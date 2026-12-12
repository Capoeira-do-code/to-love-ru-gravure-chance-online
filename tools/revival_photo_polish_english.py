"""Localize verified labels in the native photo, upgrade and storage menus."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
import hashlib
import io
from pathlib import Path


LOCKED_MEMBER = "icon_unchangeable.png"
_LOCKED_DIGEST = "2e8f0fd9845330af7eebbfba5ce730f8ec71a08dc11ac511a96c009bd6dcd60d"
_LOCKED_BOUNDS = (4, 37, 92, 62)
_LOCKED_CAPACITY = 24_064
_INVENTORY_TITLE = "title_siyoji_limit.png"


_BUTTONS = {
    "btn_gachishot.png": (
        "690e6dd8c2a461d2d86493e0d84f4a0188c38fa46edb0f77b03343ddcad54d03",
        5_120, "Pro Shot", (24, 43, 232, 89),
    ),
    "btn_slothenka.png": (
        "7c8fbf72026ce6a02e04b925bf17a0766ba8c18f79c650d167d5999cc389853c",
        5_248, "Skill Slots", (24, 43, 232, 89),
    ),
    "btn_gsstart.png": (
        "19e15622f7b0bd4bb3798fb2fc3d1f87536e614d0ebc626832a5d5ba25dedb3c",
        6_912, "Start Pro Shot", (88, 40, 424, 90),
    ),
}


@dataclass(frozen=True, slots=True)
class Caption:
    digest: str
    capacity: int
    size: tuple[int, int]
    source_bounds: tuple[int, int, int, int]
    text_bounds: tuple[int, int, int, int]
    label: str
    point_size: int
    outline: tuple[int, int, int, int]
    left_aligned: bool = False


_CAPTIONS = {
    "title_retake.png": Caption(
        "25402f011f4742e14df4a4b602dec967e3a6a4894600b25fbaa23a41821a6953",
        3_584, (1024, 64), (2, 3, 154, 57), (2, 3, 300, 57),
        "Retake Photo", 44, (106, 76, 175, 255), left_aligned=True,
    ),
    "sinkasozai_moji.png": Caption(
        "9e2eff90e708378dc0339542a7dd5af6fbe3c0f79f941474fca8993cde4ba79c",
        3_072, (256, 64), (47, 10, 209, 54), (40, 8, 216, 56),
        "Materials", 36, (60, 40, 135, 255),
    ),
    _INVENTORY_TITLE: Caption(
        "47f3612b5aebc469d280ed88e81c9565202d0a234d37cd6df60cc40fa142d91e",
        4_352, (1024, 64), (3, 6, 209, 60), (3, 6, 405, 60),
        "Inventory Full", 44, (106, 76, 175, 255), left_aligned=True,
    ),
}


def _localize_locked_badge(png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    if hashlib.sha256(png).hexdigest() != _LOCKED_DIGEST:
        raise ValueError("Unexpected stock locked costume badge")
    with Image.open(io.BytesIO(png)) as sprite:
        if sprite.format != "PNG" or sprite.mode != "RGBA" or sprite.size != (96, 96):
            raise ValueError("Unexpected locked costume badge layout")
        left, top, right, bottom = _LOCKED_BOUNDS
        draw = ImageDraw.Draw(sprite)
        draw.rounded_rectangle(
            (left, top, right - 1, bottom - 1), radius=8,
            fill=(166, 11, 23, 255), outline=(255, 255, 255, 255), width=2,
        )
        face = ImageFont.truetype(str(font), 20)
        x0, y0, x1, y1 = draw.textbbox((0, 0), "Locked", font=face)
        if x1 - x0 > right - left - 6 or y1 - y0 > bottom - top - 6:
            raise ValueError("The English locked caption does not fit its badge")
        draw.text(((left + right - x0 - x1) // 2, (top + bottom - y0 - y1) // 2),
                  "Locked", font=face, fill="white")
        output = io.BytesIO()
        sprite.save(output, format="PNG", optimize=True, dpi=sprite.info.get("dpi"))
    if len(output.getbuffer()) > _LOCKED_CAPACITY:
        raise ValueError("The English locked costume badge exceeds its native archive slot")
    return output.getvalue()


def _localize_button(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label, bounds = _BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock photo or card action button {name!r}")
    output = _button_png(png, label, bounds, font)
    if len(output) > capacity:
        raise ValueError(f"The English button exceeds its native archive slot for {name!r}")
    return output


def _localize_caption(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    from revival_home_ui_english import _paint

    caption = _CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != caption.digest:
        raise ValueError(f"Unexpected stock photo caption {name!r}")
    with Image.open(io.BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != caption.size
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
            or source.convert("RGBA").getbbox() != caption.source_bounds
        ):
            raise ValueError(f"Unexpected indexed photo caption layout for {name!r}")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        clear = palette.index((0, 0, 0, 0))
        outline = palette.index(caption.outline)
        left, top, right, bottom = caption.text_bounds
        metrics = ImageDraw.Draw(Image.new("L", (1, 1)))
        for point_size in range(caption.point_size, 22, -1):
            sprite = source.copy()
            sprite.paste(clear, caption.source_bounds)
            face = ImageFont.truetype(str(font), point_size)
            x0, y0, x1, y1 = metrics.textbbox((0, 0), caption.label, font=face, stroke_width=2)
            width = x1 - x0 + 4
            if width > right - left or y1 - y0 > bottom - top:
                continue
            text_right = left + width if caption.left_aligned else right
            _paint(sprite, palette, (left, top, text_right, bottom), caption.label, font,
                   outline, point_size, transparent=True)
            result = io.BytesIO()
            sprite.save(result, format="PNG", bits=8, optimize=True, transparency=alpha)
            if len(result.getbuffer()) <= caption.capacity:
                return result.getvalue()
    raise ValueError(f"The English photo caption exceeds its native layout for {name!r}")


PHOTO_POLISH_RENDERERS = {
    "cychara_data.lzs": {
        LOCKED_MEMBER: _localize_locked_badge,
        _INVENTORY_TITLE: partial(_localize_caption, _INVENTORY_TITLE),
    },
    "cycmn_data.lzs": {
        **{name: partial(_localize_button, name) for name in _BUTTONS},
        **{name: partial(_localize_caption, name) for name in ("title_retake.png", "sinkasozai_moji.png")},
    },
    "onechance_data.lzs": {LOCKED_MEMBER: _localize_locked_badge},
}
