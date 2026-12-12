"""Localize the Home shortcuts and energy HUD inside the verified stock PNGs."""

from __future__ import annotations

import hashlib
import io
from functools import partial
from pathlib import Path
from struct import iter_unpack
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage


Bounds = tuple[int, int, int, int]
Palette = list[tuple[int, int, int, int]]


_MEMBERS = {
    "home_gift.png": (
        "98e9ca11f47d07b7ad0d2bd7b79bdec0f9abcb12461c0788952d034d144015d0",
        (448, 160), 17_536,
    ),
    "home_contest.png": (
        "1b0e6afcbf6b12acac40a7538027a3cb61495337d16da4418d90c16fad10851a",
        (160, 160), 12_800,
    ),
    "home_header.png": (
        "3cd0026570f45d9f6dd76d3a723234e1cb8f0d4b6501a48baa11386e1b826964",
        (1024, 512), 29_568,
    ),
}

# The shortcut UVs are GiftBtn (128, 0, 160, 160), MissionBtn
# (288, 0, 160, 160), and ContestBtn (0, 0) using its whole 160px PNG.
# SpFrame and SpAfter UVs are (408, 0, 520, 64) and (936, 80, 64, 32).
_GIFT_INK = (169, 98, 245, 130)
_MISSION_INK = (317, 96, 424, 128)
_CONTEST_INK = (27, 68, 135, 105)
_ENERGY_INK = (414, 17, 509, 46)
_ENERGY_COUNTDOWN_INK = (939, 80, 997, 112)
_ENERGY_LEFT_EDGE = (
    421, 420, 419, 418, 417, 416, 416, 416, 416, 415,
    415, 414, 414, 414, 414, 414, 414, 414, 414, 415,
    415, 415, 416, 416, 417, 417, 417, 418, 419,
)
_STOCK_UVS = {
    "home_gift.png": (
        ((128, 0, 288, 160), (10, 7, 150, 153)),
        ((288, 0, 448, 160), (10, 7, 150, 153)),
    ),
    "home_contest.png": (((0, 0, 160, 160), (10, 7, 150, 153)),),
    "home_header.png": (
        ((408, 0, 928, 64), (1, 9, 518, 55)),
        ((936, 80, 1000, 112), (3, 0, 61, 32)),
    ),
}


def _paint(
    sprite: PillowImage,
    palette: Palette,
    bounds: Bounds,
    label: str,
    font: Path,
    stroke: int,
    point_size: int,
    *,
    transparent: bool = False,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    left, top, right, bottom = bounds
    region = sprite.crop(bounds)
    text = Image.new("RGBA", region.size)
    draw = ImageDraw.Draw(text)
    for size in range(point_size, 10, -1):
        face = ImageFont.truetype(str(font), size)
        x0, y0, x1, y1 = draw.textbbox((0, 0), label, font=face, stroke_width=2)
        if x1 - x0 <= right - left - 2 and y1 - y0 <= bottom - top:
            origin = ((right - left - x1 - x0) // 2, (bottom - top - y1 - y0) // 2)
            draw.text(origin, label, font=face, fill="white", stroke_width=2, stroke_fill=palette[stroke])
            break
    else:
        raise ValueError(f"The English Home caption {label!r} exceeds its native rectangle.")

    candidates = [(index, rgba) for index, rgba in enumerate(palette) if rgba[3] == 255]
    translucent = [(index, rgba) for index, rgba in enumerate(palette) if rgba[3] < 255]
    pixels = bytearray(region.tobytes())
    nearest = {}
    for i, (foreground, base) in enumerate(zip(iter_unpack("BBBB", text.tobytes()), pixels, strict=True)):
        alpha = foreground[3]
        if not alpha:
            continue
        if palette[base][3] == 255:
            rgb = tuple((above * alpha + below * (255 - alpha) + 127) // 255
                        for above, below in zip(foreground[:3], palette[base][:3], strict=True))
            target = (*rgb, 255)
            choices = candidates
        elif transparent:
            target = foreground
            choices = candidates if alpha == 255 else translucent
        else:
            continue
        if target not in nearest:
            nearest[target] = min(choices, key=lambda entry: sum(
                (desired - actual) ** 2 for desired, actual in zip(target, entry[1], strict=True)
            ))[0]
        pixels[i] = nearest[target]
    sprite.paste(Image.frombytes("P", region.size, bytes(pixels)), (left, top))


def _restore_shortcut(
    sprite: PillowImage, stock: PillowImage, palette: Palette, bounds: Bounds, center: int, offset: int,
) -> None:
    # The two orange shortcut plates share the same circular artwork and
    # palette. Sample the corresponding unlettered area where possible.
    def is_orange(index: int) -> bool:
        r, g, b, a = palette[index]
        return a == 255 and r >= 237 and 88 <= g <= 175 and b <= 94

    left, top, right, bottom = bounds
    for y in range(top, bottom):
        for x in range(left, right):
            index = stock.getpixel((x, y))
            if (x - center) ** 2 + (y - 77) ** 2 > 65 ** 2 or is_orange(index) or palette[index][3] != 255:
                continue
            background = stock.getpixel((x + offset, y))
            if not is_orange(background):
                background = 145
            sprite.putpixel((x, y), background)


def _restore_contest(sprite: PillowImage, palette: Palette) -> None:
    # The white letter faces and purple outlines differ from the gilded
    # border and ornaments. Keep the latter and restore only the label ink.
    left, top, right, bottom = _CONTEST_INK
    for y in range(top, bottom):
        for x in range(left, right):
            red, green, blue, alpha = palette[sprite.getpixel((x, y))]
            if alpha == 255 and ((red <= 149 and green <= 42 and blue >= 56) or (
                blue * 10 >= red * 7 and red - green < 92 and green >= 55
            )):
                sprite.putpixel((x, y), 105)


def localize_home_png(name: str, png: bytes, font: Path) -> bytes:
    """Draw an English caption over the verified artwork inside its original member slot."""
    from PIL import Image

    expected = _MEMBERS.get(name)
    if expected is None or hashlib.sha256(png).hexdigest() != expected[0]:
        raise ValueError(f"The stock Home member does not match for {name!r}.")
    _, size, slot = expected
    stream = io.BytesIO()
    with Image.open(io.BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != size
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError(f"Unexpected Home sprite format for {name!r}.")
        for uv, stock_mask in _STOCK_UVS[name]:
            if source.crop(uv).convert("RGBA").getchannel("A").getbbox() != stock_mask:
                raise ValueError(f"The native Home sprite layout has changed for {name!r}.")
        palette = [(*rgb[i * 3:i * 3 + 3], opacity) for i, opacity in enumerate(alpha)]
        sprite = source.copy()
        if name == "home_gift.png":
            _restore_shortcut(sprite, source, palette, _GIFT_INK, 208, 160)
            _restore_shortcut(sprite, source, palette, _MISSION_INK, 368, -160)
            _paint(sprite, palette, _GIFT_INK, "Gifts", font, 23, 31)
            _paint(sprite, palette, _MISSION_INK, "Missions", font, 23, 27)
        elif name == "home_contest.png":
            _restore_contest(sprite, palette)
            _paint(sprite, palette, _CONTEST_INK, "Contest", font, 20, 28)
        else:
            _, top, right, bottom = _ENERGY_INK
            for y, left in zip(range(top, bottom), _ENERGY_LEFT_EDGE, strict=True):
                # Keep the Energy plate's white rim and rounded join to the gauge.
                sprite.paste(77, (left, y, right - (27 <= y <= 36), y + 1))
            sprite.paste(0, _ENERGY_COUNTDOWN_INK)
            _paint(sprite, palette, _ENERGY_INK, "Energy", font, 17, 27)
            _paint(sprite, palette, _ENERGY_COUNTDOWN_INK, "In", font, 16, 29, transparent=True)
        sprite.save(stream, format="PNG", bits=8, optimize=True, transparency=alpha)

    if len(stream.getbuffer()) > slot:
        raise ValueError(f"The English Home sprite exceeds its original archive slot for {name!r}.")
    return stream.getvalue()


HOME_UI_RENDERERS = {
    "cyhome_data.lzs": {
        name: partial(localize_home_png, name) for name in ("home_gift.png", "home_contest.png")
    },
    "cycmn_data.lzs": {"home_header.png": partial(localize_home_png, "home_header.png")},
}
