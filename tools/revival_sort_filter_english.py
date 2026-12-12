"""Translate native Sort and Filter buttons in the verified common menu archive."""

from __future__ import annotations

from functools import partial
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from revival_home_ui_english import _paint


# Label, native slot capacity, tested point size, and original PNG digest.
_SPRITES = {
    "btn_filter_00.png": (
        "Filter", 4_608, 37, "6e713e6a69cd73eb6422932143637895656823931abc3d1c37f1773859ea7b9b",
    ),
    "btn_up_oder_00.png": (
        "Ascending", 3_968, 21, "439a14ba84b32d7fe0f628425713a92a7d94c2e696f26674cf7fde33cc05667c",
    ),
    "btn_down_oder_00.png": (
        "Descending", 4_096, 22, "44f1725ed2838e6cfd2454cef1ac5bbe5de320272780d1891c136b7a7eb65bfb",
    ),
    "btn_filter_01.png": (
        "Filter", 4_480, 37, "4c1133cb4abf7d50b90606d7da133a4eb87cd3fdef0922f02a01285505127266",
    ),
    "btn_so_chara_00.png": (
        "Character", 4_224, 28, "4008087fd81c335a21d4c479c0f23d6e5cba97bd61326d74c7db7edfa3cfc6b5",
    ),
    "btn_so_chara_01.png": (
        "Character", 4_224, 28, "77b6c2869598b02e05f1b5081d857467b98922928a6a60f47ec837ad334d7a68",
    ),
    "btn_so_cost_00.png": (
        "Cost", 4_096, 37, "37bb464290db7e5391038046340b3c9d985f4ce9a835eaf5e82d5670f4083d97",
    ),
    "btn_so_cost_01.png": (
        "Cost", 3_968, 37, "2f6fb1a88af53f5e5a569c73e5794adbc4e3565a2a3eeb959d21b37a0c3e8568",
    ),
    "btn_so_kaifuku_00.png": (
        "REC", 3_968, 37, "91da2e7669e790e953cb9ced8427cd00aad3db6e1ddda75dcbb1e9b469f290ef",
    ),
    "btn_so_kaifuku_01.png": (
        "REC", 3_968, 37, "b184ccc01cbeb8cb3ab03be101e24730933e6ddb2226bae45a53e0309d31c9db",
    ),
    "btn_so_kougeki_00.png": (
        "ATK", 4_224, 37, "c23b7f6120d67dbc07147f47429c1c9ef9a56d16b67a1d77891b9e033c2810f4",
    ),
    "btn_so_kougeki_01.png": (
        "ATK", 4_224, 37, "289aab340c6e4f71c6dcc4f485a421d9ec37e366eb13fc047addeb3d46b91b02",
    ),
    "btn_so_lv_00.png": (
        "Level", 4_352, 37, "fe30afb21c1fe469c3b613c60ca47f7b7387ac82a5e66d787efa683e006749be",
    ),
    "btn_so_lv_01.png": (
        "Level", 4_224, 37, "2b28813e65a28e1401b1b7ad2449538a3cfb5ad8bed5fc58b171dd6b270e8f50",
    ),
    "btn_so_nyusyu_00.png": (
        "Acquired", 3_968, 23, "f83e50350d4ab8e02fd6353f4e8127f78076e74ce60aaa99562446f69c9702dc",
    ),
    "btn_so_nyusyu_01.png": (
        "Acquired", 3_840, 25, "370c539a6431f95d39d585faa77d5fbcbfb7fd0647855a2b8b722ba018ac4403",
    ),
    "btn_so_play_00.png": (
        "Last Played", 5_376, 37, "d1bfa0763abc1365b7b17f51da26a5b33cc377d6dc0d3a4ba76c4f18bc93b698",
    ),
    "btn_so_play_01.png": (
        "Last Played", 5_248, 37, "88db9250fe350e9686e880ace28b32e4e453c5f8a888bc53946d073d3269eeec",
    ),
    "btn_so_plus_00.png": (
        "Plus", 4_352, 37, "78ad23bf0747717f9e0b0582dd31e765c977044adf586cc086eb267d23ba0c66",
    ),
    "btn_so_plus_01.png": (
        "Plus", 4_352, 37, "d7927d9df5c8cbfb795da2ebfdaa041848896b77c80034489cca526050ff1832",
    ),
    "btn_so_rank_00.png": (
        "Rank", 4_352, 37, "38630e2f224d677e32f31031e843be05a3a681f0296fb535b119ef729b89111f",
    ),
    "btn_so_rank_01.png": (
        "Rank", 4_352, 37, "57899b46d58dba8e3eafbb826fdb0afbcfabc77705d4570a6083fed713011417",
    ),
    "btn_so_rare_00.png": (
        "Rarity", 4_096, 29, "97beaef6bee12dd58c3eaf1ceb2e4d3e4c9f2a3e4c7590ceb22430f15df1f17e",
    ),
    "btn_so_rare_01.png": (
        "Rarity", 4_096, 31, "8143ce69caf035c778ed5ee2bc529efd70607c5d2bc4db1a1476ccecaea9a440",
    ),
    "btn_so_touroku_00.png": (
        "Added", 4_736, 37, "c0d32ef599555979b1311bcd6366b9b93fae77d274fe621cd664e4ee98c0d7f0",
    ),
    "btn_so_touroku_01.png": (
        "Added", 4_736, 37, "273c9273e4d9675aa20ab0e3d67f267089009cb8ac9cfc6b50a143b5ed9bf2d3",
    ),
    "btn_so_type_00.png": (
        "Type", 4_352, 37, "2e38a3da6250832faafb35ae0a00e29659b2c28d74ab9b1288d54af0f5536593",
    ),
    "btn_so_type_01.png": (
        "Type", 4_352, 37, "3c5c4fc451f8d71d780f011879734f601aae7856b27bb760b7d04120b42161de",
    ),
    "btn_so_zokusei_00.png": (
        "Attribute", 4_224, 28, "18222c1e2b0ade68aad2d7ee2786fe02020ff65ef33e54fd4223cfc92c7f504d",
    ),
    "btn_so_zokusei_01.png": (
        "Attribute", 4_224, 29, "165c228f773320453a54b14cee1479c6713d81a77e0325c77df7047660ffe555",
    ),
    "btn_filter_type_01.png": (
        "Love", 3_584, 30, "3a81a15b9dad4cd1d0e7220991705015e86096d4eff76aef6718afd96e7adc6b",
    ),
    "btn_filter_type_02.png": (
        "Beauty", 3_328, 26, "14af01cddc93a670debc35cb6c2f89706119cdcaff6f93a5fc02813712748bb8",
    ),
    "btn_filter_type_03.png": (
        "Recovery", 3_584, 30, "1c5798501a2f8773d3a63b146e280e12014899dab85fd0db9c1557622e8eb61f",
    ),
    "btn_filter_type_04.png": (
        "Noble", 3_328, 30, "1cec57175f43fc8c22c97e6a0d1b845dcac02d9ffe0a0ac22eaf87af4d66c3b8",
    ),
    "btn_filter_type_05.png": (
        "Evil", 3_328, 30, "c1692562722f67352d7c89070b646fea929de1cd54ab65c23852f92911a212a9",
    ),
    "btn_filter_type_06.png": (
        "Super", 3_200, 30, "63872a38cd87d9f0aa888943255f46c96e330f64c41b381072eb3b70a759ea63",
    ),
    "btn_up_oder_01.png": (
        "Ascending", 4_096, 23, "4b2f6a5fc964e964784956960756d99c622d7a7d3012d0b8aeacdb2234c12b14",
    ),
    "btn_down_oder_01.png": (
        "Descending", 4_096, 23, "9ee259955fe636b998e27deb949f865da252ce5b1ace749065809f863c6c2d84",
    ),
}

_ATTRIBUTE_OUTLINES = (
    (122, 32, 40), (17, 84, 122), (42, 95, 23),
    (115, 47, 10), (74, 20, 118), (133, 43, 127),
)


def _render(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image

    label, capacity, point_size, digest = _SPRITES[name]
    if sha256(png).hexdigest() != digest:
        raise ValueError(f"Unexpected stock sorting sprite {name!r}.")

    attribute = name.startswith("btn_filter_type_")
    selected = name.endswith("_01.png")
    if attribute:
        dimensions = (144, 128)
        background = (33, 28, 111, 100)
        ink = (20, 28, 124, 100)
        sample_left, sample_right = 30, 113
        outline = _ATTRIBUTE_OUTLINES[int(name[-6:-4]) - 1]
    elif name.startswith("btn_filter_"):
        dimensions = (256, 128)
        background = (53, 37, 203, 92)
        ink = (51, 39, 205, 91)
        sample_left, sample_right = 52, 203
        outline = (129, 47, 13) if selected else (129, 49, 134)
    else:
        dimensions = (256, 128)
        background = ink = (30, 42, 226, 89)
        sample_left, sample_right = 29, 226
        outline = (129, 47, 13) if selected else (60, 68, 69)

    with Image.open(BytesIO(png)) as source:
        rgb = source.getpalette()
        alpha = source.info.get("transparency")
        if (
            source.format != "PNG" or source.mode != "P" or source.size != dimensions
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError(f"Unexpected indexed sorting sprite layout for {name!r}.")
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))

        # Restore the unlettered plate from the matching gradient on each side.
        plate = source.copy()
        left, top, right, bottom = background
        for y in range(top, bottom):
            color_index = source.getpixel((sample_left, y))
            color = palette[color_index]
            opposite = palette[source.getpixel((sample_right, y))]
            if color[3] != 255 or max(abs(a - b) for a, b in zip(color, opposite, strict=True)) > 9:
                raise ValueError(f"Unexpected gradient behind the sorting caption for {name!r}.")
            plate.paste(color_index, (left, y, right, y + 1))

        stroke = min(
            (index for index, color in enumerate(palette) if color[3] == 255),
            key=lambda index: sum(
                (actual - target) ** 2 for actual, target in zip(palette[index][:3], outline, strict=True)
            ),
        )
        for size in range(point_size, 16, -1):
            sprite = plate.copy()
            _paint(sprite, palette, ink, label, font, stroke, size)
            stream = BytesIO()
            sprite.save(stream, format="PNG", bits=8, optimize=True, transparency=alpha, dpi=source.info.get("dpi"))
            if len(stream.getbuffer()) <= capacity:
                return stream.getvalue()
    raise ValueError(f"The English sorting caption exceeds its native PNG slot for {name!r}.")


SORT_FILTER_RENDERERS = {name: partial(_render, name) for name in _SPRITES}
