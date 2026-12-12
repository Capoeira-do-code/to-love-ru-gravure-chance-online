"""Render the verified native energy dialog and item-panel captions."""

from functools import partial
import hashlib
from pathlib import Path


_PILL = (30, 42, 226, 89)
_RESTORE_BUTTONS = {
    "btn_jem_use.png": (
        "35333b2c98f759402dd698c0d5ffacf35031c9d769a7b99ccf01401217aed98e",
        4_864, "Use Gems", _PILL,
    ),
    "btn_item_use.png": (
        "34f41ba7ddde194ea29d5915f2c809586b49e44d8cc508063e5b57a2953ee913",
        5_120, "Use Item", (24, 42, 232, 89),
    ),
}
# The item-panel layout 0x1e is shared by the common, results, and One Chance
# archives. These bounds stay inside the caption fills and keep the plates,
# amount glyph, description field, and other sprite pixels intact.
_ITEM_PANEL = {
    "btn_siyou.png": (
        "e6897fdb7a12c8cb9911c3e28f451a0e2ba21f516a294edd0f645c0696fcc704",
        4_736, "Use", _PILL,
    ),
    "item_name_ita.png": (
        "111bbca2f6e7efe173b249e9114eb6e769631ef12e15ed061865d4a976a3f792",
        4_608, "Item Name", (37, 13, 169, 50),
    ),
    "setumei_ita.png": (
        "8e562890a50863dbd24f283951a6816f65d5d1300c441a30df59c77a961366ce",
        3_456, "Description", (24, 6, 109, 38),
    ),
}
_CAPTIONS = {**_RESTORE_BUTTONS, **_ITEM_PANEL}


def _localize_caption(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label, bounds = _CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock energy caption {name!r}")
    output = _button_png(png, label, bounds, font)
    if len(output) > capacity:
        raise ValueError(f"The English energy caption exceeds its original archive slot for {name!r}")
    return output


_ITEM_RENDERERS = {name: partial(_localize_caption, name) for name in _ITEM_PANEL}
ENERGY_UI_RENDERERS = {
    "cycmn_data.lzs": {
        **{name: partial(_localize_caption, name) for name in _RESTORE_BUTTONS},
        **_ITEM_RENDERERS,
    },
    "cyresult_data.lzs": _ITEM_RENDERERS,
    "onechance_data.lzs": _ITEM_RENDERERS,
}
