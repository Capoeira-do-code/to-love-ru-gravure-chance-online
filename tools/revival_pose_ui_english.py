"""English badges for the original pose thumbnails in the pinned menu archives."""

from __future__ import annotations

from functools import lru_cache, partial
import io
from pathlib import Path


_STANDING = (*range(1, 8), *range(28, 47), *range(48, 52))
_SITTING = (8, 9, *range(11, 24))
_LYING = (10, *range(24, 28), 47)
_CHARACTERS = ("Lala", "Momo", "Nana", "Yami", "Mea", "Haruna", "Yui", "Mikan")
_ART_NUMBERS = {4002: 6, 4006: 2}

_LABELS = {
    pose_id: (f"{label} {number}", "")
    for label, poses in (
        ("Standing", _STANDING), ("Sitting", _SITTING), ("Lying", _LYING),
        ("One Chance", range(52, 79)),
    )
    for number, pose_id in enumerate(poses, 1)
}
for group, name in enumerate(_CHARACTERS, 1):
    for number in range(1, 7):
        # Keep the numbering shown on the stock thumbnails, including Yami 2 and 6.
        pose_id = group * 1000 + number
        _LABELS[pose_id] = (f"{name} {_ART_NUMBERS.get(pose_id, number)}", "Precious")

POSE_CATALOG_NAMES = {str(pose_id): label for pose_id, (label, _) in sorted(_LABELS.items())}


_BADGE = (6, 67, 90, 86)
_FILL = (156, 25, 94)
_WHITE = (255, 255, 255)


@lru_cache(maxsize=16)
def _badge_font(path: Path, size: int):
    from PIL import ImageFont

    return ImageFont.truetype(str(path), size)


def _draw_label(mask, caption: str, font: Path, point_size: int, center_y: int) -> None:
    from PIL import ImageDraw

    canvas = ImageDraw.Draw(mask)
    for size in range(point_size, 8, -1):
        face = _badge_font(font, size)
        x0, y0, x1, y1 = canvas.textbbox((0, 0), caption, font=face)
        width, height = x1 - x0, y1 - y0
        if width <= mask.width - 6:
            canvas.text(((mask.width - width) // 2 - x0, center_y - height // 2 - y0),
                        caption, font=face, fill=255)
            return
    raise ValueError(f"English pose label exceeds its thumbnail badge: {caption!r}")


@lru_cache(maxsize=126)
def _localize_pose(pose_id: int, png: bytes, font: Path) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(png)) as source:
        palette = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != (96, 96)
            or palette is None or len(palette) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError(f"Unexpected indexed thumbnail format for pose {pose_id}")
        colors = tuple(zip(palette[::3], palette[1::3], palette[2::3], alpha, strict=True))
        opaque = [(index, (red, green, blue)) for index, (red, green, blue, a) in enumerate(colors) if a == 255]
        left, top, right, bottom = _BADGE
        mask = Image.new("L", (right - left, bottom - top))
        label, group = _LABELS[pose_id]
        if group:
            _draw_label(mask, group, font, 9, 5)
            _draw_label(mask, label, font, 12, 13)
        else:
            _draw_label(mask, label, font, 14, 9)
        shades = []
        for coverage in range(0, 256, 51):
            desired = tuple((start * (255 - coverage) + end * coverage + 127) // 255
                            for start, end in zip(_FILL, _WHITE, strict=True))
            nearest = min(opaque, key=lambda entry: sum(
                (channel - target) ** 2 for channel, target in zip(entry[1], desired, strict=True)
            ))
            shades.append(nearest[0])
        output = source.copy()
        for position, brightness in enumerate(mask.tobytes()):
            x, y = left + position % mask.width, top + position // mask.width
            if alpha[source.getpixel((x, y))] == 255:
                output.putpixel((x, y), shades[(brightness + 25) // 51])
        buffer = io.BytesIO()
        output.save(buffer, format="PNG", bits=8, optimize=True, transparency=alpha)
        return buffer.getvalue()


# The three pinned input archives have byte-identical thumbnails. The raw-menu
# rewriter verifies their per-record boundaries and keeps all untouched data.
POSE_UI_RENDERERS = {f"situ_po_{pose_id:03}.png": partial(_localize_pose, pose_id) for pose_id in _LABELS}
