"""Localize the quest tabs, helper badges, and team badges in their stock PNG slots."""

from __future__ import annotations

import hashlib
import io
from collections import Counter
from functools import partial
from pathlib import Path


# Stock UVs sample the complete 512x128 tab or 128x64 badge. Coordinates
# below are smaller rectangles over their existing lettering.
_MAIN_BOUNDS = (192, 38, 322, 91)
_EVENT_BOUNDS = (186, 38, 326, 91)
_CAPTIONS = {
    "quest_btn_main_00.png": (
        "f90c251b30e20691e10f79dbca5c5f33660c0cc82817fb5ebb81617a3985bce9",
        13_568, "Main", _MAIN_BOUNDS,
    ),
    "quest_btn_main_01.png": (
        "0c1d689175e3748245b427d6127988cd2ee0416ca7663702938ec09c2ee88153",
        12_800, "Main", _MAIN_BOUNDS,
    ),
    "quest_btn_event_00.png": (
        "34f8f5c95e57c1a7829b93b2c136871ae10054be6d9e37a849098a6c33e30cde",
        10_368, "Events", _EVENT_BOUNDS,
    ),
    "quest_btn_event_01.png": (
        "09a66afa852413bc9dc3d7805ca6cbb8500e106d0197f6ec3b8c434307d0ff37",
        9_984, "Events", _EVENT_BOUNDS,
    ),
    "leader_icon.png": (
        "6a1aefb7148725e16416e092f4eefcf9c63591820575e5538bd4e9c35a9c0698",
        2_432, "Leader", (24, 20, 106, 47),
    ),
    "friend.png": (
        "aaba3d9c90830e7418b59e02e93ba82ee22f1fa5982bc729454cf2fbfd310834",
        2_816, "Friend", (18, 15, 112, 42),
    ),
    "friend_icon.png": (
        "1cb12a9b77e1b5d402df37817fff6062cd5331db67f7b5efc883bcffe5c7f4f0",
        2_816, "Friend", (23, 20, 104, 46),
    ),
    "skill_icon.png": (
        "13c56fb0488e3a2a924e81c6c78cb43bfc677d79be3abd93677949b7f6503dc3",
        2_432, "Skill", (24, 17, 105, 48),
    ),
}
_EVENT_INK_SCAN = (145, 37, 368, 93)
_FALLBACK_BANNER_SHA256 = "38e8929820f7e427e6f3dbb02dfd75478818e8dd5edbfba2913d0b3c77a6e16e"
_FALLBACK_BANNER_LETTERING = (260, 96, 784, 166)
_NO_REVIVES_SHA256 = "8595b10fc11cfdee3082ac8be5773a04ff390b8c7cdc63a59a26e17042c8dd71"
_NO_REVIVES_INK = (77, 31, 333, 75)


def _localize_no_revives(png: bytes, font_path: Path) -> bytes:
    from PIL import Image
    from revival_home_ui_english import _paint

    if hashlib.sha256(png).hexdigest() != _NO_REVIVES_SHA256:
        raise ValueError("The stock no-revives badge does not match.")
    with Image.open(io.BytesIO(png)) as sprite:
        alpha = sprite.info.get("transparency")
        if sprite.mode != "P" or sprite.size != (370, 100) or not isinstance(alpha, bytes):
            raise ValueError("Unexpected no-revives badge format.")
        swatches = Image.new("P", (256, 1))
        swatches.putpalette(sprite.getpalette())
        swatches.putdata(range(256))
        swatches.info["transparency"] = alpha
        palette = list(swatches.convert("RGBA").get_flattened_data())
        # This part of the badge is a flat red plate. Its crossed icon is
        # immediately to the left and retains its original pixels.
        fill = sprite.getpixel((338, 48))
        if palette[fill] != (255, 0, 66, 166):
            raise ValueError("Unexpected no-revives badge backdrop.")
        sprite.paste(fill, _NO_REVIVES_INK)
        _paint(sprite, palette, _NO_REVIVES_INK, "No Revives", font_path,
               palette.index((126, 0, 18, 255)), 43, transparent=True)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    result = output.getvalue()
    if len(result) > 6_144:
        raise ValueError("The English no-revives badge exceeds the stock archive slot.")
    return result


def _localize_fallback_banner(png: bytes, _font_path: Path) -> bytes:
    """Keep the stock placeholder plate clear for the separate area title."""
    from PIL import Image

    if hashlib.sha256(png).hexdigest() != _FALLBACK_BANNER_SHA256:
        raise ValueError("The stock quest fallback banner does not match.")
    with Image.open(io.BytesIO(png)) as sprite:
        alpha = sprite.info.get("transparency")
        if sprite.mode != "P" or sprite.size != (1024, 256) or not isinstance(alpha, bytes) or len(alpha) != 256:
            raise ValueError("Unexpected quest fallback banner format.")
        sprite.paste(202, _FALLBACK_BANNER_LETTERING)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
    result = output.getvalue()
    if len(result) > 5_888:
        raise ValueError("The quest fallback banner exceeds its stock archive slot.")
    return result


def _restore_event_surface(png: bytes, *, selected: bool) -> bytes:
    """Remove the wider stock text without extending the neighboring wing tips."""
    from PIL import Image

    left, top, right, bottom = _EVENT_INK_SCAN
    with Image.open(io.BytesIO(png)) as sprite:
        palette = sprite.getpalette()
        colors = enumerate(zip(palette[::3], palette[1::3], palette[2::3], strict=True))
        gradient_indices = set()
        outline_indices = set()
        for index, (red, green, blue) in colors:
            # The dark outline palette is distinct from the pale gradient and
            # from the white and orange wing ornaments in these pinned sprites.
            if selected:
                gradient = red >= 249 and 210 <= green < 246 and blue < 114
                outline = red < 249 and 74 <= green < 161 and blue < 109
            else:
                gradient = red >= 249 and 122 <= green <= 177 and 197 <= blue <= 240
                outline = green < 122 and 138 < blue < 224
            if gradient:
                gradient_indices.add(index)
            if outline:
                outline_indices.add(index)

        source = sprite.tobytes()
        restored = bytearray(source)
        stride = sprite.width
        strokes = {}
        for y in range(top, bottom):
            row = stride * y
            ink = [x for x in range(left, right) if source[row + x] in outline_indices]
            if ink:
                strokes[y] = (ink[0], ink[-1] + 1)
        if not strokes:
            raise ValueError("The stock Events lettering is missing.")

        for y in range(min(strokes) - 1, max(strokes) + 2):
            adjacent = [strokes[row] for row in (y - 1, y, y + 1) if row in strokes]
            if not adjacent:
                continue
            start = min(first for first, _ in adjacent) - 2
            end = max(last for _, last in adjacent) + 2
            offset = stride * y
            backdrop = Counter(index for index in source[offset + left:offset + right]
                               if index in gradient_indices)
            if not (top <= y < bottom and left <= start < end <= right and backdrop):
                raise ValueError("Unexpected boundary around the stock Events lettering.")
            fill, _ = backdrop.most_common(1)[0]
            restored[offset + start:offset + end] = bytes((fill,)) * (end - start)
        sprite.frombytes(bytes(restored))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    return output.getvalue()


def localize_quest_ui_png(name: str, png: bytes, font_path: Path) -> bytes:
    """Render the English label onto one verified stock quest member."""
    from revival_menu_english import _button_png

    spec = _CAPTIONS.get(name)
    if spec is None or hashlib.sha256(png).hexdigest() != spec[0]:
        raise ValueError(f"The stock quest UI member does not match for {name!r}.")
    _, capacity, caption, bounds = spec
    if name.startswith("quest_btn_event_"):
        png = _restore_event_surface(png, selected=name.endswith("_01.png"))
    result = _button_png(png, caption, bounds, font_path)
    if len(result) > capacity:
        raise ValueError(f"The English quest UI caption exceeds the stock archive slot for {name!r}.")
    return result


QUEST_UI_RENDERERS = {
    "cyquest_data.lzs": {
        **{name: partial(localize_quest_ui_png, name) for name in _CAPTIONS},
        "quest_bnr_loading.png": _localize_fallback_banner,
        "quest_nocontinue_icon.png": _localize_no_revives,
    },
    "cyresult_data.lzs": {"skill_icon.png": partial(localize_quest_ui_png, "skill_icon.png")},
}
