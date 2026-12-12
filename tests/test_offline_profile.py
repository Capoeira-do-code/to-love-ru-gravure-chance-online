"""Local profile and native callback checks. All writes go to test directories."""

import importlib.util
import base64
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import offline_inventory
import offline_profile
import offline_progress
from revival_catalog import RevivalDex


class ShopTransportTests(unittest.TestCase):
    def test_windows_adb_uses_text_for_live_binary_inventory(self):
        # LF, CRLF and Ctrl-Z all occur naturally in little-endian balances.
        values = {i: 10 for i in range(1, 144)}
        values.update({1: 26, 2: 0x0a0d, 3: 0})
        payload = b"".join(struct.pack("<II", i, n) for i, n in values.items())
        text = base64.encodebytes(payload).replace(b"\n", b"\r\n")
        avd = b"GravureRevivalOffline28\r\r\nOK\r\r\n"
        with patch("offline_profile._adb", side_effect=[avd, text]) as call:
            inventory = offline_profile.shop_inventory("adb", "emulator-5578")
            self.assertEqual(inventory, {i: n for i, n in values.items() if i not in (3, 4, 5)})
            self.assertIn("base64 " + offline_inventory.SNAPSHOT, call.call_args.args[-1])
        with patch("offline_profile._adb", side_effect=[avd, text[:-6]]), self.assertRaises((ValueError, RuntimeError)):
            offline_profile.shop_inventory("adb", "emulator-5578")
        sent = struct.pack("<IIII", 1, 26, 2, 0x0a0d).ljust(1144, b"\x00")
        expected = offline_profile.sha256(sent).hexdigest().encode()
        with patch("offline_profile._adb", side_effect=[avd, expected]) as call:
            offline_profile.install_items("adb", "emulator-5578", {"items": {"1": 26, "2": 0x0a0d}})
            self.assertIn("base64 -d", call.call_args.args[-1])
            self.assertEqual(call.call_args.kwargs["data"], base64.b64encode(sent))


@unittest.skipUnless((ROOT / "tologra-revival-v014.apk").exists(), "needs local v014 resources")
class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(ROOT / "tologra-revival-v014.apk") as apk:
            cls.dex = RevivalDex(apk.read("classes.dex"))

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.directory = Path(d.name)

    def edit(self, request=None):
        return offline_profile.edit(self.directory, self.dex, True, request)

    def test_sparse_edit_advance_and_snapshot(self):
        defaults = self.edit()
        self.assertFalse(defaults["snapshot"])
        self.assertEqual(len(defaults["items"]), 140)
        self.assertEqual(len(defaults["stages"]), 42)
        self.assertEqual(len(defaults["levels"]), 92)
        self.assertEqual((defaults["level"], defaults["nextLevel"], defaults["activeStage"]), (0, 0, 0))
        measured = {str(r["id"]): r["count"] for r in defaults["items"]}
        measured["1004"] = 89
        (self.directory / offline_profile.MEASURED).write_text(json.dumps({
            "items": measured, "cleared": 4, "lastStage": 1101100,
        }))
        current = self.edit()
        self.assertTrue(current["snapshot"])
        self.assertEqual(current["cleared"], 4)
        request = {"version": current["version"], "items": {"1001": 47, "1002": 0}, "stage": 1102001}
        saved = self.edit(request)
        self.assertTrue(saved["pending"])
        self.assertEqual(saved, self.edit())
        counts = {row["id"]: row["count"] for row in saved["items"]}
        self.assertEqual((counts[1001], counts[1002], counts[1004]), (47, 0, 89))
        with self.assertRaises(ValueError):
            self.edit(request)
        self.assertEqual(offline_profile.story_path(self.dex, 1102001),
                         [1100001, 1100100, 1101001, 1101100, 1101200, 1101300, 1101002])

    def test_bad_requests_leave_no_edits(self):
        version = self.edit()["version"]
        for value in ({"items": {"1001": -1}}, {"items": {"1": True}}, {"stage": 1100100},
                      {"stage": 9999999}, {"items": {"3": 1234}}, {"items": {"2": 10 ** 12}},
                      {"level": 1101001}, {"level": 2108100}, {"level": True}, {"level": -1}):
            with self.assertRaises(ValueError):
                self.edit(dict(value, version=version))
        self.assertFalse((self.directory / offline_profile.SETTINGS).exists())

    def test_level_selection_and_cancel_preserve_old_applied_settings(self):
        old = {"items": {"1002": 33}, "stage": 1101001}
        path = self.directory / offline_profile.SETTINGS
        path.write_text(json.dumps(old))
        (self.directory / offline_profile.APPLIED).write_text(offline_profile._fingerprint(old))
        profile = self.edit()
        self.assertFalse(profile["pending"])
        self.assertEqual(profile["level"], 0)
        self.assertEqual(profile["levels"][2]["name"], "Chapter 1 Area 1 · Stage 2")
        saved = self.edit(dict(version=profile["version"], level=1101200))
        self.assertTrue(saved["pending"])
        self.assertEqual((saved["level"], saved["stage"]), (1101200, 1101001))
        self.assertEqual(json.loads(path.read_bytes()), dict(old, level=1101200))
        with self.assertRaisesRegex(ValueError, "changed"):
            self.edit(dict(version=profile["version"], level=0))
        cancelled = self.edit(dict(version=saved["version"], level=0))
        self.assertEqual(cancelled, profile)
        self.assertEqual(json.loads(path.read_bytes()), old)

    def test_level_staged_while_running_is_applied_only_on_idle_restart(self):
        profile = self.edit()
        with patch("offline_profile._adb", side_effect=AssertionError("edit touched a running game")):
            staged = self.edit(dict(version=profile["version"], level=1101300))
        self.assertTrue(staged["pending"])
        self.assertFalse((self.directory / offline_profile.APPLIED).exists())
        args = ["offline_progress.py", "--adb", "unused", "--serial", "emulator-5596",
                "--revival-apk", str(ROOT / "tologra-revival-v014.apk"), "--profile-dir", str(self.directory)]
        with (patch.object(sys, "argv", args), patch("offline_progress.install_items"),
              patch("offline_progress.apply", side_effect=[False, True]) as apply):
            self.assertEqual(offline_progress.main(), 0)
            self.assertFalse((self.directory / offline_profile.APPLIED).exists())
            self.assertTrue(apply.call_args.kwargs["skip_tutorial"])
            self.assertIn("(1101300)", apply.call_args.args[2])
            self.assertEqual(offline_progress.main(), 0)
        self.assertFalse(self.edit()["pending"])

    def test_unlock_queues_and_cancels_without_losing_previous_settings(self):
        old = {"items": {"1001": 47}, "gems": 85, "stage": 1101001, "level": 1101100}
        path = self.directory / offline_profile.SETTINGS
        path.write_text(json.dumps(old))
        initial = self.edit()
        self.assertEqual(initial["totalStages"], 304)
        for request in ({"unlockAll": 1}, {"unlockAll": True, "items": {"1": 0}}):
            with self.assertRaises(ValueError):
                self.edit(dict(request, version=initial["version"]))
        with patch("offline_profile._adb", side_effect=AssertionError("edit touched a running game")):
            queued = self.edit(dict(version=initial["version"], unlockAll=True))
            self.assertTrue(queued["unlockAll"] and queued["pending"])
            self.assertEqual(json.loads(path.read_bytes()), dict(old, unlockAll=True))
            with self.assertRaisesRegex(ValueError, "changed"):
                self.edit(dict(version=initial["version"], unlockAll=False))
            self.assertEqual(self.edit(dict(version=queued["version"], unlockAll=False)), initial)
        self.assertEqual(json.loads(path.read_bytes()), old)

    def test_unlock_waits_for_idle_and_restores_missing_items_once(self):
        path = self.directory / offline_profile.SETTINGS
        path.write_text(json.dumps({"items": {"1001": 0, "1002": 98}, "stage": 1101001, "gems": 56}))
        measured = {str(r["id"]): r["count"] for r in self.edit()["items"]}
        measured["1004"] = 109
        (self.directory / offline_profile.MEASURED).write_text(json.dumps({"items": measured}))
        queued = self.edit(dict(version=self.edit()["version"], unlockAll=True))
        args = ["offline_progress.py", "--adb", "unused", "--serial", "emulator-5596",
                "--revival-apk", str(ROOT / "tologra-revival-v014.apk"), "--profile-dir", str(self.directory)]
        with (patch.object(sys, "argv", args), patch("offline_progress.install_items") as install,
              patch("offline_progress.apply", side_effect=[False, True]) as apply):
            self.assertEqual(offline_progress.main(), 0)
            self.assertEqual(self.edit(), queued)
            install.assert_not_called()
            self.assertFalse((self.directory / offline_profile.APPLIED).exists())
            self.assertEqual(offline_progress.main(), 0)
            self.assertTrue(apply.call_args.kwargs["skip_tutorial"])
            expected = {"items": {"2": 1, "1001": 1, "1002": 98, "1004": 109}, "gems": 56, "stage": 0}
            self.assertEqual(install.call_args.args[2], expected)
            self.assertEqual(json.loads(path.read_bytes()), expected)
            self.assertEqual(offline_progress.main(), 0)
            self.assertEqual(apply.call_count, 2)
        result = self.edit()
        self.assertFalse(result["pending"] or result["unlockAll"])
        self.assertTrue(all(item["count"] >= 1 for item in result["items"]))

    def test_native_snapshot_after_edit(self):
        current = self.edit()
        self.edit({"version": current["version"], "items": {"1001": 47}})
        selected = json.loads((self.directory / offline_profile.SETTINGS).read_bytes())
        (self.directory / offline_profile.APPLIED).write_text(offline_profile._fingerprint(selected))
        items = {r["id"]: r["count"] for r in current["items"]}
        items.update({3: 0, 4: 10, 5: 10, 1001: 46})
        live = b"".join(struct.pack("<II", i, n) for i, n in items.items())
        captured = b"1100001|-1100001000000\n1100100|2\nACTIVE|1101100\nITEMS\n" + base64.b64encode(live)
        with patch("offline_profile._adb", side_effect=[b"GravureRevivalOffline28\nOK\n", captured]):
            offline_profile.capture(Path("adb"), "emulator-5596", self.directory)
        profile = self.edit()
        self.assertTrue(profile["snapshot"])
        self.assertFalse(profile["pending"])
        self.assertEqual((profile["cleared"], profile["lastStage"]), (2, 1100100))
        self.assertEqual((profile["nextLevel"], profile["activeStage"]), (1101100, 1101100))
        self.assertTrue(profile["levels"][0]["cleared"])
        self.assertFalse(profile["levels"][1]["cleared"])
        self.assertEqual(next(i["count"] for i in profile["items"] if i["id"] == 1001), 46)


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("keystone"), "optional assembler")
    def test_assembly(self):
        from keystone import Ks, KS_ARCH_X86, KS_MODE_32
        lines = (ROOT / "tools/offline_inventory.s").read_text().splitlines()
        source = "\n".join(line for line in lines if not line.startswith("#"))
        code = Ks(KS_ARCH_X86, KS_MODE_32).asm(source, addr=offline_inventory.ENTRY, as_bytes=True)[0]
        self.assertEqual(code, offline_inventory.CODE)

    @unittest.skipUnless(importlib.util.find_spec("unicorn"), "optional x86 emulator")
    def test_item_callback_and_snapshot(self):
        import unicorn as uc
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_ESP
        vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        vm.mem_map(0, 0x800000)
        vm.mem_write(offline_inventory.ENTRY, offline_inventory.CODE)
        stack, frame, pointers, entries = 0x50000C, 0x510000, 0x520000, 0x530000
        vm.reg_write(UC_X86_REG_ESP, stack)
        vm.reg_write(UC_X86_REG_EBP, frame)
        vm.reg_write(UC_X86_REG_EBX, 0x1DA714)
        vm.mem_write(frame + 12, struct.pack("<I", 735))
        vm.mem_write(stack, struct.pack("<I", 0x9F651))
        vm.mem_write(stack + 0x44, struct.pack("<IIII", 0, 143, 0, pointers))
        for i in range(143):
            vm.mem_write(pointers + i * 4, struct.pack("<I", entries + i * 16))
            vm.mem_write(entries + i * 16 + 8, struct.pack("<II", 1001+i, 10))
        edits = struct.pack("<6I", 1002, 0, 1001, 123, 1004, 10 ** 9).ljust(1144, b"\0")
        observed = []

        def io_hook(machine, address, size, data):
            sp = machine.reg_read(UC_X86_REG_ESP)
            self.assertEqual(sp % 16, 12)
            arg = struct.unpack("<I", machine.mem_read(sp + 4, 4))[0]
            if address == 0x6B390:
                machine.mem_write(arg, edits)
            if address == 0x6B4D0:
                observed.extend(struct.iter_unpack("<II", machine.mem_read(arg, 1144)))
            machine.reg_write(UC_X86_REG_EAX, 1144)

        for address in (0x6B330, 0x6B390, 0x6B3B0, 0x6B4D0):
            vm.mem_write(address, b"\xc3")
            vm.hook_add(uc.UC_HOOK_CODE, io_hook, begin=address, end=address)
        vm.emu_start(offline_inventory.ENTRY, 0x9F651, count=200000)
        self.assertEqual(len(observed), 143)
        self.assertEqual(observed[:4], [(1001, 123), (1002, 0), (1003, 10), (1004, 10)])
        self.assertEqual(vm.reg_read(UC_X86_REG_EAX), 735)
        self.assertEqual(vm.reg_read(UC_X86_REG_ESP), stack+4)


if __name__ == "__main__":
    unittest.main()
