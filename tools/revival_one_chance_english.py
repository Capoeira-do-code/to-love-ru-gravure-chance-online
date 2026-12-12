"""Translate the four One Chance camera textures unique to its own stock archive."""

from __future__ import annotations

from functools import partial
from hashlib import sha256
import io
from pathlib import Path


_MEMBERS = {
    "title_onechance.png": (
        "bd3b8542e8f4245409470241ac92556ea789dabbc1bd799bed13a41b58b4546a",
        12_416, "RGBA", (1024, 64),
    ),
    "btn_satueichusi.png": (
        "437771d2e3227c2c1bf2837741c33878449c9a73d76e4e0a10d043924a5c4bc4",
        13_312, "RGBA", (1024, 128),
    ),
    "onechance_gauge_00.png": (
        "20798dc1a9bd54f021ad9f566b737e13dbb47189d7c704a616680aacb82eeeca",
        42_240, "RGBA", (1024, 128),
    ),
    "eff_count00.png": (
        "126d61fe15a65e03b31469507cbe7db97904ad8d2f3026ec628248ad51743a99",
        45_440, "P", (1024, 1024),
    ),
}
_TITLE = (0, 3, 520, 63)
_CANCEL = (340, 37, 684, 91)
_GAUGE = (104, 47, 226, 82)
_PROMPT = (0, 332, 1024, 423)
_WHITE = (255, 255, 255, 255)
_PURPLE = (109, 41, 124, 255)


def _fit_caption(draw, label: str, font_path: Path, bounds: tuple[int, int, int, int], point: int, stroke: int, *, left_aligned: bool = False):
    from PIL import ImageFont

    left, top, right, bottom = bounds
    for size in range(point, 11, -1):
        font = ImageFont.truetype(str(font_path), size)
        x0, y0, x1, y1 = draw.textbbox((0, 0), label, font=font, stroke_width=stroke)
        width, height = x1 - x0, y1 - y0
        if width <= right - left and height <= bottom - top:
            x = left if left_aligned else left + (right - left - width) // 2
            return font, (x - x0, top + (bottom - top - height) // 2 - y0)
    raise ValueError(f"Local camera caption does not fit: {label!r}")


def _draw_caption(sprite, label: str, font_path: Path, bounds: tuple[int, int, int, int], point: int, stroke: int, outline, *, left_aligned: bool = False) -> None:
    from PIL import ImageDraw

    draw = ImageDraw.Draw(sprite)
    font, position = _fit_caption(draw, label, font_path, bounds, point, stroke, left_aligned=left_aligned)
    draw.text(position, label, font=font, fill=_WHITE, stroke_width=stroke, stroke_fill=outline)


def _localize_countdown(sprite, font_path: Path) -> None:
    from PIL import Image, ImageDraw

    left, top, right, bottom = _PROMPT
    caption = Image.new("RGBA", (right - left, bottom - top))
    draw = ImageDraw.Draw(caption)
    lead, suffix = "Take the photo", " before time runs out!"
    text = lead + suffix
    stroke = 8
    font, position = _fit_caption(draw, text, font_path, (14, 0, caption.width - 14, caption.height), 65, stroke)
    draw.text(position, text, font=font, fill=_PURPLE, stroke_width=stroke, stroke_fill=_PURPLE)
    draw.text(position, lead, font=font, fill=(255, 82, 147, 255))
    draw.text((position[0] + draw.textlength(lead, font=font), position[1]), suffix, font=font, fill=(239, 174, 255, 255))

    rgb = sprite.getpalette()
    alpha = sprite.info.get("transparency")
    if rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256:
        raise ValueError("Unexpected One Chance countdown palette.")
    palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
    clear = palette.index((0, 0, 0, 0))
    indices = caption.get_flattened_data()
    colors = {}
    for color in set(indices):
        if not color[3]:
            colors[color] = clear
            continue
        choices = (i for i, rgba in enumerate(palette) if rgba[3] and (rgba[3] == 255) == (color[3] == 255))
        colors[color] = min(choices, key=lambda i: sum((a - b) ** 2 for a, b in zip(color, palette[i], strict=True)))
    localized = Image.frombytes("P", caption.size, bytes(colors[color] for color in indices))
    sprite.paste(localized, (left, top))


def _localize(name: str, png: bytes, font_path: Path) -> bytes:
    from PIL import Image

    digest, capacity, mode, size = _MEMBERS[name]
    if sha256(png).hexdigest() != digest:
        raise ValueError(f"The stock One Chance texture does not match for {name!r}.")
    with Image.open(io.BytesIO(png)) as sprite:
        if sprite.format != "PNG" or sprite.mode != mode or sprite.size != size:
            raise ValueError(f"Unexpected One Chance texture geometry for {name!r}.")

        if name == "title_onechance.png":
            sprite.paste((0, 0, 0, 0), _TITLE)
            _draw_caption(sprite, "One Chance Shot", font_path, (6, 8, 515, 60), 47, 3, (106, 76, 175, 255), left_aligned=True)
        elif name == "btn_satueichusi.png":
            left, top, right, bottom = _CANCEL
            for y in range(top, bottom):
                sprite.paste(sprite.getpixel((304, y)), (left, y, right, y + 1))
            _draw_caption(sprite, "Cancel", font_path, _CANCEL, 46, 3, (35, 86, 170, 255))
        elif name == "onechance_gauge_00.png":
            sprite.paste((239, 114, 237, 255), _GAUGE)
            _draw_caption(sprite, "Time Left", font_path, (105, 48, 225, 81), 27, 2, (196, 61, 179, 255))
        else:
            _localize_countdown(sprite, font_path)

        output = io.BytesIO()
        sprite.save(output, format="PNG", optimize=True)
    if len(output.getbuffer()) > capacity:
        raise ValueError(f"English One Chance texture {name!r} uses {len(output.getbuffer())} bytes in a {capacity}-byte slot.")
    return output.getvalue()


ONE_CHANCE_RENDERERS = {name: partial(_localize, name) for name in _MEMBERS}
