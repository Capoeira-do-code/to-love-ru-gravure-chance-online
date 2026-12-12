"""Translate the First Rewards header while retaining its dotted panel."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path


_MEMBER = "quest_syokaihousyu.png"
_SOURCE_SHA256 = "87d5ef83803c276392817379a1ff4f51dfa1a9774a796bd61849cf77a4ff2044"
_SLOT_CAPACITY = 8_704
_CAPTION_BOUNDS = (129, 29, 383, 99)


def localize_reward_heading_png(png: bytes, font_path: Path) -> bytes:
    """Render the English reward title into the verified 512×128 indexed sprite."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    if hashlib.sha256(png).hexdigest() != _SOURCE_SHA256:
        raise ValueError(f"The stock First Rewards member does not match for {_MEMBER}.")

    left, top, right, bottom = _CAPTION_BOUNDS
    width, height = right - left, bottom - top
    with Image.open(io.BytesIO(png)) as sprite:
        if sprite.format != "PNG" or sprite.mode != "P" or sprite.size != (512, 128):
            raise ValueError(f"Unexpected stock First Rewards sprite format for {_MEMBER}.")
        alpha = sprite.convert("RGBA").getchannel("A")
        if alpha.crop(_CAPTION_BOUNDS).getextrema() != (255, 255):
            raise ValueError("Unexpected transparency beneath the First Rewards lettering.")

        source = sprite.tobytes()
        pixels = bytearray(source)
        rgb = sprite.getpalette()
        colors = tuple(zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True))
        opaque_indices = sorted({index for index, opacity in zip(source, alpha.tobytes(), strict=True) if opacity == 255})

        # The lavender colour ramp and dots lie between the dark outline and
        # the white text fill. Two pixels of padding cover the original edges.
        ink = bytes(255 if colors[index][1] < 124 or colors[index][1] > 225 else 0
                    for index in sprite.crop(_CAPTION_BOUNDS).tobytes())
        old_ink = Image.frombytes("L", (width, height), ink).filter(ImageFilter.MaxFilter(5))
        # Seventeen repeats of the stock horizontal dot pattern cover 299
        # pixels. Sample the same row from either unlettered side of the title.
        donor_columns = []
        for x in range(left, right):
            distance = x - 101 if x < 256 else 411 - x
            repeats = (distance * 17) // 299
            shift = (repeats * 299 + 8) // 17
            donor_columns.append(x - shift if x < 256 else x + shift)
        for index, covered in enumerate(old_ink.tobytes()):
            if covered:
                y, x = divmod(index, width)
                row = (y + top) * sprite.width
                pixels[row + left + x] = source[row + donor_columns[x]]

        title = "First Rewards"
        overlay = Image.new("RGBA", (width, height))
        draw = ImageDraw.Draw(overlay)
        for point_size in range(50, 17, -1):
            font = ImageFont.truetype(str(font_path), point_size)
            stroke = max(1, round(point_size / 24))
            x0, y0, x1, y1 = draw.textbbox((0, 0), title, font=font, stroke_width=stroke)
            if x1 - x0 <= width - 14 and y1 - y0 <= height - 10:
                draw.text(((width - (x1 - x0)) // 2 - x0, (height - (y1 - y0)) // 2 - y0),
                          title, font=font, stroke_width=stroke, fill="#fffaff", stroke_fill="#4d337e")
                break
        else:
            raise ValueError("The English First Rewards caption does not fit.")

        palette_matches = {}
        for index, (red, green, blue, opacity) in enumerate(overlay.get_flattened_data()):
            if opacity == 0:
                continue
            y, x = divmod(index, width)
            position = (top + y) * sprite.width + left + x
            color = tuple((front * opacity + rear * (255 - opacity) + 127) // 255
                          for front, rear in zip((red, green, blue), colors[pixels[position]], strict=True))
            if color not in palette_matches:
                palette_matches[color] = min(opaque_indices, key=lambda entry: sum(
                    (target - value) ** 2 for target, value in zip(color, colors[entry], strict=True)
                ))
            pixels[position] = palette_matches[color]
        sprite.frombytes(bytes(pixels))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > _SLOT_CAPACITY:
        raise ValueError("The English First Rewards caption exceeds its stock archive slot.")
    return output.getvalue()


REWARD_HEADING_RENDERERS = {"cyquest_data.lzs": {_MEMBER: localize_reward_heading_png}}
