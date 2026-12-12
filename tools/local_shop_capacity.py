"""Native Shop capacity purchases using only a guest's existing virtual gems."""

from collections.abc import Mapping
from types import MappingProxyType

from local_stamina import debit_virtual_gem


BUY_STORAGE = "/api/MemberBuyUnitSlot"
BUY_FRIEND_SLOT = "/api/MemberBuyFriendSlot"
CAPACITY_PURCHASES = frozenset((BUY_STORAGE, BUY_FRIEND_SLOT))
PENDING_CAPACITY_PURCHASE = "pending_capacity_purchase"
CARD_CAPACITY = "unit_max"
COSTUME_CAPACITY = "costume_max"
FRIEND_CAPACITY = "friend_max"
# Stock starts at 100 photos and 10 friends. Allow the complete recovered wardrobe.
STARTING_CAPACITIES = MappingProxyType({CARD_CAPACITY: 100, COSTUME_CAPACITY: 950, FRIEND_CAPACITY: 10})
CAPACITY_LIMITS = MappingProxyType({CARD_CAPACITY: 500, COSTUME_CAPACITY: 1000, FRIEND_CAPACITY: 100})

_SLOT_STEP = 5


class CapacityError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = 23001 if reason == "shop_capacity_already_maximum" else None


def capacity(account: Mapping[str, object], field: str, baseline: int) -> int:
    count = account.get(field, baseline)
    if type(count) is not int or not 0 < count < (1 << 32):
        raise CapacityError("invalid_shop_capacity")
    return count


def purchase_capacity(
    path: str, parameters: Mapping[str, object], account: dict, defaults: Mapping[str, object],
    balances: Mapping[int, int], *, ceilings: Mapping[str, int] = CAPACITY_LIMITS,
) -> dict:
    """Update the capacity and its one-gem payment in the same locked draft."""
    if parameters or path not in CAPACITY_PURCHASES:
        raise CapacityError("invalid_shop_capacity_request")
    pending = account.get(PENDING_CAPACITY_PURCHASE)
    if pending is not None:
        if pending["path"] != path:
            raise CapacityError("shop_capacity_refresh_required")
        return {"data": {}}

    fields = (FRIEND_CAPACITY,) if path == BUY_FRIEND_SLOT else (COSTUME_CAPACITY, CARD_CAPACITY)
    limits = {}
    for field in fields:
        maximum = min(CAPACITY_LIMITS[field], ceilings[field])
        previous = capacity(account, field, defaults[field])
        if previous < maximum:
            limits[field] = min(previous + _SLOT_STEP, maximum)
    if not limits:
        raise CapacityError("shop_capacity_already_maximum")

    gems = debit_virtual_gem(account, balances, purpose="capacity")
    account.update(gems)
    account.update(limits)
    account[PENDING_CAPACITY_PURCHASE] = {"path": path, "limit": next(iter(limits.values())), "profile_read": False}
    return {"data": {}}

