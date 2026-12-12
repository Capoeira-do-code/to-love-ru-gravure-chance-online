"""Recover the pinned Revival APK's initial guest and inventory responses."""

from __future__ import annotations

import base64
import struct

import msgpack

from revival_catalog import RevivalCatalogError, RevivalDex, decode_revival_reply


_GAME = "Llib/smart/frame/game/"

# Offsets are DEX code units in EmbeddedApi.handle. Earlier handlers replace
# some of its responses, so only use the relevant literal branches below.
_LITERAL_ROUTES = {
    "/api/MemberLogin": 0x005A,
    "/api/MemberGetGravureItems": 0x007C,
    "/api/MemberCheckCommonItem": 0x00AF,
    "/api/MemberPresentCheck": 0x0104,
    "/api/MemberFriendGetRequestList": 0x0115,
    "/api/MemberGetTutorial": 0x0126,
    "/api/MemberCheckMissionClear": 0x0159,
    "/api/MemberFriendGetList": 0x016A,
    "/api/MemberFriendGetInviteList": 0x017B,
    "/api/SysBonusGetList": 0x018C,
    "/api/MemberShopGetList": 0x019D,
    "/api/MemberBoxGetList": 0x01AE,
    "/api/MemberGetMission": 0x01D0,
}

# Field-name and value constant pairs in EmbeddedTutorial.memberState. The
# guest name and current stamina timestamp are supplied by the local caller.
_PROFILE_CONSTANTS = (
    (0x0006, 0x0008),  # friend_message
    (0x0013, 0x000D),  # friend_code
    (0x001E, 0x0018),  # lv
    (0x0029, 0x0023),  # unit_max
    (0x0034, 0x002E),  # costume_max
    (0x003F, 0x0039),  # friend_max
    (0x004A, 0x0044),  # stamina
    (0x004F, 0x0044),  # stamina_max
    (0x006A, 0x0064),  # cost_max
    (0x0076, 0x006F),  # experience
    (0x0080, 0x007B),  # experience_next
    (0x0085, 0x007B),  # res_0
    (0x008A, 0x007B),  # res_1
    (0x0095, 0x008F),  # charge_point
    (0x009A, 0x008F),  # money_point
    (0x009F, 0x00A1),  # last_buy
    (0x00A6, 0x007B),  # res_2
    (0x00AB, 0x007B),  # res_3
    (0x00B0, 0x007B),  # buyquest_id
    (0x00B5, 0x00A1),  # buyquest_time
    (0x00BA, 0x007B),  # res_4
    (0x00BF, 0x0008),  # device_token
    (0x00C4, 0x00C6),  # member_id
)


def _constant(dex: RevivalDex, code: memoryview, offset: int) -> int | str:
    """Read one const instruction at a location in the pinned DEX."""
    position = offset * 2
    instruction, = struct.unpack_from("<H", code, position)
    opcode = instruction & 0xFF
    if opcode == 0x1A:
        return dex.string(struct.unpack_from("<H", code, position + 2)[0])
    if opcode == 0x12:
        value = instruction >> 12
        return value - 16 if value >= 8 else value
    if opcode in (0x13, 0x16):
        return struct.unpack_from("<h", code, position + 2)[0]
    if opcode in (0x14, 0x17):
        return struct.unpack_from("<i", code, position + 2)[0]
    raise RevivalCatalogError(f"Expected a Revival constant at code unit {offset:#x}.")


def _literal_responses(dex: RevivalDex) -> dict[str, dict[str, object]]:
    code = dex.method_code(_GAME + "EmbeddedApi;", "handle")
    replies = {}
    for route, offset in _LITERAL_ROUTES.items():
        if _constant(dex, code, offset) != route:
            raise RevivalCatalogError(f"The embedded response branch for {route} did not match.")
        literal = _constant(dex, code, offset + 8)
        if not isinstance(literal, str):
            raise RevivalCatalogError(f"Expected a response literal for {route}.")
        replies[route] = decode_revival_reply(literal)

    gravure = replies["/api/MemberGetGravureItems"]["data"]
    rows = gravure.get("data") if isinstance(gravure, dict) else None
    if not isinstance(rows, list) or len(rows) != 1072 or any(not isinstance(row, dict) for row in rows):
        raise RevivalCatalogError("Invalid embedded Gravure inventory.")
    return replies


def _member_profile(dex: RevivalDex) -> dict[str, object]:
    code = dex.method_code(_GAME + "EmbeddedTutorial;", "memberState")
    values = {}
    for key_offset, value_offset in _PROFILE_CONSTANTS:
        key = _constant(dex, code, key_offset)
        if not isinstance(key, str) or key in values:
            raise RevivalCatalogError("Invalid embedded guest profile field.")
        values[key] = _constant(dex, code, value_offset)
    return values


def _read_fixtures(dex: RevivalDex, owner: str) -> dict[str, object]:
    encoded = dex.concatenated_string(
        _GAME + owner + ";", "bytes", trailing_decode=(_GAME + "EmbeddedWire;", "decode64")
    )
    try:
        packed = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        fixture = msgpack.unpackb(packed, raw=False, strict_map_key=False)
    except (ValueError, msgpack.UnpackException):
        raise RevivalCatalogError(f"Invalid embedded data in {owner}.") from None
    if not isinstance(fixture, dict):
        raise RevivalCatalogError(f"The embedded data in {owner} is missing its map.")
    return fixture


def _card_fixtures(dex: RevivalDex) -> tuple[list[dict], list[list[int]]]:
    fixture = _read_fixtures(dex, "EmbeddedCardFixtures")
    cards = fixture.get("seed")
    if (
        not isinstance(cards, list)
        or len(cards) != 7
        or any(not isinstance(row, dict) or type(row.get("u_id")) is not int for row in cards)
        or {row["u_id"] for row in cards} != set(range(1, 8))
    ):
        raise RevivalCatalogError("Invalid embedded starter cards.")

    common = fixture.get("common_items")
    if (
        not isinstance(common, list)
        or len(common) != 143
        or any(
            not isinstance(pair, list) or len(pair) != 2 or any(type(value) is not int for value in pair)
            for pair in common
        )
        or len({pair[0] for pair in common}) != len(common)
    ):
        raise RevivalCatalogError("Invalid embedded common items.")
    # EmbeddedCards.list reads the byte-for-byte records in SQLite ID order.
    return sorted(cards, key=lambda row: row["u_id"]), common


def _characters(dex: RevivalDex) -> list[dict[str, object]]:
    code = dex.method_code(_GAME + "EmbeddedCards;", "getCharacter")
    first_id = _constant(dex, code, 0x0029)
    last_id = _constant(dex, code, 0x002B)
    level = _constant(dex, code, 0x003E)
    closeness = _constant(dex, code, 0x0049)
    initial_selection = _constant(dex, code, 0x0068)
    if not all(isinstance(value, int) for value in (first_id, last_id, level, closeness, initial_selection)):
        raise RevivalCatalogError("Invalid embedded starter character data.")
    return [
        {
            "character_id": character_id,
            "closeness_level": level,
            "closeness": closeness,
            "new_chara": bool(first_id),
            "costume_model_id": initial_selection,
            "precious_id": initial_selection,
            "ecstasy_skill_id": initial_selection,
            "ecstasy_count": initial_selection,
            "background_master_id": initial_selection,
        }
        for character_id in range(first_id, last_id + 1)
    ]


def load_revival_profile_data(dex: RevivalDex) -> dict[str, dict[str, object]]:
    """Load actual reply maps for an unmodified guest from the pinned donor.

    A caller must supply the guest name and current stamina timestamp to the
    MemberGetMyState map. Inventory rows represent the initial offline profile.
    """
    replies = _literal_responses(dex)
    cards, common = _card_fixtures(dex)
    # EmbeddedCards.handleAt replaces item 1's count before
    # returning the fixture list to the client.
    common_items = [
        {"item_id": item_id, "item_count": 999_999_999 if item_id == 1 else count}
        for item_id, count in common
    ]
    replies["/api/MemberGetMyState"] = {"data": _member_profile(dex)}
    replies["/api/MemberCardGetList"] = {"data": {"data": cards}}
    replies["/api/MemberGetCommonItem"] = {"data": {"data": common_items}}
    replies["/api/MemberGetCharacter"] = {"data": {"data": _characters(dex)}}
    return replies


def _character_records(fixture: dict[str, object], field: str) -> dict[int, list[int]]:
    records = fixture.get(field)
    if (
        not isinstance(records, list)
        or len(records) != 8
        or any(
            not isinstance(items, list) or any(type(item) is not int or not 0 < item < 2**32 for item in items)
            for items in records
        )
    ):
        raise RevivalCatalogError(f"Invalid embedded {field}.")
    return dict(enumerate(records, start=1))


def load_revival_costume_records(dex: RevivalDex) -> dict[int, dict[str, object]]:
    """Load each character's original donor reply, in the donor's record order."""
    records = _character_records(_read_fixtures(dex, "EmbeddedCardFixtures"), "costume_records")
    return {character_id: {"data": {"data": items}} for character_id, items in records.items()}


def load_revival_communication_options(dex: RevivalDex) -> dict[str, dict[int, frozenset[int]]]:
    """Load the donor's per-character wardrobe and background selections."""
    fixture = _read_fixtures(dex, "EmbeddedCardFixtures")
    return {
        option: {character_id: frozenset(items) for character_id, items in _character_records(fixture, field).items()}
        for option, field in (
            ("costume_model_id", "commu_costume_records"),
            ("background_master_id", "commu_background_records"),
        )
    }


def load_revival_quest_list(dex: RevivalDex) -> dict[str, object]:
    """Load the donor's quest menu for a guest with no cleared stages."""
    menu = _read_fixtures(dex, "EmbeddedQuestFixtures").get("menu")
    if not isinstance(menu, dict) or len(menu) != 37:
        raise RevivalCatalogError("Invalid embedded quest menu.")

    stage_ids = set()
    for area_id, area in menu.items():
        if (
            not isinstance(area_id, str) or not area_id.isascii() or not area_id.isdecimal()
            or not isinstance(area, dict) or set(area) != {"public_time", "over_public_time", "state", "stage"}
            or not isinstance(area["public_time"], str) or not isinstance(area["over_public_time"], str)
            or type(area["state"]) is not int or area["state"] != 0
            or not isinstance(area["stage"], list) or not area["stage"]
        ):
            raise RevivalCatalogError(f"Invalid embedded quest area {area_id!r}.")
        for stage in area["stage"]:
            if (
                not isinstance(stage, dict) or set(stage) != {"stage_id", "state", "c_cnt"}
                or any(type(value) is not int for value in stage.values())
                or stage["stage_id"] <= 0 or stage["stage_id"] in stage_ids
                or stage["state"] != 0 or stage["c_cnt"] != 0
            ):
                raise RevivalCatalogError(f"Invalid embedded quest stage in area {area_id}.")
            stage_ids.add(stage["stage_id"])
    if len(stage_ids) != 70:
        raise RevivalCatalogError("The embedded quest menu has an unexpected number of starter stages.")
    return {"data": {"data": menu}}
