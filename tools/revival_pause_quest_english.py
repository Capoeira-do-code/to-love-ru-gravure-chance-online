"""Use native catalog names directly in the English battle pause dialog."""

import struct

from revival_pause_text_english import PAUSE_LIBRARY_SIZE, _GOT_BASE, _verify_rodata


# These two formats each have one reference in the pause dialog builder.
# Keep one %s at each original offset and preserve the Japanese slot widths.
_FORMATS = (
    (0x2D27AA, 14, 0x256F21, b"Area %s\0"),
    (0x2D27B8, 17, 0x256F4A, b"Stage %s\0"),
)


def patch_pause_quest_labels(data: bytes) -> bytes:
    """Apply this English-only change after other native localization and gameplay edits."""
    if len(data) != PAUSE_LIBRARY_SIZE:
        raise ValueError("Unexpected x86 library size for the English quest pause labels.")
    _verify_rodata(data)
    output = bytearray(data)
    for offset, width, reference, old in _FORMATS:
        opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
        if (
            opcode != 0x8D or operand & 0xC7 != 0x83 or _GOT_BASE + displacement != offset
            or data[offset:offset + width] != old.ljust(width, b"\0")
        ):
            raise ValueError(f"Unexpected English pause format at {offset:#x}.")
        output[offset:offset + width] = b"%s\0".ljust(width, b"\0")
    return bytes(output)