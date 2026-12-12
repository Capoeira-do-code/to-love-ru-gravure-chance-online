"""Manage native quest energy and recovery on a locked local account draft."""

from collections.abc import Mapping


STAMINA_HEAL = "/api/MemberBuyHealing"
STAMINA_AMOUNT = "stamina"
STAMINA_ANCHOR = "stamina_anchor"
GEM_ITEM_IDS = (3, 4, 5)

_RECOVERY_SECONDS = 180
_STAMINA_LIMIT = (1 << 31) - 1
# Master 18 stores -1 for the charge that adds one full stamina capacity.
_CHARGES = {4001: 10, 4002: 20, 4003: 30, 4004: -1}


class StaminaError(ValueError):
    def __init__(self, reason: str, *, api_error_code: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = api_error_code


def stamina_at(account: Mapping[str, object], maximum: int, now: int) -> tuple[int, int]:
    """Return current stamina and the epoch of its most recent recovery point."""
    if type(maximum) is not int or not 0 < maximum <= _STAMINA_LIMIT or type(now) is not int or now < 0:
        raise StaminaError("invalid_stamina_context")
    if STAMINA_AMOUNT not in account and STAMINA_ANCHOR not in account:
        return maximum, now
    amount = account.get(STAMINA_AMOUNT)
    anchor = account.get(STAMINA_ANCHOR)
    if type(amount) is not int or not 0 <= amount <= _STAMINA_LIMIT or type(anchor) is not int or anchor < 0:
        raise StaminaError("invalid_stamina_state")
    if amount >= maximum or now < anchor:
        return amount, anchor

    recovered = min(maximum - amount, (now - anchor) // _RECOVERY_SECONDS)
    return amount + recovered, anchor + recovered * _RECOVERY_SECONDS


def debit_stamina(account: dict, maximum: int, cost: int, now: int) -> tuple[int, int]:
    """Charge a new quest start after the caller has established its identity."""
    if type(cost) is not int or cost < 0:
        raise StaminaError("invalid_stamina_cost")
    amount, anchor = stamina_at(account, maximum, now)
    if cost > maximum or cost > amount:
        raise StaminaError("insufficient_quest_stamina", api_error_code=17005)
    if cost == 0:
        return amount, anchor

    remaining = amount - cost
    if amount >= maximum and remaining < maximum:
        anchor = max(now, anchor)
    account.update({STAMINA_AMOUNT: remaining, STAMINA_ANCHOR: anchor})
    return remaining, anchor


def heal_stamina(
    account: dict, parameters: Mapping[str, object], balances: Mapping[int, int], *, maximum: int, now: int,
) -> dict[str, object]:
    """Spend one owned charge or one existing virtual gem and restore stamina."""
    uses_item = "item_id" in parameters
    if uses_item:
        item_id = parameters["item_id"]
        if type(item_id) is not int or item_id not in _CHARGES:
            raise StaminaError("invalid_healing_item")
        gain = _CHARGES[item_id]
    else:
        gain = -1

    amount, anchor = stamina_at(account, maximum, now)
    if amount >= maximum:
        raise StaminaError("stamina_already_full", api_error_code=23001)
    restored = amount + (maximum if gain == -1 else gain)
    if restored > _STAMINA_LIMIT:
        raise StaminaError("stamina_outside_native_range")
    if restored >= maximum:
        anchor = max(now, anchor)

    changes: dict[str, object] = {STAMINA_AMOUNT: restored, STAMINA_ANCHOR: anchor}
    if uses_item:
        remaining = balances.get(item_id, 0)
        if type(remaining) is not int or remaining <= 0:
            raise StaminaError("insufficient_healing_item")
        changes["items"] = {**account.get("items", {}), str(item_id): remaining - 1}
    else:
        changes.update(debit_virtual_gem(account, balances))
    account.update(changes)
    return {"data": {}}


def debit_virtual_gem(
    account: dict, balances: Mapping[int, int], *, purpose: str = "healing",
) -> dict[str, object]:
    """Return the account edits for spending one existing local gem."""
    if "gems" in account:
        gems = account["gems"]
        if type(gems) is not int or gems <= 0:
            raise StaminaError(f"insufficient_{purpose}_gems", api_error_code=23000)
        return {"gems": gems - 1}

    paid_id, free_id, total_id = GEM_ITEM_IDS
    paid, free, total = (balances.get(item_id, 0) for item_id in GEM_ITEM_IDS)
    if any(type(count) is not int or count < 0 for count in (paid, free, total)) or total != paid + free:
        raise StaminaError(f"inconsistent_{purpose}_gem_balance")
    if total == 0:
        raise StaminaError(f"insufficient_{purpose}_gems", api_error_code=23000)

    # For local virtual balances, spend free gems before any legacy paid balance.
    item_id, remaining = (free_id, free - 1) if free else (paid_id, paid - 1)
    return {"items": {**account.get("items", {}), str(item_id): remaining, str(total_id): total - 1}}
