"""Prepare English replies in the format of Revival's embedded catalog."""

import struct
from base64 import urlsafe_b64encode
from pathlib import Path

import msgpack

from local_help import local_help_rows
from revival_catalog import RevivalCatalog, load_revival_catalog, read_revival_dex
from revival_english import apply_english_catalog
from revival_precious_english import english_contest_title, english_precious_rows, read_precious_rows


MAX_REPLY_BYTES = 16 * 1024 * 1024

# These are the fields of EmbeddedContest.season() in the verified v014 DEX.
_TUTORIAL_CONTEST = {
    "id": 9999,
    "title": "チュートリアルコンテスト",
    "character_id": "0",
    "costume_id": "0",
    "pose_id": "0",
    "background_id": "0",
    "accessory_id": "0",
    "old_season_id": 1,
    "description": "",
    "contest_start_time": "2017-11-15 15:00:00",
    "contest_end_time": "9999-12-31 23:59:00",
    "open_ranking_time": "9999-12-31 23:59:00",
    "over_public_time": "9999-12-31 23:59:00",
    "debug_fg": 0,
}


def offline_help_binary() -> bytes:
    """Encode the two standalone guides for the native Master 23 binary importer."""
    rows = [row for row in local_help_rows(english=True) if row["help_id"] in (300, 200)]
    # Count, fields per record, then NUL-terminated field names and tagged values.
    data = bytearray(struct.pack("<I", len(rows)))
    for row in rows:
        data += struct.pack("<I", 4)
        for field in ("help_id", "parent_id", "subject", "description"):
            data += field.encode("ascii") + b"\0"
            value = row[field]
            if isinstance(value, int):
                data += struct.pack("<Bi", 5, value)
            else:
                data += b"\x0b" + value.encode("utf-8") + b"\0"
    # Revival v014's Java hash method supplies 32 zero bytes for native masters.
    return bytes(32) + data


_SEASONAL_FIRST_REWARDS = "Earn 5 gems per first clear."
_AREA_DESCRIPTIONS = {
    **dict.fromkeys(range(51, 64), _SEASONAL_FIRST_REWARDS),
    **dict.fromkeys((43, 49, 50), "Earn 100 coins per first clear."),
    44: "Red eggs can drop in battle.",
    45: "Blue eggs can drop in battle.",
    46: "Green eggs can drop in battle.",
    47: "Yellow eggs can drop in battle.",
    48: "Purple eggs can drop in battle.",
    64: "First-clear gems and SSR ticket.",
    65: "Poses, backdrops, and materials.",
    66: "Earn Love Max Drinks and gems.",
    73: "Each stage has different rewards.",
}
_ACCESSORY_AREA_IDS = frozenset(range(67, 73))
_AREA_TITLE_IDS = frozenset(range(51, 65)) | _ACCESSORY_AREA_IDS | {73}


def _offline_quest_text(catalog: RevivalCatalog) -> dict[int, bytes]:
    # These captions use the pinned offline first-reward rows and item names.
    poses = msgpack.unpackb(catalog.tables[4].payload, raw=False, strict_map_key=False)["data"]["data"]
    names = {row["id"]: row["name"] for row in poses}
    stages = {
        4000100: f"Earn the {names[11]} pose.",
        4000200: f"{names[26]} and an upgrade egg.",
        4000300: f"{names[35]} and Pro Shot items.",
        4015100: "5 Love Max Drinks and 5 gems.",
        4015200: "10 Love Max Drinks and 5 gems.",
    }
    payloads = {}
    for master_id, descriptions in ((10, stages), (24, _AREA_DESCRIPTIONS)):
        reply = msgpack.unpackb(catalog.tables[master_id].payload, raw=False, strict_map_key=False)
        for row in reply["data"]["data"]:
            row_id = row["id"]
            if row_id in descriptions:
                row["description"] = descriptions[row_id]
            if master_id == 24 and row_id in _AREA_TITLE_IDS:
                row["text_display_flag"] = 1
                if row_id in _ACCESSORY_AREA_IDS:
                    row["area_name"] = row["area_name"].replace(" Accessory Quest", "\nAccessory Quest")
        reply["data"]["last_date"] = str(int(reply["data"]["last_date"]) + 1)
        payloads[master_id] = msgpack.packb(reply, use_bin_type=False)
    return payloads


def embedded_master_replies(
    apk: Path, english_catalog: Path, *, with_quest_text: bool = False,
) -> dict[int, bytes]:
    """Build the text-bearing catalog replies for the pinned offline client."""
    dex = read_revival_dex(apk)
    stock = load_revival_catalog(dex)
    catalog = apply_english_catalog(stock, english_catalog)
    payloads = {}
    for master_id, table in catalog.tables.items():
        source_rows = msgpack.unpackb(stock.tables[master_id].payload, raw=False, strict_map_key=False)["data"]["data"]
        english_rows = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)["data"]["data"]
        # Some unchanged tables have extra rows or rewards assembled by the offline service.
        if source_rows != english_rows:
            payloads[master_id] = table.payload
    if with_quest_text:
        payloads.update(_offline_quest_text(catalog))
    season = dict(_TUTORIAL_CONTEST, title=english_contest_title(_TUTORIAL_CONTEST["title"]))
    for master_id, rows, date in (
        (29, english_precious_rows(read_precious_rows(dex)), "2026-10-19 00:00:00"),
        (34, [season], "2026-10-18 00:00:00"),
    ):
        payloads[master_id] = msgpack.packb({"data": {"data": rows, "last_date": date}}, use_bin_type=False)

    replies = {}
    for master_id, payload in payloads.items():
        encoded = urlsafe_b64encode(payload).rstrip(b"=")
        # The pinned Revival's private offline reply uses a zero-filled token.
        # The format here is only for those embedded replies.
        form = b"data=" + encoded + b"&token=" + b"0" * 64
        reply = urlsafe_b64encode(form).rstrip(b"=")
        if len(reply) > MAX_REPLY_BYTES:
            raise ValueError(f"Embedded master {master_id} exceeds the supported reply size.")
        replies[master_id] = reply
    return replies
