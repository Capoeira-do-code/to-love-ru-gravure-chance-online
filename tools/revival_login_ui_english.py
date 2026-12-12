"""Localize the regular daily login calendar in the verified Revival archive."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path

from revival_home_ui_english import _paint


LOGIN_ARCHIVE = "login.lzs"
LOGIN_SOURCE_SHA256 = "a12ca4e2cc7d7be01fafa69c9dbea626930e3818e99f31ab9b8ae0ce66a4e316"
_DATE_SHA256 = "cb898ff4a05d312764ebaa6af3abe23f4d54ae6ad61281ce6063ec1b3c3967e4"
_TITLE_SHA256 = "54c30376cc8821015f3a4ae56580e24229259ffde957d5692b041ab880a6e518"


def _palette(image):
    colors = image.getpalette()
    alpha = image.info.get("transparency")
    if (image.format != "PNG" or image.mode != "P" or colors is None or len(colors) != 768
            or not isinstance(alpha, bytes) or len(alpha) != 256):
        raise ValueError("Unexpected indexed PNG format in the login archive.")
    return [(*colors[3*i:3*i + 3], opacity) for i, opacity in enumerate(alpha)]


def _dates(png: bytes, font: Path) -> bytes:
    from PIL import Image

    with Image.open(BytesIO(png)) as stock:
        if sha256(png).hexdigest() != _DATE_SHA256 or stock.size != (256, 1024):
            raise ValueError("The login date atlas differs from the verified original.")
        palette = _palette(stock)
        sprite = stock.copy()
        # Limit caption antialiasing to the stock's main shades so the new
        # glyphs fit the original 9,984-byte slot without moving other records.
        ink = (67, 90, 116, 130, 161, 182, 186, 219, 255)
        nearest = bytes(min(ink, key=lambda index: sum(
            (desired - actual) ** 2 for desired, actual in zip(color, palette[index], strict=True)
        )) for color in palette)
        for day in range(1, 11):
            middle = round((day - 0.5) * stock.height / 10)
            bounds = (44, middle - 26, 212, middle + 26)
            if any(stock.getpixel((x, y)) != 161 for x in (44, 211) for y in (middle - 26, middle + 25)):
                raise ValueError(f"The stock date caption rectangle is wrong for day {day}.")
            sprite.paste(161, bounds)
            _paint(sprite, palette, bounds, f"Day {day}", font, 67, 47)
            region = sprite.crop(bounds)
            sprite.paste(Image.frombytes("P", region.size, region.tobytes().translate(nearest)), bounds[:2])
        output = BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=stock.info["transparency"])
        return output.getvalue()


def _regular_title(png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    from struct import iter_unpack

    with Image.open(BytesIO(png)) as stock:
        if sha256(png).hexdigest() != _TITLE_SHA256 or stock.size != (1024, 128):
            raise ValueError("The regular login title differs from the verified original.")
        palette = _palette(stock)
        bounds = stock.convert("RGBA").getbbox()
        if bounds != (182, 12, 841, 118):
            raise ValueError("The regular login title's original rectangle has changed.")
        left, top, right, bottom = bounds
        width, height = right - left, bottom - top
        title = "Login Bonus"
        canvas = Image.new("RGBA", (width, height))
        draw = ImageDraw.Draw(canvas)
        for size in range(98, 20, -1):
            face = ImageFont.truetype(str(font), size)
            x0, y0, x1, y1 = draw.textbbox((0, 0), title, font=face, stroke_width=8)
            if x1 - x0 <= width and y1 - y0 <= height:
                origin = ((width - x0 - x1) // 2, (height - y0 - y1) // 2)
                break
        else:
            raise ValueError("The English login title exceeds its original rectangle.")
        for stroke, palette_index in ((8, 19), (6, 255), (4, 1)):
            hue = palette[palette_index]
            draw.text(origin, title, font=face, fill=hue, stroke_width=stroke, stroke_fill=hue)

        face_mask = Image.new("L", canvas.size)
        ImageDraw.Draw(face_mask).text(origin, title, font=face, fill=255)
        _, first, _, last = face_mask.getbbox()
        paint = Image.new("RGBA", canvas.size)
        paint_draw = ImageDraw.Draw(paint)
        for y in range(first, last):
            weight = (y - first) / (last - first - 1)
            color = tuple(round(a + weight * (b - a)) for a, b in zip(palette[251], palette[200], strict=True))
            paint_draw.line((0, y, width - 1, y), fill=color)
        canvas.paste(paint, (0, 0), face_mask)

        choices = {
            True: [(i, rgba) for i, rgba in enumerate(palette) if rgba[3] == 255],
            False: [(i, rgba) for i, rgba in enumerate(palette) if rgba[3] < 255],
        }
        nearest = {}
        indices = bytearray(width * height)
        for index, color in enumerate(iter_unpack("BBBB", canvas.tobytes())):
            if not color[3]:
                continue
            if color not in nearest:
                nearest[color] = min(choices[color[3] == 255], key=lambda entry: sum(
                    (want - available) ** 2 for want, available in zip(color, entry[1], strict=True)
                ))[0]
            indices[index] = nearest[color]
        sprite = stock.copy()
        sprite.paste(Image.frombytes("P", canvas.size, bytes(indices)), (left, top))
        output = BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=stock.info["transparency"])
        return output.getvalue()


LOGIN_UI_RENDERERS = {
    "lgin_date.png": _dates,
    "lgin_ttl_02.png": _regular_title,
    "login_bonus_title_01.png": _regular_title,
}

