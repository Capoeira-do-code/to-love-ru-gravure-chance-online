"""Exercise the RGB mapping and pointer gestures without a real emulator."""

import asyncio
import json
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from browser_local import LocalGame, Viewer
from window_frames import FRAME, SLOT_BYTES, WindowFrames, stream_window


class FrameTests(unittest.TestCase):
    def setUp(self):
        # A regular bytearray has the same slice and pack_into semantics on Linux CI.
        with patch("window_frames.mmap.mmap", side_effect=lambda fd, size, **_: bytearray(size)):
            self.ring = WindowFrames()

    def test_ring_sequence_matches_windows_reader(self):
        for i in range(1, 5):
            data = bytes([i, 125, 255]) * 8
            packet = self.ring.publish(4, 2, data)
            self.assertEqual(len(packet), 45)
            self.assertEqual(FRAME.unpack(packet), (b"F", 4, 2, i, self.ring.key.encode("ascii")))
            offset = i % 3 * SLOT_BYTES
            self.assertEqual(struct.unpack_from("<Q", self.ring.map, offset), (i,))
            self.assertEqual(self.ring.map[offset+8:offset+32], data)
        self.assertEqual(struct.unpack_from("<Q", self.ring.map, SLOT_BYTES), (4,))
        for values in ((0, 0, b""), (2, 1, b"abc"), (1, 4097, bytes(3 * 4097))):
            with self.assertRaises(ValueError):
                self.ring.publish(*values)

    def test_only_visible_frames_and_no_video_backlog(self):
        stop = asyncio.Event()
        game = Mock(frames=self.ring, stop=stop, visible=False)

        def frames():
            yield 1, 1, b"abc"
            game.visible = True
            for _ in range(3):
                yield 1, 1, b"rgb"
            stop.set()
            yield 1, 1, b"end"

        emulator = Mock()
        emulator.frames.side_effect = frames
        with patch("window_frames.time.monotonic", side_effect=[1.0, 2.0, 2.001, 2.016]):
            stream_window(game, emulator)
        self.assertEqual(game.loop.call_soon_threadsafe.call_count, 2)
        self.assertEqual(self.ring.sequence, 2)


class PointerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.game = LocalGame.__new__(LocalGame)
        self.game.size = (721, 1281)
        self.game.stage = "ready"
        self.game.operator = None
        self.game.emulator = Mock()
        self.viewer = Viewer()

    async def send(self, phase, **fields):
        await self.game.receive(self.viewer, json.dumps(dict(phase=phase, x=.5, **fields)))

    async def test_pinch_pairs_and_releases_in_one_event(self):
        for phase, r in [("down", .14), ("move", .29), ("move", .05), ("up", .05)]:
            await self.send(phase, type="pinch", y=.3, radius=r)
            points = self.game.emulator.touch.call_args.args[0]
            self.assertEqual([p["id"] for p in points], [0, 1])
            self.assertEqual([p["x"] for p in points], [round(720*(.5-r)), round(720*(.5+r))])
            for point in points:
                self.assertEqual(point["pressure"], 0 if phase == "up" else 512)
        self.assertFalse(self.viewer.contacts)
        self.assertIsNone(self.game.operator)
        await self.send("down", type="pinch", radius=.9, y=.5)
        await self.send("move", type="pinch", radius=.12, y=.5)
        self.assertEqual(self.game.emulator.touch.call_count, 4)

    async def test_vertical_swipe_both_directions(self):
        for delta in (.15, -.15):
            for i in range(9):
                await self.send("down" if i == 0 else "up" if i == 8 else "move",
                                type="touch", id=0, y=.5 + delta * min(7, i) / 7)
            points = [call.args[0][0] for call in self.game.emulator.touch.call_args_list[-9:]]
            self.assertEqual(points[-1]["y"] - points[0]["y"], round(delta*1280))
            self.assertEqual(points[-1]["pressure"], 0)
            self.assertIsNone(self.game.operator)
