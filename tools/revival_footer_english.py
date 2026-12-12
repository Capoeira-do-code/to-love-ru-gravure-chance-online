"""Render localized caption bands within the verified stock footer atlases."""

from __future__ import annotations

import hashlib
import io
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage


_STOCK_MEMBERS = {
    "home_icon_01.png": (
        "ef09440c5bf748afb1c566eddddf84a6f97a1e57ed0c44676ae77a54f884b752", 57_088,
    ),
    "home_icon_02.png": (
        "41f6f1fdbce1668f8e7dba2c56efc731d087fc79399f65d1d3163193db21b116", 47_104,
    ),
}

# Top-left atlas coordinates from stock footer layout 2 and header layouts 0/1.
_NAVIGATION = (
    (0, 0, "Home"),
    (184, 0, "Quests"),
    (368, 0, "Characters"),
    (552, 0, "Gravure"),
    (736, 0, "Gacha"),
    (0, 184, "Shop"),
)
_HEADER = ((192, 192, "News"), (304, 192, "Menu"))
_NAVIGATION_BAND = (24, 116, 160, 161)
_HEADER_BAND = (2, 68, 110, 99)


def _caption_band(
    sprite: PillowImage,
    colors: tuple[tuple[int, int, int, int], ...],
    ink_indices: bytes,
    label: str,
    bounds: tuple[int, int, int, int],
    font_path: Path,
    *,
    clip_to_opaque: bool,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    left, top, right, bottom = bounds
    width, height = right - left, bottom - top
    glyphs = Image.new("L", (width, height))
    draw = ImageDraw.Draw(glyphs)
    for point_size in range(height - 5, 11, -1):
        font = ImageFont.truetype(str(font_path), point_size)
        x0, y0, x1, y1 = draw.textbbox((0, 0), label, font=font)
        if x1 - x0 <= width - 12 and y1 - y0 <= height - 9:
            x = (width - (x1 - x0)) // 2 - x0
            y = (height - (y1 - y0)) // 2 - y0
            draw.text((x, y), label, font=font, fill=255)
            break
    else:
        raise ValueError(f"The caption does not fit the footer for {label!r}.")

    band = Image.new("L", (width, height))
    ImageDraw.Draw(band).rounded_rectangle((0, 0, width - 1, height - 1), radius=5, fill=255)
    region = sprite.crop(bounds)
    # Keep the existing circular edges on the main buttons. The two 112-pixel
    # header sprites already extend their stock captions outside their circles.
    pixels = bytes(
        ink_indices[(glyph + 8) // 16]
        if covered and (not clip_to_opaque or colors[index][3] == 255) else index
        for index, covered, glyph in zip(region.tobytes(), band.tobytes(), glyphs.tobytes(), strict=True)
    )
    sprite.paste(Image.frombytes("P", region.size, pixels), (left, top))


def localize_footer_png(name: str, png: bytes, font_path: Path) -> bytes:
    """Translate one pinned footer member while retaining its dimensions and palette."""
    from PIL import Image

    expected = _STOCK_MEMBERS.get(name)
    if expected is None or hashlib.sha256(png).hexdigest() != expected[0]:
        raise ValueError(f"The stock footer member does not match for {name!r}.")

    with Image.open(io.BytesIO(png)) as sprite:
        stock_palette = sprite.getpalette()
        if (
            sprite.format != "PNG"
            or sprite.mode != "P"
            or sprite.size != (1024, 512)
            or not stock_palette
            or len(stock_palette) != 768
            or "transparency" not in sprite.info
        ):
            raise ValueError(f"Unexpected footer PNG geometry or format for {name!r}.")
        palette = Image.new("P", (256, 1))
        palette.putpalette(stock_palette)
        palette.putdata(range(256))
        palette.info["transparency"] = sprite.info["transparency"]
        colors = palette.convert("RGBA").get_flattened_data()
        opaque = [(index, rgb[:3]) for index, rgb in enumerate(colors) if rgb[3] == 255]

        plate = (53, 39, 82)
        foreground = (255, 250, 255)
        ink = bytearray()
        for level in range(17):
            color = tuple((front * level + back * (16 - level) + 8) // 16
                          for front, back in zip(foreground, plate, strict=True))
            index, _ = min(opaque, key=lambda entry: sum(
                (target - channel) ** 2 for target, channel in zip(color, entry[1], strict=True)
            ))
            ink.append(index)
        ink_indices = bytes(ink)

        left, top, right, bottom = _NAVIGATION_BAND
        for x, y, label in _NAVIGATION:
            _caption_band(sprite, colors, ink_indices, label, (x + left, y + top, x + right, y + bottom),
                          font_path, clip_to_opaque=True)
        if name == "home_icon_01.png":
            left, top, right, bottom = _HEADER_BAND
            for x, y, label in _HEADER:
                _caption_band(sprite, colors, ink_indices, label, (x + left, y + top, x + right, y + bottom),
                              font_path, clip_to_opaque=False)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > expected[1]:
        raise ValueError(f"The English footer exceeds the stock archive slot for {name!r}.")
    return output.getvalue()


FOOTER_RENDERERS = {name: partial(localize_footer_png, name) for name in _STOCK_MEMBERS}
