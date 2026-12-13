"""Resolve the pinned wardrobe and allocate strictly local costume instances."""

from collections.abc import Mapping


DROPPED_COSTUME_TEMPLATES = frozenset((20013100, 40201400, 40202400, 40203400))
# One verified SSR outfit from each primary element in the local draw.
SSR_DRAW_COSTUMES = (40600100, 40105100, 40204700, 40706800, 40503700)
LOCAL_COSTUME_REWARDS = DROPPED_COSTUME_TEMPLATES | frozenset(SSR_DRAW_COSTUMES)
EARNED_COSTUMES = "earned_costumes"
GRAVURE_UNLOCKED = "gravure_unlocked"
# The tutorial uses the second character's basic outfit, pose 1, background 2
# and accessory 1. Give each other character its matching basic outfit too.
_STARTER_GEAR = (
    "1:20023100", "6:1", "5:2", "3:1",  # Preserve the native first-shot ordering.
    "1:20013100", "1:20033100", "1:20043100", "1:20053100", "1:20063100", "1:20073100", "1:20083100",
)
COSTUME_REWARD_RECEIPTS = "quest_enemy_costume_receipts"
_FIRST_LOCAL_INSTANCE = 1_000_000_000
_MAX_LOCAL_INSTANCE = (1 << 31) - 1


class CostumeInventoryError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def initial_wardrobe(timestamp: int) -> dict[str, int]:
    return dict.fromkeys(_STARTER_GEAR, timestamp)


def progressive_inventory(account: Mapping[str, object]) -> bool:
    # Missing means a legacy save. An explicitly empty collection stays empty.
    return GRAVURE_UNLOCKED in account


def owns_base_item(account: Mapping[str, object], kind: int, item_id: int) -> bool:
    return not progressive_inventory(account) or f"{kind}:{item_id}" in account[GRAVURE_UNLOCKED]


def communication_models(meta: dict) -> tuple[int, ...]:
    """Map Master 1 model and colour to the native communication picker."""
    model, color = meta["model"], meta.get("cos_color", 0)
    selection = 100 * model + 10 * color + (4 if meta.get("rarity", 0) >= 4 else 1)
    if color and model in (15, 16, 17, 18):
        return selection, 100 * model + 1 + color
    return (selection,)


def earned_costume_template(account: Mapping[str, object], instance: int) -> int | None:
    row = account.get(EARNED_COSTUMES, {}).get(str(instance))
    return row["item_id"] if row is not None else None


def live_earned_costumes(account: Mapping[str, object]) -> set[int]:
    used = {str(instance) for instance in account.get("consumed_costumes", ())}
    return {row["item_id"] for ident, row in account.get(EARNED_COSTUMES, {}).items() if ident not in used}


class CostumeInventory:
    def __init__(self, starter_rows):
        self._starter_rows = tuple(starter_rows)
        self._starter_costumes = tuple(row for row in self._starter_rows if str(row["kind"]) == "1")
        self._templates = frozenset(int(row["item_id"]) for row in self._starter_costumes)
        self._reserved_ids = frozenset(int(row["id"]) for row in self._starter_rows) | self._templates
        self._catalog = {f"{row['kind']}:{row['item_id']}": row for row in self._starter_rows}

    def _base_rows(self, account):
        if not progressive_inventory(account):
            yield from self._starter_rows
            return
        for key, timestamp in account[GRAVURE_UNLOCKED].items():
            row = self._catalog.get(key)
            if row is not None:
                # The native fixture mixes numeric strings and integers.
                yield dict(row, create_time=str(timestamp) if isinstance(row.get("create_time"), str) else timestamp)

    def rows(self, account: Mapping[str, object]) -> list[dict]:
        disabled = set(account.get("gravure_disabled", ()))
        used = {str(instance) for instance in account.get("consumed_costumes", ())}
        return [
            row for row in (*self._base_rows(account), *account.get(EARNED_COSTUMES, {}).values())
            if f"{row['kind']}:{row['item_id']}" not in disabled
            and (str(row["kind"]) != "1" or str(row["id"]) not in used)
        ]

    def counts(self, account: Mapping[str, object]) -> dict[int, tuple[int, int]]:
        """Return live and spent copies by template, including hidden live copies."""
        used = {str(instance) for instance in account.get("consumed_costumes", ())}
        counts = {}
        for row in (*self._base_rows(account), *account.get(EARNED_COSTUMES, {}).values()):
            if str(row["kind"]) != "1":
                continue
            item_id = int(row["item_id"])
            live, spent = counts.get(item_id, (0, 0))
            counts[item_id] = (live, spent + 1) if str(row["id"]) in used else (live + 1, spent)
        return counts

    def space(self, account: Mapping[str, object], maximum: int) -> int:
        return max(0, maximum - sum(live for live, _ in self.counts(account).values()))

    def grant(
        self, account: dict, templates: tuple[int, ...], *, timestamp: int, maximum: int,
    ) -> tuple[int, ...]:
        """Install the whole batch or leave the caller's draft unchanged."""
        if any(template not in LOCAL_COSTUME_REWARDS for template in templates):
            raise CostumeInventoryError("unknown_costume_reward_template")
        return self.receive(account, templates, timestamp=timestamp, maximum=maximum)

    def receive(
        self, account: dict, templates: tuple[int, ...], *, timestamp: int, maximum: int,
    ) -> tuple[int, ...]:
        """Allocate native instances for an authorized transfer or checked reward."""
        if any(template not in self._templates for template in templates):
            raise CostumeInventoryError("unknown_costume_reward_template")
        if len(templates) > self.space(account, maximum):
            raise CostumeInventoryError("costume_storage_full")

        issued = account.get(EARNED_COSTUMES, {})
        instance = max((int(key) for key in issued), default=_FIRST_LOCAL_INSTANCE - 1)
        batch = {}
        for template in templates:
            instance += 1
            while instance in self._reserved_ids:
                instance += 1
            if instance > _MAX_LOCAL_INSTANCE:
                raise CostumeInventoryError("no_available_costume_instance")
            batch[str(instance)] = {
                "id": instance, "kind": 1, "item_id": template, "item_level": 1,
                "item_exp": 0, "new_item": True, "create_time": timestamp,
            }
        if batch:
            account[EARNED_COSTUMES] = {**issued, **batch}
        return tuple(int(key) for key in batch)
