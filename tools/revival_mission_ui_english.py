"""Localize the two captions on the verified Home mission panel sprites."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from functools import partial
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from revival_home_ui_english import Bounds, Palette, _paint


@dataclass(frozen=True)
class _Caption:
    digest: str
    capacity: int
    bounds: Bounds
    label: str
    size: int
    stroke: tuple[int, int, int, int]
    translucent: bool = False


_CAPTIONS = {
    "mission_btn_rate.png": _Caption(
        "b93a2f80bcdb9002b94259f9caa7c6c00558d8e9375b2b244df06aa18aeb68d5",
        10_624, (25, 93, 232, 130), "Progress", 37, (60, 40, 135, 255), True,
    ),
    "mission_btn_clear.png": _Caption(
        "5fa57479bd700e24b77a5cff01a3871fa8bbe32a8f5f717a5e1d0595d75cbec3",
        12_288, (31, 143, 224, 177), "Claim Reward", 29, (70, 57, 144, 255),
    ),
}


def _background_indices(palette: Palette, *, translucent: bool) -> set[int]:
    if translucent:
        # The stock progress plate is a transparent overlay with pink highlights.
        return {i for i, (r, g, b, a) in enumerate(palette)
                if a <= 92 and r >= 212 and 100 <= g <= 248 and b >= 237}
    # Claim uses a solid, vertically graded mint background.
    return {i for i, (r, g, b, a) in enumerate(palette)
            if a == 255 and 120 <= r <= 170 and g >= 210 and b < 232}


def _localize_mission_caption(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image

    caption = _CAPTIONS[name]
    if sha256(png).hexdigest() != caption.digest:
        raise ValueError(f"The stock Mission sprite differs for {name!r}.")
    with Image.open(BytesIO(png)) as original:
        rgb = original.getpalette()
        alpha = original.info.get("transparency")
        if (original.format != "PNG" or original.mode != "P" or original.size != (256, 256)
                or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256):
            raise ValueError(f"The stock Mission sprite format differs for {name!r}.")
        palette = [(*rgb[3 * i:3 * i + 3], opacity) for i, opacity in enumerate(alpha)]
        background = _background_indices(palette, translucent=caption.translucent)
        sprite = original.copy()
        left, top, right, bottom = caption.bounds
        for y in range(top, bottom):
            row = [original.getpixel((x, y)) for x in range(left, right)]
            samples = [x for x, index in enumerate(row) if index in background]
            if not samples:
                raise ValueError(f"Missing Mission caption background at row {y} in {name!r}.")
            scanline_background = Counter(row[x] for x in samples).most_common(1)[0][0]
            for x, index in enumerate(row):
                if index in background:
                    continue
                # The translucent highlight tapers near the middle of the
                # progress badge. Interpolate nearby exposed colors there.
                replacement = scanline_background
                if caption.translucent:
                    sample = bisect_left(samples, x)
                    lo = samples[max(0, sample - 1)]
                    hi = samples[min(sample, len(samples) - 1)]
                    if lo == hi:
                        replacement = row[lo]
                    else:
                        weight = (x - lo) / (hi - lo)
                        desired = tuple(a + weight * (b - a) for a, b in zip(palette[row[lo]], palette[row[hi]], strict=True))
                        replacement = min(sorted(background), key=lambda i: sum(
                            (actual - target) ** 2 for actual, target in zip(palette[i], desired, strict=True)
                        ))
                sprite.putpixel((left + x, y), replacement)
        _paint(sprite, palette, caption.bounds, caption.label, font, palette.index(caption.stroke),
               caption.size, transparent=caption.translucent)
        output = BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
    if len(output.getbuffer()) > caption.capacity:
        raise ValueError(f"The English Mission sprite exceeds its original archive slot for {name!r}.")
    return output.getvalue()


MISSION_UI_RENDERERS = {name: partial(_localize_mission_caption, name) for name in _CAPTIONS}