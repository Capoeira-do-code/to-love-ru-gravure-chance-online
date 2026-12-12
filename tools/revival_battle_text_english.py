"""Translate native battle settings and prompts in the verified English x86 libraries."""

import hashlib
import struct


_GOT = 0x42F75C
_HASHES = {
    False: (
        "6e50250d48a20c89d22848817d9ebdafe194d7059ca7df25652dc279e508c77b",
        "97bec6fbea19d53b3aef6ce4853bf8a4fb95ec30e9a8515e1d0a1df1dbcddc18",
    ),
    True: (
        "7f023a0b0fecf78550d80a701a6bea4aeca33ed4445732eee9ee0a92285c5270",
        "be0a75ed62d5e85eab0c660092836ca381e2c6534afa3e4f3fe33b0d2896c3bc",
    ),
}

# Read-only string slots with their native LEA reference addresses.
_BATTLE_TEXT = (
    (0x2D21FB, (0x23A1D1, 0x25228A), "様子を見ている", "Waits and watches."),
    (0x2D22D9, (0x244B59,), "ボイス", "Voices"),
    (0x2D22E3, (0x244B83,), "属性表記", "Orb Symbols"),
    (0x2D22F0, (0x244BAD,), "スキル確認", "Confirm Skill"),
    (0x2D2300, (0x244BD7,), "フィーバー確認", "Confirm Fever"),
    (
        0x2D26A8, (0x251E87,),
        "コンティニュー\nジェムを一つ使用して復活します。\n現在のジェム保持数 %d個\n     \n復活しますか？",
        "Continue\nSpend one gem to revive.\nGems held: %d\n     \nRevive now?",
    ),
)


def patch_battle_text_english(data: bytes, *, offline: bool) -> bytes:
    """Apply the battle text after the English native menu-format patch."""
    expected_input, expected_output = _HASHES[offline]
    if hashlib.sha256(data).hexdigest() != expected_input:
        raise ValueError("Unexpected native library for English battle text.")

    output = bytearray(data)
    for offset, references, japanese, english in _BATTLE_TEXT:
        old = japanese.encode("utf-8") + b"\0"
        new = english.encode("ascii") + b"\0"
        end = offset + len(old)
        if (
            len(new) > len(old)
            or data[offset:end] != old
            or data.count(old) != 1
            or [old.count(token) for token in (b"%d", b"%", b"\n")]
            != [new.count(token) for token in (b"%d", b"%", b"\n")]
        ):
            raise ValueError(f"Unexpected native battle text at {offset:#x}.")
        for reference in references:
            opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
            if opcode != 0x8D or operand & 0xC7 != 0x83 or _GOT + displacement != offset:
                raise ValueError(f"Unexpected native battle text reference at {reference:#x}.")
        output[offset:end] = new.ljust(len(old), b"\0")

    if hashlib.sha256(output).hexdigest() != expected_output:
        raise ValueError("Unexpected result for the English battle text.")
    return bytes(output)
