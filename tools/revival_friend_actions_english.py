"""Translate the verified Friends detail and inline action buttons."""

from functools import partial
from hashlib import sha256
from pathlib import Path


_LARGE_BUTTON = (30, 42, 226, 89)
_SMALL_BUTTON = (20, 45, 108, 85)
_SMALL_CANCEL = (14, 46, 114, 83)

# The names are referenced by native FriendDetail and FriendListPanel layouts.
_CAPTIONS = {
    "btn_delete.png": (
        "f6234feba3876540891e992cb587498bed99d3556a56d37bf368baf67c883914",
        4_096, "Delete", _LARGE_BUTTON, "#1868cc",
    ),
    "btn_torikesi.png": (
        "a29839aeae30e5c5c0a9f40a85383cdc332a6a96b8f9c83720ef9b33689ae7db",
        4_864, "Cancel", _LARGE_BUTTON, "#1868cc",
    ),
    "btn_siyounin.png": (
        "9ac37fbea3e3dd67692cea0971e7258b4171e7d37efa4b3c29e0a2de181cba58",
        4_224, "Accept", _LARGE_BUTTON, "#b42ac0",
    ),
    "btn_kyohi.png": (
        "11aaf08037ca8ae31a6b5d0d6ee18063ccd6bb060f4fe4a56713f001a8cacb65",
        3_840, "Decline", (66, 42, 190, 89), "#1868cc",
    ),
    "btn_touroku.png": (
        "d6aca77d9dfe54168d9777a9abcac9097de5d3bea6f8abc145a1f7d42549177a",
        3_968, "Request", (70, 42, 186, 89), "#b42ac0",
    ),
    "btn_s_siyounin.png": (
        "eb162e255f3ff7845ab47fd7c6983c755c580976fc0381ddc6058e5ac080017c",
        3_840, "Accept", _SMALL_BUTTON, "#b42ac0",
    ),
    "btn_s_kiyohi.png": (
        "bcc3879ac6e84e401e6be918279e2add1fa0b38fb75a4d9843228ce1d036fc58",
        3_584, "Decline", _SMALL_BUTTON, "#1868cc",
    ),
    "btn_s_torikesi.png": (
        "e515426ec60eb8d643ec5bdfdf36b8a18cca9cc6580dcf7a05f5485b1e44da67",
        4_352, "Cancel", _SMALL_CANCEL, "#2356aa",
    ),
}


def _cancel_gradient_columns(y: int) -> tuple[int, int]:
    # The wide Japanese caption leaves only the edges exposed. At the
    # curved ends of the label use exposed pixels further inside the pill.
    if y == 46:
        return 16, 112
    if y < 49:
        return 13, 114
    if y >= 79:
        return 20, 110
    return 12, 115


def _localize_action(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    original, capacity, label, bounds, outline = _CAPTIONS[name]
    if sha256(png).hexdigest() != original:
        raise ValueError(f"Unexpected original Friends button {name!r}.")
    columns = _cancel_gradient_columns if bounds == _SMALL_CANCEL else None
    localized = _button_png(png, label, bounds, font, gradient_columns=columns, stroke_fill=outline)
    if len(localized) > capacity:
        raise ValueError(f"The localized Friends button exceeds the stock slot for {name!r}.")
    return localized


FRIEND_ACTION_RENDERERS = {name: partial(_localize_action, name) for name in _CAPTIONS}
