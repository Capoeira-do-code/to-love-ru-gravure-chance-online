"""Connected Friend Gacha using only verified common items from the installed client."""

from collections import Counter
from collections.abc import Mapping
from functools import lru_cache
from secrets import choice

from local_gacha_art import render_banner
from local_ticket_exchange import (
    _COMMON_ITEM, _END, _END_EPOCH, _GACHA_OFFER_KIND, _START, _START_EPOCH,
    _add_gacha_rows, _master_items,
)
from profile_store import MAX_BALANCE
from revival_catalog import RevivalCatalog


BUY_FRIEND_GACHA = "/api/MemberBuyGachaFriend"
FRIEND_GACHA_BANNER_PATH = "/web/bnr/gacha/local-friend-draw-v5.png"
PENDING_FRIEND_DRAW = "pending_friend_draw"

_OFFER_ID = 99002001
_BATCH_ID = 99002002
_GROUP_ID = 1
_PAYMENT_KIND = 103
_FRIEND_POINTS = 2
_PRICE = 20
_MAX_DRAWS = 10
_PRIZE_CATEGORIES = {
    **dict.fromkeys((1001, 1002, 1003, 1004, 1005), 1),  # Upgrade Eggs
    4001: 4,  # Energy Charge 10
    **dict.fromkeys((6001, 6016, 6031, 6046), 6),  # Pro Shot materials
}
_PRIZES = tuple(_PRIZE_CATEGORIES)


class FriendGachaError(ValueError):
    def __init__(self, reason: str, *, api_error_code: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = api_error_code


def _labels(english: bool) -> tuple[str, str]:
    if english:
        return "Friend Gacha (Local)", "20 Friend Points per draw. Ten prizes at 10% each: eggs, energy and Pro Shot materials."
    return "フレンドガチャ（ローカル）", "1回20フレンドポイント。エッグ、Eチャージ、ガチショット素材の全10種が各10％。"


def friend_gacha_offers(parameters: Mapping[str, object], *, english: bool) -> tuple[dict, ...]:
    groups = (parameters.get(f"shop_group_id{index}") for index in range(9))
    if not any(type(group) is int and group == _GROUP_ID for group in groups):
        return ()
    title, details = _labels(english)
    single = {
        "sid": _OFFER_ID, "gid": _GROUP_ID, "did": 0, "idx": 0, "info": 0,
        "url": FRIEND_GACHA_BANNER_PATH, "sbj": title, "dsc": details,
        "iknd": _GACHA_OFFER_KIND, "iid": _OFFER_ID, "inum": 1, "max": 1,
        "pknd": _PAYMENT_KIND, "pid": _FRIEND_POINTS, "pnum": _PRICE,
        "lflg": False, "stime": _START_EPOCH, "etime": _END_EPOCH,
        "bnum": 0, "lmax": 0, "lnum": 0, "pri": 2,
    }
    return single, dict(single, sid=_BATCH_ID, max=_MAX_DRAWS)


def _result(items: list[int]) -> dict:
    return {"data": {"unit": [{
        "category": _COMMON_ITEM, "master_id": item, "new_flag": False, "new_chara": False,
        "to_box": False, "result_skip": False,
    } for item in items]}}


def buy_friend_gacha(account: dict, balances: Mapping[int, int], parameters: Mapping[str, object]) -> dict:
    """Commit the prize and currency together under the profile inventory lock."""
    offer, count = parameters.get("shop_id"), parameters.get("num")
    if type(offer) is not int or offer not in (_OFFER_ID, _BATCH_ID):
        raise FriendGachaError("unknown_friend_gacha_offer")
    limit = 1 if offer == _OFFER_ID else _MAX_DRAWS
    if type(count) is not int or not 1 <= count <= limit:
        raise FriendGachaError("invalid_friend_gacha_count")
    if pending := account.get(PENDING_FRIEND_DRAW):
        if pending["shop_id"] != offer or len(pending["items"]) != count:
            raise FriendGachaError("friend_gacha_refresh_required")
        return _result(pending["items"])

    cost = _PRICE * count
    points = balances.get(_FRIEND_POINTS, 0)
    if points < cost:
        raise FriendGachaError("insufficient_friend_points", api_error_code=23000)
    items = [choice(_PRIZES) for _ in range(count)]
    prizes = {item: balances.get(item, 0) + quantity for item, quantity in Counter(items).items()}
    if any(balance > MAX_BALANCE for balance in prizes.values()):
        raise FriendGachaError("friend_gacha_prize_balance_full")

    changes = {str(item): balance for item, balance in prizes.items()}
    changes[str(_FRIEND_POINTS)] = points - cost
    account.setdefault("items", {}).update(changes)
    account[PENDING_FRIEND_DRAW] = {"shop_id": offer, "items": items}
    return _result(items)


def with_friend_gacha(catalog: RevivalCatalog, *, english: bool) -> RevivalCatalog:
    items = _master_items(catalog)
    if items.get(_FRIEND_POINTS, {}).get("category") != 0 or not all(
        items.get(item, {}).get("category") == category and items[item].get("rarity") == 1
        for item, category in _PRIZE_CATEGORIES.items()
    ):
        raise ValueError("Missing the verified Friend Gacha currency or prize templates.")
    title, details = _labels(english)
    offer = {
        "gacha_id": _OFFER_ID, "banner_id": 0, "subject": title, "description": details,
        "gacha_kind": 0, "gacha_tbl_id": _OFFER_ID,
        "rare_ratio_1": 1, **{f"rare_ratio_{rank}": 0 for rank in range(2, 8)},
        "limited_flg": 0, "start_time": _START, "end_time": _END, "update_date": _START,
    }
    pool = [{
        "id": _OFFER_ID + index, "gacha_tbl_id": _OFFER_ID, "item_kind": _COMMON_ITEM,
        "item_id": item, "weight": 1, "param_id": 0,
    } for index, item in enumerate(_PRIZES, 1)]
    return _add_gacha_rows(catalog, [offer], pool, revision_offset=16_002)


@lru_cache(maxsize=1)
def render_friend_gacha_banner(*, english: bool, revival_apk) -> bytes:
    return render_banner("friend", english=english, revival_apk=revival_apk)
