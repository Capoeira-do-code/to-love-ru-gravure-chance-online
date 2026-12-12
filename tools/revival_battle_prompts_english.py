"""Translate additional game loading and battle prompts in the x86 client."""

import hashlib
import re
import struct


_GOT_BASE = 0x42F75C
_CONTROLS = re.compile(rb"%[ds]|[\n]")
_HASHES = {
    False: (
        "f0234d0a0d304e9624867a8041a58003de2769556482d0483695a46731a7fc06",
        "c8d4f09142cb0ddff7e8a5e27d5732147cc2fff05a35be40333d75a2d77068b1",
    ),
    True: (
        "ee96839ca5567a8d9020bf7445177ef1e297a6d33df191e229b873685feac3bd",
        "96c5c3e8f144ad50c12c022ffda5812e0553795e0a85fc77fb04c7e13d488b24",
    ),
}

# Read-only text offsets and their verified native LEA reference addresses.
_PROMPTS = (
    (0x2CDF20, 0x12A5E5, "アセットロード中", "Loading game data..."),
    (0x2CDF39, 0x12A7E4, "アセットロード エラー！", "Could not load game data."),
    (
        0x2D2107, 0x2307B1,
        "スキルエラー！\nこのスキルは未実装です！\n効果ＩＤ : %d\n"
        "名前 : %s\n詳細 : %s\nターン数 : %d\n",
        "Skill error!\nThis skill is unsupported.\nEffect ID: %d\n"
        "Name: %s\nDetails: %s\nTurns: %d\n",
    ),
    (
        0x2D217F, 0x2307D3,
        "スキルエラー！\nスキルデータが見つかりません\n",
        "Skill error!\nSkill data was not found.\n",
    ),
    (
        0x2D2255, 0x23CDEC, "フィーバーを開始します", "Fever is about to start.",
    ),
)


def patch_battle_prompts_english(data: bytes, *, offline: bool) -> bytes:
    """Apply loading and battle prompts after the English native menu patch."""
    expected_input, expected_output = _HASHES[offline]
    if hashlib.sha256(data).hexdigest() != expected_input:
        raise ValueError("Unexpected native library for English battle prompts.")

    output = bytearray(data)
    for offset, reference, japanese, english in _PROMPTS:
        original = japanese.encode("utf-8") + b"\0"
        replacement = english.encode("ascii") + b"\0"
        end = offset + len(original)
        opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
        if (
            len(replacement) > len(original)
            or data[offset:end] != original or data.count(original) != 1
            or _CONTROLS.findall(original) != _CONTROLS.findall(replacement)
            or original.count(b"%") != replacement.count(b"%")
            or opcode != 0x8D or operand & 0xC7 not in (0x83, 0x87)
            or _GOT_BASE + displacement != offset
        ):
            raise ValueError(f"Unexpected native battle prompt at {offset:#x}.")
        output[offset:end] = replacement.ljust(len(original), b"\0")

    if hashlib.sha256(output).hexdigest() != expected_output:
        raise ValueError("Unexpected result for the English battle prompts.")
    return bytes(output)

