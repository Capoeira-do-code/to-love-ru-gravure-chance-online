"""Localize the verified native Gacha details, holdings, and retry labels."""

from __future__ import annotations

import hashlib
from functools import partial
from pathlib import Path
import struct


GACHA_ARCHIVE = "cygacha_data.lzs"
GACHA_SOURCE_SHA256 = "0d5697be97847f05bef14c592c88a16d9712e86f7abe3ae18cb85e5e059c057d"
_BUTTONS = {
    "btn_syousai.png": (
        "b2bec6d1d38c658a538ae1c6d26102f809d6ca232d8b41e72250e87c40923689",
        6_528, "Details", (126, 36, 386, 92),
    ),
    "btn_once_b.png": (
        "062391a202b77ed9f51dfa5601b4c7004a3569b05af7759508a65839473dfef0",
        6_784, "Draw Again", (106, 38, 406, 92),
    ),
}

GACHA_HELD_OFFSET = 0x2CEB33
GACHA_HELD_REFERENCES = (0x176E64, 0x1BEA9A)
_HELD_SOURCE = "所持".encode("utf-8") + b"\0"
_HELD_ENGLISH = b"Held\0"
_V22_NATIVE_SHA256 = {
    "stock": "63fda23a719c71271ac14c7d1da9aa4db2435a585b3bd71c71e7ae0f6a78fd8d",
    "offline": "127921680798815c6d9becfbe6a3482511676e43ea765299c0268ec40ae66436",
}
GACHA_HELD_NATIVE_SHA256 = {
    "stock": "635e7b904e103c434896be92378b8404c82186edb20a070f25034341f862062c",
    "offline": "ee51def511a3872cdf5ea6d1228c2a39d8b9afafb45cbb42f195c2127ce56198",
}


def patch_gacha_held_english(data: bytes, *, offline: bool) -> bytes:
    """Localize the shared holdings caption in the pinned English v22 x86 library."""
    from revival_pause_text_english import PAUSE_LIBRARY_SIZE

    variant = "offline" if offline else "stock"
    if len(data) != PAUSE_LIBRARY_SIZE or hashlib.sha256(data).hexdigest() != _V22_NATIVE_SHA256[variant]:
        raise ValueError(f"Unexpected {variant} x86 library for the Gacha holdings caption")
    start = GACHA_HELD_OFFSET
    end = start + len(_HELD_SOURCE)
    if data[start:end] != _HELD_SOURCE or data.count(_HELD_SOURCE) != 1 or len(_HELD_ENGLISH) > end - start:
        raise ValueError("Unexpected stock holdings caption slot")
    for reference in GACHA_HELD_REFERENCES:
        opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
        if opcode != 0x8D or operand & 0xC7 != 0x83 or 0x42F75C + displacement != start:
            raise ValueError(f"Unexpected holdings caption reference at {reference:#x}")
    output = data[:start] + _HELD_ENGLISH.ljust(end - start, b"\0") + data[end:]
    if hashlib.sha256(output).hexdigest() != GACHA_HELD_NATIVE_SHA256[variant]:
        raise ValueError(f"Unexpected result for the {variant} English holdings caption")
    return output


def _localize_button(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label, bounds = _BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock Gacha button {name!r}")
    result = _button_png(png, label, bounds, font)
    if len(result) > capacity:
        raise ValueError(f"The English Gacha button exceeds its original archive slot for {name!r}")
    return result


GACHA_UI_RENDERERS = {GACHA_ARCHIVE: {name: partial(_localize_button, name) for name in _BUTTONS}}
