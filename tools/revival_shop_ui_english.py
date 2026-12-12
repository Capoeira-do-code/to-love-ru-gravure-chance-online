"""Render verified action captions on the native Shop screens."""

from __future__ import annotations

from functools import partial
import hashlib
from pathlib import Path


# Native Shop layout 0x11 uses the whole 1024 x 256 sprite for each action.
# All stock lettering lies inside this rectangle on the opaque lavender fill.
_SHOP_CAPTION_BOUNDS = (235, 88, 789, 166)
_BUTTONS = {
    "shop_jemkakunin.png": (
        "430b4a09be499a1dfb4cd4fab9a8d3d6ecd59320da028e21a5f7d3fffbe361f7",
        8_960, "Check Gems",
    ),
    "shop_friend.png": (
        "1e6d76e62a06961fd9408e8bbf7a0a7c10c8b7345e1aa7a7db3583e29042338f",
        10_880, "Expand Friend List",
    ),
    "shop_box.png": (
        "8ddc78b7efe22553025a845f60e4deacccf360650588e0bf88a4a67287a740d0",
        10_752, "Expand Storage",
    ),
    "shop_kaifuku.png": (
        "8b26a2ecad8e0cfa42080971a85634c804462b8c4e046a6f0a9e90b058520b55",
        9_344, "Restore Energy",
    ),
    "shop_jembuy.png": (
        "5208d38869e110f04eba52882fb39cafb669b62c57142958e9fc0296538fa77a",
        8_960, "Buy Gems",
    ),
}
_NOTICE_CAPTION_BOUNDS = (86, 46, 427, 87)
_NOTICE_BUTTONS = {
    "btn_torihiki.png": (
        "18c8b3ab1c57492a3cda02b4efe2e53ed4b19a48eb15649cf11cc1697e014670",
        6_144, "Commercial Transactions",
    ),
    "btn_sikin.png": (
        "aa3ba396303cb3f56d5e98f6a64294ba681e4ec2e2b19eaf928295b8ed707b48",
        6_016, "Payment Services",
    ),
}


def _localize_shop_button(name: str, png: bytes, font: Path, *, notice: bool = False) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label = (_NOTICE_BUTTONS if notice else _BUTTONS)[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock Shop button {name!r}")
    if notice:
        output = _button_png(png, label, _NOTICE_CAPTION_BOUNDS, font, stroke_fill="#494949")
    else:
        output = _button_png(png, label, _SHOP_CAPTION_BOUNDS, font)
    if len(output) > capacity:
        raise ValueError(f"The English Shop button exceeds its original archive slot for {name!r}")
    return output


_NOTICE_RENDERERS = {name: partial(_localize_shop_button, name, notice=True) for name in _NOTICE_BUTTONS}
SHOP_UI_RENDERERS = {
    "cycmn_data.lzs": {**{name: partial(_localize_shop_button, name) for name in _BUTTONS}, **_NOTICE_RENDERERS},
    "cnpuzzle_shop_data.lzs": _NOTICE_RENDERERS,
}
