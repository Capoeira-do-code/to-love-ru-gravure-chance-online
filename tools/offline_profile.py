"""Read and edit the isolated Offline profile. Never open a Connected account."""

import argparse
import base64
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import threading
import zipfile

import msgpack

from local_quest import quest_fixtures
from offline_inventory import INPUT_FILE, SNAPSHOT, WARDROBE_FILE
from prepare_local_data import write_file
from revival_catalog import RevivalDex, load_revival_catalog
from revival_profile_data import load_revival_profile_data


MAX = 999_999_999
SETTINGS = "profile-settings.json"
MEASURED = "profile-snapshot.json"
APPLIED = "profile-applied.txt"
_SHOP_LOCK = threading.Lock()
_CURRENCIES = {"coins": 1, "gems": 5, "points": 2}


def _encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("ascii")


def _load(path, fallback):
    if not path.exists():
        return fallback
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("Invalid Offline profile file.")
    return json.loads(path.read_bytes())


def _fingerprint(value):
    return sha256(_encoded(value)).hexdigest()


def _main_path(plans, target, kind):
    row = plans.get(str(target))
    if (type(target) is not int or not row or row["category_id"] != 1
            or row["kind"] != kind or not row["prerequisite"]):
        choice = "battle" if kind == "battle" else "chapter"
        raise ValueError(f"Choose a {choice} in the main story.")
    # A story selection opens that scene. A battle selection skips the fight itself too.
    path = [target] if kind == "battle" else []
    while row["prerequisite"]:
        stage = row["prerequisite"]
        if stage in path or str(stage) not in plans or plans[str(stage)]["category_id"] != 1:
            raise ValueError("Invalid story path.")
        path.append(stage)
        row = plans[str(stage)]
    return path[::-1]


def story_path(dex, target):
    """Return prerequisites in order, leaving the requested scene playable."""
    return _main_path(quest_fixtures(dex)["plans"], target, "story")


def progress_targets(plans, stage, level):
    """Validate both optional choices before merging their main-story prerequisites."""
    if type(stage) is not int or type(level) is not int:
        raise ValueError("Invalid story stage or battle.")
    stages = set(_main_path(plans, stage, "story")) if stage else set()
    if level:
        stages.update(_main_path(plans, level, "battle"))
    return stages


def balances(dex):
    rows = load_revival_profile_data(dex)["/api/MemberGetCommonItem"]["data"]["data"]
    # Gems have a second, independent MemberGetMyState representation.
    return {str(r["item_id"]): r["item_count"] for r in rows if r["item_id"] not in (3, 4, 5)}


def _validate(items, defaults, stage, level, plans):
    if (not isinstance(items, dict) or items.keys() - defaults.keys()
            or any(type(n) is not int or not 0 <= n <= MAX for n in items.values())):
        raise ValueError("Invalid item ID or amount.")
    progress_targets(plans, stage, level)


def wardrobe_counts(replies, changes):
    """Keep the original v014 response order, including mixed string/int IDs."""
    rows = replies["/api/MemberGetGravureItems"]["data"]["data"]
    keys = [f"{int(r['kind'])}:{int(r['item_id'])}" for r in rows]
    if (len(set(keys)) != 1072 or len(keys) != 1072 or not isinstance(changes, dict)
            or changes.keys() - set(keys)):
        raise ValueError("Invalid Offline wardrobe.")
    counts = {}
    outfits = 0
    for i, key in enumerate(keys):
        copies = changes.get(key, 1)
        outfit = key.startswith("1:")
        if type(copies) is not int or not 0 <= copies <= (99 if outfit else 1):
            raise ValueError("Choose 0–99 copies for an outfit or 0–1 for a unique piece.")
        if i < 11 and not copies:
            raise ValueError("Keep the basic pieces needed for the tutorial and first photo.")
        if outfit:
            outfits += copies
        counts[key] = copies
    if outfits > 1000:
        raise ValueError("Offline has 1,000 outfit slots. Remove another copy first.")
    return counts


def inventory_edit(directory, dex, request):
    """Stage a single local item or template, without modifying cards or Android."""
    if (not isinstance(request, dict) or set(request) != {"version", "kind", "id", "count"}
            or any(type(request[k]) is not int for k in ("kind", "id", "count"))):
        raise ValueError("Invalid inventory change.")
    defaults = balances(dex)
    selected = settings(directory, dex, defaults)
    measured = _load(directory / MEASURED, {})
    if request["version"] != _fingerprint([selected, measured]):
        raise ValueError("The Offline profile changed. Refresh the collection before saving.")
    if selected.get("unlockAll"):
        raise ValueError("Apply or cancel Unlock all before editing your collection.")
    kind, item, count = request["kind"], request["id"], request["count"]
    if kind == 0:
        if str(item) not in defaults or not 0 <= count <= MAX:
            raise ValueError("Unknown item or invalid quantity.")
        selected["items"][str(item)] = count
    else:
        key = f"{kind}:{item}"
        changes = selected.setdefault("wardrobe", {})
        changes[key] = count
        wardrobe_counts(load_revival_profile_data(dex), changes)
        if count == 1:
            # Retain an empty object to reset a previously installed override.
            changes.pop(key)
    directory.mkdir(parents=True, exist_ok=True)
    write_file(directory / SETTINGS, _encoded(selected), preserve=False)
    return {"count": count, "inventoryVersion": _fingerprint([selected, measured])}


def settings(directory, dex, defaults, *, plans=None):
    data = _load(directory / SETTINGS, {"items": {}, "stage": 0})
    allowed = {"level", "gems", "unlockAll", "wardrobe", "infiniteGems", "claimedEvents", "clubRewards"}
    if (not isinstance(data, dict) or data.keys() - allowed != {"items", "stage"}
            or type(data.get("unlockAll", False)) is not bool or type(data.get("infiniteGems", False)) is not bool):
        raise ValueError("Invalid Offline settings.")
    claims = data.get("claimedEvents", [])
    if (type(claims) is not list or len(claims) > 128
            or any(type(k) is not str or not re.fullmatch("[0-9a-f]{64}", k) for k in claims)):
        raise ValueError("Invalid event receipt.")
    if "clubRewards" in data:
        from offline_activities import validate_receipts
        validate_receipts(data["clubRewards"])
    if "wardrobe" in data:
        wardrobe_counts(load_revival_profile_data(dex), data["wardrobe"])
    if "gems" in data and (type(data["gems"]) is not int or not 0 <= data["gems"] <= MAX):
        raise ValueError("Invalid Offline gem balance.")
    _validate(data["items"], defaults, data["stage"], data.get("level", 0), plans or quest_fixtures(dex)["plans"])
    return data


def unlocked_profile(directory, selected, defaults):
    """Consume the one-shot request only after the offline quest grant succeeds."""
    updated = dict(selected)
    updated.pop("unlockAll")
    updated.pop("level", None)
    if "wardrobe" in updated:
        updated["wardrobe"] = {k: v for k, v in updated["wardrobe"].items() if v > 1}
    updated["stage"] = 0
    items = updated["items"] = dict(selected["items"])
    # The embedded item list is rebuilt every launch. Keep overrides sparse,
    # preserve higher balances and never add IDs outside that list (such as gems).
    latest = _load(directory / MEASURED, {}).get("items", {})
    for key, default in defaults.items():
        current = items.get(key, default)
        last = latest.get(key, 0) if isinstance(latest, dict) else 0
        if type(last) is not int or not 0 <= last <= MAX:
            last = 0
        if current == 0 or current < last:
            items[key] = max(last, 1)
    return updated


def edit(directory: Path, dex: RevivalDex, english: bool, request=None, *, revival_apk=None):
    defaults = balances(dex)
    plans = quest_fixtures(dex)["plans"]
    selected = settings(directory, dex, defaults, plans=plans)
    measured = _load(directory / MEASURED, {})
    version = _fingerprint([selected, measured])
    if request is not None:
        if not isinstance(request, dict) or request.keys() - {"version", "items", "stage", "level", "unlockAll"}:
            raise ValueError("Invalid Offline profile request.")
        if request.get("version") != version:
            raise ValueError("The Offline profile has changed. Reopen it before saving.")
        if "unlockAll" in request:
            if type(request["unlockAll"]) is not bool or len(request) != 2:
                raise ValueError("Save your other changes before unlocking the Offline profile.")
            if request["unlockAll"]:
                if "wardrobe" in selected:
                    wardrobe_counts(load_revival_profile_data(dex),
                                    {k: v for k, v in selected["wardrobe"].items() if v > 1})
                selected["unlockAll"] = True
            else:
                selected.pop("unlockAll", None)
        elif selected.get("unlockAll"):
            raise ValueError("Cancel the pending unlock before editing the Offline profile.")
        changes = request.get("items", {})
        stage = request.get("stage", selected["stage"])
        level = request.get("level", selected.get("level", 0))
        _validate(changes, defaults, stage, level, plans)
        selected["items"].update(changes)
        selected["stage"] = stage
        if level:
            selected["level"] = level
        else:
            # Keep the fingerprint of previously applied profiles without a level.
            selected.pop("level", None)
        version = _fingerprint([selected, measured])

    catalog = load_revival_catalog(dex)
    if revival_apk is not None and directory.name == "offline-device" and request is None:
        from local_item_icons import prepare_icons
        prepare_icons(directory.parent, revival_apk, catalog)
    if english:
        # All editable names have reviewed translations. Also available before
        # the first English launch, with no translation runtime or model.
        from revival_review_english import REVIEWED_CATALOG_TEXT

    def rows(table):
        return msgpack.unpackb(catalog.tables[table].payload, raw=False)["data"]["data"]

    areas = {r["area_id"]: r["area_name"] for r in rows(24)}
    labels = {str(r["id"]): REVIEWED_CATALOG_TEXT[r["name"]] if english else r["name"] for r in rows(18)}
    cleared = set(measured.get("clearedStages", ()))
    stages, levels = [], []
    for row in rows(10):
        stage_id, area = row["id"], row["area_id"]
        plan = plans[str(stage_id)]
        if plan["category_id"] != 1 or not plan["prerequisite"]:
            continue
        chapter = f"Chapter {area // 100000 % 10} Area {area // 1000 % 100}" if english else areas[area]
        if plan["kind"] == "story":
            scene = REVIEWED_CATALOG_TEXT[row["stage_name"]] if english else row["stage_name"]
            stages.append({"id": stage_id, "name": f"{chapter} · {scene}"})
        elif plan["kind"] == "battle":
            battle = f"Stage {(stage_id - area) // 100}" if english else row["stage_name"]
            title = f"{chapter} · {battle}"
            if stage_id == 1100100:
                title = "Tutorial battle" if english else row["stage_name"]
            levels.append({"id": stage_id, "name": title, "cleared": stage_id in cleared})
    levels.sort(key=lambda choice: choice["id"])
    next_level = 0
    if "clearedStages" in measured:
        next_level = next((choice["id"] for choice in levels if not choice["cleared"]), 0)
    digest = _fingerprint(selected)
    applied = directory / APPLIED
    pending = bool(selected["items"] or "gems" in selected or selected["stage"] or selected.get("level")
                   or selected.get("unlockAll") or "wardrobe" in selected)
    pending = pending and (not applied.exists() or applied.read_text("ascii") != digest)
    live = measured.get("items", {})
    snapshot = isinstance(live, dict) and live.keys() == defaults.keys() and all(
        type(n) is int and 0 <= n <= MAX for n in live.values()
    )
    shown = defaults | (live if snapshot else {})
    if not snapshot or pending or measured.get("applied") != digest:
        shown.update(selected["items"])
    items = [{"id": int(k), "name": labels[k], "count": shown[k], "default": v} for k, v in defaults.items()]
    if request is not None:
        directory.mkdir(parents=True, exist_ok=True)
        write_file(directory / SETTINGS, _encoded(selected), preserve=False)
    return {
        "version": version, "items": items, "stage": selected["stage"], "stages": stages, "max": MAX,
        "level": selected.get("level", 0), "levels": levels, "nextLevel": next_level,
        "activeStage": measured.get("activeStage", 0),
        "unlockAll": selected.get("unlockAll", False), "totalStages": len(plans),
        "pending": pending, "snapshot": snapshot, "cleared": measured.get("cleared", 0),
        "lastStage": measured.get("lastStage", 0),
    }


def _adb(adb, serial, *args, data=b""):
    result = subprocess.run(
        [str(adb), "-s", serial, *args], input=data, capture_output=True, timeout=6,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "ADB command failed.")
    return result.stdout


def check_device(adb, serial):
    if not re.fullmatch(r"emulator-[0-9]{4}", serial) or _adb(
        adb, serial, "emu", "avd", "name"
    ).splitlines()[:1] != [b"GravureRevivalOffline28"]:
        raise ValueError("Only the managed Offline AVD can receive progress changes.")


def install_wardrobe(adb, serial, selected, dex, *, live=False):
    if "wardrobe" not in selected:
        return
    check_device(adb, serial)
    counts = wardrobe_counts(load_revival_profile_data(dex), selected["wardrobe"])
    payload = bytes(counts.values())
    shell = f"""
set -e
test {"-n" if live else "-z"} "$(pidof jp.furyu.tologra)"
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
cd /data/data/jp.furyu.tologra
uid=$(stat -c %u .)
test "$uid" -ge 10000
test ! -L files
test ! -L {WARDROBE_FILE}
umask 077
tmp=$(mktemp files/.gear-XXXXXXXX)
base64 -d > "$tmp"
test "$(stat -c %s "$tmp")" = 1072
chown "$uid:$uid" "$tmp"
restorecon "$tmp"
mv -f "$tmp" {WARDROBE_FILE}
sha256sum {WARDROBE_FILE}
"""
    received = _adb(adb, serial, "shell", "-T", shell, data=base64.b64encode(payload)).split()
    if received[:1] != [sha256(payload).hexdigest().encode()]:
        raise RuntimeError("The Offline wardrobe did not verify.")


def install_items(adb, serial, selected, *, live=False):
    check_device(adb, serial)
    items = dict(selected["items"])
    if "gems" in selected or selected.get("infiniteGems"):
        # Offline v014 starts with zero paid Gems. Its free and total rows
        # are independent and both are read by the native balance dialog.
        gems = MAX if selected.get("infiniteGems") else selected["gems"]
        items.update({"4": gems, "5": gems})
    payload = b"".join(struct.pack("<II", int(i), count) for i, count in items.items())
    payload = payload.ljust(143 * 8, b"\0")
    shell = f"""
set -e
test {"-n" if live else "-z"} "$(pidof jp.furyu.tologra)"
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
cd /data/data/jp.furyu.tologra
uid=$(stat -c %u .)
test "$uid" -ge 10000
test ! -L files
if [ ! -d files ]; then mkdir -m 700 files; chown "$uid:$uid" files; restorecon files; fi
umask 077
tmp=$(mktemp files/.items-XXXXXXXX)
base64 -d > "$tmp"
test "$(stat -c %s "$tmp")" = 1144
chown "$uid:$uid" "$tmp"
restorecon "$tmp"
if [ {"1" if live else "0"} = 0 ] && [ -f {SNAPSHOT} ] && ! cmp -s "$tmp" {INPUT_FILE}; then rm -f {SNAPSHOT}; fi
mv -f "$tmp" {INPUT_FILE}
sha256sum {INPUT_FILE}
"""
    # Windows adb shell may treat 0x1a as EOF and expand LF on output.
    # Encode both directions so all little-endian IDs and counts survive.
    received = _adb(adb, serial, "shell", "-T", shell, data=base64.b64encode(payload)).split()
    if received[:1] != [sha256(payload).hexdigest().encode()]:
        raise RuntimeError("The Offline item file did not verify.")


def _live_items(adb, serial):
    check_device(adb, serial)
    encoded = _adb(adb, serial, "shell", "-T", f"""
set -e
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
test -n "$(pidof jp.furyu.tologra)"
test ! -L {SNAPSHOT}
test "$(stat -c %s {SNAPSHOT})" = 1144
base64 {SNAPSHOT}
""")
    binary = base64.b64decode(b"".join(encoded.splitlines()), validate=True)
    if len(binary) != 143 * 8:
        raise RuntimeError("Reopen the Offline shop after the inventory has loaded.")
    items = dict(struct.iter_unpack("<II", binary))
    if (len(items) != 143 or any(not i or count > MAX for i, count in items.items())
            or items.get(3) != 0 or 5 not in items or items.get(4) != items[5]):
        raise ValueError("The Offline inventory did not verify.")
    return items


def infinite_gems(directory):
    return _load(directory / SETTINGS, {}).get("infiniteGems") is True


def gem_balance(adb, serial, directory=None):
    """The native Offline shop snapshots the current save before posting its event."""
    current = _live_items(adb, serial)[5]
    if current < MAX and directory and infinite_gems(directory):
        return buy(adb, serial, directory, 5, 1, infinite=True)["count"]
    return current


def shop_inventory(adb, serial):
    """Only non-gem inventory belongs in the item picker."""
    return {i: count for i, count in _live_items(adb, serial).items() if i not in (3, 4, 5)}


def _request_snapshot(adb, serial, signal, octal):
    """Request a fresh, complete HUD snapshot under the caller's offline lock."""
    check_device(adb, serial)
    # The HUD closes its snapshot before unlinking the signal. Move the old
    # snapshot out of the way first: the timestamps can have equal seconds
    # and identical inventories legitimately have identical hashes. Publish
    # with a hard link so a pending command is never overwritten, and only
    # retract our own inode on timeout. A missing HUD keeps the prior cache.
    output = _adb(adb, serial, "shell", "-T", f"""
set -e
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
pid=$(pidof jp.furyu.tologra)
test -n "$pid"
cd /data/data/jp.furyu.tologra
test ! -L files
uid=$(stat -c %u .)
test "$uid" -ge 10000
signal={signal}
snapshot={SNAPSHOT}
test ! -L "$signal"
test ! -e "$signal"
test ! -L "$snapshot"
if [ -e "$snapshot" ]; then
    test -f "$snapshot"
    test "$(stat -c %u "$snapshot")" = "$uid"
fi
umask 077
tmp=$(mktemp files/.refresh-XXXXXXXX)
old="$tmp.previous"
if [ -e "$old" ] || [ -L "$old" ]; then rm -f "$tmp"; exit 1; fi
cleanup() {{
    if [ ! -L "$signal" ] && [ -f "$signal" ] && [ "$(stat -c %i "$signal")" = "$(stat -c %i "$tmp")" ]; then
        rm -f "$signal"
    fi
    if [ -f "$old" ] && [ ! -e "$snapshot" ] && [ ! -L "$snapshot" ]; then
        ln "$old" "$snapshot" || true
    fi
    rm -f "$tmp" "$old"
}}
trap cleanup EXIT
printf '{octal}' > "$tmp"
test "$(stat -c %s "$tmp")" = 12
chown "$uid:$uid" "$tmp"
restorecon "$tmp"
if [ -f "$snapshot" ]; then mv "$snapshot" "$old"; fi
ln "$tmp" "$signal"
i=0
while [ -f "$signal" ] && [ "$i" -lt 60 ]; do
    sleep 0.05
    i=$((i + 1))
done
test ! -e "$signal"
test ! -L "$signal"
test "$(pidof jp.furyu.tologra)" = "$pid"
test ! -L "$snapshot"
test -f "$snapshot"
test "$(stat -c %u "$snapshot")" = "$uid"
test "$(stat -c %s "$snapshot")" = 1144
echo snapshot-received
""")
    if output.rstrip().splitlines()[-1:] != [b"snapshot-received"]:
        raise RuntimeError("Return to the offline home screen, then try again.")


def _send_shop(adb, serial, item, count=None, free=0, *, deferred=False):
    from native_shop_entry import _SIGNALS

    # The two online operations omit amounts. Reserve the unused free-Gems
    # field for an explicit offline spend-to-zero on coins or friend points.
    if item in (1, 2) and count == 0 and free == 0:
        check_device(adb, serial)
        free = 0xFFFFFFFF
    if count is None:
        count = 0
    payload = struct.pack("<III", item, count, free)
    # API 23 lacks shell v2 binary stdin. Send only generated octal bytes.
    octal = "".join(f"\\{byte:03o}" for byte in payload)
    if item == 0xFFFFFFFF:
        if count or free or deferred:
            raise ValueError("Invalid live inventory request.")
        return _request_snapshot(adb, serial, _SIGNALS, octal)
    output = _adb(adb, serial, "shell", f"""
set -e
cd /data/data/jp.furyu.tologra
test ! -L files
uid=$(stat -c %u .)
test "$uid" -ge 10000
umask 077
tmp=files/.shop-$$
trap 'rm -f "$tmp"' EXIT
printf '{octal}' > "$tmp"
test "$(stat -c %s "$tmp")" = 12
chown "$uid:$uid" "$tmp"
restorecon "$tmp"
mv -f "$tmp" {_SIGNALS}
{"echo menu-queued; exit 0" if deferred else ""}
i=0
while [ -f {_SIGNALS} ] && [ "$i" -lt 60 ]; do
    sleep 0.05
    i=$((i + 1))
done
if [ -f {_SIGNALS} ]; then rm -f {_SIGNALS}; else echo menu-received; fi
""")
    # API 23 merges restorecon's SELinux status line into shell stdout.
    if output.rstrip().splitlines()[-1:] != [b"menu-queued" if deferred else b"menu-received"]:
        raise RuntimeError("Reopen the in-game shop and try again.")


def check_online_device(adb, serial):
    if not re.fullmatch(r"emulator-[0-9]{4}", serial):
        raise ValueError("Invalid managed device.")
    names = _adb(adb, serial, "emu", "avd", "name").splitlines()
    if not names or not re.fullmatch(rb"Gravure(?:Local(?:PlayerTwo|-[A-Za-z0-9_-]+)?|Remote-[A-Za-z0-9_-]+)", names[0]):
        raise ValueError("The online shop requires a connected device.")


def _online_command(adb, serial, command):
    check_online_device(adb, serial)
    with _SHOP_LOCK:
        _send_shop(adb, serial, command)


def refresh_online(adb, serial):
    """Request MemberGetCommonItem. No online balance ever comes from the launcher."""
    _online_command(adb, serial, 1)


def queue_online_refresh(adb, serial):
    """Leave a fixed, idempotent refresh for the next MenuHUD update.

    Unlike a shop opened in the game, a browser order may happen during a
    quest, with no HUD available for several minutes. Startup clears stale
    commands before launching the client.
    """
    check_online_device(adb, serial)
    with _SHOP_LOCK:
        _send_shop(adb, serial, 1, deferred=True)


def open_online_items(adb, serial):
    """Open the existing server-authorized coin catalog from the gem page."""
    _online_command(adb, serial, 2)


@contextmanager
def _offline_shop_lock(directory):
    """The launcher wallet and game shop run in different Python processes."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ".offline-shop.lock"
    if path.is_symlink() or directory.is_symlink():
        raise ValueError("Invalid Offline profile folder.")
    with _SHOP_LOCK, path.open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Wait for the other Offline purchase to finish.") from exc
        # Closing the descriptor releases the byte-range lock on both platforms.
        yield


def _check_applied(directory, selected):
    applied = directory / APPLIED
    if applied.is_symlink() or (applied.exists() and applied.read_text("ascii") != _fingerprint(selected)):
        raise ValueError("Offline settings changed. Restart the game to apply them first.")


def _apply_purchase(adb, serial, directory, selected, item_id, count):
    _send_shop(adb, serial, item_id, count, count if item_id == 5 else 0)
    confirmed = _live_items(adb, serial)
    if confirmed[item_id] != count:
        raise RuntimeError("The game did not confirm the new balance.")
    write_file(directory / SETTINGS, _encoded(selected), preserve=False)
    write_file(directory / APPLIED, _fingerprint(selected).encode("ascii"), preserve=False)
    install_items(adb, serial, selected, live=True)
    return confirmed


def wallet_edit(directory, dex, request, *, adb=None, serial=None):
    """Apply one positive addition to a verified Offline wallet, never a caller-supplied total."""
    if (not isinstance(request, dict) or set(request) != {"currency", "amount", "balance", "version"}
            or type(request["currency"]) is not str or request["currency"] not in _CURRENCIES
            or type(request["amount"]) is not int or not 1 <= request["amount"] <= MAX
            or type(request["balance"]) is not int or not 0 <= request["balance"] <= MAX
            or type(request["version"]) is not str or bool(adb) != bool(serial)):
        raise ValueError("Invalid Offline wallet request.")
    item_id = _CURRENCIES[request["currency"]]
    with _offline_shop_lock(directory):
        selected = settings(directory, dex, balances(dex))
        measured = _load(directory / MEASURED, {})
        if request["version"] != _fingerprint([selected, measured]):
            raise ValueError("The Offline profile changed. Reload your save and try again.")
        if selected.get("unlockAll"):
            raise ValueError("Apply or cancel Unlock all before adding currency.")
        infinite = selected.get("infiniteGems", False)
        if item_id == 5 and infinite:
            raise ValueError("Turn off Infinite gems in Gem Shop before adding gems.")
        if adb:
            _check_applied(directory, selected)
            try:
                _send_shop(adb, serial, 0xFFFFFFFF)
            except RuntimeError as exc:
                raise RuntimeError("Return to the offline home screen, then try again.") from exc
            amounts = _live_items(adb, serial)
        else:
            from offline_collection import _cached, inventory_account
            from local_profile import common_balances
            account = inventory_account(selected, measured, _cached(directory))
            amounts = common_balances(load_revival_profile_data(dex), account)
        if any(type(amounts.get(i)) is not int or not 0 <= amounts[i] <= MAX for i in _CURRENCIES.values()):
            raise ValueError("The Offline wallet could not be verified.")
        if amounts[item_id] != request["balance"]:
            raise ValueError("Your balance changed. Reload your save and try again.")
        count = amounts[item_id] + request["amount"]
        if count > MAX:
            raise ValueError(f"The maximum balance is {MAX:,}.")
        amounts = {**amounts, item_id: count}
        # A pending profile overrides older snapshots. Preserve the current value
        # of previously edited currencies, including changes made during play.
        for i in (1, 2):
            if i == item_id or str(i) in selected["items"]:
                selected["items"][str(i)] = amounts[i]
        if item_id == 5 or ("gems" in selected and not infinite):
            selected["gems"] = amounts[5]
        if adb:
            amounts = _apply_purchase(adb, serial, directory, selected, item_id, count)
        else:
            write_file(directory / SETTINGS, _encoded(selected), preserve=False)
        wallet = {name: amounts[i] for name, i in _CURRENCIES.items()}
        wallet["infiniteGems"] = infinite
        if infinite:
            wallet["gems"] = MAX
        return {"wallet": wallet, "inventoryVersion": _fingerprint([selected, measured])}


def buy(adb, serial, directory: Path, item_id: int, quantity: int, *, infinite=None):
    """Add local inventory, verify the live native result and persist only that row."""
    if type(item_id) is not int or item_id in (3, 4) or type(quantity) is not int or not 1 <= quantity <= MAX:
        raise ValueError("Choose an Offline item and a positive quantity.")
    if infinite is not None and (item_id != 5 or type(infinite) is not bool or quantity != 1):
        raise ValueError("Invalid Offline gem option.")
    with _offline_shop_lock(directory):
        live = _live_items(adb, serial)
        if item_id not in live:
            raise ValueError("Unknown Offline item.")
        if infinite is None and quantity > MAX - live[item_id]:
            raise ValueError(f"This item can hold up to {MAX:,}.")
        selected = _load(directory / SETTINGS, {"items": {}, "stage": 0})
        if not isinstance(selected, dict) or not isinstance(selected.get("items"), dict):
            raise ValueError("Invalid Offline settings.")
        if any(key not in {str(i) for i in live if i not in (3, 4, 5)}
               or type(n) is not int or not 0 <= n <= MAX for key, n in selected["items"].items()):
            raise ValueError("Invalid Offline inventory.")
        _check_applied(directory, selected)
        count = live[item_id] + quantity
        if infinite is not None:
            # Keep the player's original balance separate from the reversible
            # cap. The native inventory callback reloads the cap on every sync.
            if infinite:
                if not selected.get("infiniteGems"):
                    selected["gems"] = live[5]
                selected["infiniteGems"] = True
                count = MAX
            else:
                if not selected.pop("infiniteGems", False):
                    raise ValueError("Infinite gems are already off.")
                count = selected.get("gems")
                if type(count) is not int or not 0 <= count <= MAX:
                    raise ValueError("The previous balance could not be verified.")
        elif item_id == 5:
            if selected.get("infiniteGems"):
                raise ValueError("Turn off infinite gems before adding an amount.")
            selected["gems"] = count
        else:
            selected["items"][str(item_id)] = count
        _apply_purchase(adb, serial, directory, selected, item_id, count)
        if infinite is not None:
            return {"id": item_id, "infinite": infinite, "count": count}
        return {"id": item_id, "added": quantity, "count": count}


def capture(adb, serial, directory):
    check_device(adb, serial)
    # Android is in the background. Read in place, including the live WAL.
    shell = f"""
set -e
cd /data/data/jp.furyu.tologra
db=databases/embedded_quests.sqlite3
if [ -s "$db" ]; then
    sqlite3 "file:$db?mode=ro" "
        BEGIN;
        SELECT stage_id,MAX(rowid) FROM quest_sessions WHERE status='cleared' GROUP BY stage_id ORDER BY MAX(rowid);
        SELECT 'ACTIVE|' || stage_id FROM quest_sessions WHERE status='active' ORDER BY rowid DESC LIMIT 1;
        COMMIT;"
fi
echo ITEMS
if [ -s {SNAPSHOT} ]; then base64 {SNAPSHOT}; fi
"""
    raw = _adb(adb, serial, "shell", "-T", shell).decode("ascii").replace("\r", "")
    quests, sep, binary = raw.partition("ITEMS\n")
    if not sep:
        raise ValueError("No Offline snapshot received.")
    quests, _, active = quests.partition("ACTIVE|")
    stages = [tuple(map(int, line.split("|"))) for line in quests.splitlines() if line.strip()]
    live = base64.b64decode(binary)
    items = {}
    if len(live) == 143 * 8:
        items = {str(i): n for i, n in struct.iter_unpack("<II", live) if i not in (3, 4, 5) and n <= MAX}
    applied = directory / APPLIED
    measured = {"items": items, "cleared": len(stages), "applied": applied.read_text("ascii") if applied.exists() else "",
                "clearedStages": [stage for stage, _ in stages], "activeStage": int(active) if active else 0,
                "lastStage": next((stage for stage, row in reversed(stages) if row != -stage * 1000000), 0)}
    write_file(directory / MEASURED, _encoded(measured), preserve=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--revival-apk", type=Path)
    parser.add_argument("--english", action="store_true")
    parser.add_argument("--adb", type=Path)
    parser.add_argument("--serial")
    parser.add_argument("action", choices=("list", "save", "capture", "inventory", "wallet", "activities", "login"))
    args = parser.parse_args()
    if args.action == "capture":
        failure = None
        try:
            capture(args.adb, args.serial, args.directory)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            # Quest and card data live in independent databases. A failed
            # progress read must not skip the last chance to cache the album.
            failure = error
        # A missing picture must not invalidate the inventory or delay shutdown
        # until the next boot. Never run this for a connected save.
        try:
            from offline_collection import capture_collection
            capture_collection(args.adb, args.serial, args.directory)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError, IndexError):
            print("Offline gallery unavailable. Reopen the profile while playing.", file=sys.stderr)
        if failure is not None:
            parser.exit(1, f"Offline snapshot: {failure}\n")
        return
    try:
        with zipfile.ZipFile(args.revival_apk) as apk, apk.open("classes.dex") as stream:
            dex = RevivalDex(stream.read(34_000_000))
        request = None
        if args.action in ("save", "inventory", "wallet", "activities"):
            body = sys.stdin.read(65537)
            if len(body) > 65536 or not isinstance(request := json.loads(body), dict):
                raise ValueError("Invalid Offline profile request.")
        if args.action in ("activities", "login"):
            from offline_activities import handle
            result = handle(args.directory, dex, args.english, request or {"action": args.action},
                            adb=args.adb, serial=args.serial)
        elif args.action == "inventory":
            result = inventory_edit(args.directory, dex, request)
        elif args.action == "wallet":
            result = wallet_edit(args.directory, dex, request, adb=args.adb, serial=args.serial)
        else:
            result = edit(args.directory, dex, args.english, request, revival_apk=args.revival_apk)
            if args.action == "list":
                from offline_activities import read
                stock = read(args.directory)["config"].get("stock")
                if isinstance(stock, list) and all(type(i) is int for i in stock):
                    result["storeStock"] = stock
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        result = {"error": str(error)}
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
