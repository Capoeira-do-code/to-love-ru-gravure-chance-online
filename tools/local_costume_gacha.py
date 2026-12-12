"""Spend an earned SSR ticket on an outfit from one of the five elements."""

from collections.abc import Mapping
from functools import lru_cache
from secrets import choice
from time import time
from uuid import uuid4

import msgpack

from local_costume_inventory import CostumeInventory, SSR_DRAW_COSTUMES
from local_present import queue_costume_present
from local_gacha_art import render_banner
from local_ticket_exchange import (
    _END, _END_EPOCH, _GACHA_GROUP, _GACHA_OFFER_KIND, _START, _START_EPOCH,
    _TICKET_PAYMENT_KIND, _add_gacha_rows, _master_items,
)
from revival_catalog import RevivalCatalog


COSTUME_GACHA_OFFER = 99007002
COSTUME_GACHA_BATCH = 99007003
COSTUME_GACHA_BANNER_PATH = "/web/bnr/gacha/local-ssr-costume-draw-v5.png"
PENDING_COSTUME_DRAW = "pending_costume_draw"
_SSR_TICKET = 7002
_COSTUME = 1
_SSR = 4


class CostumeDrawError(ValueError):
    def __init__(self, reason: str, *, api_error_code: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = api_error_code


def _copy(english: bool) -> tuple[str, str]:
    if english:
        return "SSR Costume Draw", "Draw up to 10 times. Each draw uses 1 Guaranteed SSR Ticket. Five outfits at 20% each."
    return "SSR衣装ガチャ", "1回につきSSR確定ガチャ券1枚、最大10連。SSR衣装5種がそれぞれ20％。"


def costume_gacha_offers(parameters: Mapping[str, object], *, english: bool) -> tuple[dict, ...]:
    requested = (parameters.get(f"shop_group_id{index}") for index in range(9))
    if not any(type(group) is int and group == _GACHA_GROUP for group in requested):
        return ()
    if not _START_EPOCH <= time() < _END_EPOCH:
        return ()
    title, details = _copy(english)
    single = {
        "sid": COSTUME_GACHA_OFFER, "gid": _GACHA_GROUP, "did": 0, "idx": 0, "info": 0,
        "url": COSTUME_GACHA_BANNER_PATH, "sbj": title, "dsc": details,
        "iknd": _GACHA_OFFER_KIND, "iid": COSTUME_GACHA_OFFER, "inum": 1, "max": 1,
        "pknd": _TICKET_PAYMENT_KIND, "pid": _SSR_TICKET, "pnum": 1,
        "lflg": False, "stime": _START_EPOCH, "etime": _END_EPOCH,
        "bnum": 0, "lmax": 0, "lnum": 0, "pri": 0,
    }
    return single, dict(single, sid=COSTUME_GACHA_BATCH, max=10)


def _result(receipt: Mapping[str, object]) -> dict:
    if "units" in receipt:
        return {"data": {"unit": receipt["units"]}}
    # Pre-batch receipts can still be replayed after an upgrade.
    return {"data": {"unit": [{
        "category": _COSTUME, "master_id": receipt["template"], "new_flag": False, "new_chara": False,
        "to_box": receipt["to_box"], "result_skip": False, "get_gacha_ticket": False,
    }]}}


def deliver_costumes(account, prizes, wardrobe, costume_max, now, subject):
    """Grant available slots in order and mark individual overflow results as gifts."""
    room = wardrobe.space(account, costume_max)
    wardrobe.grant(account, tuple(prizes[:room]), timestamp=now, maximum=costume_max)
    for template in prizes[room:]:
        queue_costume_present(account, template, now, subject=subject)
    return room


def draw_unit(kind, item_id, to_box=False):
    return {"category": kind, "master_id": item_id, "new_flag": False, "new_chara": False,
            "to_box": to_box, "result_skip": False, "get_gacha_ticket": False}


def buy_costume_draw(
    account: dict, balances: Mapping[int, int], parameters: Mapping[str, object], *,
    wardrobe: CostumeInventory, costume_max: int, english: bool,
) -> dict:
    """Settle the ticket, prize and replay receipt in the same profile edit."""
    offer, count = parameters.get("shop_id"), parameters.get("num")
    if (type(offer) is not int or offer not in (COSTUME_GACHA_OFFER, COSTUME_GACHA_BATCH)
            or type(count) is not int or not 1 <= count <= (1 if offer == COSTUME_GACHA_OFFER else 10)):
        raise CostumeDrawError("invalid_ssr_costume_draw")
    if receipt := account.get(PENDING_COSTUME_DRAW):
        if receipt.get("shop_id", COSTUME_GACHA_OFFER) != offer or receipt.get("count", 1) != count:
            raise CostumeDrawError("ssr_costume_draw_refresh_required", api_error_code=23000)
        return _result(receipt)
    now = int(time())
    if not _START_EPOCH <= now < _END_EPOCH:
        raise CostumeDrawError("ssr_costume_draw_closed")
    amount = balances.get(_SSR_TICKET, 0)
    if amount < count:
        raise CostumeDrawError("insufficient_ssr_draw_tickets", api_error_code=23000)

    prizes = [choice(SSR_DRAW_COSTUMES) for _ in range(count)]
    room = deliver_costumes(account, prizes, wardrobe, costume_max, now, _copy(english)[0])
    receipt = {"id": uuid4().hex, "shop_id": offer, "count": count,
               "units": [draw_unit(_COSTUME, prize, index >= room) for index, prize in enumerate(prizes)]}
    account.setdefault("items", {})[str(_SSR_TICKET)] = amount - count
    account[PENDING_COSTUME_DRAW] = receipt
    return _result(receipt)


def with_costume_gacha(catalog: RevivalCatalog, *, english: bool) -> RevivalCatalog:
    ticket = _master_items(catalog).get(_SSR_TICKET, {})
    outfits = {
        row["id"]: row for row in msgpack.unpackb(catalog.tables[1].payload, raw=False)["data"]["data"]
    }
    if ticket.get("category") != 7 or ticket.get("gacha") != 2 or not all(
        outfits.get(template, {}).get("attr_1") == element and outfits[template].get("rarity") == _SSR
        for element, template in enumerate(SSR_DRAW_COSTUMES, 1)
    ):
        raise ValueError("Missing the verified SSR ticket or one of the five SSR outfit templates.")
    title, details = _copy(english)
    offer = {
        "gacha_id": COSTUME_GACHA_OFFER, "banner_id": 0, "subject": title, "description": details,
        "gacha_kind": 0, "gacha_tbl_id": COSTUME_GACHA_OFFER,
        **{f"rare_ratio_{rank}": int(rank == _SSR) for rank in range(1, 8)},
        "limited_flg": 0, "start_time": _START, "end_time": _END, "update_date": _START,
    }
    prizes = [{
        "id": COSTUME_GACHA_OFFER * 10 + element, "gacha_tbl_id": COSTUME_GACHA_OFFER,
        "item_kind": _COSTUME, "item_id": template, "weight": 1, "param_id": 0,
    } for element, template in enumerate(SSR_DRAW_COSTUMES, 1)]
    return _add_gacha_rows(catalog, [offer], prizes, revision_offset=100_003)


@lru_cache(maxsize=1)
def render_costume_gacha_banner(*, english: bool, revival_apk) -> bytes:
    return render_banner("costume", english=english, revival_apk=revival_apk)
