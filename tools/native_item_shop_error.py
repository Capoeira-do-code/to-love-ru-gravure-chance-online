"""Use the native error dialog for rejected fixed-price Item Shop purchases."""

from __future__ import annotations

from hashlib import sha256
from struct import pack, pack_into, unpack_from

from native_startup_draw import call_instruction


_QUIET_DIGESTS = {
    False: "dfbc93ec50007bdf2656ed41afde1b93c9bb2306808b23f630593cddb2a1b353",
    True: "ef57daf4c88d0c0020eae31b5a42b91632b035e6afd54ec28a8e400e47874a78",
}
_PROGRAM_HEADER = 0x54
_QUIET_RX_END = 0x1D1D5C
_HELPER = 0x1D1D60
_RW_START = 0x1D1E80
_FORMAT_SITE = 0xC8CA5  # TaskApiCall::errorNoticeProc calls getErrorString here.
_FORMAT_PLT = 0x683D0
_GACHA_NOTICE_SITE = 0xD32E6  # TaskGachaBuy::Main calls errorNoticeProc here.
_NOTICE_PLT = 0x68570
_INSUFFICIENT_COINS = 23000
_INVENTORY_LIMIT = 23001

# These are the fixed-price common items in local_item_shop.py. Use exact offer
# IDs so other purchases using the same API and codes keep their normal dialog.
_OFFER_IDS = (
    99009001, 99009002, 99009003, 99009004, 99009005,
    99012001, 99012002, 99012003,
    99014001, 99014016, 99014031, 99014046,
    99016001, 99016002,
)
_COPY = {
    False: ("アイテムショップ", "コインが足りません。", "このアイテムはこれ以上所持できません。"),
    True: ("Item Shop", "Not enough Coins.", "You cannot hold any more of this item."),
}


def _dialog_helper(english: bool) -> bytes:
    title, coins, limit = (label.encode("utf-8") + b"\0" for label in _COPY[english])
    offers = pack(f"<{len(_OFFER_IDS)}I", *_OFFER_IDS)
    helper_size = 108
    pc_offset = 25  # The call/pop pair provides the load address without relocations.
    title_offset = helper_size + len(offers)
    coins_offset = title_offset + len(title)

    code = (
        # Compare TaskApiCall's response code, then check the original caller frame.
        bytes.fromhex("8b442404 6681782e") + pack("<H", _INSUFFICIENT_COINS)
        + bytes.fromhex("7408 6681782e") + pack("<H", _INVENTORY_LIMIT)
        + bytes.fromhex("7553 e800000000 5a 8d8a")
        + pack("<i", _GACHA_NOTICE_SITE + 5 - (_HELPER + pc_offset))
        + bytes.fromhex("394d04 7542")
        # Scan the exact offers for TaskGachaBuy's ID at +0x48. Preserve ESI/EDI.
        + bytes.fromhex("5756 b9") + pack("<I", len(_OFFER_IDS))
        + bytes.fromhex("8dba") + pack("<i", helper_size - pc_offset)
        + bytes.fromhex("89c6 8b4048 f2af 0fb7462e 5e5f 7526")
        # Set the existing title/body output pointers. The remaining dialog path
        # uses the original buttons and completion logic with the original error.
        + bytes.fromhex("8d8a") + pack("<i", title_offset - pc_offset)
        + bytes.fromhex("8d92") + pack("<i", coins_offset - pc_offset)
        + bytes.fromhex("3d") + pack("<I", _INSUFFICIENT_COINS)
        + bytes.fromhex("7406 81c2") + pack("<I", len(coins))
        + bytes.fromhex("8b442408 8908 8b44240c 8910 c3")
    )
    if len(code) + 5 != helper_size:
        raise ValueError("The Item Shop error helper layout changed.")
    # Tail-jump to the original formatter for all other requests and error codes.
    fallback = b"\xe9" + pack("<i", _FORMAT_PLT - (_HELPER + helper_size))
    return code + fallback + offers + title + coins + limit


def patch_item_shop_errors(data: bytes, *, english: bool) -> bytes:
    """Keep the existing dialog and replace its text only for known Shop errors."""
    if sha256(data).hexdigest() != _QUIET_DIGESTS[english]:
        raise ValueError("The Item Shop errors expect the verified Connected library.")
    if (
        unpack_from("<8I", data, _PROGRAM_HEADER) != (1, 0, 0, 0, _QUIET_RX_END, _QUIET_RX_END, 5, 4096)
        or unpack_from("<II", data, _PROGRAM_HEADER + 32) != (1, _RW_START)
        or data[_FORMAT_SITE:_FORMAT_SITE + 5] != call_instruction(_FORMAT_SITE, _FORMAT_PLT)
        or data[_GACHA_NOTICE_SITE:_GACHA_NOTICE_SITE + 5] != call_instruction(_GACHA_NOTICE_SITE, _NOTICE_PLT)
    ):
        raise ValueError("The Connected error dialog layout did not match.")
    helper = _dialog_helper(english)
    end = _HELPER + len(helper)
    if not _QUIET_RX_END <= _HELPER < end <= _RW_START or any(data[_QUIET_RX_END:end]):
        raise ValueError("No verified padding for the Item Shop error dialog.")

    result = bytearray(data)
    pack_into("<II", result, _PROGRAM_HEADER + 16, end, end)
    result[_FORMAT_SITE:_FORMAT_SITE + 5] = call_instruction(_FORMAT_SITE, _HELPER)
    result[_HELPER:end] = helper
    return bytes(result)
