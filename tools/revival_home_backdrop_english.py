"""Localize the original Latin and Japanese tiles in the Sainan studio backdrop."""

from hashlib import sha256
import io
from pathlib import Path


BACKDROP_FIELDS = {
    1: {"name": "Rito's Room", "description": "Rito's room."},
    2: {"description": "A school classroom."},
    4: {"description": "An empty white studio."},
    5: {"description": "A rooftop backdrop."},
    6: {"name": "Photo Session", "description": "The photo session venue."},
    7: {"description": "An empty black studio."},
}


HOME_BACKDROP_ARCHIVE = "bg06.lzs"
HOME_BACKDROP_SOURCE_SHA256 = "f467ee7357c97504c9bd25f1b434472d5fefa484d7adc466e2e528197da34a5c"
HOME_BACKDROP_MEMBER = "tex_bg06_obj_01.png"

_SOURCE_PNG_SHA256 = "7b68bc5ed9158ae1ea16ce51d28160504c949b9c74c4381e58dc045d89702a43"
_LATIN_TILE_LABEL = (45, 37, 212, 94)
_JAPANESE_TILE_LABEL = (45, 165)
_STUDIO_PURPLE = (139, 69, 255)


def localize_home_backdrop(png: bytes, _font: Path) -> bytes:
    """Reuse the original English lettering in the white checkerboard tiles."""
    from PIL import Image, ImageChops

    if sha256(png).hexdigest() != _SOURCE_PNG_SHA256:
        raise ValueError("The Sainan studio texture differs from the verified original.")
    with Image.open(io.BytesIO(png)) as sprite:
        if sprite.mode != "RGBA" or sprite.size != (256, 256):
            raise ValueError("Unexpected pixel format for the Sainan studio texture.")
        source = sprite.crop(_LATIN_TILE_LABEL)
        # Reverse the white and purple endpoints while preserving the stock
        # antialiasing between those colors and the geometry of the Latin text.
        inverted = ImageChops.invert(source.convert("RGB"))
        label = ImageChops.add(inverted, Image.new("RGB", source.size, _STUDIO_PURPLE))
        label.putalpha(source.getchannel("A"))
        sprite.paste(label, _JAPANESE_TILE_LABEL)
        output = io.BytesIO()
        sprite.save(output, format="PNG", optimize=True)
    return output.getvalue()


# Inverse projections for the original shop sign and banner.
_DANGO_SIGNS = (
    ((88, 45), (0.69601051, 0.15660236, -55.05443133, -0.53757658,
                0.76260864, -95.31357775, -0.00321203, -0.00052137),
     ("SWEET SOY", "DANGO"), "#235735", "#5f8c64", 14),
    ((49, 106), (1.00254992, 0.156361, -123.68154828, -0.03697387,
                 0.70250349, -169.67308028, -0.00034881, -0.00069849),
     tuple("DANGO"), "#ad0508", "#680101", 21),
)


def localize_dango_signs(jpeg: bytes, font_path: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont, JpegImagePlugin

    if sha256(jpeg).hexdigest() != "1af6887f9a4c92eab2e7c31a3500d91c3988f46c998aa0b7790f8f3ba49ca34d":
        raise ValueError("The Sainan street backdrop differs from the verified original.")
    with Image.open(io.BytesIO(jpeg)) as source:
        if source.format != "JPEG" or source.mode != "RGB" or source.size != (300, 535):
            raise ValueError("Unexpected Sainan street backdrop format.")
        scene = source.convert("RGBA")
        for size, perspective, lines, top, bottom, font_size in _DANGO_SIGNS:
            width, height = size
            gradient = Image.linear_gradient("L").resize(size)
            sign = Image.composite(Image.new("RGBA", size, bottom), Image.new("RGBA", size, top), gradient)
            draw = ImageDraw.Draw(sign)
            font = ImageFont.truetype(str(font_path), font_size)
            for row, line in enumerate(lines):
                draw.text((width / 2, (row + 0.5) * height / len(lines)), line,
                          font=font, fill="#fff7e2", anchor="mm")
            projected = sign.transform(scene.size, Image.Transform.PERSPECTIVE, perspective,
                                       resample=Image.Resampling.BICUBIC)
            scene = Image.alpha_composite(scene, projected)
        output = io.BytesIO()
        scene.convert("RGB").save(output, "JPEG", optimize=True, qtables=source.quantization,
                                  subsampling=JpegImagePlugin.get_sampling(source))
    return output.getvalue()
