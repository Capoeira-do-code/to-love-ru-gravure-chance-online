"""Verify Offline camera staging and run the native drag path with synthetic touch inputs."""

import hashlib
import importlib.util
import math
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import offline_shot_camera as camera


class ShotStaging(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PIL") and (ROOT / "tologra-revival-v014.apk").is_file(),
                         "requires Pillow and the local Offline APK")
    def test_stage_each_offline_hud_with_its_standard_rotation_and_pan_hashes(self):
        from revival_offline_gameplay_fix import prepare_offline_gameplay_fix
        from revival_pause_text_english import prepare_pause_text_english

        script = (ROOT / "tools/start_local_android.ps1").read_text(encoding="utf-8-sig")
        apk = ROOT / "tologra-revival-v014.apk"
        # Stage genuine native releases. The independent generation of quest
        # banner pictures has no bearing on the menu binary or its hash.
        with tempfile.TemporaryDirectory() as work, patch("local_quest_banners.prepare_offline_quest_previews"):
            state = Path(work).resolve()
            library = prepare_pause_text_english(state, state / "localization/en/v80", apk=apk, offline=True,
                                                 include_battle_prompts=True)
            for (home, training), (_, stock_hash, english_hash) in camera.GAMEPLAY.items():
                options = dict(animate_home=home, include_training_events=training)
                root = prepare_offline_gameplay_fix(state, apk, english_library=library,
                                                    preview_catalog=state / "unused.json", **options)
                self.assertEqual(root.name, "shop-entry-v8")
                for edition, expected in (("stock", stock_hash), ("english", english_hash)):
                    with self.subTest(home=home, training=training, edition=edition):
                        source = root / edition / "libspsys.so"
                        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected)
                        for pan in (False, True):
                            output = camera.prepare(state, english=edition == "english", pan=pan, **options)
                            digest = hashlib.sha256(output.read_bytes()).hexdigest()
                            self.assertIn(f"'{expected}' = '{digest}'", script)

    def test_device_accepts_each_offline_variant(self):
        script = (ROOT / "tools/start_local_android.ps1").read_text(encoding="utf-8-sig")
        variants = set()
        for table in ("shotRotationHashes", "shotPanHashes"):
            section = script.split(f"${table} = @{{", 1)[1].split("}", 1)[0]
            pairs = dict(re.findall(r"'([0-9a-f]{64})' = '([0-9a-f]{64})'", section))
            self.assertEqual(set(pairs), {h for _, *hashes in camera.GAMEPLAY.values() for h in hashes})
            variants.update(pairs.values())
        self.assertEqual(len(variants), 16)

    def test_preserves_standard_and_existing_files_and_rejects_modified_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            state = Path(work).resolve()
            source = state / "localization/release/retake-stats-v1/shop-entry-v8/stock/libspsys.so"
            source.parent.mkdir(parents=True)
            data = bytes(camera._YAW) + camera._ORIGINAL + b"end"
            source.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            with patch.dict(camera.GAMEPLAY, {(False, False): ("release", digest, "")}):
                result = camera.prepare(state)
                self.assertEqual(result, source.parents[1] / "shot-rotation-v1/stock/libspsys.so")
                self.assertEqual(result.read_bytes(), bytes(camera._YAW) + camera._CONTINUOUS + b"end")
                self.assertEqual(camera.prepare(state), result)
                self.assertEqual(source.read_bytes(), data)
                with self.assertRaisesRegex(ValueError, "Unexpected Shot camera"):
                    camera.prepare(state, pan=True)
                result.write_bytes(b"local change")
                with self.assertRaises(ValueError):
                    camera.prepare(state)
                self.assertEqual(result.read_bytes(), b"local change")
                source.write_bytes(data + b"?")
                with self.assertRaisesRegex(ValueError, "Unexpected Offline"):
                    camera.prepare(state)


@unittest.skipUnless(importlib.util.find_spec("unicorn") and (ROOT / "tologra-revival-v014.apk").is_file(),
                     "requires the local Offline APK and optional Unicorn x86 emulator")
class NativeShotRotation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from revival_offline_gameplay_fix import prepare_offline_gameplay_fix

        with tempfile.TemporaryDirectory() as work:
            state = Path(work).resolve()
            original = prepare_offline_gameplay_fix(state, ROOT / "tologra-revival-v014.apk")
            cls.standard = (original / "stock/libspsys.so").read_bytes()
            cls.continuous = camera.prepare(state).read_bytes()
            cls.free = camera.prepare(state, pan=True).read_bytes()

    def test_device_digest_and_scope(self):
        script = (ROOT / "tools/start_local_android.ps1").read_text(encoding="utf-8-sig")
        self.assertIn(f"'{hashlib.sha256(self.standard).hexdigest()}' = "
                      f"'{hashlib.sha256(self.continuous).hexdigest()}'", script)
        end = camera._YAW + len(camera._ORIGINAL)
        self.assertEqual(self.standard[:camera._YAW], self.continuous[:camera._YAW])
        self.assertEqual(self.standard[end:], self.continuous[end:])
        self.assertIn(f"'{hashlib.sha256(self.standard).hexdigest()}' = "
                      f"'{hashlib.sha256(self.free).hexdigest()}'", script)
        end = camera._RECENTER + len(camera._BASIC)
        self.assertEqual(self.continuous[:camera._RECENTER], self.free[:camera._RECENTER])
        self.assertEqual(self.continuous[end:], self.free[end:])

    def _machine(self, library, pro):
        import unicorn as uc

        vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        vm.mem_map(0, 0x800000)
        for i in range(struct.unpack_from("<H", library, 0x2C)[0]):
            kind, offset, virtual, _, size, *_ = struct.unpack_from("<8I", library, 0x34 + 32 * i)
            if kind == 1:
                vm.mem_write(virtual, library[offset:offset+size])
        task, stack, end = 0x510000, 0x600000, 0x700000
        vm.mem_write(task + 0x5690, bytes([pro]))  # BeGachiShot flag
        vm.mem_write(task + 0x14C4, struct.pack("<f", 25))
        vm.mem_write(0x9EBD0, b"\xb0\x01\xc3")  # opening tutorial read
        vm.mem_write(0xA07F0, b"\x31\xc0\xc3")  # no pinch
        vm.mem_write(0x9A420, b"\xc3")          # CTouch::Get
        # Feed the touch API a single synthetic pointer at 0x520000. IsTouch
        # returns the active byte. GetPos copies x and y to its second argument.
        vm.mem_write(0xA0820, bytes.fromhex("a0 08005200 c3"))
        vm.mem_write(0xA07D0, bytes.fromhex("8b542408 a1 00005200 8902 a1 04005200 894204 c3"))
        # CameraUpdate uses the engine's interpolated sine table. Supply its
        # 256 samples and per-fraction slopes without initializing a renderer.
        vm.mem_write(0x42F75C - 0xDEC, struct.pack("<I", 0x530000))
        samples = [math.sin(math.tau * i / 256) for i in range(257)]
        for i, (a, b) in enumerate(zip(samples, samples[1:])):
            vm.mem_write(0x530000 + 8*i, struct.pack("<ff", a, (b-a) / 65536))
        return vm, task, stack, end

    def _camera(self, library, pro):
        from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

        vm, task, stack, end = self._machine(library, pro)

        def frame(x=None, y=0):
            vm.mem_write(0x520000, struct.pack("<ii?", x or 0, y, x is not None))
            vm.reg_write(UC_X86_REG_ESP, stack)
            vm.mem_write(stack, struct.pack("<II", end, task))
            vm.emu_start(0x185ED0, end, count=600)  # CTTaskGravureShot::CameraOperation
            self.assertEqual(vm.reg_read(UC_X86_REG_EIP), end)
            distance, yaw, pitch = struct.unpack("<ff4xf", vm.mem_read(task + 0x14C4, 16))

            # Check the orbit vector consumed by the scene before collisions.
            vm.reg_write(UC_X86_REG_ESP, stack)
            vm.emu_start(0x184590, 0x184763, count=300)
            self.assertEqual(vm.reg_read(UC_X86_REG_EIP), 0x184763)
            sp = vm.reg_read(UC_X86_REG_ESP)
            z, height, side = struct.unpack("<f12xf12xf", vm.mem_read(sp + 0x20, 36))
            self.assertAlmostEqual(math.hypot(z, height, side), distance, places=4)
            self.assertAlmostEqual(math.remainder(math.atan2(side, z) - yaw, math.tau), 0, places=4)
            return distance, yaw, pitch

        return frame

    def test_pan_moves_position_and_target_and_zoom_still_changes_depth(self):
        from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

        for pro in (False, True):
            vm, task, stack, end = self._machine(self.free, pro)
            # A synthetic model with its origin at the default focus, and
            # right/up camera axes. Basic Shot used to pull the focus back
            # inside a 2.25-unit sphere around this point after every drag.
            vm.mem_write(task + 0x14F0, struct.pack("<I", 0x540000))
            vm.mem_write(0x540190, struct.pack("<f", 1))
            vm.mem_write(0x9BD10, bytes.fromhex("b8 00105400 c3"))
            vm.mem_write(task + 0x130, struct.pack("<8f", 1, 0, 0, 0, 0, 1, 0, 0))
            # Stub the touch API and feed TUtil::GetPinchPos both physical
            # points. The actual midpoint math and camera handler run on x86.
            vm.mem_write(0xA07F0, bytes.fromhex("a0 10005200 c3"))
            vm.mem_write(0xA0800, bytes.fromhex("d905 14005200 c3"))
            vm.mem_write(0xA0810, bytes.fromhex("e9") + struct.pack("<i", 0x272C50 - 0xA0815))
            vm.mem_write(0x9A410, bytes.fromhex("b0 01 c3"))
            vm.mem_write(0xAA480, bytes.fromhex("b8 02000000 c3"))
            vm.mem_write(0xA07D0, bytes.fromhex("8b542408 8b442410 f30f7e04c5 00005200 660fd602 c3"))
            vm.mem_write(0xA0820, bytes.fromhex("31c0 c3"))
            # CameraUpdate uses the normal room bounds for the look-at
            # target and the camera itself. Use a simple axis-aligned set.
            vm.mem_write(0xA1800, bytes.fromhex("b8 00205400 c3"))
            vm.mem_write(0x542000, struct.pack("<8f", -40, -40, -40, 0, 40, 40, 40, 0))
            vm.mem_write(0x42F75C - 0x8BC, struct.pack("<I", 0x543000))

            def gesture(x=0, y=0, scale=1, active=True):
                vm.mem_write(0x520000, struct.pack("<iiiiI f", x-64, y, x+64, y, active, scale))
                for start, stop in ((0x185ED0, end), (0x184590, 0x184DD9)):
                    vm.reg_write(UC_X86_REG_ESP, stack)
                    vm.mem_write(stack, struct.pack("<II", end, task))
                    vm.emu_start(start, stop, count=1000)
                    self.assertEqual(vm.reg_read(UC_X86_REG_EIP), stop)
                return struct.unpack("<3f4x3f", vm.mem_read(task + 0x4C, 28))

            self.assertEqual(gesture(120, 200), (0, 0, 25, 0, 0, 0))
            moved = gesture(440, 680)
            for value, expected in zip(moved, (-4, 6, 25, -4, 6, 0)):
                self.assertAlmostEqual(value, expected, places=4)
            self.assertEqual(gesture(active=False), moved)
            self.assertEqual(gesture(300, 400), moved)
            closer = gesture(300, 400, scale=2)
            self.assertAlmostEqual(closer[2], 12.5)
            self.assertEqual(closer[3:], moved[3:])
            farther = gesture(300, 400, scale=.25)
            self.assertAlmostEqual(farther[2], 40 if pro else 30)
            self.assertEqual(farther[3:], moved[3:])

    def test_short_drag_vertical_and_zoom_unchanged(self):
        for pro in (False, True):
            standard, continuous = (self._camera(lib, pro) for lib in (self.standard, self.continuous))
            for x, y in ((100, 0), (170, 80), (260, 1000), (0, -1000), (None, 0)):
                self.assertEqual(standard(x, y), continuous(x, y))
            start = standard(0)
            self.assertEqual(start, continuous(0))
            distance, yaw, pitch = standard(900, 1000)
            free_distance, free_yaw, free_pitch = continuous(900, 1000)
            self.assertAlmostEqual(yaw - start[1], -math.pi / 2, places=5)
            self.assertEqual((distance, pitch), (free_distance, free_pitch))
            self.assertNotAlmostEqual(yaw, free_yaw)

    def test_both_directions_wrap_and_resume_after_release(self):
        for pro in (False, True):
            for direction in (1, -1):
                frame = self._camera(self.continuous, pro)
                start = 0 if direction == 1 else 900
                frame(start)
                for dx in range(0, 901, 20):
                    angle = .0025 * dx
                    target = -direction * (angle + 3 * max(0, angle - .4))
                    _, yaw, _ = frame(start + direction * dx)
                    self.assertAlmostEqual(yaw, math.remainder(target, math.tau), places=5)
                self.assertGreater(abs(target), math.tau)
                self.assertEqual(frame()[1], yaw)
                self.assertEqual(frame(start)[1], yaw)
                self.assertAlmostEqual(frame(start + direction * 80)[1], yaw - direction * .2, places=5)


if __name__ == "__main__":
    unittest.main()
