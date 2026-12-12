"""English character names for the original title loading carousel."""

from functools import partial
import hashlib
import io
from pathlib import Path


# The Original and Revival title archives contain identical name sprites in
# these slots. Every rectangle describes the original nontransparent pixels.
_CAPTIONS = (
    ("Lala Satalin Deviluke", "ee51dbc19a337a964f5d35593e560517ccc521ad805cbd42aa323b660026e341",
     (3, 16, 506, 68), 7_296),
    ("Momo Belia Deviluke", "9d1658257b62df84c1394a15592f8a910ed116b7b7b88cbbcecd81dd1ba40917",
     (3, 17, 479, 69), 6_912),
    ("Nana Asta Deviluke", "bf7053e752f6289ff948e174bf649c1b436c5d661c6b55ebc98507dc1c75c639",
     (3, 16, 487, 68), 7_040),
    ("Yami", "4119f9ef90f1f558f77230e9c5ece1d51f1008f4260141890032ee2c8403d6f4",
     (2, 16, 188, 68), 4_096),
    ("Mea", "2d1711d003b1c5c0c8a476beeb164160da7ff16b6dee5de36b9c768b50efa5a8",
     (3, 18, 96, 67), 2_944),
    ("Haruna Sairenji", "435197ef054c5a904bf5e5006078e36e6ee01b2b30054640f95b45221b53784f",
     (4, 17, 238, 68), 4_224),
    ("Yui Kotegawa", "c1e91f192e7a69dc3f3e79b28b32f08978c0a82cd963dd7296fbad1cfc585598",
     (4, 17, 202, 68), 3_456),
    ("Mikan Yuki", "57cd5602618f4086e686e59e94620f7fb3eea1be445f27eb7db1de6b496d8e3c",
     (3, 16, 202, 68), 4_224),
)


def _loading_name_png(index: int, png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    from revival_home_ui_english import _paint

    label, digest, bounds, capacity = _CAPTIONS[index]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock loading name sprite for {label!r}.")

    with Image.open(io.BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != (512, 80)
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
            or source.convert("RGBA").getbbox() != bounds
        ):
            raise ValueError(f"Unexpected loading name sprite layout for {label!r}.")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        clear = palette.index((0, 0, 0, 0))
        outline = palette.index((228, 72, 164, 255))
        left, top, right, bottom = bounds
        metrics = ImageDraw.Draw(Image.new("L", (1, 1)))
        for size in range(47, 18, -1):
            face = ImageFont.truetype(str(font), size)
            x0, y0, x1, y1 = metrics.textbbox((0, 0), label, font=face, stroke_width=2)
            width = x1 - x0 + 2
            if width > right - left or y1 - y0 > bottom - top:
                continue
            sprite = source.copy()
            sprite.paste(clear, bounds)
            _paint(sprite, palette, (left, top, left + width, bottom), label, font, outline, size, transparent=True)
            output = io.BytesIO()
            sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
            if len(output.getbuffer()) <= capacity:
                return output.getvalue()
    raise ValueError(f"English loading name does not fit its native slot for {label!r}.")


LOADING_NAME_RENDERERS = {
    f"title_charaname_{index + 1:02}.png": partial(_loading_name_png, index)
    for index in range(len(_CAPTIONS))
}
