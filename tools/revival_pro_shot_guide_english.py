"""Translate the illustrated Pro Shot tutorial without replacing its sample photos."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage


PRO_SHOT_GUIDE_ARCHIVE = "tutorial/cktutorial_data.lzs"
PRO_SHOT_GUIDE_SOURCE_SHA256 = "232c93ab94b9a187ced526bcac14d1403e450befe6d330f5af303fab2a716708"
_SPRITE_NAME = "gs_tutorial_ita.png"
_SPRITE_SHA256 = "76a7a28eebd330681ad50df95689ee0394a5864eea634770454b32cfa90d9e5b"
_SPRITE_SIZE = (940, 820)
_SPRITE_CAPACITY = 184_192
_PLATE_FILL = 254
_PLATE_EDGE = 201


@dataclass(frozen=True)
class _Caption:
    bounds: tuple[int, int, int, int]
    text: str
    point_size: int
    ink: int


# Follow the original five blocks so the plate stays away from the clear
# middle of the collage. The three lower blocks form one connected callout.
_CAPTIONS = (
    _Caption((6, 3, 760, 147), "Pro Shot", 88, 16),
    _Caption((32, 145, 940, 232), "More freedom over camera angle and distance.", 38, 6),
    _Caption((389, 550, 918, 647), "Raises the level cap", 43, 20),
    _Caption((11, 631, 794, 728), "and increases the number of", 44, 20),
    _Caption((472, 719, 940, 820), "expanded skill slots.", 42, 20),
)


def _plate_mask() -> PillowImage:
    from PIL import Image, ImageDraw

    mask = Image.new("L", _SPRITE_SIZE)
    draw = ImageDraw.Draw(mask)
    for caption in _CAPTIONS:
        left, top, right, bottom = caption.bounds
        draw.rounded_rectangle((left, top, right - 1, bottom - 1), radius=10, fill=255)
    return mask


def _draw_caption(
    sprite: PillowImage, caption: _Caption, font_path: Path, palette: list[tuple[int, int, int]],
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    left, top, right, bottom = caption.bounds
    mask = Image.new("L", (right - left, bottom - top))
    draw = ImageDraw.Draw(mask)
    for size in range(caption.point_size, 20, -1):
        face = ImageFont.truetype(str(font_path), size)
        x0, y0, x1, y1 = draw.textbbox((0, 0), caption.text, font=face)
        if x1 - x0 <= mask.width - 22 and y1 - y0 <= mask.height - 14:
            break
    else:
        raise ValueError(f"The Pro Shot caption does not fit the source panel: {caption.text!r}.")
    draw.text(
        ((mask.width - x1 - x0) // 2, (mask.height - y1 - y0) // 2),
        caption.text, fill=255, font=face,
    )

    # Use the original RGB and alpha entries when antialiasing the new text.
    opaque = [index for index, alpha in enumerate(sprite.info["transparency"]) if alpha == 255]
    for threshold, coverage in ((24, 62), (95, 128), (162, 192), (227, 255)):
        rgb = tuple(
            (ink * coverage + background * (255 - coverage)) / 255
            for ink, background in zip(palette[caption.ink], palette[_PLATE_FILL], strict=True)
        )
        color = min(opaque, key=lambda index: sum(
            (actual - desired) ** 2 for actual, desired in zip(palette[index], rgb, strict=True)
        ))
        sprite.paste(color, caption.bounds, mask.point([0] * threshold + [255] * (256 - threshold)))


def localize_pro_shot_guide(png: bytes, font: Path) -> bytes:
    """Render the English callouts inside the original illustration geometry."""
    from PIL import Image, ImageFilter

    if sha256(png).hexdigest() != _SPRITE_SHA256:
        raise ValueError("The Pro Shot illustration does not match the pinned source.")
    with Image.open(BytesIO(png)) as sprite:
        if sprite.format != "PNG" or sprite.mode != "P" or sprite.size != _SPRITE_SIZE:
            raise ValueError("Unexpected Pro Shot illustration format or geometry.")
        rgb_table = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if len(rgb_table) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256:
            raise ValueError("Unexpected Pro Shot illustration palette.")
        if alpha[_PLATE_FILL] != 255 or alpha[_PLATE_EDGE] != 255:
            raise ValueError("The Pro Shot illustration plates require opaque palette entries.")
        palette = list(zip(rgb_table[::3], rgb_table[1::3], rgb_table[2::3], strict=True))

        plates = _plate_mask()
        sprite.paste(_PLATE_EDGE, (0, 0, *sprite.size), plates)
        sprite.paste(_PLATE_FILL, (0, 0, *sprite.size), plates.filter(ImageFilter.MinFilter(5)))
        for caption in _CAPTIONS:
            _draw_caption(sprite, caption, font, palette)
        output = BytesIO()
        sprite.save(output, "PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > _SPRITE_CAPACITY:
        raise ValueError("The English Pro Shot illustration exceeds its original archive slot.")
    return output.getvalue()


PRO_SHOT_GUIDE_RENDERERS = {_SPRITE_NAME: localize_pro_shot_guide}
