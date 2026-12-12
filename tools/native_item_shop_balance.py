"""Refresh the native Item Shop's displayed balance after a rejected purchase."""

from __future__ import annotations

from hashlib import sha256
from struct import pack_into, unpack_from

from native_startup_draw import call_instruction


_PROGRAM_HEADER = 0x54
_ORIGINAL_RX_END = 0x418970
_NEXT_LOAD_OFFSET = 0x418AC0
_HELPER = 0x418980
_IS_ITEM_SHOP = 0x418870
_HUD_SITE = 0x17E812
_HUD_ENABLE = 0x9FD90
_HELD_FORMAT = 0x2CEB6A

_DIGESTS = {
    # Connected with Retake and the Item Shop title, in stock and English.
    "210aa846b337da5f6151329d50270b6b4aa7846bc36044f4720de853546a39ac":
        "32caab650f0db83dc2c76945d017d0d882c8150e732624d98a9c4b7043fb0cdd",
    "eb2f8a432297b4494c22e9e70b5c95dc24772ab45d0d1f5a153feff0fca4069c":
        "f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981",
    # The same two editions with the Live Home model enabled.
    "9e26d9c483b6e3b1ff71016094dfb7cf833c7ec2fe0fd90b4a66377e5a9d7d00":
        "a48708108558a495b98867bb822549284fd0431dca0074164ca299ff6daba424",
    "eab99e0ac7c1d65f82869e4d772585e84b15f7e4727b6757004e601a96ae6cbf":
        "326e6bf7a3fab675622e1fa8a9d2a2fafcb3352d91994b72fb80857e10f14186",
}

_CODE = bytes.fromhex(
    # Align nested calls and check the same menu marker as the Item Shop title.
    "55 89e5 57 56 83e4f0 83ec20 e8e0feffff 7574"
    # The enclosing SQM_TopMenu frame owns the live CYGachaPanel vector.
    "8b4500 8b4008 8bb060100000 8bb864100000 39fe 735e"
    # Get the refreshed COIN_ITEM_ID (1) count once and store it outside the arguments.
    "e8135bc8ff 85c0 7455 890424 c744240401000000 e83f6bc8ff 89442410"
    # Iterate original panels and skip any missing data, non-Coin offers, or missing font.
    "8b06 85c0 7434 8b9028020000 85d2 742a 837a3801 7524 8b8044020000 85c0 741a"
    # CYFont::SetTextFmt(panel->HeldFont, nativeHeldFormat, coins).
    "890424 8d930ef4e9ff 89542404 8b442410 89442408 e86161c8ff 83c604 39fe 72bf"
    # Restore the original frame and tail-call the HUD activation with its original argument.
    "8d65f8 5e 5f 5d e97f73c8ff"
)


def patch_item_shop_held_balance(data: bytes) -> bytes:
    """Refresh visible Coin counts using the stock formatter and panel objects."""
    expected = _DIGESTS.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("The Item Shop balance needs a verified Connected library.")
    end = _HELPER + len(_CODE)
    if (
        unpack_from("<8I", data, _PROGRAM_HEADER) != (1, 0, 0, 0, _ORIGINAL_RX_END, _ORIGINAL_RX_END, 5, 4096)
        or unpack_from("<II", data, _PROGRAM_HEADER + 32) != (1, _NEXT_LOAD_OFFSET)
        or not _ORIGINAL_RX_END <= _HELPER < end <= _NEXT_LOAD_OFFSET
        or any(data[_ORIGINAL_RX_END:end])
        or data[_HUD_SITE:_HUD_SITE + 5] != call_instruction(_HUD_SITE, _HUD_ENABLE)
        or data[_IS_ITEM_SHOP:_IS_ITEM_SHOP + 16] != bytes.fromhex("8b9374f4ffff8b12817a1053565247c3")
        or data[_HELD_FORMAT:_HELD_FORMAT + 5] != b"\xc3\x97%d\0"
    ):
        raise ValueError("The original Item Shop balance layout did not match.")

    image = bytearray(data)
    pack_into("<II", image, _PROGRAM_HEADER + 16, end, end)
    image[_HUD_SITE:_HUD_SITE + 5] = call_instruction(_HUD_SITE, _HELPER)
    image[_HELPER:end] = _CODE
    if sha256(image).hexdigest() != expected:
        raise ValueError("The Item Shop balance library failed verification.")
    return bytes(image)
