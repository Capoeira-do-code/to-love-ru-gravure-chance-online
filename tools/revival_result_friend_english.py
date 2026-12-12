"""Translate the Friend Points and Affinity result caption sprites."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from functools import partial
from pathlib import Path


_POINT_OUTLINE = (70, 57, 144, 255)
_NAME_OUTLINE = (60, 40, 135, 255)
_NAME_SIZE = (256, 64)


@dataclass(frozen=True)
class _Caption:
    digest: str
    capacity: int
    size: tuple[int, int]
    ink: tuple[int, int, int, int]
    label: str
    outline: tuple[int, int, int, int] = _POINT_OUTLINE
    right: int | None = None


# Native layouts display the full UV. Keep each visible left edge. The names
# can use more of the UV within the name plate in CYClosenessPanel layout 0x9c.
_CAPTIONS = {
    "cardname_moji.png": _Caption(
        "09f0bc990cc1eaa55668d2cbd2467d36bd7830037fa1e272d9f547d2b1752491",
        2_048, (128, 64), (19, 18, 110, 48), "Card",
    ),
    "friend_point.png": _Caption(
        "2b44b8fa97eb746c2033380b5899b1dc180b2791eeb92c893d9c8841ca895547",
        3_200, (512, 64), (128, 13, 384, 50), "Friend Points",
    ),
    "syoyuu_point.png": _Caption(
        "1f46728e5855897ee500926a5d9f0e83ed84f5be2d9951b443dfd723f225875f",
        3_840, (512, 64), (95, 13, 417, 50), "Owned Friend Points",
    ),
    "get_shinmitsudo.png": _Caption(
        "5fd3097799c16b447dfbaacfff2205d440b9a61bc39eac86d958d338c195d1ab",
        2_560, (256, 64), (56, 16, 200, 48), "Affinity Earned", right=236,
    ),
    "total_shinmitsudo.png": _Caption(
        "a2e8270cf40c2e0e49cec5387341a362f8808120ae6eb9740ed96c30f277e7d2",
        2_432, (256, 64), (56, 15, 200, 48), "Total Affinity", right=236,
    ),
    "next_bounus.png": _Caption(
        "29f4bae18fca1e118d0064b945176d1e1e2a05dc1c612e3f22271bb4ad2cff04",
        4_224, (512, 32), (1, 0, 298, 32), "Next Level In", (66, 64, 97, 255),
    ),
    "chara_name01.png": _Caption(
        "252cdb17f4f93004ff807a56f2aed9c18b1b9802b97794b49e52fb270c8723ea",
        1_664, _NAME_SIZE, (0, 14, 76, 51), "Lala", _NAME_OUTLINE, 220,
    ),
    "chara_name02.png": _Caption(
        "651e7152fe9a6a50f19beb87d83dfea01c58a80a89a0004f4c5848757412af51",
        1_664, _NAME_SIZE, (0, 14, 78, 51), "Momo", _NAME_OUTLINE, 220,
    ),
    "chara_name03.png": _Caption(
        "56064e26edc05cfd17babd6a5032d2b863cd4893c8491267fa303b1375351dda",
        1_792, _NAME_SIZE, (0, 12, 78, 52), "Nana", _NAME_OUTLINE, 220,
    ),
    "chara_name04.png": _Caption(
        "b048cde23fab28d0d22609dd07eea353f0c3506d0af9936bf5cd2c1fa942b1db",
        3_456, _NAME_SIZE, (0, 12, 154, 53), "Golden Darkness", _NAME_OUTLINE, 220,
    ),
    "chara_name05.png": _Caption(
        "18a847db13bac047cbf41ab503e96aac11a2bca5d8ca15cbcda43e59b9df8df0",
        2_304, _NAME_SIZE, (0, 13, 76, 52), "Mea", _NAME_OUTLINE, 220,
    ),
    "chara_name06.png": _Caption(
        "4ddb90f93c1ae43aa244ec8cba9642352667d8e937dd2299a6a8464ddf66067e",
        2_432, _NAME_SIZE, (0, 12, 79, 53), "Haruna", _NAME_OUTLINE, 220,
    ),
    "chara_name07.png": _Caption(
        "36216631cc97dd1cbad0939f3bf16400c5e7c666287f05916aa1fa19d3f32f6b",
        3_328, _NAME_SIZE, (0, 12, 154, 53), "Yui Kotegawa", _NAME_OUTLINE, 220,
    ),
    "chara_name08.png": _Caption(
        "47b6a15bd4e02b244ebc18b437a669de4c3eef63a0dee57336fed84b9d1c8bee",
        2_432, _NAME_SIZE, (0, 12, 80, 53), "Mikan", _NAME_OUTLINE, 220,
    ),
}


def _name_swatch_palette(
    palette: list[tuple[int, int, int, int]], clear: int, outline: int,
) -> list[tuple[int, int, int, int]]:
    # A few original color indices keep the narrow name slots below their
    # limits. Keep a mixed fill and a translucent outline for antialiasing.
    swatches = {clear, outline, palette.index((255, 255, 255, 255))}
    for target in ((60, 40, 135, 128), (158, 148, 195, 255)):
        swatches.add(min(range(len(palette)), key=lambda index: sum(
            (actual - desired) ** 2 for actual, desired in zip(palette[index], target, strict=True)
        )))
    return [color if index in swatches else palette[clear] for index, color in enumerate(palette)]


def _localize_result_caption(name: str, png: bytes, font_path: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    from revival_home_ui_english import _paint

    caption = _CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != caption.digest:
        raise ValueError(f"The stock result caption does not match for {name!r}.")
    with Image.open(io.BytesIO(png)) as sprite:
        if (
            sprite.format != "PNG"
            or sprite.mode != "P"
            or sprite.size != caption.size
            or "transparency" not in sprite.info
            or sprite.convert("RGBA").getbbox() != caption.ink
        ):
            raise ValueError(f"Unexpected geometry for the stock result caption {name!r}.")

        palette_image = Image.new("P", (256, 1))
        palette_image.putpalette(sprite.getpalette())
        palette_image.putdata(range(256))
        palette_image.info["transparency"] = sprite.info["transparency"]
        palette = list(palette_image.convert("RGBA").get_flattened_data())
        outline = palette.index(caption.outline)
        clear = palette.index((0, 0, 0, 0))
        if caption.outline == _NAME_OUTLINE:
            palette = _name_swatch_palette(palette, clear, outline)
        left, top, source_right, bottom = caption.ink
        right = source_right if caption.right is None else caption.right
        metrics = ImageDraw.Draw(Image.new("L", (1, 1)))
        for point_size in range(bottom - top, 10, -1):
            face = ImageFont.truetype(str(font_path), point_size)
            x0, y0, x1, y1 = metrics.textbbox((0, 0), caption.label, font=face, stroke_width=2)
            width = x1 - x0 + 2
            if width <= right - left and y1 - y0 <= bottom - top:
                break
        else:
            raise ValueError(f"The English result caption does not fit for {name!r}.")

        sprite.paste(clear, caption.ink)
        _paint(sprite, palette, (left, top, left + width, bottom), caption.label, font_path,
               outline, point_size, transparent=True)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > caption.capacity:
        raise ValueError(f"The English result caption exceeds the stock archive slot for {name!r}.")
    return output.getvalue()


RESULT_FRIEND_RENDERERS = {
    "cyresult_data.lzs": {name: partial(_localize_result_caption, name) for name in _CAPTIONS},
}
