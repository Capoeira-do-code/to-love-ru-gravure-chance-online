"""Translate the verified Character Hangout caption sprites."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct

from prepare_local_data import expand_compressed_archive
from revival_home_ui_english import Bounds, Palette, _paint


HANGOUT_ARCHIVE = "cycommu_data.lzs"
HANGOUT_SOURCE_SHA256 = "3429c359ed52f3bff4689fd8b39b299d7b6148fa7951fbe69c3bd3d47640b0b3"
_TITLE_OUTLINE = (106, 76, 175, 255)
_SHORTCUT_OUTLINE = (196, 61, 179, 255)
_GAUGE_REWARD = (368, 292, 474, 327)


@dataclass(frozen=True)
class _Caption:
    digest: str
    capacity: int
    size: tuple[int, int]
    ink: Bounds
    text: str
    point_size: int


_TITLES = {
    "title_kigae_top.png": _Caption(
        "7c9fc6a58284f57904e6008c43f49cf88e66dd07092bd0f22e095a315c8a9d36",
        3328, (1024, 64), (3, 6, 154, 60), "Outfits", 48,
    ),
    "title_present_top.png": _Caption(
        "4e631be7f24aca01cdbfbb0e1bfe8537c64bfed58cfe26890c56a05e7be37821",
        4096, (1024, 64), (6, 5, 254, 59), "Gifts", 48,
    ),
    "title_precious.png": _Caption(
        "d949db281690e53d9ef40c2c4eb20d457bbf4fc6bc4aed7ceec1ffe82b0e2a6f",
        5888, (1024, 64), (6, 5, 452, 60), "Precious Memories", 48,
    ),
    "title_bgchange.png": _Caption(
        "bc90fcd98a2e0f93734b776170b400375b827f326d094a8a2d98f51897d5966a",
        3968, (1024, 64), (3, 6, 197, 60), "Background", 48,
    ),
    "title_characommu.png": _Caption(
        "ea69557bf04eb3427880195d5110df9b31fe68a7ee94fdc00ea16afcfe08044e",
        3968, (1024, 64), (3, 7, 301, 60), "Character Hangout", 48,
    ),
    "title_mimawasi.png": _Caption(
        "51472c1edf78656d917789d2061ce962cdd3ff4959f901a549b9f3d7e2c1d486",
        1920, (1024, 64), (3, 8, 302, 60), "Look Around", 48,
    ),
}

# UIs use the full 256 × 256 button UV. The vertical bounds below contain
# the original letter outlines and antialiasing without the upper icon.
_SHORTCUTS = {
    "btn_mimawasu.png": _Caption(
        "68a6e0681add7ba8aaaa2d2ba566dc98f3522b6d813ca3db2973faf248bf9828",
        5888, (256, 256), (62, 137, 194, 171), "Look", 33,
    ),
    "btn_present.png": _Caption(
        "6b18464edd7dcee689be4c9e35eea848b9e28655900c9f8957e46d17c47c8c08",
        6400, (256, 256), (54, 136, 202, 172), "Gifts", 33,
    ),
    "btn_kigae.png": _Caption(
        "79e245fd9a4066a039014c8e3274b6443b8ebfa09c7827b151e4dcfed8d53c20",
        5888, (256, 256), (62, 143, 194, 177), "Outfits", 33,
    ),
    "btn_precious.png": _Caption(
        "19f2489879561785eb0a7087b80eddd4c8fd6755ec074985117a7f33e23e6d0f",
        6272, (256, 256), (49, 142, 210, 178), "Precious", 33,
    ),
    "btn_bgchange.png": _Caption(
        "180532a62b8637c5d1162af96888766d77768184917c1375f59b97c7884c114e",
        6016, (256, 256), (62, 143, 198, 178), "Backdrop", 31,
    ),
}

_GAUGE = {
    "shinmitsu_gauge.png": _Caption(
        "6474322545bafbba30e1a4c66bda840a62f58b89877ea770dc2cc2a15f9a3ffa",
        31744, (1024, 512), (12, 67, 1014, 455), "Reward", 27,
    ),
    "sinaido.png": _Caption(
        "7f9889ee4d76d906b6aa62606811e0285bf7c7f5652bfbe0977dcab0c1c4dcd8",
        3328, (256, 64), (69, 8, 186, 54), "Affinity", 34,
    ),
}


def decode_hangout_archive(archive: bytes) -> bytes:
    """Verify and unpack the stock menu to the native raw LZS form."""
    if sha256(archive).hexdigest() != HANGOUT_SOURCE_SHA256:
        raise ValueError("Unexpected stock Character Hangout archive.")
    body = expand_compressed_archive(archive, 553_728)
    return struct.pack("<I", 0x80000000 | len(body)) + body


def _restore_shortcut(sprite, original, palette: Palette, bounds: Bounds) -> None:
    fill = palette.index((239, 114, 237, 255))
    left, top, right, bottom = bounds
    for y in range(top, bottom):
        for x in range(left, right):
            if (x - 127.5) ** 2 + (y - 124.5) ** 2 < 50 ** 2:
                sprite.putpixel((x, y), fill)
                continue
            reflected = original.getpixel((x, 249 - y))
            if not palette[reflected][3]:
                below = original.getpixel((x, y))
                if palette[below][:3] == (0, 0, 0):
                    reflected = below
            sprite.putpixel((x, y), reflected)


def _localize(name: str, caption: _Caption, png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageFont

    if sha256(png).hexdigest() != caption.digest:
        raise ValueError(f"Unexpected stock Character Hangout sprite {name}.")
    with Image.open(BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        depth = png[24]
        if (
            source.format != "PNG" or source.mode != "P" or source.size != caption.size
            or depth not in (4, 8) or rgb is None or len(rgb) != 3 << depth
            or not isinstance(alpha, bytes) or len(alpha) != 1 << depth
        ):
            raise ValueError(f"Invalid Character Hangout sprite geometry for {name}.")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        clear = palette.index((0, 0, 0, 0))
        for point_size in range(caption.point_size, max(18, caption.point_size - 15), -1):
            sprite = source.copy()
            bounds = caption.ink
            outline = _TITLE_OUTLINE
            if name in _SHORTCUTS:
                _restore_shortcut(sprite, source, palette, caption.ink)
                outline = _SHORTCUT_OUTLINE
            elif name == "shinmitsu_gauge.png":
                bounds = _GAUGE_REWARD
                sprite.paste(palette.index((178, 156, 213, 255)), bounds)
                outline = (101, 72, 168, 255)
            else:
                if source.convert("RGBA").getbbox() != caption.ink:
                    raise ValueError(f"Unexpected source ink for {name}.")
                sprite.paste(clear, caption.ink)
                if name in _TITLES:
                    face = ImageFont.truetype(str(font), point_size)
                    left, top, _, bottom = bounds
                    x0, _, x1, _ = face.getbbox(caption.text, stroke_width=2)
                    bounds = (left, top, left + x1 - x0 + 2, bottom)
                else:
                    bounds = (61, 8, 195, 54)
                    outline = (213, 5, 91, 255)
            _paint(sprite, palette, bounds, caption.text, font, palette.index(outline), point_size,
                   transparent=name != "shinmitsu_gauge.png")
            output = BytesIO()
            sprite.save(output, format="PNG", bits=depth, optimize=True, transparency=alpha)
            if len(output.getbuffer()) <= caption.capacity:
                return output.getvalue()
    raise ValueError(f"English Character Hangout sprite exceeds its slot for {name}.")


HANGOUT_RENDERERS = {
    name: partial(_localize, name, caption)
    for name, caption in (_TITLES | _SHORTCUTS | _GAUGE).items()
}
