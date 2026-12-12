"""Remove the Japanese reading above the existing Precious Time wordmark."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage


_MEMBER = "precious_logo.png"
_SOURCE_SHA256 = "b96e65f33d9314c4a93a294ca37c8d9777ba676c1553440f074e3ee73f64b627"
_SPRITE_SIZE = (1024, 256)
_CAPACITY = 49_536
_CUTOUT_AREA = (150, 0, 710, 137)
_INK_INDICES = frozenset((1, 31, 220))
_SUBTITLE_SEED = (215, 48)
_WORDMARK_SEEDS = ((85, 32), (700, 32))
_MAX_RADIUS = 20


def _ink_component(ink: PillowImage, seed: tuple[int, int]) -> PillowImage:
    from PIL import ImageDraw

    if ink.getpixel(seed) != 255:
        raise ValueError("The Precious Time lettering anchor does not match the pinned sprite.")
    component = ink.copy()
    ImageDraw.floodfill(component, seed, 128)
    return component.point([255 if index == 128 else 0 for index in range(256)])


def _distance_to(component: PillowImage) -> bytearray:
    """Measure pixel distance in the small area shared by the lettering."""
    from PIL import ImageFilter

    reached = component.crop(_CUTOUT_AREA)
    unreached = _MAX_RADIUS + 1
    distances = bytearray(0 if pixel else unreached for pixel in reached.tobytes())
    for radius in range(1, unreached):
        reached = reached.filter(ImageFilter.MaxFilter(3))
        for index, pixel in enumerate(reached.tobytes()):
            if pixel and distances[index] == unreached:
                distances[index] = radius
    return distances


def localize_precious_logo(png: bytes, _font: Path) -> bytes:
    """Clear the redundant reading while keeping the original English lettering."""
    from PIL import Image, ImageChops

    if sha256(png).hexdigest() != _SOURCE_SHA256:
        raise ValueError("The Precious Time logo does not match the pinned source.")
    with Image.open(BytesIO(png)) as sprite:
        palette = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != _SPRITE_SIZE
            or palette is None or len(palette) != 768
            or not isinstance(alpha, bytes) or len(alpha) != 256 or alpha[0] != 0
        ):
            raise ValueError("Unexpected geometry or palette for the Precious Time logo.")

        ink = Image.frombytes(
            "L", sprite.size, bytes(255 if pixel in _INK_INDICES else 0 for pixel in sprite.tobytes()),
        )
        subtitle = _ink_component(ink, _SUBTITLE_SEED)
        first, second = (_ink_component(ink, seed) for seed in _WORDMARK_SEEDS)
        wordmark = ImageChops.lighter(first, second)
        if subtitle.getbbox() != (189, 20, 660, 93) or subtitle.tobytes().count(255) != 23_875:
            raise ValueError("The Japanese reading does not match the verified logo.")
        if wordmark.getbbox() != (16, 32, 818, 228) or wordmark.tobytes().count(255) != 32_287:
            raise ValueError("The English lettering does not match the verified logo.")

        # The pastel outline joins the two inscriptions. Clear its Japanese
        # side with a reserve around the English stroke and keep all other art.
        region = sprite.crop(_CUTOUT_AREA)
        pixels = bytes(
            0 if to_subtitle == 0 or (
                to_subtitle <= _MAX_RADIUS and to_wordmark > 8 and to_subtitle - 6 < to_wordmark
            ) else pixel
            for pixel, to_subtitle, to_wordmark in zip(
                region.tobytes(), _distance_to(subtitle), _distance_to(wordmark), strict=True,
            )
        )
        sprite.paste(Image.frombytes("P", region.size, pixels), _CUTOUT_AREA)
        buffer = BytesIO()
        sprite.save(buffer, "PNG", bits=8, optimize=True)
    if len(buffer.getbuffer()) > _CAPACITY:
        raise ValueError("The English Precious Time logo exceeds its original archive slot.")
    return buffer.getvalue()


PRECIOUS_LOGO_RENDERERS = {_MEMBER: localize_precious_logo}
