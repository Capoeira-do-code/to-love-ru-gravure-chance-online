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
    def test_device_accepts_each_offline_variant(self):
        script = (ROOT / "tools/start_local_android.ps1").read_text(encoding="utf-8-sig")
        section = script.split("$shotRotationHashes = @{", 1)[1].split("}", 1)[0]
        pairs = dict(re.findall(r"'([0-9a-f]{64})' = '([0-9a-f]{64})'", section))
        self.assertEqual(set(pairs), {h for _, *hashes in camera.GAMEPLAY.values() for h in hashes})
        self.assertEqual(len(set(pairs.values())), 8)

    def test_preserves_standard_and_existing_files_and_rejects_modified_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            state = Path(work).resolve()
            source = state / "localization/release/retake-stats-v1/shop-entry-v7/stock/libspsys.so"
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

    def test_device_digest_and_scope(self):
        script = (ROOT / "tools/start_local_android.ps1").read_text(encoding="utf-8-sig")
        self.assertIn(f"'{hashlib.sha256(self.standard).hexdigest()}' = "
                      f"'{hashlib.sha256(self.continuous).hexdigest()}'", script)
        end = camera._YAW + len(camera._ORIGINAL)
        self.assertEqual(self.standard[:camera._YAW], self.continuous[:camera._YAW])
        self.assertEqual(self.standard[end:], self.continuous[end:])

    def _camera(self, library, pro):
        import unicorn as uc
        from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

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
