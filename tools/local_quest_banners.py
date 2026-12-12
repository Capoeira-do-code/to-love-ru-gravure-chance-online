"""Compose native quest panels from verified Revival v014 location art."""

from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import struct
import zlib
from zipfile import ZipFile

import msgpack
from PIL import Image, ImageDraw, ImageFont

from prepare_local_data import ARCHIVE_RECORD
from recover_revival_assets import resource_records
from revival_catalog import RevivalCatalog


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_WIDTH, _HEIGHT = 1024, 256
# CYQuestPanel shows 960 pixels of the texture. Each pair selects a background
# archive and the vertical focus of the landscape crop in its 300 x 535 JPEG.
_SCENES = {
    1: {1: (3, 288), 2: (9, 207), 3: (5, 174), 4: (11, 233), 5: (19, 257),
        6: (35, 348), 7: (16, 245), 8: (12, 208), 11: (10, 221), 12: (20, 236), 18: (17, 246)},
    2: {21: (39, 222), 22: (28, 243)},
    5: {1: (59, 287), 2: (56, 276), 3: (62, 187), 4: (61, 158), 5: (34, 316),
        6: (9, 374), 7: (21, 239), 8: (66, 245), 9: (47, 175), 10: (72, 218),
        11: (49, 239), 12: (72, 299), 13: (63, 225), 14: (48, 219), 15: (35, 253)},
    6: {1: (1, 322), 2: (4, 270), 3: (36, 318), 4: (37, 241), 5: (8, 226),
        6: (42, 223), 7: (38, 250), 8: (14, 182), 9: (73, 260), 10: (48, 242),
        11: (74, 215), 12: (75, 265), 13: (39, 271), 14: (65, 195), 15: (26, 236),
        16: (63, 305), 17: (59, 365), 18: (62, 176), 19: (6, 248)},
}
# Fallback for server platforms without any Japanese typeface.
_LATIN = {
    5: ("White Day", "Maid Uniform", "Bunny Costumes", "Swimwear", "Nurse", "Tennis", "Leather Suit",
        "Halloween", "RPG", "Christmas", "New Year Quest", "Hot Springs", "Valentine's Day",
        "Angels and Devils", "Last Gravure Chance"),
    6: ("Broom Accessory Quest", "Taiyaki Accessory Quest", "Dial Accessory Quest", "Candy Accessory Quest",
        "Bouquet Accessory Quest", "Microphone Accessory Quest"),
}


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


@lru_cache(maxsize=1)
def _locations(apk: Path) -> dict[int, bytes]:
    """The catalog has already checked the APK. Verify only the archives we read."""
    indices = {index for scenes in _SCENES.values() for index, _ in scenes.values()}
    images = {}
    with ZipFile(apk) as package:
        records = resource_records(package)
        for index in sorted(indices):
            name = f"bg_img/bg_img_{index:03d}.lzs"
            entry = package.getinfo("assets/offline/dl/res/assets/" + name)
            expected_size, expected_digest = records[name]
            if entry.file_size != expected_size:
                raise ValueError(f"Unexpected size of quest background {name}.")
            data = package.read(entry)
            if sha256(data).hexdigest() != expected_digest:
                raise ValueError(f"Unverified quest background {name}.")
            count, kind, offset, length, _, tag = ARCHIVE_RECORD.unpack_from(data, 4)
            if count != 1 or kind != 3 or not tag.split(b"\0", 1)[0].endswith(b".jpg"):
                raise ValueError(f"Unexpected quest background member in {name}.")
            images[index] = data[4 + offset:4 + offset + length]
    return images


def _draw_title(image: Image.Image, title: str, category: int, banner: int) -> None:
    """Only panels with text_display_flag=0 lack the game's own title."""
    from local_gacha_art import _typeface

    japanese = None if title.isascii() else _typeface(False)
    if not japanese and not title.isascii():
        title = _LATIN[category][banner - (13 if category == 6 else 1)]
    draw = ImageDraw.Draw(image)
    # The English preview cache uses Pillow's bundled face on every machine.
    for size in range(78, 20, -2):
        face = japanese.font_variant(size=size) if japanese else ImageFont.load_default(size=size)
        if draw.textlength(title, font=face) < 805:
            break
    box = draw.textbbox((0, 0), title, font=face)
    x, y = (image.width - box[0] - box[2]) // 2, (image.height - box[1] - box[3]) // 2
    draw.text((x, y + 3), title, font=face, fill="#251630", stroke_width=6, stroke_fill="#251630")
    draw.text((x, y), title, font=face, fill="#fffdf4", stroke_width=2, stroke_fill="#fffdf4")


def _encode(image: Image.Image) -> bytes:
    # The native offline decoder caps input at 64 KiB and expects RGBA. Limit
    # the number of shades before packing, retaining full-size crisp title edges.
    header = struct.pack(">IIBBBBB", _WIDTH, _HEIGHT, 8, 6, 0, 0, 0)
    padding = bytes(32 * 4)
    for colors in (144, 96, 64, 40, 24):
        reduced = image.quantize(colors=colors, method=Image.Quantize.FASTOCTREE).convert("RGBA")
        data = reduced.tobytes()
        stride = reduced.width * 4
        scanlines = b"".join(b"\0" + padding + data[i:i+stride] + padding for i in range(0, len(data), stride))
        body = PNG_SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(scanlines, 6)) + _chunk(b"IEND", b"")
        if len(body) <= 65536:
            return body
    raise ValueError("Quest background exceeds the native image limit.")


def _render(jpeg: bytes, focus: int, title: str, category: int, banner: int) -> bytes:
    with Image.open(BytesIO(jpeg), formats=("JPEG",)) as original:
        if original.mode != "RGB" or original.size != (300, 535):
            raise ValueError("Quest background dimensions changed.")
        panel = original.crop((0, focus - 44, 300, focus + 44)).resize((960, 256), Image.Resampling.BICUBIC)
    # Shade the middle behind the game's text. Keep the sky and foreground
    # bright enough to distinguish a schoolyard, a night festival or a shrine.
    alpha = Image.linear_gradient("L").point(lambda y: int(42 + 108 * (1 - abs(y-128) / 128) ** 0.62))
    shade = Image.new("RGB", panel.size, "#181029")
    panel.paste(shade, mask=alpha.resize(panel.size))
    draw = ImageDraw.Draw(panel)
    trim = {1: "#ffdc9b", 2: "#ffd1e1", 5: "#ffdfa7", 6: "#d7f0ff"}[category]
    draw.rectangle((0, 0, 959, 255), outline="#3d294f", width=4)
    draw.rectangle((4, 4, 955, 251), outline=trim, width=2)
    for x in (34, 926):
        draw.polygon(((x, 104), (x+5, 122), (x+15, 128), (x+5, 134),
                      (x, 152), (x-5, 134), (x-15, 128), (x-5, 122)), fill=trim)
    if title:
        _draw_title(panel, title, category, banner)
    return _encode(panel)


class LocalQuestBanners:
    def __init__(self, catalog: RevivalCatalog, revival_apk: Path):
        rows = msgpack.unpackb(catalog.tables[24].payload, raw=False, strict_map_key=False)["data"]["data"]
        groups = defaultdict(list)
        for row in rows:
            if row["banner_id"] > 0:
                groups[row["category_id"], row["banner_id"]].append(row)
        self._locations = _locations(Path(revival_apk).resolve())
        self._banners = {}
        self._images = {}
        for (category, banner), group in groups.items():
            index, focus = _SCENES[category][banner]
            # One file can appear in several areas with different names.
            title = group[0]["area_name"] if len(group) == 1 and not group[0]["text_display_flag"] else ""
            self._banners[f"quest_{category}_{banner:03d}.png"] = (index, focus, title, category, banner)

    def get(self, name: str) -> bytes | None:
        name = name.lower()
        if name not in self._banners:
            return None
        if name not in self._images:
            index, *arguments = self._banners[name]
            self._images[name] = _render(self._locations[index], *arguments)
        return self._images[name]


def prepare_offline_quest_previews(state: Path, apk: Path, english_catalog: Path) -> Path:
    """Stage deterministic previews for the offline client's private image directory."""
    from prepare_local_data import PROJECT, directory, write_file
    from revival_catalog import load_revival_catalog
    from revival_english import apply_english_catalog

    state = state.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Choose an offline preview state directory outside the project.")
    catalog = apply_english_catalog(load_revival_catalog(apk), english_catalog)
    previews = LocalQuestBanners(catalog, apk)
    root = directory(state / "localization" / "offline-quest-previews" / "v2")
    destination = directory(root / "quest-previews-v1")
    for name in sorted(previews._banners):
        if not re.fullmatch(r"quest_[1-6]_[0-9]{3}\.png", name):
            raise ValueError(f"Unsupported local quest preview name: {name}")
        write_file(destination / name, previews.get(name), preserve=True)
    return root
