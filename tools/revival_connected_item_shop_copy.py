"""Use purchase wording in the dedicated Item Shop view."""

from __future__ import annotations

from hashlib import sha256
from struct import pack, pack_into, unpack_from


_RX_HEADER = 0x54
_INSERT_AT = 0x418870
_RX_GAP_END = 0x418AC0
_EDITS = (
    # Native font button, confirmation heading, body, and result retry.
    (0x177617, bytes.fromhex("e83475f2ff"), bytes.fromhex("e864122a00")),
    (0x17E516, bytes.fromhex("e82529f2ff"), bytes.fromhex("e885a32900")),
    (0x17E6DC, bytes.fromhex("e87f11f2ff"), bytes.fromhex("e8dfa12900")),
    (0x177AE1, bytes.fromhex("807f02007423"), bytes.fromhex("e93a0e2a0090")),
)
_DIGESTS = {
    "c345e92177941add4740e66a86ed03dbb7296327ad78d77db472fb205f69a807":
        "a16b274f8bf2fa88e4b6dfbf605e8ba2ae8297fb32c5cc1a1e974ac9f4394087",
    "7e73e241f942aeee91736321c83baba01b1961daea0f52e99e53edec01708bbb":
        "71f2e26c4246778357707ece89c8891d1624738fb8a499c6c5110609431d9ad4",
}

_CODE = bytes.fromhex(
    # Check the menu parameter at CTScriptBase::m_pGlobalVolue + 0x10.
    "8b9374f4ffff8b12817a1053565247c3"
    # SetText("Buy") in Item Shop, or preserve Gacha's SetMessageFmt.
    "e8ebffffff0f85c562c8ff8d83e491feff89442408e9c65dc8ff909090909090"
    # AddTitleTextBar("Item Shop"), or preserve Gacha's texture title.
    "e8cbffffff0f859585c8ff8d83e891feff89442408e94660c8ff909090909090"
    # Format the same four native arguments into a bounded buffer, then call
    # CYDialog::AddText, just as CYDialog::AddMessageFmt does.
    "e8abffffff0f85956fc8ff5589e583e4f081ec100100008d442410890424c7442404"
    "000100008d83f491feff894424088d45108944240ce83416c8ff8d44241089442404"
    "8b4508890424e8f10ac8ff89ec5dc390909090909090909090909090"
    # Hide Draw Again here, then preserve the existing ordinary Gacha logic.
    "e84bffffff0f84bcf1d5ff807f02000f84d5f1d5ffe9adf1d5ff909090909090"
)
_TEXT = b"Buy\0Item Shop\0\0\0Pay %s x$CR%d$CE?\nBuy %s (x%d).\0"

_LOCAL_DENIAL_TITLE_SITES = (0x17E5D3, 0x17E66B)
_STOCK_TITLE = 0xA0E40
_ITEM_SHOP_TITLE = 0x4188A0
_LOCAL_DENIAL_DIGESTS = {
    # Connected with Retake, in stock and English, followed by the two Live Home builds.
    "abbff004eb3c3a75f75c030db9121074b362fd8b8fbec7759ce41091bec36e35":
        "210aa846b337da5f6151329d50270b6b4aa7846bc36044f4720de853546a39ac",
    "529c40922946b299c0905d8c356e09c44713013967ff2913c5f147134b9a33d0":
        "eb2f8a432297b4494c22e9e70b5c95dc24772ab45d0d1f5a153feff0fca4069c",
    "52bd59b3c62b1ddda9615a6bfa1c3b4abf941a09c2d4a4932752f5aa96790955":
        "9e26d9c483b6e3b1ff71016094dfb7cf833c7ec2fe0fd90b4a66377e5a9d7d00",
    "4bd5ed1587c2b470b7f4b25a477b9fb228113e57e557cf56f661d09a1b803796":
        "eab99e0ac7c1d65f82869e4d772585e84b15f7e4727b6757004e601a96ae6cbf",
}
_JAPANESE_COPY_START = 0x418A11
_SHOP_COPY_GOT = 0x42F75C
_JAPANESE_COPY = (
    (0x41888B, 0x418940, "購入"),
    (0x4188AB, 0x418944, "アイテムショップ"),
    (0x4188E6, 0x418950, "%s×$CR%d$CEで\n%sを%d個購入しますか？"),
)
_JAPANESE_COPY_DIGESTS = {
    "32caab650f0db83dc2c76945d017d0d882c8150e732624d98a9c4b7043fb0cdd":
        "78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99",
    "a48708108558a495b98867bb822549284fd0431dca0074164ca299ff6daba424":
        "3e578aca5c945a68f0fd3a59e481f26257931e4cb46f1018ff70a198a173ac87",
}


def patch_connected_item_shop_copy(data: bytes) -> bytes:
    """Reserve separate Item Shop copy and leave normal Gacha wording alone."""
    expected = _DIGESTS.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("The Item Shop copy expects the verified connected Home and Shop library.")

    end = _INSERT_AT + len(_CODE) + len(_TEXT)
    header = unpack_from("<8I", data, _RX_HEADER)
    if (
        header != (1, 0, 0, 0, _INSERT_AT, _INSERT_AT, 5, 0x1000)
        or unpack_from("<2I", data, _RX_HEADER + 0x20) != (1, _RX_GAP_END)
        or end > _RX_GAP_END
        or any(data[_INSERT_AT:end])
    ):
        raise ValueError("The dedicated Item Shop text range is already in use.")

    image = bytearray(data)
    image[_INSERT_AT:end] = _CODE + _TEXT
    pack_into("<II", image, _RX_HEADER + 0x10, end, end)
    for offset, original, replacement in _EDITS:
        limit = offset + len(original)
        if len(replacement) != len(original) or image[offset:limit] != original:
            raise ValueError(f"Unexpected Item Shop text patch site at {offset:#x}.")
        image[offset:limit] = replacement
    if sha256(image).hexdigest() != expected:
        raise ValueError("The connected Item Shop purchasing text failed verification.")
    return bytes(image)


def patch_local_item_shop_denial_titles(data: bytes) -> bytes:
    """Use the existing mode-aware title when the local balance prevents ordering."""
    expected = _LOCAL_DENIAL_DIGESTS.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("The Item Shop denial titles require a verified connected Retake library.")
    image = bytearray(data)
    for site in _LOCAL_DENIAL_TITLE_SITES:
        stock = b"\xe8" + pack("<i", _STOCK_TITLE - site - 5)
        if data[site:site + 5] != stock:
            raise ValueError(f"Unexpected Item Shop denial title call at {site:#x}.")
        image[site:site + 5] = b"\xe8" + pack("<i", _ITEM_SHOP_TITLE - site - 5)
    if sha256(image).hexdigest() != expected:
        raise ValueError("The connected Item Shop denial titles failed verification.")
    return bytes(image)


def patch_japanese_item_shop_copy(data: bytes) -> bytes:
    """Use Japanese text in the existing Item Shop purchase and denial dialogs."""
    expected = _JAPANESE_COPY_DIGESTS.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("The Japanese Item Shop copy requires the verified stock Connected UI library.")
    start = _JAPANESE_COPY_START
    if (
        unpack_from("<8I", data, _RX_HEADER) != (1, 0, 0, 0, start, start, 5, 0x1000)
        or unpack_from("<2I", data, _RX_HEADER + 0x20) != (1, _RX_GAP_END)
    ):
        raise ValueError("The Japanese Item Shop text range did not match.")

    image = bytearray(data)
    offset = start
    for site, original, label in _JAPANESE_COPY:
        text = label.encode("utf-8") + b"\0"
        end = offset + len(text)
        # These LEAs are reached only after the existing Item Shop mode check.
        if (
            data[site:site + 6] != b"\x8d\x83" + pack("<i", original - _SHOP_COPY_GOT)
            or end > _RX_GAP_END
            or any(data[offset:end])
        ):
            raise ValueError(f"Unexpected Japanese Item Shop text layout at {site:#x}.")
        pack_into("<i", image, site + 2, offset - _SHOP_COPY_GOT)
        image[offset:end] = text
        offset = end
    pack_into("<II", image, _RX_HEADER + 0x10, offset, offset)
    if sha256(image).hexdigest() != expected:
        raise ValueError("The Japanese Item Shop copy failed verification.")
    return bytes(image)
