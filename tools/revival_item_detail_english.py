"""Translate native detail headings and stat labels in the verified English x86 libraries."""

import hashlib
import struct


_GOT_BASE = 0x42F75C
_HASHES = {
    False: (
        "97bec6fbea19d53b3aef6ce4853bf8a4fb95ec30e9a8515e1d0a1df1dbcddc18",
        "e0bcfe6596adc2c9e7c20e95dda1dd5714dc1b895fc7203bfa62a679d0d03f58",
    ),
    True: (
        "be0a75ed62d5e85eab0c660092836ca381e2c6534afa3e4f3fe33b0d2896c3bc",
        "2f90c78e329fd9b35658b5d76bff361ece729d94077d6697c5f5f44012d30d7f",
    ),
}

# CYGrvBnsInfo appends ATK and REC with a fixed byte length. Printable spaces
# keep the following numeric values and color controls in the final string.
_ITEM_TEXT = (
    (0x2CDFB8, (0x12C1AD,), "カード詳細", "Card Details", False),
    (0x2CE037, (0x12DA21, 0x138BF5), "拡張スキル詳細", "Extra Skill Details", False),
    (0x2CE1A5, (0x13817F, 0x13B88E), "コスチューム詳細", "Costume Details", False),
    (0x2CE20F, (0x139C70, 0x139DE0), "　攻撃力", "     ATK    ", True),
    (0x2CE21C, (0x139CDB, 0x139E4B), "　回復力", "     REC    ", True),
    (0x2CE24D, (0x13B896,), "ポーズ詳細", "Pose Details", False),
    (0x2CE25D, (0x13B89E,), "背景詳細", "Background", False),
    (0x2CE26A, (0x13B8A6,), "アクセサリ詳細", "Accessory Details", False),
)


def patch_item_detail_english(data: bytes, *, offline: bool) -> bytes:
    """Apply the item text after the English v30 battle-text patch."""
    expected_input, expected_output = _HASHES[offline]
    if hashlib.sha256(data).hexdigest() != expected_input:
        raise ValueError("Unexpected native library for English item detail text.")

    output = bytearray(data)
    for offset, references, japanese, english, fixed_width in _ITEM_TEXT:
        old = japanese.encode("utf-8")
        new = english.encode("ascii")
        end = offset + len(old)
        if (
            data[offset : end + 1] != old + b"\0" or data.count(old + b"\0") != 1
            or len(new) > len(old) or (fixed_width and len(new) != len(old))
        ):
            raise ValueError(f"Unexpected item detail text at {offset:#x}.")
        for reference in references:
            opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
            if opcode != 0x8D or operand & 0xC7 != 0x83 or _GOT_BASE + displacement != offset:
                raise ValueError(f"Unexpected item detail reference at {reference:#x}.")
            if fixed_width and data[reference + 6 : reference + 8] != bytes((0x6A, len(old))):
                raise ValueError(f"Unexpected item detail label length at {reference:#x}.")
        output[offset:end] = new.ljust(len(old), b"\0")

    if hashlib.sha256(output).hexdigest() != expected_output:
        raise ValueError("Unexpected result for the English item detail text.")
    return bytes(output)
