"""Localize verified battle and team controls within their stock texture slots."""

from __future__ import annotations

import hashlib
import io
from functools import partial
from pathlib import Path


EXPANDED_SKILL_NAMES = {
    first_id + index: f"{name} {rank}"
    for first_id, name in (
        (3004001, "Red Damage Guard"),
        (3004004, "Blue Damage Guard"),
        (3004007, "Green Damage Guard"),
        (3004010, "Yellow Damage Guard"),
        (3004013, "Purple Damage Guard"),
        (3007001, "Bind Guard"),
        (3014001, "Skill Lock Guard"),
        (3015001, "Jammer Guard"),
    )
    for index, rank in enumerate(("N", "R", "S"))
}
EXPANDED_SKILL_DESCRIPTIONS = {
    3004001 + family * 3 + rank: f"Allies take {rank + 1}% less {color} damage."
    for family, color in enumerate(("red", "blue", "green", "yellow", "purple"))
    for rank in range(3)
} | {
    3015001 + rank: f"{chance}% chance to block orb jamming."
    for rank, chance in enumerate((10, 20, 50))
}

YUKATA_SKILL_FIELDS = {
    **{
        skill_id: {"description": "Remove binds from all allies."}
        for skill_id in range(129510000, 129610000, 10000)
    },
    230470001: {"name": "Misty Yukata Recovery"},
}

_BUTTONS = {
    "btn_back_menu.png": (
        "b42fbed69e3f125bfe4b8de6f666009f3b886bf369be705236d1205d01ada123",
        7_168, "Back to Menu", (69, 32, 443, 95),
    ),
}
_BUY_SMALL = "btn_buy_s.png"
_BUY_PINK = "btn_buy.png"
_PURCHASE_BUTTONS = {
    _BUY_SMALL: (
        "f1a3f41afa3dd85ea5152201fdf32dd4747a5d8c07db717db8b7d67f2d5f77c5",
        4_096, (30, 42, 226, 89), "#b87500",
    ),
    _BUY_PINK: (
        "fab061b1f257ac4ed877cd2e1ba293f0b7dcb58837e48ee3f59a4f93c13958e0",
        4_608, (158, 42, 354, 89), "#b42ac0",
    ),
}
_TURN_MEMBER = "turn_num.png"
_TURN_DIGEST = "3671dcd7a065d9e80a2584f2b549c5dd468be018067babd7439a20e6fa2a834d"
_TURN_CAPACITY = 20_352
_TURN_UV = (960, 0, 1024, 64)
_TURN_INK = (966, 30, 1018, 62)

_GUARD_MEMBER = "statuskouka_04.png"
_GUARD_DIGEST = "f8ab91a7e7cd5b790a2ee690301b18d16bf54531f9433f6c6e5d21f306ba4145"
_GUARD_CAPACITY = 2_688
_GUARD_LETTERS = (
    ("##.", "#.#", "#.#", "#.#", "##."),
    ("###", "#..", "##.", "#..", "###"),
    ("###", "#..", "##.", "#..", "#.."),
)


def _localize_button(name: str, png: bytes, font_path: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label, bounds = _BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"The stock battle or team button does not match for {name!r}.")
    rendered = _button_png(png, label, bounds, font_path)
    if len(rendered) > capacity:
        raise ValueError(f"The English label exceeds the stock archive slot for {name!r}.")
    return rendered


def _localize_turn_prefix(png: bytes, font_path: Path) -> bytes:
    from PIL import Image

    from revival_home_ui_english import _paint

    if hashlib.sha256(png).hexdigest() != _TURN_DIGEST:
        raise ValueError("The stock turn-number atlas does not match.")
    with Image.open(io.BytesIO(png)) as sprite:
        if (
            sprite.format != "PNG"
            or sprite.mode != "P"
            or sprite.size != (1024, 128)
            or "transparency" not in sprite.info
            or sprite.crop(_TURN_UV).convert("RGBA").getbbox() != (6, 30, 58, 62)
        ):
            raise ValueError("Unexpected stock turn-prefix geometry.")
        palette_image = Image.new("P", (256, 1))
        palette_image.putpalette(sprite.getpalette())
        palette_image.putdata(range(256))
        palette_image.info["transparency"] = sprite.info["transparency"]
        palette = list(palette_image.convert("RGBA").get_flattened_data())
        sprite.paste(palette.index((0, 0, 0, 0)), _TURN_INK)
        _paint(sprite, palette, _TURN_INK, "In", font_path, palette.index((0, 5, 114, 255)), 32, transparent=True)
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > _TURN_CAPACITY:
        raise ValueError("The English turn prefix exceeds its stock archive slot.")
    return output.getvalue()



def _localize_guard_status(png: bytes, _font_path: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFilter

    if hashlib.sha256(png).hexdigest() != _GUARD_DIGEST:
        raise ValueError("The stock battle guard shield does not match.")

    with Image.open(io.BytesIO(png)) as sprite:
        if (
            sprite.format != "PNG"
            or sprite.mode != "P"
            or sprite.size != (64, 64)
            or "transparency" not in sprite.info
            or sprite.convert("RGBA").getbbox() != (10, 10, 55, 55)
        ):
            raise ValueError("Unexpected stock battle guard shield geometry.")

        palette_image = Image.new("P", (256, 1))
        palette_image.putpalette(sprite.getpalette())
        palette_image.putdata(range(256))
        palette_image.info["transparency"] = sprite.info["transparency"]
        palette = list(palette_image.convert("RGBA").get_flattened_data())

        # Fill the stock letter and shadow with the adjacent red shield tones.
        for y in range(22, 38):
            left = sprite.getpixel((21, y))
            right = sprite.getpixel((43, y))
            sprite.paste(left, (22, y, 33, y + 1))
            sprite.paste(right, (33, y, 43, y + 1))
        for y, start, end, anchor in (
            (38, 22, 43, (43, 35)),
            (39, 22, 42, (43, 25)),
            (40, 23, 42, (43, 23)),
            (41, 24, 40, (43, 22)),
        ):
            sprite.paste(sprite.getpixel(anchor), (start, y, end, y + 1))

        # Build three crisp 3?5 letters with two texture pixels per cell.
        # The native 64-unit slot projects to 32 pixels in the QA capture.
        ink = Image.new("L", sprite.size)
        draw = ImageDraw.Draw(ink)
        for letter, rows in enumerate(_GUARD_LETTERS):
            for row, pattern in enumerate(rows):
                for column, cell in enumerate(pattern):
                    if cell == "#":
                        x, y = 22 + 8 * letter + 2 * column, 26 + 2 * row
                        draw.rectangle((x, y, x + 1, y + 1), fill=255)
        outline = ink.filter(ImageFilter.MaxFilter(3))
        sprite.paste(palette.index((208, 29, 29, 255)), mask=outline)
        sprite.paste(palette.index((255, 255, 255, 255)), mask=ink)

        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)

    if len(output.getbuffer()) > _GUARD_CAPACITY:
        raise ValueError("The English shield exceeds its stock archive slot.")
    return output.getvalue()


def _localize_purchase(name: str, png: bytes, font_path: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, bounds, outline = _PURCHASE_BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"The stock purchase button does not match for {name!r}.")
    rendered = _button_png(png, "Buy", bounds, font_path, stroke_fill=outline)
    if len(rendered) > capacity:
        raise ValueError(f"The English purchase label exceeds the archive slot for {name!r}.")
    return rendered


BUY_SMALL_RENDERERS = {_BUY_SMALL: partial(_localize_purchase, _BUY_SMALL)}
PURCHASE_BUTTON_RENDERERS = {**BUY_SMALL_RENDERERS, _BUY_PINK: partial(_localize_purchase, _BUY_PINK)}


BATTLE_LABEL_RENDERERS = {
    "cnpuzzle_data.lzs": {
        **BUY_SMALL_RENDERERS,
        _TURN_MEMBER: _localize_turn_prefix,
        _GUARD_MEMBER: _localize_guard_status,
        "btn_back_menu.png": partial(_localize_button, "btn_back_menu.png"),
    },
}
