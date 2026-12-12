"""Localize the wave and skill cut-in captions in the verified puzzle animation archive."""

import hashlib
import io
import struct
import zlib
from pathlib import Path

from prepare_local_data import ARCHIVE_RECORD, expand_compressed_archive


BATTLE_ANIMATION_ARCHIVE = "puzzle/ckanimation_data.lzs"
BATTLE_ANIMATION_SOURCE_SHA256 = "a282da392fe6554d750fd91eb644576e6a9294aa0d747fa6bb77b394e3febdc1"
_ARCHIVE_SIZE = 0x3CC200
_ATLAS_INDEX = 78
_ATLAS_DIGEST = "ae55c220a97c716b7e1ab3295d3672c13be910fde37d302192335ccedbe5638f"
# battle_anm.bum's obj_moji samples this part of the lower row.
_CAPTION_UV = (230, 128, 512, 256)
_CAPTION_INK = (235, 147, 502, 243)


def _render_caption(font: Path):
    from PIL import Image, ImageDraw, ImageFont

    label = "Battle"
    face = ImageFont.truetype(str(font), 112)
    left, top, right, bottom = face.getbbox(label, stroke_width=11)
    size = (right - left + 4, bottom - top + 4)
    origin = (2 - left, 2 - top)
    caption = Image.new("RGBA", size)
    draw = ImageDraw.Draw(caption)
    for width, color in ((11, (98, 0, 108)), (7, (255, 255, 255)), (4, (98, 0, 108))):
        draw.text(origin, label, font=face, fill=color, stroke_width=width, stroke_fill=color)

    mask = Image.new("L", size)
    ImageDraw.Draw(mask).text(origin, label, font=face, fill=255)
    gradient = Image.new("RGB", size)
    draw_gradient = ImageDraw.Draw(gradient)
    height = size[1] - 1
    for row in range(size[1]):
        gradient_step = max(0, row * 5 - height) * 18 // (4 * height)
        green = 202 - gradient_step * 9
        draw_gradient.line((0, row, size[0] - 1, row), fill=(255, green, 66))
    caption.paste(gradient, (0, 0), mask)
    left, top, right, bottom = _CAPTION_INK
    return caption.resize((right - left, bottom - top), Image.Resampling.LANCZOS)


def _indexed_png(sprite, transparency: bytes) -> bytes:
    def chunk(kind: bytes, contents: bytes) -> bytes:
        return struct.pack(">I", len(contents)) + kind + contents + struct.pack(">I", zlib.crc32(kind + contents))

    width, height = sprite.size
    pixels = sprite.tobytes()
    rows = b"".join(b"\0" + pixels[row : row + width] for row in range(0, len(pixels), width))
    # A smaller DEFLATE table keeps this sparse indexed image inside its archive slot.
    compressor = zlib.compressobj(level=9, memLevel=5)
    return b"".join((
        b"\x89PNG\r\n\x1a\n",
        chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)),
        chunk(b"PLTE", bytes(sprite.getpalette())),
        chunk(b"tRNS", transparency),
        chunk(b"IDAT", compressor.compress(rows) + compressor.flush()),
        chunk(b"IEND", b""),
    ))


def _localize_atlas(png: bytes, font: Path) -> bytes:
    from PIL import Image

    if hashlib.sha256(png).hexdigest() != _ATLAS_DIGEST:
        raise ValueError("Unexpected stock battle-number atlas.")
    with Image.open(io.BytesIO(png)) as sprite:
        transparency = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != (1024, 256)
            or not isinstance(transparency, bytes)
            or sprite.crop(_CAPTION_UV).convert("RGBA").getbbox() != (5, 19, 272, 115)
        ):
            raise ValueError("Unexpected battle wave caption geometry.")

        swatches = Image.new("P", (256, 1))
        swatches.putpalette(sprite.getpalette())
        swatches.putdata(range(256))
        swatches.info["transparency"] = transparency
        palette = list(swatches.convert("RGBA").get_flattened_data())
        opaque = [(index, color) for index, color in enumerate(palette) if color[3] == 255]
        edges = [(index, color[3]) for index, color in enumerate(palette) if color[3] < 255]

        caption = _render_caption(font)
        nearest = {}
        for color in set(caption.get_flattened_data()):
            alpha = color[3]
            if alpha < 255:
                nearest[color] = min(edges, key=lambda entry: abs(entry[1] - alpha))[0]
            else:
                nearest[color] = min(opaque, key=lambda entry: sum(
                    (desired - actual) ** 2 for desired, actual in zip(color, entry[1], strict=True)
                ))[0]
        indexes = bytes(nearest[color] for color in caption.get_flattened_data())
        sprite.paste(Image.frombytes("P", caption.size, indexes), _CAPTION_INK[:2])
        return _indexed_png(sprite, transparency)


# The animation uses name_chr_%02d and name_skill_%d on the same
# transparent 1024x128 material. Stock aliases effects 1001 through 1037
# to name_skill_1001 at 0x1fa40d, so that shared label must cover any skill.
_CHARACTER_CAPTIONS = (
    "Lala", "Momo", "Nana", "Golden Darkness", "Mea", "Haruna", "Yui", "Mikan",
)
_EFFECT_CAPTIONS = {
    10: "Element Counter",
    1001: "Skill",
    1003: "Jammer Orbs",
    1004: "Set Orb Layout",
    1005: "Dark Orbs",
    1009: "Move Time",
    1010: "Move Time",
    1011: "Time Stop",
    1012: "Clear Status",
    1013: "Status Immunity",
    1014: "Escape",
    1015: "Heal",
    1019: "Damage",
    1020: "Poison",
    1021: "Absorb",
    1023: "Damage Reduction",
    1024: "Counter",
    1026: "Turn Delay",
    1027: "Sleep",
    1028: "Bind",
    1029: "Skill Lock",
    1030: "Buff",
    1031: "Debuff",
    1032: "Fever Orb Boost",
    1033: "Fever Combo Boost",
    1035: "DEF Down",
    1037: "Fever Time Boost",
    13: "Boosted Attack",
    14: "Multi-Hit",
    19: "Fixed Damage",
    20: "Percent Damage",
    26: "Turn Skip",
}
_CUT_IN_CAPTIONS = {
    **{f"name_chr_{chara_id:02}.png".encode("ascii"): label
       for chara_id, label in enumerate(_CHARACTER_CAPTIONS, start=1)},
    **{f"name_skill_{effect_id}.png".encode("ascii"): label
       for effect_id, label in _EFFECT_CAPTIONS.items()},
}


def _localize_cut_in(png: bytes, label: str, font: Path, capacity: int) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(io.BytesIO(png)) as stock:
        alpha = stock.info.get("transparency")
        rgb = stock.getpalette()
        if (stock.format != "PNG" or stock.mode != "P" or stock.size != (1024, 128)
                or not isinstance(alpha, bytes) or len(alpha) != 256 or rgb is None or len(rgb) != 768):
            raise ValueError(f"Unexpected skill cut-in PNG format for {label!r}.")
        bounds = stock.convert("RGBA").getbbox()
        if bounds is None:
            raise ValueError(f"Missing stock skill cut-in rectangle for {label!r}.")
        left, top, right, bottom = bounds
        width, height = right - left, bottom - top
        palette = list(zip(rgb[::3], rgb[1::3], rgb[2::3], alpha, strict=True))
        clear = palette.index((0, 0, 0, 0))
        opaque = [(index, rgba) for index, rgba in enumerate(palette) if rgba[3] == 255]
        edges = [(index, value) for index, value in enumerate(alpha) if value < 255]
        for size in range(112, 44, -2):
            face = ImageFont.truetype(str(font), size)
            stroke = max(3, round(size / 13))
            x0, y0, x1, y1 = face.getbbox(label, stroke_width=stroke)
            if x1 - x0 > width or y1 - y0 > height:
                continue

            canvas = Image.new("RGBA", (width, height))
            draw = ImageDraw.Draw(canvas)
            origin = ((width - x0 - x1) // 2, (height - y0 - y1) // 2)
            for thickness, color in (
                (stroke, "#3e3365"),
                (max(2, stroke - 2), "#f9c854"),
                (max(1, stroke - 4), "#ff6354"),
                (0, "#ffffff"),
            ):
                draw.text(origin, label, font=face, fill=color, stroke_width=thickness, stroke_fill=color)

            pixels = canvas.get_flattened_data()
            colors = {color: min(edges, key=lambda entry: abs(entry[1] - color[3]))[0]
                      if color[3] < 255 else min(opaque, key=lambda entry: sum(
                          (desired - actual) ** 2 for desired, actual in zip(color, entry[1], strict=True)
                      ))[0]
                      for color in set(pixels)}
            sprite = stock.copy()
            sprite.paste(clear, (0, 0, stock.width, stock.height))
            sprite.paste(Image.frombytes("P", canvas.size, bytes(colors[c] for c in pixels)), (left, top))
            result = _indexed_png(sprite, alpha)
            if len(result) <= capacity:
                return result
    raise ValueError(f"The English skill cut-in exceeds its original archive slot for {label!r}.")


def localize_battle_animation(archive: bytes, font: Path) -> bytes:
    """Preserve archive positions while localizing verified battle captions."""
    if hashlib.sha256(archive).hexdigest() != BATTLE_ANIMATION_SOURCE_SHA256:
        raise ValueError("The original battle animation archive does not match the verified donor.")
    body = expand_compressed_archive(archive, _ARCHIVE_SIZE)
    entry = _ATLAS_INDEX * ARCHIVE_RECORD.size
    _, kind, offset, length, index, name = ARCHIVE_RECORD.unpack_from(body, entry)
    next_offset = ARCHIVE_RECORD.unpack_from(body, entry + ARCHIVE_RECORD.size)[2]
    if (
        struct.unpack_from("<H", body)[0] != 82 or kind != 4 or index != _ATLAS_INDEX
        or name.split(b"\0", 1)[0] != b"battle_anm_num.png"
        or not 82 * ARCHIVE_RECORD.size <= offset < offset + length <= next_offset <= len(body)
    ):
        raise ValueError("Unexpected battle-number atlas index.")
    replacement = _localize_atlas(bytes(body[offset : offset + length]), font)
    if len(replacement) > next_offset - offset:
        raise ValueError("The English battle wave caption exceeds its original archive slot.")
    struct.pack_into("<I", body, entry + 8, len(replacement))
    end = max(length, len(replacement))
    body[offset : offset + end] = replacement.ljust(end, b"\0")
    found = set()
    for index in range(12, 52):
        entry = index * ARCHIVE_RECORD.size
        _, kind, offset, length, member_index, tag = ARCHIVE_RECORD.unpack_from(body, entry)
        next_offset = ARCHIVE_RECORD.unpack_from(body, entry + ARCHIVE_RECORD.size)[2]
        name = tag.split(b"\0", 1)[0]
        if (
            kind != 4 or member_index != index or name not in _CUT_IN_CAPTIONS or name in found
            or not 82 * ARCHIVE_RECORD.size <= offset < offset + length <= next_offset <= len(body)
        ):
            raise ValueError("Unexpected skill cut-in caption archive member.")
        found.add(name)
        replacement = _localize_cut_in(bytes(body[offset:offset + length]), _CUT_IN_CAPTIONS[name],
                                       font, next_offset - offset)
        struct.pack_into("<I", body, entry + 8, len(replacement))
        end = max(length, len(replacement))
        body[offset:offset + end] = replacement.ljust(end, b"\0")
    if found != _CUT_IN_CAPTIONS.keys():
        raise ValueError("The verified battle animation archive lacks skill cut-in captions.")
    return struct.pack("<I", 0x80000000 | len(body)) + body
