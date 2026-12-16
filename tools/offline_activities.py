"""Offline session rules and rewards. No server, network or online accounts."""
from copy import deepcopy
from datetime import datetime, timezone
import re
import secrets
import time

from local_profile import common_balances
from offline_collection import _read_collection, inventory_account
from offline_profile import (MAX, MEASURED, SETTINGS, _encoded, _fingerprint, _load, _offline_shop_lock,
                             balances, edit, settings, wardrobe_counts, _check_applied, APPLIED,
                             _live_items, _send_shop, check_device, install_items, install_wardrobe)
from prepare_local_data import write_file
from revival_profile_data import load_revival_profile_data

FILE = "club-activities.json"
EMPTY = {"stock": None, "draws": [], "events": [], "contests": []}
COST = {"coins": 1, "points": 2, "gems": 5}


def number(n, low, high):
    return type(n) is int and low <= n <= high


def check(ok, message="Check your activity settings."):
    if not ok:
        raise ValueError(message)


def text(value, low, high):
    return (type(value) is str and low <= len(value.strip()) <= len(value) <= high
            and all(c.isprintable() or c == "\n" for c in value))


def is_open(row, now):
    return row["start"] <= now and (row.get("recurring") or now < row["start"] + row["days"] * 86400)


def round_start(row, now):
    length = row["days"] * 86400
    start = row["start"]
    if not row.get("recurring") or now <= start:
        return start
    return start + (now - start) // length * length


def round_key(row, now):
    key = identity(row)
    return _fingerprint([key, round_start(row, now)]) if row.get("recurring") else key


def offer_ready(row, times):
    last = times.get(identity(row))
    if last is None:
        return 0
    period = row.get("reset")
    if period == "daily":
        return (last // 86400 + 1) * 86400
    if period == "weekly":
        return ((last // 86400 + 3) // 7 * 7 + 4) * 86400
    if period == "monthly":
        date = datetime.fromtimestamp(last, timezone.utc)
        return int(datetime(date.year + int(date.month == 12), date.month % 12 + 1, 1, tzinfo=timezone.utc).timestamp())
    return last + row["cooldown"] * 3600


def validate(config, defaults, outfits):
    extra = {"welcome", "news", "gifts", "offers", "calendar"}
    check(type(config) is dict and config.keys() - extra == EMPTY.keys())
    if "calendar" in config:
        calendar = config["calendar"]
        check(type(calendar) is dict and calendar.keys() == {"enabled", "repeat", "days"}
              and type(calendar["enabled"]) is bool and type(calendar["repeat"]) is bool
              and type(calendar["days"]) is list and len(calendar["days"]) == 10,
              "Choose exactly ten daily rewards.")
        for day in calendar["days"]:
            check(type(day) is dict and day.keys() == {"kind", "id", "amount"}, "Check the daily reward.")
            validate_prize(day, defaults, outfits)
    check(text(config.get("welcome", ""), 0, 180), "Use up to 180 characters for the welcome message.")
    stock = config["stock"]
    if stock is not None:
        check(type(stock) is list and len(stock) <= len(defaults)
              and all(type(i) is int and str(i) in defaults for i in stock) and len(set(stock)) == len(stock),
              "Select valid items for the Coin Shop.")
    for group in ("draws", "events", "contests", "news", "offers", "gifts"):
        if group not in config:
            continue
        check(type(config[group]) is list and len(config[group]) <= 12, "Use up to 12 entries per category.")
        titles = set()
        for row in config[group]:
            check(type(row) is dict and text(row.get("title"), 1, 50), "Choose a title of 1–50 characters.")
            key = row["title"].strip().casefold()
            check(key not in titles, "Give each entry in a category a different title.")
            titles.add(key)
            check(type(row.get("enabled", True)) is bool)
            keys = row.keys() - {"enabled"}
            if group in ("gifts", "offers"):
                base = {"title", "kind", "id", "amount"}
                if group == "gifts":
                    check(keys == base | {"repeat"} and row["repeat"] in ("once", "daily", "weekly", "manual"),
                          "Choose a gift schedule.")
                else:
                    check(keys - {"reset"} == base | {"currency", "cost", "cooldown"}
                          and row.get("reset", "hours") in ("hours", "daily", "weekly", "monthly") and number(row["cost"], 0, MAX)
                          and type(row["currency"]) is str and row["currency"] in COST
                          and number(row["cooldown"], 0, 8760), "Check the offer price and cooldown.")
                validate_prize(row, defaults, outfits)
            elif group == "draws":
                check(keys - {"limit", "period"} == {"title", "currency", "cost", "prizes"}
                      and number(row.get("limit", 0), 0, MAX) and row.get("period", "daily") in ("daily", "lifetime")
                      and type(row["currency"]) is str and row["currency"] in COST
                      and number(row["cost"], 0, MAX), "Check the draw price.")
                check(type(row["prizes"]) is list and 1 <= len(row["prizes"]) <= 64,
                      "Choose between 1 and 64 prizes per draw.")
                seen = set()
                for prize in row["prizes"]:
                    check(type(prize) is dict and prize.keys() == {"id", "amount", "weight", "kind"})
                    item, kind = prize["id"], prize["kind"]
                    validate_prize(prize, defaults, outfits)
                    check(number(prize["weight"], 1, 1000000), "Check the prize weight.")
                    check((kind, item) not in seen, "Merge duplicate prizes using the weight field.")
                    seen.add((kind, item))
            else:
                check(text(row.get("description"), 0, 200) and number(row.get("days"), 1, 365)
                      and number(row.get("start"), 0, 32503680000), "Check the description, start and duration.")
                required = {"title", "description", "start", "days"}
                if group in ("events", "contests"):
                    check(type(row.get("recurring", False)) is bool)
                    keys -= {"recurring"}
                if group == "events":
                    check(keys - {"kind"} == required | {"goal", "target", "item", "amount"}
                          and row["goal"] in ("cleared", "cards") and number(row["target"], 1, 1000), "Check the event goal and reward.")
                    validate_prize(dict(row, id=row["item"], kind=row.get("kind", 0)), defaults, outfits)
                elif group == "news":
                    check(keys - {"format"} == required)
                    if "format" in row:
                        fmt = row["format"]
                        check(type(fmt) is dict and fmt.keys() == {"tone", "size", "font", "bold", "italic", "line"}
                              and fmt["tone"] in ("normal", "accent", "success", "warning")
                              and fmt["size"] in ("normal", "large", "small")
                              and fmt["font"] in ("default", "serif", "mono")
                              and fmt["line"] in ("none", "underline", "line-through")
                              and type(fmt["bold"]) is bool and type(fmt["italic"]) is bool,
                              "Choose a supported notice format.")
                else:
                    check(keys - {"limit"} == required | {"character"} and number(row.get("limit", 5), 1, 5) and number(row["character"], 0, 8),
                          "Choose a contest character or Any.")


def validate_prize(row, defaults, outfits):
    item, kind = row["id"], row["kind"]
    check(type(item) is int and number(kind, 0, 1)
          and (item in outfits if kind else item == 5 or str(item) in defaults)
          and number(row["amount"], 1, 99 if kind else MAX), "Check the item and quantity.")


def validate_receipts(ledger):
    check(type(ledger) is dict and ledger.keys() - {"draws", "calendar"} == {"times", "history"}
          and type(ledger["times"]) is dict and len(ledger["times"]) <= 128
          and all(type(k) is str and re.fullmatch("[0-9a-f]{64}", k) and number(v, 0, 32503680000)
                  for k, v in ledger["times"].items()), "Invalid offline receipts.")
    check(type(ledger["history"]) is list and len(ledger["history"]) <= 24)
    if "calendar" in ledger:
        entry = ledger["calendar"]
        check(type(entry) is dict and entry.keys() == {"schedule", "claimed", "time"}
              and type(entry["schedule"]) is str and re.fullmatch("[0-9a-f]{64}", entry["schedule"])
              and number(entry["claimed"], 1, 10) and number(entry["time"], 0, 32503680000),
              "Invalid daily reward receipt.")
    draws = ledger.get("draws", {})
    check(type(draws) is dict and len(draws) <= 128 and all(
        type(k) is str and re.fullmatch("[0-9a-f]{64}", k) and type(v) is list and len(v) == 2
        and number(v[0], 0, 32503680000) and number(v[1], 0, MAX) for k, v in draws.items()),
        "Invalid draw counts.")
    for r in ledger["history"]:
        check(type(r) is dict and r.keys() == {"time", "title", "kind", "id", "amount"}
              and text(r["title"], 1, 50) and number(r["time"], 0, 32503680000)
              and number(r["kind"], 0, 1) and number(r["id"], 1, 0xffffffff) and number(r["amount"], 1, MAX))


def identity(row):
    # Pausing a rule must not reset its claims, cooldown or contest entries.
    defaults = {"recurring": False, "reset": "hours"}
    if "character" in row:
        defaults["limit"] = 5
    if "goal" in row:
        defaults["kind"] = 0
    return _fingerprint({k: v for k, v in row.items()
                         if k != "enabled" and (k not in defaults or v != defaults[k])})


def read(directory):
    data = _load(directory / FILE, {"config": EMPTY, "entries": {}})
    check(type(data) is dict and data.keys() == {"config", "entries"} and type(data["entries"]) is dict)
    for ids in data["entries"].values():
        check(type(ids) is list and len(ids) <= 5 and all(number(i, 1, 0xffffffff) for i in ids))
    return data


def write(directory, data):
    raw = _encoded(data)
    check(len(raw) <= 65536, "These activities are too large. Remove some prizes or descriptions.")
    directory.mkdir(parents=True, exist_ok=True)
    write_file(directory / FILE, raw, preserve=False)


def refresh_items(adb, serial):
    check_device(adb, serial)
    try:
        _send_shop(adb, serial, 0xffffffff)
        return _live_items(adb, serial)
    except RuntimeError as exc:
        raise ValueError("Return to the offline home screen, then try again.") from exc


def commit(directory, dex, selected, original, changes, adb, serial):
    raw = _encoded(selected)
    check(len(raw) <= 65536, "Not enough space in the offline profile.")
    if not adb:
        write_file(directory / SETTINGS, raw, preserve=False)
        return
    wardrobe = original.get("wardrobe", {}) != selected.get("wardrobe", {})
    applied = []
    try:
        # All validation is complete before spending. The shop accepts absolute
        # totals. Confirm each acknowledged command and undo on a partial failure.
        for item, (before, after) in changes.items():
            _send_shop(adb, serial, item, after, after if item == 5 else 0)
            applied.append((item, before))
            check(_live_items(adb, serial)[item] == after, "The game did not confirm the balance.")
        if wardrobe:
            install_wardrobe(adb, serial, selected, dex, live=True)
        install_items(adb, serial, selected, live=True)
        write_file(directory / SETTINGS, raw, preserve=False)
        write_file(directory / APPLIED, _fingerprint(selected).encode("ascii"), preserve=False)
    except Exception:
        for item, before in reversed(applied):
            _send_shop(adb, serial, item, before, before if item == 5 else 0)
        if wardrobe:
            install_wardrobe(adb, serial, dict(original, wardrobe=original.get("wardrobe", {})), dex, live=True)
        install_items(adb, serial, original, live=True)
        write_file(directory / SETTINGS, _encoded(original), preserve=False)
        write_file(directory / APPLIED, _fingerprint(original).encode("ascii"), preserve=False)
        raise


def calendar_progress(calendar, ledger, now):
    # Only the prize sequence defines a cycle. Editing prizes restarts it, but
    # cannot issue a second reward on the same UTC date or after clock rollback.
    entry = ledger.get("calendar")
    claimed = entry["claimed"] if entry and entry["schedule"] == _fingerprint(calendar["days"]) else 0
    following = claimed + 1 if claimed < 10 else (1 if calendar["repeat"] else None)
    ready = not entry or now // 86400 > entry["time"] // 86400
    return {"claimed": claimed, "next": following, "ready": calendar["enabled"] and following is not None and ready}


def gift_due(row, times, now):
    if not row.get("enabled", True) or row["repeat"] == "manual":
        return False
    last = times.get(identity(row))
    if last is None:
        return True
    if row["repeat"] == "daily":
        return now // 86400 > last // 86400
    return row["repeat"] == "weekly" and now >= last + 7 * 86400


def handle(directory, dex, english, request, *, adb=None, serial=None):
    check(bool(adb) == bool(serial) and isinstance(request, dict))
    with _offline_shop_lock(directory):
        defaults = balances(dex)
        replies = load_revival_profile_data(dex)
        outfits = {int(key[2:]) for key in wardrobe_counts(replies, {}) if key.startswith("1:")}
        data = read(directory)
        config = data["config"]
        selected = settings(directory, dex, defaults)
        measured = _load(directory / MEASURED, {})
        version = _fingerprint([selected, measured])
        action = request.get("action")
        claimed = selected.get("claimedEvents", [])
        ledger = selected.get("clubRewards", {"history": [], "times": {}})
        times = ledger["times"]
        if action not in ("list", "login"):
            check(request.get("revision") == _fingerprint(data), "Rules changed. Reload before editing.")
        now = int(time.time())
        counts = ledger.get("draws", {})
        def drawn(entry):
            last, count = counts.get(identity(entry), (0, 0))
            return count if entry.get("period") == "lifetime" or last // 86400 == now // 86400 else 0

        if action == "save":
            config = request.get("config")
            validate(config, defaults, outfits)
            keys = {round_key(row, now) for row in config["contests"]}
            data = {"config": config, "entries": {k: v for k, v in data["entries"].items() if k in keys}}
            write(directory, data)
        validate(config, defaults, outfits)
        pending = [g for g in config.get("gifts", []) if gift_due(g, times, now)]
        calendar = config.get("calendar")
        daily = calendar_progress(calendar, ledger, now) if calendar else None
        daily_prize = None
        if action == "login" and daily and daily["ready"]:
            day = daily["next"]
            daily_prize = dict(calendar["days"][day - 1], title=f"Daily reward · Day {day}")
            pending.append(daily_prize)
        welcome = {"message": config.get("welcome", ""),
                   "news": [n for n in config.get("news", []) if n.get("enabled", True) and is_open(n, now)],
                   "gifts": []}
        if action == "login" and not pending:
            return welcome

        cached, live = _read_collection(directory, adb if action in ("list", "claim", "enter") else None, serial)
        if adb and action in ("claim", "enter"):
            check(live, "Return to the offline home screen to refresh your progress.")
        cards = {c["u_id"]: c for c in cached.get("cards", [])}
        progress = {"cards": len(cards), "cleared": len(cached.get("stages", measured.get("clearedStages", [])))}
        if action in ("list", "save"):
            result = {"config": config, "revision": _fingerprint(data), "version": version,
                      "progress": progress, "now": now, "history": ledger["history"], "calendar": daily,
                      "ready": [offer_ready(r, times) for r in config.get("offers", [])],
                      "drawn": [drawn(r) for r in config["draws"]],
                      "entries": [data["entries"].get(round_key(c, now), []) for c in config["contests"]],
                      "claimed": [round_key(e, now) in claimed for e in config["events"]]}
            if action == "list":
                result["items"] = edit(directory, dex, english)["items"]
            return result
        groups = {"draw": "draws", "claim": "events", "enter": "contests", "gift": "gifts", "buy": "offers"}
        if action == "login":
            row = pending[0]
        else:
            check(type(action) is str and action in groups, "Unknown action.")
            rows = config.get(groups[action], [])
            index = request.get("index")
            check(number(index, 0, len(rows) - 1), "Select an existing entry.")
            row = rows[index]
            check(row.get("enabled", True), "This entry is paused.")
        if action in ("enter", "claim"):
            check(is_open(row, now), "This entry is not open.")
        if action == "enter":
            ids = request.get("cards")
            check(type(ids) is list and len(ids) <= row.get("limit", 5) and all(type(i) is int and i in cards for i in ids)
                  and len(set(ids)) == len(ids), "Choose up to five different saved cards.")
            if row["character"]:
                from revival_catalog import load_revival_catalog
                import msgpack
                table = load_revival_catalog(dex).tables[1]
                owners = {int(r["id"]): int(r["use_chara_id"]) for r in msgpack.unpackb(
                    table.payload, raw=False)["data"]["data"]}
                check(all(owners.get(cards[i]["costume_id"]) == row["character"] for i in ids),
                      "Choose a card of the selected character.")
            current = {round_key(c, now) for c in config["contests"]}
            data["entries"] = {k: v for k, v in data["entries"].items() if k in current}
            data["entries"][round_key(row, now)] = ids
            write(directory, data)
            return {"saved": True}
        check((action == "login" or request.get("version") == version) and not selected.get("unlockAll"),
              "Your inventory changed or Unlock all is pending. Reload after applying your changes.")
        original = deepcopy(selected)
        if adb:
            _check_applied(directory, selected)
            amounts = refresh_items(adb, serial)
        else:
            amounts = common_balances(replies, inventory_account(selected, measured, cached))
        before = dict(amounts)
        if action in ("draw", "buy"):
            if action == "buy":
                check(offer_ready(row, times) <= now, "This offer is still on cooldown.")
            elif row.get("limit"):
                check(drawn(row) < row["limit"], "Draw limit reached.")
                counts[identity(row)] = [now, drawn(row) + 1]
                if len(counts) > 128:
                    current = {identity(d) for d in config["draws"]}
                    counts = {k: v for k, v in counts.items() if k in current}
                ledger["draws"] = counts
            currency = COST[row["currency"]]
            infinite = currency == 5 and selected.get("infiniteGems")
            check(amounts[currency] >= row["cost"], "Insufficient balance for this purchase.")
            if not infinite:
                amounts[currency] -= row["cost"]
        if action == "draw":
            roll = secrets.randbelow(sum(p["weight"] for p in row["prizes"]))
            for prize in row["prizes"]:
                roll -= prize["weight"]
                if roll < 0:
                    break
            rewards = [dict(prize, title=row["title"])]
        elif action == "claim":
            key = round_key(row, now)
            check(key not in claimed and progress[row["goal"]] >= row["target"], "Goal not reached or already claimed.")
            selected["claimedEvents"] = (claimed + [key])[-128:]
            rewards = [dict(row, id=row["item"], kind=row.get("kind", 0))]
        else:
            rewards = pending if action == "login" else [row]

        for reward in rewards:
            kind, item, count = reward["kind"], reward["id"], reward["amount"]
            if kind == 1:
                changes = selected.setdefault("wardrobe", {})
                slot = f"1:{item}"
                changes[slot] = changes.get(slot, 1) + count
                wardrobe_counts(replies, changes)
            else:
                check(not (item == 5 and selected.get("infiniteGems")), "Turn off Infinite gems to accept gems.")
                check(amounts[item] + count <= MAX, "Not enough space for this reward. Nothing was spent.")
                amounts[item] += count
            prize = {"kind": kind, "id": item, "amount": count}
            receipt = dict(prize, title=reward["title"], time=now)
            if reward is daily_prize:
                # This receipt is part of the same rollback as the inventory.
                ledger["calendar"] = {"schedule": _fingerprint(calendar["days"]), "claimed": day, "time": now}
            elif action in ("login", "gift", "buy"):
                times[identity(reward)] = now
            if action == "login":
                welcome["gifts"].append(receipt)
            ledger["history"].insert(0, receipt)
        ledger["history"] = ledger["history"][:24]
        if len(times) > 128:
            current = {identity(r) for key in ("gifts", "offers") for r in config.get(key, [])}
            ledger["times"] = {k: v for k, v in times.items() if k in current}
        selected["clubRewards"] = ledger
        delta = {i: (before[i], v) for i, v in amounts.items() if v != before[i]}
        for key in set(selected["items"]) | {str(i) for i in delta if i != 5}:
            selected["items"][key] = amounts[int(key)]
        if 5 in delta or ("gems" in selected and not selected.get("infiniteGems")):
            selected["gems"] = amounts[5]
        commit(directory, dex, selected, original, delta, adb, serial)
        return {**(welcome if action == "login" else {"prize": prize}),
                "inventoryVersion": _fingerprint([selected, measured])}
