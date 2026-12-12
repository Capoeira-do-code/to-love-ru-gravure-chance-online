"""Render verified English captions for the native Contest menu."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
import hashlib
import io
from pathlib import Path


CONTEST_ARCHIVE = "contest_data.lzs"
CONTEST_SOURCE_SHA256 = "c05ed7981b9667b384ee87911c795a19d4c8927c67d484e7a4156f5bc838d410"


@dataclass(frozen=True, slots=True)
class Button:
    sha256: str
    capacity: int
    label: str
    bounds: tuple[int, int, int, int]


_BUTTONS = {
    "btn_detail.png": Button(
        "058dbbdcd7590fe9321ccb39d623387bf0b2d57112be8acba1b5dc9ff9c760be",
        2_944, "Details", (23, 20, 84, 52),
    ),
    "btn_entry.png": Button(
        "40846077e0cf8251d7916bf088e29f59a5a092bdbe95b209670bbfae0e3303f6",
        4_096, "Entry", (20, 28, 240, 78),
    ),
    "btn_housyu.png": Button(
        "3795f9527f4bb7e96490693d2403b2c6119e642a1058192ab3f769c8be30ba90",
        2_816, "Rewards", (23, 19, 84, 52),
    ),
    "btn_ranking.png": Button(
        "af59887794109521aabae9c09cea84529746d5236e517f4a1535aee9191ae9c7",
        4_224, "Ranking", (20, 28, 240, 78),
    ),
    "btn_rireki.png": Button(
        "4e089bcfcfd135f96039c88b60489ce4b04f12b94adfd732f128d7ea5e0e9d80",
        3_584, "History", (71, 29, 189, 76),
    ),
    "btn_cardout.png": Button(
        "3e90b0d538decce5f85f0e7bbe804885d89292d95a0d191d73fffab7cc7dc767",
        3_712, "Remove", (62, 30, 198, 74),
    ),
    "btn_cardset.png": Button(
        "812421b0c7d7e904d465cefdb47cec0daf3b724d214c7c9c29ee84a52835bfa8",
        4_352, "Set Card", (24, 29, 236, 77),
    ),
}


@dataclass(frozen=True, slots=True)
class Title:
    sha256: str
    capacity: int
    label: str
    source_ink: tuple[int, int, int, int]
    point_size: int = 47


_TITLES = {
    "title_contest.png": Title(
        "3b8e3100f9c61151009fcf98b7eb71b2033836eb826bc50ab3b391723eac09df",
        3_840, "Contest", (7, 8, 242, 59),
    ),
    "title_entry.png": Title(
        "862f9dfe047cf0be7813db500e86c955b230e4f2df680380dcaa84b590056e64",
        3_328, "Entry", (4, 8, 243, 59),
    ),
    "title_ranking.png": Title(
        "40739f3dc8826cc1d7f1d9415c3c9f94a79c6f9a66fd399140334ff0f5cdea2f",
        3_968, "Ranking", (5, 6, 246, 60),
    ),
    "title_rireki.png": Title(
        "b1b561d8688d18004f987a369dd2f142fde761c371a2f846a6a24ea575b21e25",
        2_816, "History", (2, 7, 102, 60), point_size=42,
    ),
}
_TITLE_TEXT_RIGHT = 250
_TITLE_OUTLINE = (106, 76, 175, 255)


@dataclass(frozen=True, slots=True)
class VotingCaption:
    sha256: str
    capacity: int
    size: tuple[int, int]
    bounds: tuple[int, int, int, int]
    label: str
    point_size: int
    fill: str
    outline: str
    stroke: int
    outer_outline: str | None = None
    centered: bool = True


# Contest layout 0x57 samples these full textures at half scale. VoteBtnL
# and VoteBtnR share the same button and the energy caption stays left aligned.
_VOTING_CAPTIONS = {
    "btn_contest_skip.png": VotingCaption(
        "dc0f1ae45e589b7c445d1927992ced96a5f5ed4ad4d709efc1a7967c6f1a13a5",
        6_144, (150, 150), (17, 59, 134, 93), "Skip", 33, "#fbd16f", "#1b0f20", 3,
    ),
    "btn_vote.png": VotingCaption(
        "b5c665e2ba0839bf0c691d134a9bab06dcfdbb29773584cf4b24ecbfc085ef8f",
        4_096, (280, 100), (90, 28, 190, 72), "Vote", 42, "#470000", "#ffff80", 2,
    ),
    "contest_vs.png": VotingCaption(
        "63e0d6a6f156b304daceef19c969c4964e913c2c015c964c6eca20eea39c1472",
        8_704, (620, 45), (3, 2, 617, 44), "Vote for your favorite card!", 38,
        "#fba51b", "#4b0900", 3, outer_outline="#fbd16f",
    ),
    "title_voteene.png": VotingCaption(
        "8bf6316c566d978ae687ccba67b2cae1ea5d63111bb1352701d8db0cbaa710ee",
        3_328, (460, 43), (2, 2, 244, 40), "Vote Energy", 35, "#fbd16f", "#3e002a", 3,
        centered=False,
    ),
}

# Only these two fragments of the Skip shadow fall outside the central band.
# The two arrow heads touch the adjacent rows and retain their original pixels.
_VOTING_BUTTON_BANDS = {
    "btn_contest_skip.png": ((124, 58, 128, 59), (60, 93, 64, 94)),
    "btn_vote.png": (),
}


def _paint_voting_caption(sprite, palette, caption: VotingCaption, font: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    left, top, right, bottom = caption.bounds
    plate = sprite.crop(caption.bounds)
    ink = Image.new("RGBA", plate.size)
    draw = ImageDraw.Draw(ink)
    outer_stroke = caption.stroke + (2 if caption.outer_outline else 0)
    for size in range(caption.point_size, 17, -1):
        face = ImageFont.truetype(str(font), size)
        x0, y0, x1, y1 = draw.textbbox((0, 0), caption.label, font=face, stroke_width=outer_stroke)
        width, height = x1 - x0, y1 - y0
        if width <= right - left and height <= bottom - top:
            x = ((right - left - width) // 2 if caption.centered else 0) - x0
            y = (bottom - top - height) // 2 - y0
            if caption.outer_outline:
                draw.text((x, y), caption.label, font=face, fill=caption.fill,
                          stroke_width=outer_stroke, stroke_fill=caption.outer_outline)
            draw.text((x, y), caption.label, font=face, fill=caption.fill,
                      stroke_width=caption.stroke, stroke_fill=caption.outline)
            break
    else:
        raise ValueError(f"English voting caption does not fit for {caption.label!r}.")

    # Composite into the original index buffer and keep the palette and alpha
    # table. Keep fully opaque pixels opaque when blending the button lettering.
    composite = Image.alpha_composite(plate.convert("RGBA"), ink)
    opaque = [i for i, color in enumerate(palette) if color[3] == 255]
    translucent = [i for i, color in enumerate(palette) if color[3] < 255]
    closest = {}
    pixels = bytearray(plate.tobytes())
    for i, (alpha, target) in enumerate(zip(ink.getchannel("A").getdata(), composite.getdata(), strict=True)):
        if not alpha:
            continue
        if target not in closest:
            swatches = opaque if target[3] == 255 else translucent
            closest[target] = min(swatches, key=lambda index: sum(
                (wanted - actual) ** 2 for wanted, actual in zip(target, palette[index], strict=True)
            ))
        pixels[i] = closest[target]
    sprite.paste(Image.frombytes("P", plate.size, bytes(pixels)), (left, top))


def _localize_voting_caption(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image

    caption = _VOTING_CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != caption.sha256:
        raise ValueError(f"Unexpected stock Contest voting sprite {name!r}")
    with Image.open(io.BytesIO(png)) as sprite:
        rgb = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != caption.size
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError(f"Unexpected indexed Contest voting layout for {name!r}")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        if name in _VOTING_BUTTON_BANDS:
            # The caption obscures a horizontal gradient. Each band is
            # restored from an untouched pixel on the same original row.
            edge = caption.bounds[0] - 1
            for left, top, right, bottom in (caption.bounds, *_VOTING_BUTTON_BANDS[name]):
                for y in range(top, bottom):
                    index = sprite.getpixel((edge, y))
                    if palette[index][3] != 255:
                        raise ValueError(f"Unexpected Contest voting background for {name!r}")
                    sprite.paste(index, (left, y, right, y + 1))
        else:
            sprite.paste(alpha.index(0), caption.bounds)
        _paint_voting_caption(sprite, palette, caption, font)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
        if len(output.getbuffer()) > caption.capacity:
            raise ValueError(f"The English Contest voting caption exceeds the slot for {name!r}")
        return output.getvalue()


def _localize_button(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    button = _BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != button.sha256:
        raise ValueError(f"Unexpected stock Contest button {name!r}")
    output = _button_png(png, button.label, button.bounds, font)
    if len(output) > button.capacity:
        raise ValueError(f"The English Contest button exceeds its original archive slot for {name!r}")
    return output


def _localize_title(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    from revival_home_ui_english import _paint

    title = _TITLES[name]
    if hashlib.sha256(png).hexdigest() != title.sha256:
        raise ValueError(f"Unexpected stock Contest title {name!r}")
    with Image.open(io.BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != (1024, 64)
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
            or source.convert("RGBA").getbbox() != title.source_ink
        ):
            raise ValueError(f"Unexpected indexed Contest title layout for {name!r}")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        clear = alpha.index(0)
        outline = palette.index(_TITLE_OUTLINE)
        left, top, _, bottom = title.source_ink
        metrics = ImageDraw.Draw(Image.new("L", (1, 1)))
        for point_size in range(title.point_size, 32, -1):
            face = ImageFont.truetype(str(font), point_size)
            x0, y0, x1, y1 = metrics.textbbox((0, 0), title.label, font=face, stroke_width=2)
            right = left + x1 - x0 + 4
            if right > _TITLE_TEXT_RIGHT or y1 - y0 > bottom - top:
                continue
            sprite = source.copy()
            sprite.paste(clear, title.source_ink)
            _paint(sprite, palette, (left, top, right, bottom), title.label, font,
                   outline, point_size, transparent=True)
            output = io.BytesIO()
            sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
            if len(output.getbuffer()) <= title.capacity:
                return output.getvalue()
    raise ValueError(f"The English Contest title exceeds its original archive slot for {name!r}")


CONTEST_UI_RENDERERS = {
    CONTEST_ARCHIVE: {
        **{name: partial(_localize_button, name) for name in _BUTTONS},
        **{name: partial(_localize_title, name) for name in _TITLES},
        **{name: partial(_localize_voting_caption, name) for name in _VOTING_CAPTIONS},
    },
}
