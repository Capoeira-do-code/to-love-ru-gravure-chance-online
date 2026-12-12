"""Translate the textures sampled by the native card upgrade animation."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage


_RESULT_MEMBER = "kyoukaensyutu_moji.png"
_START_MEMBER = "kyoukastart_moji.png"
_RESULT_SHA256 = "1d4472b680bba4aa58a3364d93c14489335be188901a171f27a6bb973f297787"
_START_SHA256 = "3eff40a8a0bfa7c33d3a1031f518339202954283ff357ccb85ac7f973e0f0e3e"
_START_BOUNDS = (80, 84, 434, 173)


@dataclass(frozen=True)
class _Lettering:
    text: str
    border: int
    highlight: int
    gradient: tuple[int, ...]
    glow: tuple[int, ...] = ()


# gousei_anm.bum samples these three separate atlas regions. The ordinary
# result's mesh ends at y=153.875, slightly above the original alpha extent.
_RESULT_LABELS = (
    ((4, 4, 316, 155), (4, 4, 316, 153), _Lettering("Success", 7, 255, (255, 226, 97))),
    ((5, 163, 619, 422), (5, 163, 619, 422),
     _Lettering("Great Success", 1, 245, (245, 218, 160), (132, 130, 137))),
    ((0, 433, 728, 761), (0, 433, 728, 761),
     _Lettering("Super Success", 2, 255, (194, 236, 79), (177, 179, 181))),
)
_START_LABEL = _Lettering("Upgrading", 0, 239, (239, 152, 124))


def _paint(
    atlas: PillowImage,
    bounds: tuple[int, int, int, int],
    style: _Lettering,
    font_path: Path,
) -> None:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    region = atlas.crop(bounds)
    width, height = region.size
    face = ImageFont.truetype(str(font_path), 160)
    left, top, right, bottom = face.getbbox(style.text)
    glyphs = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(glyphs).text((-left, -top), style.text, fill=255, font=face)
    glyphs = glyphs.crop(glyphs.getbbox())

    stroke = max(3, round(height / 22))
    glow = min(18, height // 15) if style.glow else 0
    margin = stroke + 2 * glow + 3
    # A slightly taller word matches the proportions of the animated panels.
    ratio = min((width - 2 * margin) / glyphs.width, (height - 2 * margin) / (glyphs.height * 1.45))
    glyphs = glyphs.resize(
        (round(glyphs.width * ratio), round(glyphs.height * ratio * 1.45)),
        Image.Resampling.LANCZOS,
    )
    glyph_top = (height - glyphs.height) // 2
    mask = Image.new("L", region.size)
    mask.paste(glyphs, ((width - glyphs.width) // 2, glyph_top))
    outer = mask.filter(ImageFilter.MaxFilter(2 * stroke + 1))
    inner = mask.filter(ImageFilter.MaxFilter(2 * (stroke // 2) + 1))

    def opaque_mask(layer: PillowImage, threshold: int) -> PillowImage:
        return layer.point([0] * threshold + [255] * (256 - threshold))

    if style.glow:
        halo = outer.filter(ImageFilter.GaussianBlur(glow))
        for threshold, index in zip((20, 50, 100), style.glow, strict=True):
            region.paste(index, (0, 0, width, height), opaque_mask(halo, threshold))
    region.paste(style.border, (0, 0, width, height), opaque_mask(outer, 110))
    region.paste(style.highlight, (0, 0, width, height), opaque_mask(inner, 120))

    rgb_table = atlas.getpalette()
    stock_palette = list(zip(rgb_table[::3], rgb_table[1::3], rgb_table[2::3], strict=True))
    solid = [i for i, alpha in enumerate(atlas.info["transparency"]) if alpha == 255]
    rgb_stops = [stock_palette[i] for i in style.gradient]
    row_indices = bytearray()
    for y in range(height):
        position = min(1, max(0, (y - glyph_top) / max(1, glyphs.height - 1))) * (len(rgb_stops) - 1)
        previous = min(int(position), len(rgb_stops) - 2)
        fraction = position - previous
        rgb = tuple(a + fraction * (b - a) for a, b in zip(rgb_stops[previous], rgb_stops[previous + 1], strict=True))
        color = min(solid, key=lambda index: sum(
            (actual - desired) ** 2 for actual, desired in zip(stock_palette[index], rgb, strict=True)
        ))
        row_indices.extend(bytes((color,)) * width)
    gradient = Image.frombytes("P", region.size, bytes(row_indices))
    region.paste(gradient, (0, 0), opaque_mask(mask, 128))
    atlas.paste(region, bounds)


def _verify(atlas: PillowImage, size: tuple[int, int]) -> None:
    if (
        atlas.format != "PNG" or atlas.mode != "P" or atlas.size != size
        or len(atlas.getpalette()) != 768
        or not isinstance(atlas.info.get("transparency"), bytes)
        or len(atlas.info["transparency"]) != 256
    ):
        raise ValueError("Unexpected palette or geometry for the native upgrade animation.")


def localize_upgrade_result(png: bytes, font: Path) -> bytes:
    """Replace the three result captions without moving their animation meshes."""
    from PIL import Image

    if sha256(png).hexdigest() != _RESULT_SHA256:
        raise ValueError("The upgrade animation result texture does not match the pinned source.")
    with Image.open(BytesIO(png)) as atlas:
        _verify(atlas, (1024, 1024))
        if atlas.info["transparency"][0] != 0:
            raise ValueError("The upgrade animation transparent index did not match.")
        for original_ink, paint_bounds, style in _RESULT_LABELS:
            atlas.paste(0, original_ink)
            _paint(atlas, paint_bounds, style, font)
        output = BytesIO()
        atlas.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > 92_288:
        raise ValueError("The upgrade result texture exceeds its original archive slot.")
    return output.getvalue()


def localize_upgrade_start(png: bytes, font: Path) -> bytes:
    """Replace the upgrade start text on its existing translucent banner."""
    from PIL import Image

    if sha256(png).hexdigest() != _START_SHA256:
        raise ValueError("The upgrade animation start texture does not match the pinned source.")
    with Image.open(BytesIO(png)) as atlas:
        _verify(atlas, (512, 256))
        left, top, right, bottom = _START_BOUNDS
        # The banner is identical by column throughout its interior. Use the
        # stock unlettered row so its alpha fade and rails stay exact.
        plate = atlas.crop((left, 80, right, 81))
        atlas.paste(plate.resize((right - left, bottom - top), Image.Resampling.NEAREST), _START_BOUNDS)
        _paint(atlas, _START_BOUNDS, _START_LABEL, font)
        output = BytesIO()
        atlas.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > 13_056:
        raise ValueError("The upgrade start texture exceeds its original archive slot.")
    return output.getvalue()


UPGRADE_ANIMATION_RENDERERS = {
    _RESULT_MEMBER: localize_upgrade_result,
    _START_MEMBER: localize_upgrade_start,
}
