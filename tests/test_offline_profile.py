"""Local profile and native callback checks. All writes go to test directories."""

import importlib.util
import base64
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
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


class OfflineNameTests(unittest.TestCase):
    def test_only_read_valid_club_names_including_utf8_limit(self):
        with tempfile.TemporaryDirectory() as state, patch("builtins.print"):
            path = Path(state) / "controller" / "offline-club.json"
            path.parent.mkdir()
            for name in ("Rin", "x" * 24, "花" * 13 + "A", "🌸" * 10, "L'été"):
                path.write_text(json.dumps({"name": " " + name + " ", "bio": "private", "picture": "x" * 100000}))
                self.assertEqual(offline_progress.club_name(path), name)
            for name in (None, {}, "", "  ", "x" * 25, "花" * 14, "🌸" * 11, "a\0b", "a\nb", "\ud800"):
                path.write_text(json.dumps({"name": name}))
                self.assertIsNone(offline_progress.club_name(path))
            for data in (b'{', b'{"name":"Cloud"}' + b' ' * 524288):
                path.write_bytes(data)
                self.assertIsNone(offline_progress.club_name(path))

    def test_member_state_name_only_preserves_first_items_and_tutorial(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)

        def fake_adb(args, *, input, **kwargs):
            if args[3:] == ["emu", "avd", "name"]:
                return subprocess.CompletedProcess(args, 0, b"GravureRevivalOffline28\nOK\n")
            shell = args[-1]
            self.assertIn('test -z "$(pidof jp.furyu.tologra)"', shell)
            self.assertIn('test "$(settings get global airplane_mode_on)" = 1', shell)
            self.assertIn("sqlite3 -bail embedded_member.sqlite3", shell)
            self.assertIn("before-rename", shell)
            self.assertNotIn("embedded_quests", shell)
            self.assertNotIn("embedded_cards", shell)
            db.executescript(input.decode("ascii"))
            stored = db.execute("SELECT hex(name) FROM profile WHERE id=1").fetchone()[0]
            return subprocess.CompletedProcess(args, 0, (stored + "\n").encode())

        with patch.object(offline_progress.subprocess, "run", side_effect=fake_adb):
            offline_progress.apply_name("adb", "emulator-5566", "First")
            self.assertEqual(db.execute("SELECT * FROM profile").fetchall(), [(1, "First", 0)])
            db.executescript("UPDATE profile SET first_items=1; CREATE TABLE tutorial(tuto_cnt); INSERT INTO tutorial VALUES(4);")
            name = "里奈'; DROP TABLE x;--"
            offline_progress.apply_name("adb", "emulator-5566", name)
            after = db.total_changes
            offline_progress.apply_name("adb", "emulator-5566", name)
            self.assertEqual(db.total_changes, after)
            self.assertEqual(db.execute("SELECT * FROM profile").fetchall(), [(1, name, 1)])
            self.assertEqual(db.execute("SELECT tuto_cnt FROM tutorial").fetchall(), [(4,)])

    def test_refuse_non_offline_target_and_unconfirmed_rename(self):
        other = subprocess.CompletedProcess([], 0, b"GravureLocal\n")
        with patch.object(offline_progress.subprocess, "run", return_value=other) as adb:
            with self.assertRaisesRegex(ValueError, "Offline AVD"):
                offline_progress.apply_name("adb", "emulator-5566", "Cloud")
            self.assertEqual(adb.call_count, 1)
            self.assertEqual(adb.call_args.args[0][3:], ["emu", "avd", "name"])
        with patch.object(offline_progress, "_run_sql", return_value=""):
            with self.assertRaisesRegex(RuntimeError, "confirm"):
                offline_progress.apply_name("adb", "emulator-5566", "Cloud")


class WalletTests(unittest.TestCase):
    def setUp(self):
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.root = Path(state.name)
        self.path = self.root / offline_profile.SETTINGS
        self.measured = self.root / offline_profile.MEASURED
        self.applied = self.root / offline_profile.APPLIED
        self.live = {1: 20, 2: 4, 3: 0, 4: 10, 5: 10, 1001: 9}
        rows = [{"item_id": i, "item_count": n} for i, n in self.live.items()]
        replies = {"/api/MemberGetCommonItem": {"data": {"data": rows}}}
        self.enterContext(patch.object(offline_profile, "load_revival_profile_data", return_value=replies))
        self.enterContext(patch.object(offline_profile, "quest_fixtures", return_value={"plans": {}}))

    def request(self, currency="coins", balance=20, amount=3, **changes):
        selected = offline_profile._load(self.path, {"items": {}, "stage": 0})
        measured = offline_profile._load(self.measured, {})
        return {"currency": currency, "balance": balance, "amount": amount,
                "version": offline_profile._fingerprint([selected, measured]), **changes}

    def apply_live(self, adb, serial, item, count=0, free=0):
        if item == 0xFFFFFFFF:
            return
        self.live[item] = count
        if item == 5:
            self.live[4] = free

    def test_strict_request_stale_balance_and_caps(self):
        for change in ({"currency": "fp"}, {"currency": []}, {"amount": 0}, {"amount": -1},
                       {"amount": True}, {"amount": 0.1}, {"amount": "5"}, {"balance": True},
                       {"balance": -1}, {"balance": 21}, {"balance": 20.0}, {"version": "old"},
                       {"amount": offline_profile.MAX}, {"item": 3}, {"infiniteGems": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                offline_profile.wallet_edit(self.root, None, self.request(**change))
        self.assertFalse(self.path.exists())
        first = self.request(amount=offline_profile.MAX - 20)
        reply = offline_profile.wallet_edit(self.root, None, first)
        self.assertEqual(reply["wallet"]["coins"], offline_profile.MAX)
        with self.assertRaisesRegex(ValueError, "changed"):
            offline_profile.wallet_edit(self.root, None, first)
        with self.assertRaisesRegex(ValueError, "maximum"):
            offline_profile.wallet_edit(self.root, None, self.request(balance=offline_profile.MAX))
        self.assertFalse(self.applied.exists())

    def test_closed_wallet_uses_current_and_then_pending_balances(self):
        saved = {"stage": 0, "items": {"1": 40, "2": 14, "1001": 9}, "gems": 21}
        self.path.write_text(json.dumps(saved))
        self.measured.write_text(json.dumps({"applied": offline_profile._fingerprint(saved)}))
        (self.root / "collection-snapshot.json").write_text(json.dumps({"items": {"1": 30, "2": 4}, "gems": 17}))
        for request in (self.request("points", 4, 6), self.request("gems", 17, 7), self.request("coins", 30, 8)):
            request["version"] = self.request()["version"]
            result = offline_profile.wallet_edit(self.root, None, request)
            self.assertEqual(result["inventoryVersion"], self.request()["version"])
        self.assertEqual(result["wallet"], {"coins": 38, "points": 10, "gems": 24, "infiniteGems": False})
        self.assertEqual(json.loads(self.path.read_bytes()),
                         {"stage": 0, "items": {"1": 38, "2": 10, "1001": 9}, "gems": 24})
        with self.assertRaisesRegex(ValueError, "balance changed"):
            offline_profile.wallet_edit(self.root, None, self.request("gems", 17, 7))

    def test_infinite_gems_keep_previous_amount_when_adding_points(self):
        saved = {"stage": 0, "items": {}, "gems": 47, "infiniteGems": True}
        self.path.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "Infinite gems"):
            offline_profile.wallet_edit(self.root, None, self.request("gems", offline_profile.MAX))
        reply = offline_profile.wallet_edit(self.root, None, self.request("points", 4))
        self.assertEqual(reply["wallet"], {"coins": 20, "points": 7, "gems": offline_profile.MAX, "infiniteGems": True})
        self.assertEqual(json.loads(self.path.read_bytes())["gems"], 47)
        with (patch.object(offline_profile, "_live_items", return_value=self.live),
              patch.object(offline_profile, "_send_shop", side_effect=self.apply_live),
              patch.object(offline_profile, "install_items")):
            offline_profile.buy("adb", "offline", self.root, 5, 1, infinite=False)
        self.assertEqual([self.live[i] for i in (3, 4, 5)], [0, 47, 47])

    def test_live_requires_verified_offline_device_and_confirmed_shop_command(self):
        with (patch.object(offline_profile, "_adb", return_value=b"GravureLocal\n") as adb,
              self.assertRaisesRegex(ValueError, "Offline AVD")):
            offline_profile.wallet_edit(self.root, None, self.request(), adb="adb", serial="emulator-5566")
        adb.assert_called_once_with("adb", "emulator-5566", "emu", "avd", "name")
        with (patch.object(offline_profile, "_live_items") as read,
              patch.object(offline_profile, "_send_shop", side_effect=RuntimeError("busy")),
              self.assertRaisesRegex(RuntimeError, "home screen")):
            offline_profile.wallet_edit(self.root, None, self.request(), adb="adb", serial="emulator-5566")
        read.assert_not_called()
        with (patch.object(offline_profile, "_live_items", return_value={**self.live, 1: 19}),
              patch.object(offline_profile, "_send_shop") as sent, self.assertRaisesRegex(ValueError, "balance changed")):
            offline_profile.wallet_edit(self.root, None, self.request(), adb="adb", serial="emulator-5566")
        sent.assert_called_once_with("adb", "emulator-5566", 0xFFFFFFFF)
        with (patch.object(offline_profile, "_live_items", return_value=self.live),
              patch.object(offline_profile, "_send_shop"), self.assertRaisesRegex(RuntimeError, "confirm")):
            offline_profile.wallet_edit(self.root, None, self.request(), adb="adb", serial="emulator-5566")
        self.assertFalse(self.path.exists())
        self.assertFalse(self.applied.exists())
        with (patch.object(offline_profile, "_live_items", return_value=self.live),
              patch.object(offline_profile, "_send_shop", side_effect=self.apply_live) as sent,
              patch.object(offline_profile, "install_items") as install):
            for name, old, add in (("coins", 20, 5), ("gems", 10, 8), ("points", 4, 3)):
                reply = offline_profile.wallet_edit(self.root, None, self.request(name, old, add),
                                                    adb="adb", serial="emulator-5566")
            self.assertEqual([call.args[2:] for call in sent.call_args_list],
                             [(0xFFFFFFFF,), (1, 25, 0), (0xFFFFFFFF,), (5, 18, 18), (0xFFFFFFFF,), (2, 7, 0)])
            self.assertEqual(reply["wallet"], {"coins": 25, "points": 7, "gems": 18, "infiniteGems": False})
            saved = json.loads(self.path.read_bytes())
            self.assertEqual(self.applied.read_text(), offline_profile._fingerprint(saved))
            install.assert_called_with("adb", "emulator-5566", saved, live=True)
            self.applied.write_text("changed")
            with self.assertRaisesRegex(ValueError, "Restart"):
                offline_profile.wallet_edit(self.root, None, self.request(balance=25), adb="adb", serial="emulator-5566")
            self.assertEqual(sent.call_count, 6)


class ShopTransportTests(unittest.TestCase):
    def test_snapshot_transport_only_accepts_a_replacement_from_the_live_hud(self):
        shell = shutil.which("sh")
        if not shell and (git := shutil.which("git")):
            candidate = Path(git).parents[1] / "bin/sh.exe"
            if candidate.exists():
                shell = str(candidate)
        if not shell:
            self.skipTest("requires sh or Git for Windows")
        from native_shop_entry import _SIGNALS
        with patch.object(offline_profile, "_adb", side_effect=[b"GravureRevivalOffline28\n", b"snapshot-received\n"]) as adb:
            offline_profile._send_shop("adb", "emulator-5566", 0xFFFFFFFF)
        # Run the actual shell transaction in an isolated directory. Substitute
        # only device paths, Android tools, uid and the asynchronous HUD tick.
        command = adb.call_args.args[-1].replace("cd /data/data/jp.furyu.tologra", "cd .")
        command = command.replace("/data/data/jp.furyu.tologra/files/", "files/")
        self.assertNotIn("/data/", command)
        stub = r"""
getprop() { echo 28; }
settings() { echo 1; }
pidof() { echo 1234; }
chown() { :; }
restorecon() { :; }
stat() { if [ "$2" = "%u" ]; then echo 10001; else command stat "$@"; fi; }
sleep() {
    if [ "$mode" != timeout ]; then
        test ! -e "$snapshot"
        cmp "$signal" ../expected
        if [ "$mode" = ready ]; then cp ../fresh "$snapshot"; fi
        if [ "$mode" = busy ]; then
            rm "$signal"
            printf 'other' > "$signal"
            mode=timeout
        else
            rm "$signal"
        fi
    fi
}
"""
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "expected").write_bytes(struct.pack("<III", 0xFFFFFFFF, 0, 0))
            (root / "fresh").write_bytes(b"B" * 1144)
            for mode in ("ready", "timeout", "consumed", "pending", "busy"):
                with self.subTest(mode=mode):
                    cwd = root / mode
                    files = cwd / "files"
                    files.mkdir(parents=True)
                    snapshot, signal = files / Path(offline_inventory.SNAPSHOT).name, files / Path(_SIGNALS).name
                    snapshot.write_bytes(b"A" * 1144)
                    if mode == "pending":
                        signal.write_bytes(b"other")
                    result = subprocess.run([shell, "-c", "mode=" + mode + "\n" + stub + command], cwd=cwd,
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode == 0, mode == "ready", result.stderr)
                    self.assertEqual(b"snapshot-received" in result.stdout, mode == "ready")
                    self.assertEqual(snapshot.read_bytes(), (b"B" if mode == "ready" else b"A") * 1144)
                    if mode in ("pending", "busy"):
                        self.assertEqual(signal.read_bytes(), b"other")
                        signal.unlink()
                    self.assertEqual(list(files.iterdir()), [snapshot])

    def test_only_the_offline_read_command_invalidates_a_snapshot(self):
        with patch.object(offline_profile, "_adb", return_value=b"GravureLocal\n") as adb:
            with self.assertRaisesRegex(ValueError, "Offline AVD"):
                offline_profile._send_shop("adb", "emulator-5566", 0xFFFFFFFF)
            self.assertEqual(adb.call_count, 1)
            for count, free, deferred in ((1, 0, False), (0, 1, False), (0, 0, True)):
                with self.assertRaises(ValueError):
                    offline_profile._send_shop("adb", "emulator-5566", 0xFFFFFFFF, count, free, deferred=deferred)
            self.assertEqual(adb.call_count, 1)
        with patch.object(offline_profile, "_adb", side_effect=[b"GravureLocal\n", b"menu-received\n"]) as adb:
            offline_profile.refresh_online("adb", "emulator-5562")
            self.assertNotIn(offline_inventory.SNAPSHOT, adb.call_args.args[-1])
        for item in (1, 2):
            with patch.object(offline_profile, "_adb", side_effect=[b"GravureRevivalOffline28\n", b"menu-received\n"]) as adb:
                offline_profile._send_shop("adb", "emulator-5566", item, 0, 0)
                command = adb.call_args.args[-1]
                self.assertNotIn(offline_inventory.SNAPSHOT, command)
                self.assertIn(r"\377" * 4 + "'", command)

    def test_infinite_gems_restore_original_balance_and_leave_paid_alone(self):
        balances = {3: 0, 4: 128, 5: 128, 1001: 6}
        def apply(adb, serial, item, count, free):
            balances[item] = count
            if item == 5:
                balances[4] = free

        with (tempfile.TemporaryDirectory() as state, patch.object(offline_profile, "_live_items", return_value=balances),
              patch.object(offline_profile, "_send_shop", side_effect=apply), patch.object(offline_profile, "install_items")):
            root = Path(state)
            for item, amount, toggle in ((3, 1, True), (5, 2, True), (5, 1, 0), (1001, 1, True)):
                with self.assertRaises(ValueError):
                    offline_profile.buy("adb", "offline", root, item, amount, infinite=toggle)
            offline_profile.buy("adb", "offline", root, 5, 1, infinite=True)
            self.assertTrue(offline_profile.infinite_gems(root))
            self.assertEqual((balances[3], balances[4], balances[5]), (0, offline_profile.MAX, offline_profile.MAX))
            balances[4] -= 50
            balances[5] -= 50
            self.assertEqual(offline_profile.gem_balance("adb", "offline", root), offline_profile.MAX)
            offline_profile.buy("adb", "offline", root, 1001, 10)
            offline_profile.buy("adb", "offline", root, 5, 1, infinite=False)
            self.assertFalse(offline_profile.infinite_gems(root))
            self.assertEqual(balances, {3: 0, 4: 128, 5: 128, 1001: 16})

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

    def test_only_a_club_name_needs_no_progress_edit_or_inventory(self):
        source = self.directory / "controller" / "offline-club.json"
        source.parent.mkdir()
        source.write_text(json.dumps({"name": "Sky", "picture": "local", "theme": "mint", "bio": "private"}))
        args = ["offline_progress.py", "--serial", "emulator-5566", "--adb", "mock",
                "--revival-apk", str(ROOT / "tologra-revival-v014.apk"), "--club-profile", str(source)]
        with (patch.object(sys, "argv", args), patch.object(offline_progress, "_run_sql", return_value="536B79") as sql,
              patch.object(offline_progress, "install_items") as inventory):
            self.assertEqual(offline_progress.main(), 0)
            inventory.assert_not_called()
            self.assertEqual(sql.call_count, 1)
            self.assertTrue(sql.call_args.kwargs["member_only"])
            statement = sql.call_args.args[2]
            self.assertIn("536B79", statement)
            self.assertNotIn("private", statement)
            self.assertNotIn("tutorial", statement)
            self.assertFalse((self.directory / offline_profile.APPLIED).exists())
        # Confirm this is the table queried by the bundled member-state handler.
        self.assertIn(b"SELECT name FROM profile WHERE id=1\0", self.dex._data)

    def test_wallet_and_collection_use_the_same_balances_and_item_ids(self):
        import offline_collection
        apk = ROOT / "tologra-revival-v014.apk"
        snapshot = {"items": {"1": 150, "2": 91}, "gems": 65}
        (self.directory / "collection-snapshot.json").write_text(json.dumps(snapshot))
        view = offline_collection.offline_collection(self.directory, apk, False, snapshot)
        for currency in ("gems", "coins", "points"):
            request = {"currency": currency, "amount": 10, "balance": view["wallet"][currency],
                       "version": view["inventoryVersion"]}
            view = offline_profile.wallet_edit(self.directory, self.dex, request)
            self.assertTrue(self.edit()["pending"])
        reread = offline_collection.offline_collection(self.directory, apk, False, snapshot)
        self.assertEqual(view["wallet"], {"coins": 160, "points": 101, "gems": 75, "infiniteGems": False})
        self.assertEqual(reread["wallet"], view["wallet"])
        self.assertEqual(reread["inventoryVersion"], view["inventoryVersion"])
        self.assertEqual({i["id"]: i["count"] for i in reread["inventory"] if i["id"] in (1, 2)}, {1: 160, 2: 101})

    def test_collection_removal_quantity_unlock_and_stale_editor(self):
        import offline_collection
        apk = ROOT / "tologra-revival-v014.apk"
        def view():
            return offline_collection.offline_collection(self.directory, apk, True, {"items": {"1001": 10}})
        def change(version, kind, item, count):
            return offline_profile.inventory_edit(self.directory, self.dex,
                                                  dict(version=version, kind=kind, id=item, count=count))
        profile = view()
        version = profile["inventoryVersion"]
        self.assertEqual(len(profile["equipment"]), 1072)
        self.assertTrue(all(r["count"] == 1 for r in profile["equipment"]))
        for kind, item, count in ((1, 20023100, 0), (1, 40100200, 74), (1, 40100200, -1), (1, 40100200, True),
                                  (1, 999, 1), (5, 3, 2), (0, 5, 1), (True, 40100200, 1)):
            with self.assertRaises(ValueError):
                change(version, kind, item, count)
        self.assertFalse((self.directory / offline_profile.SETTINGS).exists())
        edited = change(version, 1, 40100200, 3)
        with self.assertRaisesRegex(ValueError, "changed"):
            change(version, 5, 7, 0)
        removed = change(edited["inventoryVersion"], 5, 7, 0)
        saved = change(removed["inventoryVersion"], 0, 1001, 0)
        refreshed = view()
        self.assertEqual(refreshed["inventoryVersion"], saved["inventoryVersion"])
        self.assertEqual(next(r for r in refreshed["inventory"] if r["id"] == 1001)["count"], 0)
        pieces = {(r["kind"], r["id"]): r for r in refreshed["equipment"]}
        self.assertEqual((pieces[1, 40100200]["count"], pieces[5, 7]["count"]), (3, 0))
        selected = json.loads((self.directory / offline_profile.SETTINGS).read_bytes())
        unlocked = offline_profile.unlocked_profile(self.directory, dict(selected, unlockAll=True),
                                                    offline_profile.balances(self.dex))
        self.assertEqual(unlocked["wardrobe"], {"1:40100200": 3})
        payload = bytearray([1] * 1072)
        payload[11] = 3
        payload[1061] = 0
        digest = offline_profile.sha256(payload).hexdigest().encode()
        with patch.object(offline_profile, "_adb", side_effect=[b"GravureRevivalOffline28\n", digest]) as adb:
            offline_profile.install_wardrobe("adb", "emulator-5566", selected, self.dex)
            self.assertEqual(adb.call_args.kwargs["data"], base64.b64encode(payload))
        change(saved["inventoryVersion"], 5, 7, 1)
        self.assertEqual(json.loads((self.directory / offline_profile.SETTINGS).read_bytes())["wardrobe"],
                         {"1:40100200": 3})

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
        lines = (ROOT / "tools/offline_wardrobe.s").read_text().splitlines()
        source = "\n".join(line for line in lines if not line.startswith("#"))
        code = Ks(KS_ARCH_X86, KS_MODE_32).asm(source, addr=offline_inventory.WARDROBE_ENTRY, as_bytes=True)[0]
        self.assertEqual(code, offline_inventory.WARDROBE_CODE)

    @unittest.skipUnless(importlib.util.find_spec("unicorn"), "optional x86 emulator")
    def test_native_wardrobe_filter_and_deterministic_copies(self):
        import unicorn as uc
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_ESP
        vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        vm.mem_map(0, 0x800000)
        entry = offline_inventory.WARDROBE_ENTRY
        vm.mem_write(entry, offline_inventory.WARDROBE_CODE)
        stack, array, row = 0x500000, 0x510000, 0x520000
        vm.reg_write(UC_X86_REG_EBX, 0x1DA714)
        vm.mem_write(stack, struct.pack("<II", array, row))
        vm.mem_write(stack + 0x10, struct.pack("<I", 1072))
        vm.mem_write(row + 8, struct.pack("<I", 234))
        observed = []
        counts = bytearray([1] * 1072)
        counts[11:13] = bytes([0, 3])

        def hook(machine, address, size, data):
            sp = machine.reg_read(UC_X86_REG_ESP)
            self.assertEqual(sp % 16, 12)
            arg, second = struct.unpack("<II", machine.mem_read(sp + 4, 8))
            if address == 0x6B390:
                machine.mem_write(arg, bytes(counts))
            elif address == 0x668B0:
                self.assertEqual((arg, second), (array, row))
                observed.append(struct.unpack("<I", machine.mem_read(second + 8, 4))[0])
            machine.reg_write(UC_X86_REG_EAX, len(counts))

        for address in (0x6B330, 0x6B390, 0x6B3B0, 0x668B0):
            vm.mem_write(address, b"\xc3")
            vm.hook_add(uc.UC_HOOK_CODE, hook, begin=address, end=address)

        def run(index=None):
            vm.reg_write(UC_X86_REG_ESP, stack - 4)
            vm.mem_write(stack - 4, struct.pack("<I", 0x9F28B))
            vm.reg_write(UC_X86_REG_ESI, row)
            vm.reg_write(UC_X86_REG_EDI, index or 0)
            vm.emu_start(entry if index is None else entry + 2, 0x9F28B, count=50000)
            self.assertEqual(vm.reg_read(UC_X86_REG_ESP), stack)
            self.assertEqual(vm.reg_read(UC_X86_REG_EDI), index or 0)
            self.assertEqual(struct.unpack("<I", vm.mem_read(row + 8, 4))[0], 234)

        run()
        run(11)
        self.assertEqual(observed, [])
        run(12)
        run(13)
        self.assertEqual(observed, [234, 1000001201, 1000001202, 234])
        for index, value in ((0, 0), (931, 2), (13, 99)):
            counts[index] = value
            observed.clear()
            run()
            run(11)
            run(12)
            self.assertEqual(observed, [234, 234])
            counts[index] = 1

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
