"""Stage optional continuous horizontal Shot rotation from the verified Offline cache."""

import argparse
from hashlib import sha256
from pathlib import Path

from offline_launch_cache import GAMEPLAY
from prepare_local_data import PROJECT, directory, write_file


# CTTaskGravureShot::CameraOperation in Revival v014 x86, after horizontal
# touch displacement has been converted to radians. The original SSE block
# clamps the *entire* displacement of a single drag to +/- pi/2.
_YAW = 0x186207
_ORIGINAL = bytes.fromhex(
    "f30f108bd4b8e9ff f30f5dcb f30f10a3d8b8e9ff f30fc2dc01 0f28eb 0f55e9 0f54dc 0f56dd"
)
# Keep the first 160 touch units at normal precision. Beyond that point
# turn four times as fast so a long gesture can sweep a full circle.
# delta += 3 * (delta - clamp(delta, -0.4, 0.4)). Use the existing floats
# in .rodata. The original angle wrapping, pitch, zoom and reset follow.
_CONTINUOUS = bytes.fromhex(
    "0f28e3 "                   # movaps xmm4, xmm3
    "f30f5fa378b8e9ff "         # maxss xmm4, [ebx - 0x164788]
    "f30f5da3b0b7e9ff "         # minss xmm4, [ebx - 0x164850]
    "0f28eb 0f5cec "            # xmm5 = xmm3 - xmm4
    "f30f58dd f30f58dd f30f58dd"
)


def prepare(state_root: Path, *, english: bool = False, animate_home: bool = False,
            include_training_events: bool = False) -> Path:
    """Keep the original library intact for the next launch with the switch off."""
    state = state_root.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Shot rotation requires an external localization directory.")
    release, stock_hash, english_hash = GAMEPLAY[animate_home, include_training_events]
    base = state / "localization" / release / "retake-stats-v1" / "shop-entry-v7"
    edition = "english" if english else "stock"
    source = base / edition / "libspsys.so"
    if source.resolve(strict=True) != source or not source.is_file():
        raise ValueError("Expected a regular Offline gameplay library.")
    data = source.read_bytes()
    if sha256(data).hexdigest() != (english_hash if english else stock_hash):
        raise ValueError("Unexpected Offline gameplay release.")
    end = _YAW + len(_ORIGINAL)
    if len(_ORIGINAL) != len(_CONTINUOUS) or data[_YAW:end] != _ORIGINAL:
        raise ValueError("Unexpected Shot camera instructions.")
    output = directory(base / "shot-rotation-v1" / edition) / source.name
    write_file(output, data[:_YAW] + _CONTINUOUS + data[end:], preserve=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--english", action="store_true")
    parser.add_argument("--animate-home", action="store_true")
    parser.add_argument("--include-training-events", action="store_true")
    try:
        prepare(**vars(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Offline Shot setup failed: {error}\n")
