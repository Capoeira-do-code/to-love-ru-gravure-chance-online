"""Editable Workshop login calendar and administrator deliveries to MemberBox."""

from hashlib import sha256
import json
from pathlib import Path
import re
from time import time

from local_activity import activity
from local_present import queue_present
from profile_store import AccountError, ProfileStore, write_record
from revival_item_english import ITEM_TEXT_OVERRIDES


_FILE = "login-rewards.json"
_DEFAULT = (4001, 1001, 1002, 4002, 1003, 1004, 1005, 4003, 2001, 4004)
# Rev. 014 Master18. The paid and aggregate gem entries are not deliverable.
_ITEMS = frozenset((
    1, 2, 4, 6, *range(11, 16), *range(1001, 1021), *range(2001, 2006),
    *range(3001, 3004), *range(4001, 4006), 4014, *range(5001, 5004),
    *range(6001, 6076), *range(7001, 7005), 8001, 8002, *range(9001, 9021),
))
_ADMIN_GIFT_BASE = 500_000_000


def starter_inventory() -> dict[str, int]:
    """Explicit v014 balances so new online accounts never inherit the offline stockpile."""
    items = {str(item): 0 for item in _ITEMS if item >= 1000}
    items.update({"1": 2000, "2": 40, "3": 0, "4": 10, "5": 10, "4001": 2, "7001": 1, "8001": 1})
    for item in (1001, 1002, 1003, 1004, 1005, 6001, 6016, 6031, 6046):
        items[str(item)] = 1
    return items


def defaults() -> dict:
    return {"enabled": True, "repeat": False, "days": [{"id": item, "quantity": 1} for item in _DEFAULT]}


def _digest(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _reward(item) -> dict:
    if (not isinstance(item, dict) or set(item) != {"id", "quantity"}
            or type(item["id"]) is not int or item["id"] not in _ITEMS
            or type(item["quantity"]) is not int or not 1 <= item["quantity"] <= 999):
        raise AccountError("Select an available item and a quantity between 1 and 999.")
    return item


def validate_schedule(schedule) -> dict:
    if (not isinstance(schedule, dict) or set(schedule) != {"enabled", "repeat", "days"}
            or type(schedule["enabled"]) is not bool or type(schedule["repeat"]) is not bool
            or not isinstance(schedule["days"], list) or len(schedule["days"]) != len(_DEFAULT)):
        raise AccountError("The login calendar needs exactly ten days and two switches.")
    for row in schedule["days"]:
        _reward(row)
    return schedule


def read_schedule(state_dir: Path) -> dict:
    try:
        with (state_dir / _FILE).open("rb") as stream:
            data = stream.read(16385)
    except FileNotFoundError:
        return defaults()
    if len(data) > 16384:
        raise AccountError("The login rewards file is too large.")
    return validate_schedule(json.loads(data.decode("utf-8-sig")))


def live_schedule(state_dir: Path) -> dict:
    try:
        return read_schedule(state_dir)
    except (OSError, ValueError, RecursionError):
        # A broken file should suspend new awards, never block a game login.
        return dict(defaults(), enabled=False)


def schedule_revision(state_dir: Path) -> int:
    calendar = live_schedule(state_dir)
    return 0 if calendar == defaults() else 1 + int(_digest(calendar)[:12], 16) % 1_000_000


def schedule_master(state_dir: Path, original_rows: list[dict]) -> list[dict]:
    days = live_schedule(state_dir)["days"]
    return [dict(row, present_id=day["id"], present_num=day["quantity"])
            for row, day in zip(original_rows, days, strict=True)]


def _registered(store):
    return [(path, record) for path, record in store.records(store.directory) if "key_material" in record]


def _audience(entries) -> str:
    return _digest(sorted(path.stem for path, _ in entries))


def reward_snapshot(store: ProfileStore, names: dict) -> dict:
    with store.locked():
        entries = _registered(store)
        schedule = read_schedule(store.directory.parent)
    catalog = {item: ITEM_TEXT_OVERRIDES.get(name, name) for item, name in names.items()}
    catalog[4] = "Free Gems"
    return {
        "schedule": schedule, "version": _digest(schedule), "defaults": defaults(),
        "items": [{"id": key, "name": catalog[key]} for key in sorted(catalog.keys() & _ITEMS)],
        "audience": _audience(entries),
        "players": sorted(({"id": path.stem, "name": record["name"]} for path, record in entries),
                          key=lambda row: (row["name"].casefold(), row["id"])),
    }


def save_schedule(store: ProfileStore, request: dict) -> dict:
    schedule = validate_schedule(request.get("schedule"))
    with store.locked():
        state = store.directory.parent
        if request.get("version") != _digest(read_schedule(state)):
            raise AccountError("Another administrator changed the calendar. Reopen it before saving.")
        write_record(state / _FILE, schedule)
    return {"version": _digest(schedule)}


def send_gift(store: ProfileStore, request: dict) -> dict:
    """The durable receipt lives with each gift. A retry resumes an interrupted broadcast."""
    reward = _reward(request.get("item"))
    subject = request.get("subject")
    receipt = request.get("receipt")
    if (not isinstance(subject, str) or not subject.strip() or not subject.isprintable()
            or len(subject.encode("utf-8")) > 60):
        raise AccountError("Enter a gift title of up to 60 UTF-8 bytes.")
    if not isinstance(receipt, str) or not re.fullmatch("[0-9a-f]{32}", receipt):
        raise AccountError("This delivery needs a new receipt.")
    everyone = request.get("all") is True
    expected = {"all", "subject", "item", "receipt", "audience" if everyone else "id"}
    if set(request) != expected or type(request["all"]) is not bool:
        raise AccountError("Choose one recipient or confirm all registered players.")
    stamp = int(time())
    sent = 0
    with store.locked():
        entries = _registered(store)
        if everyone:
            if request["audience"] != _audience(entries):
                raise AccountError("The recipient list changed. Reopen Gifts to review it.")
        else:
            target = store.account_path(request["id"])
            entries = [(path, row) for path, row in entries if path == target]
        if not entries:
            raise AccountError("No matching registered player. Pending accounts have no inbox.")
        for path, row in entries:
            gifts = row.get("local_presents", {})
            delivered = next((gift for gift in gifts.values() if gift.get("delivery") == receipt), None)
            if delivered is not None:
                previous = delivered["reward"]
                if (previous["item_id"], previous["item_num"], previous["subject"]) != (
                        reward["id"], reward["quantity"], subject):
                    raise AccountError("That receipt already identifies a different delivery.")
                continue
            number = 1 + max((int(key) for key in gifts if _ADMIN_GIFT_BASE <= int(key) < 1_000_000_000),
                             default=_ADMIN_GIFT_BASE - 1)
            if number >= 1_000_000_000:
                raise AccountError("This inbox has no free gift IDs.")
            queue_present(row, number, subject, reward["id"], reward["quantity"], stamp)
            row["local_presents"][str(number)]["delivery"] = receipt
            write_record(path, row)
            sent += 1
            activity(store, row.get("client_id", path.stem), "Admin gift",
                     f"Item #{reward['id']} × {reward['quantity']} sent to Gifts")
    return {"sent": sent, "recipients": len(entries)}
