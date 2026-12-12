"""Local welcome rewards and mission rewards in the native present box."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from time import time

import msgpack

from local_costume_inventory import CostumeInventory, LOCAL_COSTUME_REWARDS
from local_stamina import GEM_ITEM_IDS
from profile_store import MAX_BALANCE
from revival_catalog import RevivalCatalog, RevivalCatalogError


BOX_LIST = "/api/MemberBoxGetList"
BOX_TO_HAND = "/api/MemberBoxToHand"
BOX_TO_HAND_ALL = "/api/MemberBoxToHandAll"
BOX_DELETE = "/api/MemberBoxDelete"
BOX_MUTATIONS = frozenset((BOX_TO_HAND, BOX_TO_HAND_ALL, BOX_DELETE))

_GIFT_ID = 1
_ITEM_ID = 1001
_ITEM_COUNT = 1
_ITEM_LIMIT = 999
_STATE_KEY = "local_welcome_gift"
_QUEUED = "local_presents"
_FIRST_QUEST_COSTUME_GIFT = 1_000_000_000


class PresentRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def validate_welcome_gift(catalog: RevivalCatalog) -> None:
    """Check that the donor contains the Red Egg used for the local gift."""
    table = catalog.tables.get(18)
    if table is None:
        raise RevivalCatalogError("Missing common item master for the local gift.")
    rows = msgpack.unpackb(table.payload, raw=False)["data"]["data"]
    if not any(
        row.get("id") == _ITEM_ID and row.get("category") == 1 and row.get("exp") == 100
        for row in rows
    ):
        raise RevivalCatalogError("Missing Red Egg (1001) for the local gift.")


def _gift_row(
    gift_id: int, subject: str, item_id: int, quantity: int, timestamp: int, *, item_kind: int = 8,
) -> dict:
    return {
        "id": gift_id,
        "message_kind": 2,  # The stock renderer uses the supplied subject for kind 2.
        "subject": subject,
        "message_param": "",
        "reg_time": timestamp,
        "update_time": timestamp,
        "get_limit_time": 0,
        "item_kind": item_kind,
        "item_id": item_id,
        "item_num": quantity,
    }


def _welcome(account: Mapping[str, object]) -> dict:
    registered_at = account.get("registered_at")
    timestamp = 0
    if isinstance(registered_at, str):
        try:
            date = datetime.strptime(registered_at, "%Y-%m-%d %H:%M:%S")
            timestamp = max(0, int(date.replace(tzinfo=timezone.utc).timestamp()))
        except ValueError:
            pass
    return _gift_row(_GIFT_ID, "Local welcome gift", _ITEM_ID, _ITEM_COUNT, timestamp)


def queue_present(account: dict, gift_id: int, subject: str, item_id: int, quantity: int, timestamp: int) -> None:
    """Record one durable common-item delivery under the profile lock."""
    queued = account.setdefault(_QUEUED, {})
    key = str(gift_id)
    if not 1 < gift_id < (1 << 32) or key in queued:
        raise PresentRequestError("duplicate_local_present")
    queued[key] = {"reward": _gift_row(gift_id, subject, item_id, quantity, timestamp)}


def queue_costume_present(account: dict, template: int, timestamp: int, *, subject: str = "Quest costume reward") -> int:
    if template not in LOCAL_COSTUME_REWARDS:
        raise PresentRequestError("unknown_costume_reward_template")
    queued = account.setdefault(_QUEUED, {})
    gift_id = 1 + max(_FIRST_QUEST_COSTUME_GIFT - 1, max((int(key) for key in queued), default=0))
    if gift_id >= 1 << 31:
        raise PresentRequestError("no_available_costume_present")
    queued[str(gift_id)] = {"reward": _gift_row(
        gift_id, subject, template, 1, timestamp, item_kind=1,
    )}
    return gift_id


def present_list(
    account: Mapping[str, object],
    *,
    subject_renderers: tuple[Callable[[Mapping[str, object]], str | None], ...] = (),
) -> dict[str, object]:
    rows = [_welcome(account)] if _STATE_KEY not in account else []
    rows.extend(gift["reward"] for gift in account.get(_QUEUED, {}).values() if "state" not in gift)
    if subject_renderers:
        for index, row in enumerate(rows):
            if row.get("message_kind") != 2 or type(row.get("id")) is not int:
                continue
            for render in subject_renderers:
                if (subject := render(row)) is not None:
                    rows[index] = dict(row, subject=subject)
                    break
    return {"data": {"data": rows}}


def mutate_present(
    path: str,
    account: dict,
    parameters: Mapping[str, object],
    balances: Mapping[int, int],
    *, wardrobe: CostumeInventory | None = None, costume_max: int = 0,
) -> dict[str, object]:
    """Update the gifts and inventory together inside the caller's profile lock."""
    if path not in BOX_MUTATIONS:
        raise PresentRequestError("unknown_present_operation")
    queued = account.get(_QUEUED, {})
    pending = present_list(account)["data"]["data"]
    bulk = path == BOX_TO_HAND_ALL
    if not bulk:
        gift_id = parameters.get("id")
        if type(gift_id) is not int or (gift_id != _GIFT_ID and str(gift_id) not in queued):
            raise PresentRequestError("unknown_present_id")
        pending = [row for row in pending if row["id"] == gift_id]

    if path != BOX_DELETE and pending:
        if bulk:
            pending.sort(key=lambda row: (row["reg_time"], row["id"]))
        claimed = []
        changes = {}
        costumes = []
        costume_slots = None
        for row in pending:
            if row["item_kind"] == 8:
                item_id = row["item_id"]
                key = str(item_id)
                balance = changes.get(key, balances.get(item_id, 0))
                if type(balance) is not int or balance < 0:
                    raise PresentRequestError("invalid_present_item_balance")
                total = balance + row["item_num"]
                paid, free, aggregate = GEM_ITEM_IDS
                limit = MAX_BALANCE if item_id in (1, 2, free) else _ITEM_LIMIT
                if item_id == free:
                    limit -= balances.get(paid, 0)
                if total > limit:
                    if bulk:
                        continue
                    raise PresentRequestError("present_inventory_full")
                changes[key] = total
            elif row["item_kind"] == 1 and row["item_num"] == 1:
                if wardrobe is None:
                    raise PresentRequestError("unavailable_costume_present")
                if bulk:
                    if costume_slots is None:
                        costume_slots = wardrobe.space(account, costume_max)
                    if len(costumes) >= costume_slots:
                        continue
                costumes.append(row["item_id"])
            else:
                raise PresentRequestError("unknown_present_item_kind")
            claimed.append(row)
        if costumes:
            wardrobe.grant(account, tuple(costumes), timestamp=int(time()), maximum=costume_max)
        if changes:
            paid, free, aggregate = GEM_ITEM_IDS
            if str(free) in changes:
                if "gems" in account:
                    account["gems"] = changes.pop(str(free))
                else:
                    changes[str(aggregate)] = changes[str(free)] + balances.get(paid, 0)
            account.setdefault("items", {}).update(changes)
        pending = claimed

    state = "deleted" if path == BOX_DELETE else "claimed"
    for row in pending:
        if row["id"] == _GIFT_ID:
            account[_STATE_KEY] = state
        else:
            queued[str(row["id"])]["state"] = state
    return {"data": {}}
