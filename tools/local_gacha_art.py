"""Compose the server offers from the installed v014 menu sprites."""

from collections.abc import Mapping
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

from prepare_local_data import ARCHIVE_RECORD
from item_shop_settings import RESALE
from revival_gacha_ui_english import GACHA_SOURCE_SHA256

# Offer URLs change when artwork changes. Honor older custom artwork installations.
PREVIOUS_NAMES = {
    "local-friend-draw-v5.png": "local-friend-draw-v4.png",
    "local-ticket-exchange-v4.png": "local-ticket-exchange-v3.png",
    "local-ssr-costume-draw-v5.png": "local-ssr-costume-draw-v4.png",
    "local-ssr-costume-draw-v4.png": "local-ssr-costume-draw-v3.png",
    "local-friend-draw-v4.png": "local-friend-draw-v3.png",
    "local-ticket-exchange-v3.png": "local-ticket-exchange-v2.png",
    "local-ssr-costume-draw-v3.png": "local-ssr-costume-draw-v2.png",
}
_ARCHIVES = {
    "cygacha_data.lzs": (2977668, GACHA_SOURCE_SHA256),
    "cycmn_data.lzs": (6643716, "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b"),
}
_ELEMENTS = dict(zip(("attr01_eac4.png", "attr02_79e3.png", "attr03_c0bb.png", "attr04_6511.png", "attr05_120f.png"),
                     ("passion", "beauty", "heal", "noble", "devil")))
_FILES = {"zokusei_" + name + ".png" for name in _ELEMENTS.values()} | {"bg_n.png", "bg_r.png", "bg_sr.png", "bg_ssr.png", "gacha_rarity.png", "efe_kira.png",
          *(f"item_{item:05d}.png" for item in RESALE)}


@lru_cache(maxsize=32)
def _decode_sprite(data: bytes):
    with Image.open(BytesIO(data), formats=("PNG",)) as png:
        return png.convert("RGBA")


class _Sprites(Mapping):
    """Keep the 137 potential shop icons compressed until actually featured."""
    def __init__(self, images):
        self.images = images

    def __getitem__(self, key):
        return _decode_sprite(self.images[key])

    def __iter__(self):
        return iter(self.images)

    def __len__(self):
        return len(self.images)

    def __contains__(self, key):
        return key in self.images


@lru_cache(maxsize=1)
def _sprites(apk: Path) -> Mapping[str, Image.Image]:
    result = {}
    with ZipFile(apk) as package:
        for name, (size, digest) in _ARCHIVES.items():
            entry = package.getinfo("assets/offline/dl/res/assets/menu/" + name)
            if entry.file_size != size:
                raise ValueError(f"Unexpected menu archive size for {name}.")
            data = package.read(entry)
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Unverified menu archive {name}.")
            for i in range(int.from_bytes(data[4:6], "little")):
                _, _, offset, length, _, tag = ARCHIVE_RECORD.unpack_from(data, 4 + i * ARCHIVE_RECORD.size)
                key = tag.split(b"\0", 1)[0].decode("ascii")
                if key in _FILES:
                    result[key] = data[4 + offset:4 + offset + length]
    if result.keys() != _FILES:
        raise ValueError("Missing Gacha sprites in the v014 menus.")
    return _Sprites(result)


@lru_cache(maxsize=2)
def _typeface(english: bool):
    names = ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if english else (
        "YuGothB.ttc", "meiryob.ttc", "msgothic.ttc", "NotoSansCJK-Bold.ttc",
    )
    for name in names:
        try:
            return ImageFont.truetype(name, 60)
        except OSError:
            continue
    return None


def element_icons(apk: Path) -> dict[str, bytes]:
    """The native drop-rate WebView requests these five exact asset paths."""
    result = {}
    for filename, tag in _ELEMENTS.items():
        icon = _sprites(apk)["zokusei_" + tag + ".png"]
        out = BytesIO()
        icon.crop(icon.getbbox()).resize((48, 48), Image.Resampling.LANCZOS).save(out, format="PNG")
        result["/web/mat/" + filename] = out.getvalue()
    return result


def offer_card(canvas):
    # The 1024px native slot starts 106px *above* the end of the caption.
    # Reserve both that caption and the live balance below the illustration.
    panel = canvas.convert("RGB").crop((28, 120, 996, 884)).convert("RGBA")
    result = Image.new("RGBA", (1024, 1024))
    mask = Image.new("L", panel.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 967, 763), radius=36, fill=255)
    ImageDraw.Draw(panel).rounded_rectangle((1, 1, 966, 762), radius=36, outline="#fff3fa", width=5)
    result.paste(panel, (28, 120), mask)
    return result


def render_banner(kind: str, *, revival_apk: Path, english: bool, custom=None, prizes=()) -> bytes:
    """Leave the edges clear of copy for native arrows, balances and title."""
    sprites = _sprites(revival_apk)
    background, ink, captions = {
        "friend": ("bg_n.png", "#9d2269", (("Eggs, Energy & Gear", "20 FP per draw", "10 prizes · 10% each"),
                                           ("フレンドガチャ", "1回 20フレンドポイント", "全10種・各10％"),
                                           ("FRIEND", "20 FP", "10 x 10%"))),
        "ticket": ("bg_sr.png", "#493096", (("Red Egg", "1 ticket for 1 Red Egg", "Once per player"),
                                             ("チケット交換", "単発ガチャ券1枚でレッドエッグ1個", "1人1回限定"),
                                             ("TICKET", "1 : 1", "x 1"))),
        "costume": ("bg_ssr.png", "#8b390d", (("Guaranteed SSR", "1 ticket per draw · up to 10", "5 outfits · 20% each"),
                                               ("SSR衣装ガチャ", "1回1枚・最大10連", "全5種・各20％"),
                                               ("SSR", "1 - 10", "5 x 20%"))),
        "custom": ("bg_r.png", "#643479", (custom, custom, custom)),
    }[kind]
    canvas = sprites[background].resize((1024, 1024), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas)

    def place(sprite, x, y, width, angle=0):
        picture = sprite.resize((width, round(sprite.height * width / sprite.width)), Image.Resampling.LANCZOS)
        if angle:
            picture = picture.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        canvas.alpha_composite(picture, (x - picture.width // 2, y - picture.height // 2))

    def ticket(name):
        # The two original ticket icons have a small curved Japanese label.
        # Localize that label on a copy, preserving the original art in Japanese.
        source = sprites[name]
        if not english:
            return source
        stamp = Image.new("RGBA", (66, 18))
        label = ImageDraw.Draw(stamp)
        label.rounded_rectangle((0, 0, 65, 17), 6, fill="white")
        face = font.font_variant(size=14) if font else ImageFont.load_default(size=14)
        label.text((33, 8), "GACHA", font=face, anchor="mm", fill="#41316d")
        stamp = stamp.rotate(12, resample=Image.Resampling.BICUBIC, expand=True)
        copy = source.copy()
        copy.alpha_composite(stamp, (111 - stamp.width // 2, 114 - stamp.height // 2))
        return copy

    def text(label, y, size, width, *, light=False):
        for height in range(size, 17, -2):
            face = font.font_variant(size=height) if font else ImageFont.load_default(size=height)
            if draw.textlength(label, font=face) <= width:
                break
        stroke = max(3, height // 12)
        draw.text((512, y + 5), label, font=face, anchor="mm", fill=ink, stroke_width=stroke + 1, stroke_fill=ink)
        color, edge = ("white", ink) if light else (ink, "white")
        draw.text((512, y), label, font=face, anchor="mm", fill=color, stroke_width=stroke, stroke_fill=edge)

    font = _typeface(english)
    title, price, detail = captions[0 if english else 1 if font else 2]
    text(title, 225, 85, 832)
    if kind == "custom":
        featured = [(f"item_{item:05}.png", n) for item, n in prizes if f"item_{item:05}.png" in sprites][:3]
        icons = [(sprites[key], n) for key, n in featured]
        if not icons:
            place(sprites["efe_kira.png"], 512, 455, 268)
            text("?", 452, 205, 260)
        for i, (sprite, quantity) in enumerate(icons):
            x = 512 + (2 * i + 1 - len(icons)) * 135
            width = 262 if len(icons) == 3 else 282
            place(sprite, x, 455, width, (len(icons) - 1 - 2 * i) * 5)
            if quantity > 1:
                face = font.font_variant(size=48) if font else ImageFont.load_default(size=48)
                draw.text((x, 585), f"×{quantity}", font=face, anchor="mm", fill="white", stroke_width=6, stroke_fill=ink)
    elif kind == "friend":
        place(sprites["item_04001.png"], 301, 466, 248, 13)
        place(sprites["item_06001.png"], 723, 466, 248, -13)
        place(sprites["item_01001.png"], 512, 464, 320)
    elif kind == "ticket":
        place(ticket("item_07001.png"), 320, 458, 305, 8)
        place(sprites["item_01001.png"], 704, 458, 305, -8)
        draw.polygon(((449, 442), (529, 442), (529, 404), (589, 458), (529, 512),
                      (529, 474), (449, 474)), fill="white", outline=ink, width=6)
    else:
        place(ticket("item_07002.png"), 343, 461, 324, 8)
        place(sprites["gacha_rarity.png"].crop((0, 170, 348, 333)), 665, 455, 364, -6)
    for x, y, width in ((193, 325, 85), (817, 371, 104), (240, 585, 100), (785, 576, 70)):
        place(sprites["efe_kira.png"], x, y, width)
    text(price, 678, 63, 798, light=True)
    text(detail, 782, 48, 754)
    result = BytesIO()
    offer_card(canvas).save(result, format="PNG", compress_level=2)
    return result.getvalue()
