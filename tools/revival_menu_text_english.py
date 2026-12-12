"""Translate menu prompts and status labels in the verified English x86 libraries."""

import hashlib
import re
import struct


_GOT = 0x42F75C
_FORMAT_CONTROLS = re.compile(rb"%[0-9]*d|[\r\n]")
_HASHES = {
    False: (
        "e0bcfe6596adc2c9e7c20e95dda1dd5714dc1b895fc7203bfa62a679d0d03f58",
        "f0234d0a0d304e9624867a8041a58003de2769556482d0483695a46731a7fc06",
    ),
    True: (
        "2f90c78e329fd9b35658b5d76bff361ece729d94077d6697c5f5f44012d30d7f",
        "ee96839ca5567a8d9020bf7445177ef1e297a6d33df191e229b873685feac3bd",
    ),
}

# String offsets and the verified native LEA references for each caption.
_MENU_TEXT = (
    (
        0x2CE5C2, (0x14BDF2,),
        "プラス値が溢れています。\nよろしいですか？",
        "Bonus points exceed the limit.\nContinue?",
    ),
    (
        0x2CE81B, (0x15911B,),
        "近日実装予定",
        "Coming Soon",
    ),
    (
        0x2CF6F3, (0x18DCF6,),
        "アクセサリは消費アイテムです。\nセットを変更して再撮影を行った場合、\n既にセットされていたアクセサリは消えてしまいます。",
        "Accessories are consumed.\nChanging the set for a retake\nremoves the current accessories.",
    ),
    (
        0x2CFC0E, (0x19D4FE,),
        "終了期間：%02d月%02d日　%02d：%02dまで",
        "Ends %02d/%02d at %02d:%02d",
    ),
    (
        0x2CFCD9, (0x1A6B61,),
        "ミッション報酬の受け取りに失敗しました。\n",
        "Could not claim the mission reward.\n",
    ),
    (
        0x2CFD76, (0x1AFD85,),
        "ヘルプ",
        "Help",
    ),
    (
        0x2CFE21, (0x1B62F9, 0x1B9540),
        "プレイヤーID",
        "Player ID",
    ),
    (
        0x2CFE33, (0x1B6323, 0x1B9582),
        "プレイヤーネーム",
        "Player Name",
    ),
    (
        0x2CFE4C, (0x1B634D, 0x1B95BE),
        "リーダーカード名",
        "Leader Card",
    ),
    (
        0x2CFE65, (0x1B6377,),
        "最終プレイ日時",
        "Last Played",
    ),
    (
        0x2CFEAC, (0x1B82BC,),
        "相手のIDを入力してください",
        "Enter a player's ID.",
    ),
    (
        0x2CFED3, (0x1B873E,),
        "IDを入力",
        "Player ID",
    ),
    (
        0x2CFEF3, (0x1BA78D, 0x1BB57F, 0x1BC3D1, 0x1BDBD9),
        "フレンド %03d/%03d",
        "Friends %03d/%03d",
    ),
)


def patch_menu_text_english(data: bytes, *, offline: bool) -> bytes:
    """Apply menu text after the item-detail patch."""
    expected_input, expected_output = _HASHES[offline]
    if hashlib.sha256(data).hexdigest() != expected_input:
        raise ValueError("Unexpected native library for English menu text.")

    output = bytearray(data)
    for offset, references, japanese, english in _MENU_TEXT:
        original = japanese.encode("utf-8") + b"\0"
        replacement = english.encode("ascii") + b"\0"
        end = offset + len(original)
        if (
            len(replacement) > len(original)
            or data[offset:end] != original
            or data.count(original) != 1
            or _FORMAT_CONTROLS.findall(original) != _FORMAT_CONTROLS.findall(replacement)
            or original.count(b"%") != replacement.count(b"%")
        ):
            raise ValueError(f"Unexpected native menu text at {offset:#x}.")
        for reference in references:
            opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
            if opcode != 0x8D or operand & 0xC7 not in (0x83, 0x87) or _GOT + displacement != offset:
                raise ValueError(f"Unexpected native menu text reference at {reference:#x}.")
        output[offset:end] = replacement.ljust(len(original), b"\0")

    if hashlib.sha256(output).hexdigest() != expected_output:
        raise ValueError("Unexpected result for the English menu text.")
    return bytes(output)
