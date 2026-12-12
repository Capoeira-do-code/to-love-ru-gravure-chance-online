"""Offer one deterministic local ticket exchange using the stock Gacha screen."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
import struct
import time
from types import MappingProxyType
import zlib

import msgpack

from local_quest_banners import PNG_SIGNATURE, _WIDTH, _chunk
from local_gacha_art import render_banner
from profile_store import MAX_BALANCE
from revival_catalog import MasterTable, RevivalCatalog


SHOP_LIST = "/api/MemberShopGetList"
BUY_TICKET_EXCHANGE = "/api/MemberBuyGachaRare"
TICKET_EXCHANGE_ROUTES = frozenset({SHOP_LIST, BUY_TICKET_EXCHANGE})
TICKET_EXCHANGE_BANNER_PATH = "/web/bnr/gacha/local-ticket-exchange-v4.png"
TICKET_EXCHANGE_OFFER_ID = 99007001

_MASTER_OFFER = 19
_MASTER_POOL = 20
_REVISION_OFFSET = 2001
_TICKET = 7001
_RED_EGG = 1001
_COMMON_ITEM = 8
_GACHA_GROUP = 2
_GACHA_OFFER_KIND = 106
_TICKET_PAYMENT_KIND = 105
_RECEIPT = "local_ticket_exchange_redeemed"
_START = "2020-01-01 00:00:00"
_END = "2037-12-31 23:59:00"
_START_EPOCH = int(datetime.fromisoformat(_START).replace(tzinfo=timezone.utc).timestamp())
_END_EPOCH = int(datetime.fromisoformat(_END).replace(tzinfo=timezone.utc).timestamp())


class TicketExchangeError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _labels(english: bool) -> tuple[str, str]:
    if english:
        return "Ticket Exchange", "Exchange 1 Single Draw Ticket for 1 Red Egg. Once per guest."
    return "チケット交換", "単発ガチャ券1枚をレッドエッグ1個と交換できます。ゲストごとに1回。"


def _offer(english: bool) -> dict:
    title, details = _labels(english)
    # The single-draw branch of CYTaskGacha requires a nonzero inum and max.
    return {
        "sid": TICKET_EXCHANGE_OFFER_ID, "gid": _GACHA_GROUP, "did": 0, "idx": 0, "info": 0,
        "url": TICKET_EXCHANGE_BANNER_PATH, "sbj": title, "dsc": details,
        "iknd": _GACHA_OFFER_KIND, "iid": TICKET_EXCHANGE_OFFER_ID, "inum": 1, "max": 1,
        "pknd": _TICKET_PAYMENT_KIND, "pid": _TICKET, "pnum": 1,
        "lflg": False, "stime": _START_EPOCH, "etime": _END_EPOCH,
        "bnum": 0, "lmax": 0, "lnum": 0, "pri": 1,
    }


def _redeemed(account: Mapping[str, object]) -> bool:
    received = account.get(_RECEIPT, False)
    if type(received) is not bool:
        raise TicketExchangeError("invalid_ticket_exchange_receipt")
    return received


def _result() -> dict:
    return {"data": {"unit": [{
        "category": _COMMON_ITEM, "master_id": _RED_EGG, "new_flag": False, "new_chara": False,
        "to_box": False, "result_skip": False, "get_gacha_ticket": False,
    }]}}


def ticket_exchange_reply(
    path: str, parameters: Mapping[str, object], account: dict, *,
    balances: Mapping[int, int], english: bool, now: float | None = None,
) -> dict:
    """Dispatch an enabled exchange under the authenticated guest's inventory lock."""
    if path not in TICKET_EXCHANGE_ROUTES:
        raise KeyError(path)
    received = _redeemed(account)
    instant = time.time() if now is None else now
    is_open = _START_EPOCH <= instant < _END_EPOCH
    if path == SHOP_LIST:
        requested = (parameters.get(f"shop_group_id{index}") for index in range(9))
        includes_group = any(type(value) is int and value == _GACHA_GROUP for value in requested)
        rows = [_offer(english)] if includes_group and is_open and not received else []
        return {"data": {"data": rows}}

    offer_id, count = parameters.get("shop_id"), parameters.get("num")
    if type(offer_id) is not int or offer_id != TICKET_EXCHANGE_OFFER_ID:
        raise TicketExchangeError("unknown_local_ticket_offer")
    if type(count) is not int or count != 1:
        raise TicketExchangeError("invalid_ticket_exchange_count")
    if received:
        return _result()
    if not is_open:
        raise TicketExchangeError("local_ticket_offer_closed")
    tickets, eggs = balances.get(_TICKET, 0), balances.get(_RED_EGG, 0)
    if tickets < 1:
        raise TicketExchangeError("insufficient_single_draw_tickets")
    if eggs >= MAX_BALANCE:
        raise TicketExchangeError("red_egg_balance_full")
    account.setdefault("items", {}).update({str(_TICKET): tickets - 1, str(_RED_EGG): eggs + 1})
    account[_RECEIPT] = True
    return _result()


def _master_items(catalog: RevivalCatalog) -> dict:
    payload = catalog.tables[18].payload
    rows = msgpack.unpackb(payload, raw=False, strict_map_key=False)["data"]["data"]
    return {row["id"]: row for row in rows}


def _add_gacha_rows(
    catalog: RevivalCatalog, offers: list[dict], pool: list[dict], *, revision_offset: int,
) -> RevivalCatalog:
    count = msgpack.unpackb(catalog.master_count_payload, raw=False, strict_map_key=False)
    table_ids = count["data"]["id"]
    if (
        not isinstance(table_ids, list) or any(type(item) is not int for item in table_ids)
        or len(table_ids) != len(catalog.tables) or set(table_ids) != catalog.tables.keys()
        or (_MASTER_OFFER in catalog.tables) != (_MASTER_POOL in catalog.tables)
    ):
        raise ValueError("Invalid master index for local Gacha.")

    tables = {}
    additions = {_MASTER_OFFER: ("gacha_id", offers), _MASTER_POOL: ("id", pool)}
    for table_id in table_ids:
        table = catalog.tables[table_id]
        data = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)
        new_rows = []
        if table_id in additions:
            key, new_rows = additions.pop(table_id)
            rows = data["data"]["data"]
            if {row[key] for row in rows} & {row[key] for row in new_rows}:
                raise ValueError("Local Gacha row collides with an existing master row.")
            rows.extend(new_rows)
        revision = str(int(table.revision) + revision_offset)
        data["data"]["last_date"] = revision
        tables[table_id] = replace(
            table, revision=revision, row_count=table.row_count + len(new_rows),
            payload=msgpack.packb(data, use_bin_type=False),
        )

    revision = tables[table_ids[0]].revision
    for table_id, (_, rows) in additions.items():
        payload = msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False)
        tables[table_id] = MasterTable(table_id, revision, len(rows), payload)
    extended_count = msgpack.packb({"data": {"id": [*table_ids, *additions]}}, use_bin_type=False)
    return RevivalCatalog(extended_count, MappingProxyType(tables))


def with_ticket_exchange(catalog: RevivalCatalog, *, english: bool) -> RevivalCatalog:
    """Append the two local Gacha masters and refresh the native master revision."""
    if {_MASTER_OFFER, _MASTER_POOL} & catalog.tables.keys() or 18 not in catalog.tables:
        raise ValueError("Expected a Revival catalog without existing Gacha masters.")
    items = _master_items(catalog)
    ticket = items.get(_TICKET, {})
    egg = items.get(_RED_EGG, {})
    if ticket.get("category") != 7 or ticket.get("gacha") != 1 or egg.get("rarity") != 1:
        raise ValueError("Missing the verified Single Draw Ticket and Red Egg templates.")

    title, details = _labels(english)
    offer = {
        "gacha_id": TICKET_EXCHANGE_OFFER_ID, "banner_id": 0,
        "subject": title, "description": details,
        "gacha_kind": 0, "gacha_tbl_id": TICKET_EXCHANGE_OFFER_ID,
        # The lineup UI normalizes these relative rarity ratios.
        "rare_ratio_1": 1, **{f"rare_ratio_{rank}": 0 for rank in range(2, 8)},
        "limited_flg": 0, "start_time": _START, "end_time": _END, "update_date": _START,
    }
    pool = {
        "id": TICKET_EXCHANGE_OFFER_ID, "gacha_tbl_id": TICKET_EXCHANGE_OFFER_ID,
        "item_kind": _COMMON_ITEM, "item_id": _RED_EGG, "weight": 1, "param_id": 0,
    }
    return _add_gacha_rows(catalog, [offer], [pool], revision_offset=_REVISION_OFFSET)


@lru_cache(maxsize=1)
def render_ticket_exchange_banner(*, english: bool, revival_apk) -> bytes:
    return render_banner("ticket", english=english, revival_apk=revival_apk)


def _square_png(canvas: bytearray) -> bytes:
    stride = _WIDTH * 4
    scanlines = b"".join(b"\0" + canvas[offset:offset + stride] for offset in range(0, len(canvas), stride))
    header = struct.pack(">IIBBBBB", _WIDTH, _WIDTH, 8, 6, 0, 0, 0)
    return PNG_SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(scanlines)) + _chunk(b"IEND", b"")
