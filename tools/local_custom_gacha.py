"""Live, server-owned native rare draws. Only authenticated inventory edits settle draws."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from secrets import randbelow
from threading import Lock
from time import time
from uuid import uuid4

import msgpack

from local_costume_gacha import CostumeDrawError, deliver_costumes, draw_unit
from local_costume_inventory import LOCAL_COSTUME_REWARDS
from local_gacha_art import render_banner
from local_ticket_exchange import (
    _END, _END_EPOCH, _GACHA_GROUP, _GACHA_OFFER_KIND, _START, _START_EPOCH,
    _TICKET_PAYMENT_KIND, _master_items,
)
from profile_store import MAX_BALANCE

CONFIG_FILE = "custom-gacha.json"
PENDING_CUSTOM_DRAW = "pending_custom_draw"
_CURRENCY = (1, 2, 5, 7001, 7002)
_OFFER_BASE = 100_000_000
_OFFER_END = 900_000_000
# Supported Master18 inventory rows. The three virtual gem rows and internal
# accounting counters are not independent common-item rewards.
_COMMON = {1, 2, 4014, *(group * 1000 + n for group, size in enumerate(
    (0, 20, 5, 3, 5, 3, 75, 4, 2, 20)) for n in range(1, size + 1))}


@dataclass(frozen=True)
class Prize:
    kind: int
    id: int
    weight: int
    quantity: int


@dataclass(frozen=True)
class Draw:
    id: int
    title: str
    currency: int
    price: int
    multi: bool
    period: str
    limit: int
    prizes: tuple[Prize, ...]
    sid: int

    @property
    def banner(self):
        return f"/web/bnr/gacha/local-custom-{self.sid}.png"

    def usage(self, account, now):
        history = account.get("custom_draw_limits", {}).get(str(self.id), {})
        today = history.get("today", 0) if history.get("day") == now // 86400 else 0
        total = history.get("total", 0)
        used = today if self.period == "day" else total
        return today, total, max(0, self.limit - used) if self.limit else 10

    def choose(self):
        n = randbelow(sum(p.weight for p in self.prizes))
        for prize in self.prizes:
            n -= prize.weight
            if n < 0:
                return prize
        raise AssertionError("Invalid weighted draw.")


def is_custom_offer(value):
    return type(value) is int and _OFFER_BASE <= value < _OFFER_END


def number(value, lower, upper):
    return type(value) is int and lower <= value <= upper


def read_document(path: Path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(131073)
    except FileNotFoundError:
        return {"gachas": []}
    if len(raw) > 131072:
        raise ValueError("Custom Gacha file is too large.")
    return json.loads(raw.decode("utf-8-sig"))


def read_config(path: Path) -> tuple[Draw, ...]:
    return validate_config(read_document(path))


def validate_config(data) -> tuple[Draw, ...]:
    if not isinstance(data, dict) or data.keys() != {"gachas"} or not isinstance(data["gachas"], list) or len(data["gachas"]) > 12:
        raise ValueError("Use up to 12 custom Gachas.")
    ids, offers = set(), set()
    active = []
    for row in data["gachas"]:
        if (not isinstance(row, dict) or row.keys() != {
                "id", "enabled", "title", "currency", "price", "multi", "period", "limit", "prizes"}
                or not number(row["id"], 1, 2147483647) or row["id"] in ids
                or type(row["enabled"]) is not bool or type(row["multi"]) is not bool
                or not isinstance(row["title"], str) or not 1 <= len(row["title"]) <= 32
                or not row["title"].strip() or not row["title"].isprintable() or set(row["title"]) & {"<", ">"}
                or type(row["currency"]) is not int or row["currency"] not in _CURRENCY
                or not number(row["price"], 1, 999999) or not number(row["limit"], 0, 999999)
                or row["period"] not in ("day", "lifetime")
                or not isinstance(row["prizes"], list) or not 1 <= len(row["prizes"]) <= 64):
            raise ValueError("Invalid custom Gacha settings.")
        ids.add(row["id"])
        prizes, seen = [], set()
        for item in row["prizes"]:
            if (not isinstance(item, dict) or item.keys() != {"kind", "id", "quantity", "weight"}
                    or type(item["kind"]) is not int or item["kind"] not in (1, 8)
                    or type(item["id"]) is not int or item["id"] in seen
                    or item["id"] not in (LOCAL_COSTUME_REWARDS if item["kind"] == 1 else _COMMON)
                    or not number(item["weight"], 1, 100000)
                    or not number(item["quantity"], 1, 1 if item["kind"] == 1 else 9999)):
                raise ValueError("Invalid custom prize, quantity or weight.")
            prizes.append(Prize(**item))
            seen.add(item["id"])
        # An old client cannot buy a changed pool or pay a newly increased price.
        # The stable admin id, separate from the offer id, keeps usage across edits.
        digest = sha256(json.dumps(row, sort_keys=True).encode("ascii")).digest()
        sid = _OFFER_BASE + 2 * (int.from_bytes(digest[:4], "big") % ((_OFFER_END - _OFFER_BASE) // 2))
        if sid in offers:
            raise ValueError("Conflicting custom Gacha IDs.")
        offers.add(sid)
        if row["enabled"]:
            active.append(Draw(row["id"], row["title"], row["currency"], row["price"], row["multi"],
                               row["period"], row["limit"], tuple(prizes), sid))
    return tuple(active)


def reject(reason):
    raise CostumeDrawError(reason, api_error_code=23000)


class CustomGachas:
    def __init__(self, state_dir, catalog, apk, english):
        self.path = state_dir / CONFIG_FILE
        self.lock = Lock()
        self.stamp = None
        self.active = ()
        self.items = _master_items(catalog)
        self.outfits = {r["id"]: r for r in msgpack.unpackb(catalog.tables[1].payload, raw=False)["data"]["data"]}
        self.english = english
        self.apk = apk

    def current(self):
        with self.lock:
            try:
                stat = self.path.stat()
                stamp = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
                if stamp != self.stamp:
                    self.active = read_config(self.path)
                    self.stamp = stamp
            except (OSError, ValueError, RecursionError):
                # If an administrator removes or damages the file, close all
                # custom offers immediately. Stock Gachas remain available.
                self.active, self.stamp = (), None
            return self.active

    def captions(self, draw):
        name = self.items[draw.currency]["name"]
        if self.english:
            if draw.price == 1 and name.endswith("s"):
                name = name[:-1]
            limit = ("No limit" if not draw.limit else
                     f"{draw.limit} per day (UTC)" if draw.period == "day" else f"{draw.limit} per account")
            pool = "1 prize" if len(draw.prizes) == 1 else f"{len(draw.prizes)} prizes"
            return draw.title, f"{draw.price} {name} per draw", f"{pool} · {limit}"
        limit = "回数無制限" if not draw.limit else ("1日" if draw.period == "day" else "合計") + f"{draw.limit}回まで"
        return draw.title, f"1回 {name} ×{draw.price}", f"全{len(draw.prizes)}種・{limit}"

    @lru_cache(maxsize=12)
    def _render(self, draw):
        featured = sorted(draw.prizes, key=lambda prize: prize.weight, reverse=True)
        return render_banner("custom", english=self.english, revival_apk=self.apk, custom=self.captions(draw),
                             prizes=tuple((p.id, p.quantity) for p in featured))

    def banner(self, path):
        if path.startswith("/web/bnr/gacha/local-custom-"):
            for draw in self.current():
                if path == draw.banner:
                    return self._render(draw), "local_custom_gacha_banner"

    def description(self, draw):
        _, cost, limit = self.captions(draw)
        quantities = ", ".join(f"{self.items[p.id]['name']} ×{p.quantity}" for p in draw.prizes if p.quantity > 1)
        return " · ".join(filter(None, (cost, limit, quantities)))[:240]

    def rows(self, active, table):
        for index, draw in enumerate(active):
            ratios = Counter()
            for position, prize in enumerate(draw.prizes):
                if table == 20:
                    yield {"id": 1_100_000_000 + 64 * index + position, "gacha_tbl_id": draw.sid,
                           "item_kind": prize.kind, "item_id": prize.id, "weight": prize.weight, "param_id": 0}
                else:
                    source = self.outfits if prize.kind == 1 else self.items
                    ratios[source[prize.id]["rarity"]] += prize.weight
            if table == 19:
                yield {"gacha_id": draw.sid, "banner_id": 0, "subject": draw.title,
                       "description": self.description(draw), "gacha_kind": 0, "gacha_tbl_id": draw.sid,
                       **{f"rare_ratio_{r}": ratios[r] for r in range(1, 8)}, "limited_flg": 0,
                       "start_time": _START, "end_time": _END, "update_date": _START}

    def offers(self, account, parameters):
        now = int(time())
        if not _START_EPOCH <= now < _END_EPOCH or not any(
            type(value) is int and value == _GACHA_GROUP
            for value in (parameters.get(f"shop_group_id{i}") for i in range(9))
        ):
            return
        for index, draw in enumerate(self.current()):
            _, _, left = draw.usage(account, now)
            if not left:
                continue
            offer = {
                "sid": draw.sid, "gid": _GACHA_GROUP, "did": 0, "idx": 0, "info": 0,
                "url": draw.banner, "sbj": draw.title, "dsc": self.description(draw),
                "iknd": _GACHA_OFFER_KIND, "iid": draw.sid, "inum": 1, "max": 1,
                "pknd": _TICKET_PAYMENT_KIND, "pid": draw.currency, "pnum": draw.price,
                "lflg": False, "stime": _START_EPOCH, "etime": _END_EPOCH,
                "bnum": 0, "lmax": 0, "lnum": 0, "pri": 3 + index,
            }
            yield offer
            if draw.multi and left > 1:
                yield dict(offer, sid=draw.sid + 1, max=min(left, 10))

    def buy(self, account, balances, parameters, wardrobe, maximum):
        offer, count = parameters.get("shop_id"), parameters.get("num")
        if not is_custom_offer(offer) or not number(count, 1, 10):
            reject("invalid_custom_draw")
        draw = next((d for d in self.current() if offer == d.sid or (d.multi and offer == d.sid + 1)), None)
        now = int(time())
        if not draw or (offer == draw.sid and count != 1) or not _START_EPOCH <= now < _END_EPOCH:
            reject("custom_draw_closed")
        if receipt := account.get(PENDING_CUSTOM_DRAW):
            if receipt["shop_id"] != offer or receipt["count"] != count:
                reject("custom_draw_refresh_required")
            return {"data": {"unit": receipt["units"]}}
        today, total, left = draw.usage(account, now)
        if count > left:
            reject("custom_draw_limit")
        cost = draw.price * count
        if balances.get(draw.currency, 0) < cost:
            reject("insufficient_custom_draw_currency")
        prizes = [draw.choose() for _ in range(count)]
        changes = Counter()
        changes[draw.currency] -= cost
        costumes = []
        for prize in prizes:
            if prize.kind == 1:
                costumes.append(prize.id)
            else:
                changes[prize.id] += prize.quantity
        edits = {str(k): balances.get(k, 0) + v for k, v in changes.items()}
        if any(v < 0 or v > MAX_BALANCE for v in edits.values()):
            reject("custom_draw_inventory_full")
        if draw.currency == 5:
            if "gems" in account:
                account["gems"] = edits.pop("5")
            else:
                free, paid = balances.get(4, 0), balances.get(3, 0)
                if free + paid != balances[5]:
                    reject("invalid_gem_balance")
                edits.update({"4": max(0, free - cost), "3": paid - max(0, cost - free)})
        room = deliver_costumes(account, costumes, wardrobe, maximum, now, draw.title) if costumes else 0
        units = []
        for prize in prizes:
            units.append(draw_unit(prize.kind, prize.id, prize.kind == 1 and room <= 0))
            if prize.kind == 1:
                room -= 1
        account.setdefault("items", {}).update(edits)
        account.setdefault("custom_draw_limits", {})[str(draw.id)] = {
            "day": now // 86400, "today": today + count, "total": total + count,
        }
        account[PENDING_CUSTOM_DRAW] = {
            "id": uuid4().hex, "shop_id": offer, "gacha_id": draw.id, "title": draw.title,
            "currency": draw.currency, "cost": cost, "count": count, "units": units,
            "prizes": [{"id": p.id, "kind": p.kind, "quantity": p.quantity} for p in prizes],
        }
        return {"data": {"unit": units}}
