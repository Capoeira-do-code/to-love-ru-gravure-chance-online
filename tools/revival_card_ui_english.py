"""Localize the verified native team and collection controls."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
import hashlib
import io
from pathlib import Path
import struct


TEAM_CONFIRM_OFFSET = 0x2CE53C
TEAM_CONFIRM_REFERENCES = (0x1498BC, 0x149EE9)
TEAM_CONFIRM_JAPANESE = "このカードを編成しますか\uff1f"
TEAM_CONFIRM_ENGLISH = "Add this card to your team?"
CARD_ACTION_OFFSET = 0x2CE573
CARD_ACTION_REFERENCES = (0x14A9DA, 0x14AED6)
CARD_ACTION_JAPANESE = "このカードを選択しますか\uff1f"
CARD_ACTION_ENGLISH = "Choose an action for this card."
CARD_UI_NATIVE_SHA256 = {
    "stock": "1ddd7d9f95a0bf738742ed18550f2be948e5ab841cf168856746761823f82107",
    "offline": "4a112e120ebcdf194eed8bdb04aca772817fbdbc3d7cf718b412071698edcaae",
}
CARD_ACTION_NATIVE_SHA256 = {
    "stock": "63fda23a719c71271ac14c7d1da9aa4db2435a585b3bd71c71e7ae0f6a78fd8d",
    "offline": "127921680798815c6d9becfbe6a3482511676e43ea765299c0268ec40ae66436",
}


def _patch_confirmation(data: bytes, offset: int, references: tuple[int, ...], japanese: str, english: str) -> bytes:
    old = japanese.encode("utf-8") + b"\0"
    new = english.encode("ascii") + b"\0"
    end = offset + len(old)
    if len(old) != 40 or len(new) > len(old) or data[offset:end] != old or data.count(old) != 1:
        raise ValueError(f"Unexpected native card confirmation text at {offset:#x}")
    for reference in references:
        opcode, operand, displacement = struct.unpack_from("<BBi", data, reference)
        if opcode != 0x8D or operand & 0xC7 != 0x83 or 0x42F75C + displacement != offset:
            raise ValueError(f"Unexpected native card confirmation reference at {reference:#x}")
    return data[:offset] + new.ljust(len(old), b"\0") + data[end:]


def patch_team_selection_english(data: bytes, *, offline: bool, include_actions: bool = False) -> bytes:
    """Replace the verified card confirmations in the English pause library."""
    from revival_pause_text_english import PAUSE_LIBRARY_SIZE, PAUSE_OFFLINE, PAUSE_STOCK

    variant = PAUSE_OFFLINE if offline else PAUSE_STOCK
    if len(data) != PAUSE_LIBRARY_SIZE or hashlib.sha256(data).hexdigest() != variant.patched_sha256:
        raise ValueError(f"Unexpected {variant.folder} x86 library for the team confirmation")

    output = _patch_confirmation(data, TEAM_CONFIRM_OFFSET, TEAM_CONFIRM_REFERENCES,
                                 TEAM_CONFIRM_JAPANESE, TEAM_CONFIRM_ENGLISH)
    expected = CARD_UI_NATIVE_SHA256
    if include_actions:
        output = _patch_confirmation(output, CARD_ACTION_OFFSET, CARD_ACTION_REFERENCES,
                                     CARD_ACTION_JAPANESE, CARD_ACTION_ENGLISH)
        expected = CARD_ACTION_NATIVE_SHA256
    if hashlib.sha256(output).hexdigest() != expected[variant.folder]:
        raise ValueError(f"Unexpected {variant.folder} English native card library")
    return output


_OWNED = "syoji_gokei_ita.png"
_OWNED_DIGEST = "0737fd40176f78867ea0ae749a8bbd42d1dcff1b3f0a06d5d5e1f2352dcc06b6"
_OWNED_BOUNDS = (15, 17, 124, 62)
_OWNED_CAPACITY = 4_864


def _localize_owned(png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    if hashlib.sha256(png).hexdigest() != _OWNED_DIGEST:
        raise ValueError("Unexpected stock inventory caption")
    result = _button_png(png, "Owned", _OWNED_BOUNDS, font)
    if len(result) > _OWNED_CAPACITY:
        raise ValueError("The English inventory caption exceeds its native archive slot")
    return result


@dataclass(frozen=True, slots=True)
class CardCaption:
    digest: str
    capacity: int
    size: tuple[int, int]
    bounds: tuple[int, int, int, int]
    label: str
    point_size: int
    foreground: tuple[int, int, int, int]
    background: tuple[int, int, int, int]
    corner_radius: int = 0


_MATTE = (94, 93, 101, 255)
_BADGE = (156, 70, 169, 255)
_WHITE = (255, 255, 255, 255)
_CAPTIONS = {
    "card_remove.png": CardCaption(
        "0c0af929c63e5bd5c063bac579541bf1e948a76aa96c304fc30d9ca16433e533",
        4_480, (270, 480), (77, 225, 196, 264), "Remove", 30, (144, 143, 149, 255), _MATTE,
    ),
    "situ_remove.png": CardCaption(
        "42169e62cd2348ba08f2d32ba7674b159307a48d64290fc78308e7252d0b6faa",
        1_792, (96, 96), (14, 39, 82, 63), "Remove", 17, (146, 145, 150, 255), _MATTE,
    ),
    "sentaku_icon.png": CardCaption(
        "b278b9a747d862ba38ffe2fc5464c640a861bf21ef82da03ef18ab3fad735689",
        6_144, (128, 128), (0, 48, 128, 88), "Selected", 23, _WHITE, _BADGE, 4,
    ),
    "sentakuchu_icon.png": CardCaption(
        "5e99ae90143e0b71cb79f82c1f46f43bdcc51c4312b2668c957f6b46372dd2ab",
        5_888, (128, 128), (0, 48, 128, 88), "In Team", 23, _WHITE, _BADGE, 4,
    ),
}


def _localize_caption(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    caption = _CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != caption.digest:
        raise ValueError(f"Unexpected stock card caption {name!r}")
    with Image.open(io.BytesIO(png)) as sprite:
        rgb = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != caption.size
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, (bytes, int))
        ):
            raise ValueError(f"Unexpected indexed card texture for {name!r}")
        palette_image = Image.new("P", (256, 1))
        palette_image.putpalette(rgb)
        palette_image.putdata(range(256))
        palette_image.info["transparency"] = alpha
        palette = list(palette_image.convert("RGBA").get_flattened_data())
        background = palette.index(caption.background)
        foreground = palette.index(caption.foreground)

        left, top, right, bottom = caption.bounds
        if caption.corner_radius:
            # The stock heart behind the lettering is partially obscured.
            # Cover just the old label strip with a palette-matched badge.
            ImageDraw.Draw(sprite).rounded_rectangle(
                (left, top, right - 1, bottom - 1), radius=caption.corner_radius, fill=background,
            )
        else:
            sprite.paste(background, caption.bounds)
        mask = Image.new("L", (right - left, bottom - top))
        face = ImageFont.truetype(str(font), caption.point_size)
        draw = ImageDraw.Draw(mask)
        x0, y0, x1, y1 = draw.textbbox((0, 0), caption.label, font=face)
        if x1 - x0 > mask.width - 2 or y1 - y0 > mask.height - 2:
            raise ValueError(f"The English card label does not fit the native bounds for {name!r}")
        position = ((mask.width - x1 - x0) // 2, (mask.height - y1 - y0) // 2)
        draw.text(position, caption.label, font=face, fill=255)
        sprite.paste(foreground, caption.bounds, mask=mask.point(lambda value: 255 if value >= 112 else 0))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
    if len(output.getbuffer()) > caption.capacity:
        raise ValueError(f"The English card caption exceeds its native archive slot for {name!r}")
    return output.getvalue()


_COMMON_CAPTIONS = {name: partial(_localize_caption, name) for name in _CAPTIONS}
_SHARED_CAPTIONS = {
    name: _COMMON_CAPTIONS[name] for name in ("situ_remove.png", "sentakuchu_icon.png")
}
CARD_UI_RENDERERS = {
    "cychara_data.lzs": {_OWNED: _localize_owned},
    "cycmn_data.lzs": _COMMON_CAPTIONS,
    "cyresult_data.lzs": _SHARED_CAPTIONS,
    "onechance_data.lzs": dict(_SHARED_CAPTIONS),
}
