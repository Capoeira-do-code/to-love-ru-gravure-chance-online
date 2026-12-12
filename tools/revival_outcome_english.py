"""English text for the isolated upgrade-outcome captions in the stock atlas."""

import hashlib
import io
from pathlib import Path


UPGRADE_OUTCOME_MEMBER = "kyoukaseikou_moji.png"
_STOCK_SHA256 = "b279d3bf32bebb616dfdebe84455480f4a88c2bba7048401a72fe54d84084f55"
_OUTCOMES = (
    ((122, 34, 799, 185), "Success!", 255, 6),
    ((13, 220, 907, 431), "Great Success!", 246, 1),
    ((13, 436, 907, 647), "Super Success!", 253, 2),
)


def localize_upgrade_outcome(png: bytes, font_path: Path) -> bytes:
    """Render new labels inside the original atlas' three caption bounds."""
    from PIL import Image, ImageDraw, ImageFont

    if hashlib.sha256(png).hexdigest() != _STOCK_SHA256:
        raise ValueError("The upgrade outcome texture differs from the verified stock atlas.")
    output = io.BytesIO()
    with Image.open(io.BytesIO(png)) as atlas:
        if atlas.format != "PNG" or atlas.mode != "P" or atlas.size != (1024, 1024):
            raise ValueError("Unexpected upgrade outcome texture format.")

        for bounds, text, fill, outline in _OUTCOMES:
            left, top, right, bottom = bounds
            width, height = right - left, bottom - top
            label = Image.new("P", (width, height), 0)
            draw = ImageDraw.Draw(label)
            for size in range(height, 11, -1):
                face = ImageFont.truetype(str(font_path), size)
                stroke = max(3, size // 20)
                x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=face, stroke_width=stroke)
                ink_width, ink_height = x1 - x0, y1 - y0
                if ink_width <= width - 12 and ink_height <= height - 10:
                    x = (width - ink_width) // 2 - x0
                    y = (height - ink_height) // 2 - y0
                    draw.text((x, y), text, font=face, fill=fill, stroke_width=stroke, stroke_fill=outline)
                    break
            else:
                raise ValueError(f"The English outcome {text!r} does not fit the original atlas.")
            atlas.paste(label, (left, top))
        atlas.save(output, format="PNG", bits=8, optimize=True)
    return output.getvalue()
