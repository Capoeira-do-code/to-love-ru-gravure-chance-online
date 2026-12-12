"""A Windows-only RGB ring for the game window. The socket carries frame numbers."""

import mmap
import secrets
import struct
import time

# Three full HD slots. A slow window skips overwritten frames instead of queuing video.
MAX_BYTES = 1920 * 1080 * 3
SLOT_BYTES = MAX_BYTES + 8
FRAME = struct.Struct("<cHHQ32s")


class WindowFrames:
    def __init__(self):
        self.key = secrets.token_hex(16)
        self.map = mmap.mmap(-1, 3 * SLOT_BYTES, tagname="Local\\GravureFrames-" + self.key)
        self.sequence = 0

    def publish(self, width, height, rgb):
        if not (0 < width <= 4096 and 0 < height <= 4096 and len(rgb) == width * height * 3 <= MAX_BYTES):
            raise ValueError("Invalid game frame dimensions.")
        self.sequence += 1
        offset = (self.sequence % 3) * SLOT_BYTES
        struct.pack_into("<Q", self.map, offset, 0)
        self.map[offset + 8:offset + 8 + len(rgb)] = rgb
        struct.pack_into("<Q", self.map, offset, self.sequence)
        return FRAME.pack(b"F", width, height, self.sequence, self.key.encode("ascii"))

    def close(self):
        self.map.close()


def stream_window(game, emulator):
    ring = game.frames
    if not ring:
        return
    last = 0
    try:
        for width, height, pixels in emulator.frames():
            if game.stop.is_set():
                return
            now = time.monotonic()
            # Allow jitter in a 60 Hz stream. Only coalesce bursts shorter
            # than 8 ms. WPF draws the newest available slot on its render tick.
            if now - last < .008 or not game.visible:
                continue
            last = now
            packet = ring.publish(width, height, pixels)
            game.loop.call_soon_threadsafe(game.publish_frame, width, height, packet)
    except Exception as error:
        game.loop.call_soon_threadsafe(game.fail_stream, error)
    else:
        game.loop.call_soon_threadsafe(game.fail_stream, "The emulator closed the video stream.")
