"""Localize the verified battle timer labels inside the original indexed atlas."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from struct import iter_unpack


TIMER_MEMBER = "pazzle_gage.png"
_ATLAS_SHA256 = "36e2987ea7a4497893aa079be2ed6461e02e7f8886a71956f0aae9ace958e18c"
_ATLAS_SIZE = (512, 256)
_SLOT_BYTES = 12_544
_TRANSPARENT = 0
_GREEN = 60
_WHITE = 254
_TEAL_OUTLINE = 36
_PURPLE_OUTLINE = 9

# Native UVs use (x, y, width, height). These are the translated label
# rectangles expressed as Pillow boxes, with their original ink bounds.
_LIMIT_FRAME = (32, 171, 166, 206)  # Within green Icon UV (0, 160, 175, 56)
_PREFIX_FRAME = (0, 120, 72, 160)
_UNIT_FRAME = (72, 120, 112, 160)
_LIMIT_INK = (2, 0, 125, 34)
_PREFIX_INK = (2, 1, 70, 39)
_UNIT_INK = (1, 1, 39, 39)


def _label_indices(
    original: bytes,
    frame_size: tuple[int, int],
    ink: tuple[int, int, int, int],
    text: str,
    font: Path,
    color: int,
    stroke: int,
    palette: list[tuple[int, int, int, int]],
    *,
    alignment: str,
    max_font_size: int,
) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    width, height = frame_size
    label = Image.new("RGBA", frame_size)
    draw = ImageDraw.Draw(label)
    left, top, right, bottom = ink
    for font_size in range(max_font_size, 11, -1):
        face = ImageFont.truetype(str(font), font_size)
        border = 2
        x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=face, stroke_width=border)
        ink_width, ink_height = x1 - x0, y1 - y0
        if ink_width <= right - left and ink_height <= bottom - top:
            break
    else:
        raise ValueError(f"The English timer label {text!r} does not fit the native rectangle.")

    if alignment == "center":
        x = (left + right - ink_width) // 2
        y = (top + bottom - ink_height) // 2
    else:
        x = left if alignment == "left" else right - ink_width
        # "Left" and "s" share the native timer's bottom alignment so
        # they sit on the same baseline as the separately rendered digits.
        y = bottom - ink_height
    draw.text(
        (x - x0, y - y0), text, font=face, fill=palette[_WHITE],
        stroke_width=border, stroke_fill=palette[stroke],
    )
    rendered_ink = label.getbbox()
    if rendered_ink is None or not (
        left <= rendered_ink[0] < rendered_ink[2] <= right
        and top <= rendered_ink[1] < rendered_ink[3] <= bottom
    ):
        raise ValueError(f"The English timer label {text!r} exceeds the verified ink bounds.")

    # Reuse only indices present in the stock label. The transparent
    # labels match on premultiplied color so their outlines keep their
    # original edge opacity when the game composites them.
    def premultiplied(rgba: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        red, green, blue, alpha = rgba
        return red * alpha // 255, green * alpha // 255, blue * alpha // 255, alpha

    entries = [(index, premultiplied(palette[index])) for index in sorted(set(original))]
    nearest = {}
    pixels = bytearray([color]) * (width * height)
    back = palette[color][:3]
    for position, rgba in enumerate(iter_unpack("BBBB", label.tobytes())):
        alpha = rgba[3]
        if alpha == 0:
            continue
        if color == _TRANSPARENT:
            target = premultiplied(rgba)
        else:
            rgb = tuple((fore * alpha + under * (255 - alpha) + 127) // 255
                        for fore, under in zip(rgba[:3], back, strict=True))
            target = (*rgb, 255)
        if target not in nearest:
            nearest[target] = min(
                entries,
                key=lambda entry: sum((expected - actual) ** 2
                                      for expected, actual in zip(target, entry[1], strict=True)),
            )[0]
        pixels[position] = nearest[target]
    return bytes(pixels)


def localize_timer_png(png: bytes, font: Path) -> bytes:
    """Return the atlas with English timer labels and unmodified surrounding pixels."""
    from PIL import Image

    if hashlib.sha256(png).hexdigest() != _ATLAS_SHA256:
        raise ValueError("The battle timer texture does not match the pinned stock atlas.")
    output = io.BytesIO()
    with Image.open(io.BytesIO(png)) as atlas:
        if atlas.format != "PNG" or atlas.mode != "P" or atlas.size != _ATLAS_SIZE:
            raise ValueError("Unexpected battle timer atlas format.")
        rgb = atlas.getpalette()
        alpha = atlas.info.get("transparency")
        if rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256:
            raise ValueError("Unexpected battle timer atlas palette.")
        palette = [(*rgb[index * 3:index * 3 + 3], opacity) for index, opacity in enumerate(alpha)]
        if (
            palette[_TRANSPARENT] != (0, 0, 0, 0)
            or palette[_GREEN] != (17, 183, 109, 255)
            or palette[_WHITE] != (255, 255, 255, 255)
            or palette[_TEAL_OUTLINE] != (0, 115, 100, 255)
            or palette[_PURPLE_OUTLINE] != (55, 53, 82, 255)
        ):
            raise ValueError("The pinned battle timer paint colors are missing.")

        labels = (
            (_LIMIT_FRAME, _LIMIT_INK, "Time Limit", _GREEN, _TEAL_OUTLINE, "center", 36),
            (_PREFIX_FRAME, _PREFIX_INK, "Left", _TRANSPARENT, _PURPLE_OUTLINE, "right", 39),
            (_UNIT_FRAME, _UNIT_INK, "s", _TRANSPARENT, _PURPLE_OUTLINE, "left", 33),
        )
        for frame, ink, text, color, stroke, alignment, max_font_size in labels:
            left, top, right, bottom = frame
            region = atlas.crop(frame)
            indices = region.tobytes()
            mask = Image.frombytes("L", region.size, bytes(index != color for index in indices))
            if mask.getbbox() != ink or (color == _GREEN and any(
                atlas.getpixel((anchor, y)) != color
                for anchor in (left - 1, right) for y in range(top, bottom)
            )):
                raise ValueError(f"The stock mask for the battle timer label {text!r} has changed.")
            replacement = _label_indices(
                indices, region.size, ink, text, font, color, stroke, palette,
                alignment=alignment, max_font_size=max_font_size,
            )
            atlas.paste(Image.frombytes("P", region.size, replacement), (left, top))
        atlas.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)

    result = output.getvalue()
    if len(result) > _SLOT_BYTES:
        raise ValueError("The translated battle timer atlas exceeds its original archive slot.")
    return result
