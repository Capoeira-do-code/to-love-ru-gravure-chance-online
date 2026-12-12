"""English labels for the verified Gravure menus and costume families."""

from __future__ import annotations

from functools import partial
import hashlib
import io
from pathlib import Path
from textwrap import wrap


WARDROBE_FAMILY_NAMES = {
    1: "Winter Uniform",
    2: "Summer Uniform",
    3: "Gym Uniform",
    4: "School Swimsuit",
    5: "White School Swimsuit",
    10: "Cheerful Princess Outfit",
    11: "Tomboy Princess Outfit",
    12: "Precocious Princess Outfit",
    13: "Lovely Weapon Outfit",
    14: "Transformation Weapon Outfit",
    17: "Mermaid Bikini",
    18: "Striped Bikini",
    19: "Dress Shirt",
    21: "Spring Dress",
    22: "Cute Imp",
    23: "Boyish Imp",
    24: "Imp Dress",
    26: "Orange Racing Swimsuit",
    27: "Chinese Dress",
    28: "Cheerleader",
    30: "Ribbed Sweater",
    31: "Little Sister Casualwear",
    32: "Apron",
    35: "Blue Racing Swimsuit",
    36: "Modest Casualwear",
    37: "Black Chinese Dress",
    38: "White Racing Suit (Red)",
    39: "Anniversary Dress",
    40: "Blessed Dress",
    41: "Celebration Dress",
    42: "Hot Race Queen",
    43: "Vivid Race Queen",
    46: "Brown Duffle Coat",
    47: "Brown Ribbed Sweater",
    48: "Sky-Blue Dress",
    54: "Girly Imp",
    55: "Gothic Lolita",
    56: "Blood Lolita",
    59: "Beauty Pareo",
    61: "Tennis Wear",
    62: "Pastel Skort",
    63: "Mission Suit",
    67: "Gym Bloomers",
    68: "Discipline Patrol",
    70: "Brave Bikini",
    71: "Armored Bikini",
    72: "Divine Dress",
    74: "Halloween Sorcerer",
    78: "Kunoichi",
    79: "Dangerous Mummy",
    80: "Ancient Mummy",
    81: "Dancer Mysteria",
    84: "Chronos Hero",
    85: "Reindeer Girl",
    90: "Bath Towel",
    94: "Hot Spring Yukata",
    95: "Misty Yukata",
    96: "Holy Angel",
    98: "Pheromone Devil",
    101: "Barely There Ribbon",
    103: "Venus Bustier",
    104: "Love Bustier",
}
_WARDROBE_GRADES = {"普通の": "Standard", "神ってる": "Exceptional"}


def costume_family_fields(row, families):
    family = families.get((row["cos_type"], row["cos_color"]))
    grade = _WARDROBE_GRADES.get(row["description"].removesuffix(row["name"]))
    return {"name": family, "description": f"{grade} {family}"} if family and grade else {}


def costume_info(row, families, character_names):
    character_id = row["use_chara_id"]
    material_exp = row["material_exp"]
    if (
        type(character_id) is not int or not 1 <= character_id <= len(character_names)
        or type(material_exp) is not int or material_exp < 0
    ):
        raise ValueError("Invalid costume data for the English info panel.")
    family = families.get((row["cos_type"], row["cos_color"]), "")
    lines = wrap(family, width=36, break_long_words=False, break_on_hyphens=False)
    lines.append(f"Costume for {character_names[character_id - 1]}.")
    lines.append(f"{material_exp} base EXP as upgrade material.")
    return "\n".join(lines)


_SMALL_BUTTON = (30, 41, 226, 90)
_BUTTONS = {
    "btn_sinkisatuei_00.png": (
        "77d837450ca16eb6c1b2cc4edee6dea11f3b897b7f337c749d0653eee4852362",
        4_992, "New Photo", _SMALL_BUTTON,
    ),
    "btn_retake.png": (
        "c03f733b84e0ce253e62ddeac139f69976188a6c2b198c625494cc57fc9e307f",
        4_352, "Retake", _SMALL_BUTTON,
    ),
    "btn_omakase.png": (
        "4fd960745b912ba1784e053b62dbf4ae41360a0b67dc7a3a4cd44e149324ff17",
        4_864, "Auto Setup", _SMALL_BUTTON,
    ),
    "btn_sinkisatuei_01.png": (
        "26f8d129e8064050297b8b3b0f2608d3f827d82a8d8095d4d270d9e14c9dc6cc",
        6_912, "Open Camera", (350, 35, 675, 94),
    ),
    "btn_tocontest.png": (
        "dd50da5a874b832f68c948d8e1e6179f7f2f0c81c81bc63800ac69bdf85f9396",
        6_784, "Contest", (106, 38, 406, 92),
    ),
    "btn_zenkai.png": (
        "d15ab26c62b2c3ce7a65f6f17e18b516aa72c5a6ed8a7429f1f2629d96458955",
        3_712, "Old", _SMALL_BUTTON,
    ),
    "btn_konkai.png": (
        "22f313c8d0379af5fa2634030a6571bd04c4b0a641c550534e4e371847a5c192",
        3_840, "New", _SMALL_BUTTON,
    ),
    "btn_next.png": (
        "de837b7c87798e483d33d8171ab4b7cdd60c2942e3e2b3bda05c07600d8fe5bc",
        4_096, "Next", _SMALL_BUTTON,
    ),
    "cost_ita.png": (
        "e83e61ce8ae9f48a1e2dd818b2f01ec4ab235b150afd9b86a1fc1989ddd379ae",
        3_072, "Cost", (75, 15, 181, 49),
    ),
}

# The comparison markers use the same left anchors as the original portraits.
# Backdrop occupies the same centered slot, with room to expand beyond two kanji.
_BACKDROP_INK_INDICES = frozenset((0, 215, 216, 248, 255))
_CAPTIONS = {
    "situationset_moji.png": (
        "cdb43dc1051a5f3c37720fd6c8ef11ae1096c8d6a312080ac63bf6f2e4be3832",
        4_992, "Scene Setup", (512, 64), (26, 9, 486, 54), (26, 9, 486, 54),
        (106, 76, 175, 255), 46,
    ),
    "retake_after.png": (
        "209d0f8a05bdb1971b17b35e55601db123d19482c5cd48427089f49370e8ff11",
        2_176, "New", (256, 64), (4, 3, 111, 60), (4, 3, 111, 60),
        (40, 13, 101, 255), 41,
    ),
    "retake_before.png": (
        "ff0acdc20fa5f9de6ae4a8e4b76a3031ca348092e0040913d14c6b0a17f09e16",
        1_920, "Old", (256, 64), (2, 3, 108, 60), (2, 3, 108, 60),
        (40, 13, 101, 255), 41,
    ),
    "situation_moji_bg.png": (
        "1ea807f3c0084a00c5cc2ce0444121e10e9448dab45319f90f7c3175a6b05007",
        1_920, "Backdrop", (256, 64), (94, 14, 162, 50), (43, 13, 213, 51),
        (47, 15, 119, 255), 31,
    ),
}


def _localize_button(name: str, png: bytes, font: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, label, bounds = _BUTTONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock Gravure button {name!r}")
    output = _button_png(png, label, bounds, font)
    if len(output) > capacity:
        raise ValueError(f"English Gravure button exceeds its native slot for {name!r}")
    return output


def _localize_caption(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image

    from revival_home_ui_english import _paint

    digest, capacity, label, size, ink, bounds, outline, point_size = _CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock Gravure caption {name!r}")
    with Image.open(io.BytesIO(png)) as original:
        rgb = original.getpalette()
        alpha = original.info.get("transparency")
        if (
            original.format != "PNG" or original.mode != "P" or original.size != size
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
            or original.convert("RGBA").getbbox() != ink
        ):
            raise ValueError(f"Unexpected stock Gravure caption geometry for {name!r}")
        palette = list(zip(rgb[0::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        if name == "situation_moji_bg.png":
            # Use five stock swatches for the glyphs to fit the narrow PNG slot at full size.
            clear = palette[0]
            palette = [color if index in _BACKDROP_INK_INDICES else clear for index, color in enumerate(palette)]
        for font_size in range(point_size, 16, -1):
            sprite = original.copy()
            sprite.paste(palette.index((0, 0, 0, 0)), ink)
            _paint(sprite, palette, bounds, label, font, palette.index(outline), font_size, transparent=True)
            output = io.BytesIO()
            sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
            if len(output.getbuffer()) <= capacity:
                return output.getvalue()
    raise ValueError(f"English Gravure caption exceeds its native slot for {name!r}")


_RENDERERS = {name: partial(_localize_button, name) for name in _BUTTONS}
_RENDERERS.update({name: partial(_localize_caption, name) for name in _CAPTIONS})

# The One Chance layouts refer to these same resources in their own archive.
_ONE_CHANCE_MEMBERS = (
    "situation_moji_bg.png", "btn_omakase.png", "btn_sinkisatuei_01.png",
    "situationset_moji.png", "btn_retake.png",
)
GRAVURE_MENU_RENDERERS = {
    "cychara_data.lzs": {name: renderer for name, renderer in _RENDERERS.items() if name != "cost_ita.png"},
    "cycmn_data.lzs": {"cost_ita.png": _RENDERERS["cost_ita.png"]},
    "onechance_data.lzs": {name: _RENDERERS[name] for name in _ONE_CHANCE_MEMBERS},
}
