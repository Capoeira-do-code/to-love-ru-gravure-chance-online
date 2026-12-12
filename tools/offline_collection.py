"""Read the managed offline player's collection without modifying Android data.

Only the offline window can ask for its local pictures. No photo is published
to the game server. The owned device's final profile capture caches a bounded
read-only view for the launcher, including the newest images that fit.
"""

import argparse
import base64
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

import msgpack

from offline_inventory import SNAPSHOT
from offline_profile import _adb, _load, check_device, MEASURED, SETTINGS
from prepare_local_data import write_file
from profile_store import valid_name


_CACHE = "collection-snapshot.json"
# v014 EmbeddedTutorial.memberState returns a fixed rank even after stage grants.
_OFFLINE_LEVEL = 500
_IMAGE_LIMIT = 4 * 1024 * 1024
_CACHE_LIMIT = 16 * 1024 * 1024
_PICTURE_BUDGET = 8 * 1024 * 1024
_CARD_FIELDS = (
    "u_id", "costume_id", "level", "favorite", "experience", "evolution", "skill_level", "pose_id", "picture_id",
    "background_id", "accessory_id", "expression_id", "picture_create_time", "plus_hp", "plus_attack",
    "plus_recovery", *(f"ex_skill_{i:02}" for i in range(10)),
)
# The immutable SQL text reads existing WALs, never creates a save on first run.
# Hex protects names and MessagePack from the Windows console's CRLF handling.
_GUARD = """
set -e
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
cd /data/data/jp.furyu.tologra
for p in databases files files/cache files/cache/shot; do test ! -L "$p"; done
"""
_READ = _GUARD + """
for db in databases/embedded_member.sqlite3 databases/embedded_cards.sqlite3 databases/embedded_quests.sqlite3; do
    test ! -L "$db"
    test ! -L "$db-shm"
    test ! -L "$db-wal"
done
query() {
    db="databases/embedded_$1.sqlite3"
    if [ -s "$db" ] && [ "$(sqlite3 "file:$db?mode=ro" "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='$2'")" = 1 ]; then
        sqlite3 -bail -cmd '.timeout 900' "file:$db?mode=ro" "$3"
    fi
}
query member profile "SELECT 'NAME',hex(name) FROM profile WHERE id=1"
query cards cards "SELECT 'CARD',hex(record) FROM cards WHERE length(record) BETWEEN 1 AND 16384 ORDER BY id LIMIT 500"
query cards card_leader "SELECT 'LEADER',u_id FROM card_leader WHERE id=1"
query cards character_commu_costume "SELECT 'OUTFIT',character_id,costume_model_id FROM character_commu_costume LIMIT 8"
query cards character_commu_background "SELECT 'BG',character_id,background_master_id FROM character_commu_background LIMIT 8"
# A stage granted through offline_progress stays cleared. Its synthetic
# rowid must not count towards battle wins.
query quests quest_sessions "SELECT 'STAGE',stage_id,sum(rowid != -stage_id*1000000) FROM quest_sessions WHERE status='cleared' GROUP BY stage_id LIMIT 304"
query quests quest_sessions "SELECT 'PLAY',stage_id,status,hex(substr(request,1,4096)) FROM quest_sessions WHERE rowid != -stage_id*1000000 AND status IN ('active','cleared','failed','aborted') ORDER BY rowid DESC LIMIT 50"
for file in files/cache/shot/gshot_fl_[0-9][0-9][0-9].jpg; do
    if [ -f "$file" ] && [ ! -L "$file" ]; then echo "FILE|$file"; fi
done
""" + f"""
if [ ! -L {SNAPSHOT} ] && [ -f {SNAPSHOT} ] && [ "$(stat -c %s {SNAPSHOT})" = 1144 ]; then
    echo ITEMS
    base64 {SNAPSHOT}
fi
"""


def _parse(payload: bytes) -> dict:
    if len(payload) > 18 * 1024 * 1024:
        raise ValueError("Offline collection is too large.")
    text = payload.decode("ascii").replace("\r", "")
    rows, _, raw = text.partition("ITEMS\n")
    result = {"cards": [], "characters": {}, "stages": {}, "images": [], "sessions": []}
    owned = set()
    for line in rows.splitlines():
        if not line:
            continue
        tag, *parts = line.split("|")
        if tag == "NAME":
            name = bytes.fromhex(parts[0]).decode("utf-8")
            if name and valid_name(name):
                result["name"] = name
        elif tag == "CARD":
            record = msgpack.unpackb(bytes.fromhex(parts[0]), raw=False, max_map_len=200)
            if not isinstance(record, dict):
                raise ValueError("Unexpected Offline card data.")
            card = {k: record[k] for k in _CARD_FIELDS if type(record.get(k)) in (int, bool)}
            if not 0 < card.get("u_id", 0) <= 0xffffffff or not card.get("costume_id"):
                raise ValueError("Invalid Offline card.")
            result["cards"].append(card)
            owned.add(card["u_id"])
        elif tag == "LEADER":
            result["leader"] = int(parts[0])
        elif tag in ("OUTFIT", "BG"):
            field = "costume_model_id" if tag == "OUTFIT" else "background_master_id"
            result["characters"].setdefault(str(int(parts[0])), {})[field] = int(parts[1])
        elif tag == "STAGE":
            result["stages"][str(int(parts[0]))] = int(parts[1])
        elif tag == "PLAY":
            # Keep only references to locally owned cards, never a saved
            # request, helper code, token or result in the launcher cache.
            try:
                request = json.loads(bytes.fromhex(parts[2]))
            except (ValueError, RecursionError):
                request = None
            units = []
            if isinstance(request, dict):
                for i in range(3):
                    uid = request.get(f"unit_uid{i}")
                    if isinstance(uid, str) and re.fullmatch(r"[0-9]{1,10}", uid):
                        uid = int(uid)
                    units.append(uid if type(uid) is int and uid in owned else None)
            result["sessions"].append([int(parts[0]), parts[1], units])
        elif tag == "FILE":
            match = re.fullmatch(r"files/cache/shot/gshot_fl_([0-9]{3})\.jpg", parts[0])
            if match and 1 <= int(match[1]) <= 500:
                result["images"].append(int(match[1]))
    if raw:
        items = dict(struct.iter_unpack("<II", base64.b64decode(b"".join(raw.encode().splitlines()), validate=True)))
        if len(items) != 143 or any(not item or n > 999999999 for item, n in items.items()):
            raise ValueError("Invalid Offline inventory.")
        result["items"] = {str(k): v for k, v in items.items() if k not in (3, 4, 5)}
        result["gems"] = items[5]
    return result


def _index(snapshot):
    """The native cache slot is not a card ID. Slots can be reused after a sale."""
    images = set(snapshot.get("images", ()))
    cards = snapshot.get("cards", ())
    counts = Counter(card.get("picture_id") for card in cards)
    indexed = {}
    for card in cards:
        slot = card.get("picture_id", 0)
        if slot in images and counts[slot] == 1:
            indexed[card["u_id"]] = slot
            images.remove(slot)
    # A single starter card in a new save has no picture_id yet.
    if len(cards) == 1 and len(images) == 1 and not indexed and not cards[0].get("picture_id"):
        indexed[cards[0]["u_id"]] = images.pop()
    # Do not guess links after card sales. Keep unmatched native shots available
    # in the owner's offline gallery under separate, negative photo IDs.
    indexed.update((-slot, slot) for slot in sorted(images))
    return indexed


def _device(adb, serial):
    check_device(adb, serial)
    return _parse(_adb(adb, serial, "shell", "-T", _READ))


def _images(adb, serial, slots, budget):
    if not slots:
        return {}
    if len(slots) > 500 or any(type(n) is not int or not 1 <= n <= 500 for n in slots):
        raise ValueError("Invalid Offline photo.")
    request = _GUARD + f"""
left={budget}
for n in {' '.join(f'{n:03}' for n in slots)}; do
    file="files/cache/shot/gshot_fl_$n.jpg"
    if [ -f "$file" ] && [ ! -L "$file" ]; then
        size=$(stat -c %s "$file")
        if [ "$size" -gt 0 ] && [ "$size" -le {_IMAGE_LIMIT} ] && [ "$size" -le "$left" ]; then
            echo "SHOT|$n"
            base64 "$file"
            left=$((left-size))
        fi
    fi
done
"""
    data = _adb(adb, serial, "shell", "-T", request)
    if len(data) > 2 * budget + 10000:
        raise ValueError("Oversized Offline photo data.")
    results = {}
    for part in data.split(b"SHOT|")[1:]:
        number, _, body = part.partition(b"\n")
        if int(number) in slots:
            results[str(int(number))] = b"".join(body.splitlines()).decode("ascii")
    return results


def capture_collection(adb, serial, directory):
    snapshot = _device(adb, serial)
    badge = {"name": snapshot.get("name") or "Offline", "level": _OFFLINE_LEVEL}
    write_file(directory / "collection-badge.json", json.dumps(badge).encode("ascii"), preserve=False)
    try:
        # Capture local full-size photos in a single bounded ADB exchange.
        snapshot["pictures"] = _images(adb, serial, sorted(snapshot["images"], reverse=True), _PICTURE_BUDGET)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        snapshot["pictures"] = {}
    encoded = json.dumps(snapshot, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if len(encoded) > _CACHE_LIMIT:
        raise ValueError("Offline collection cache is too large.")
    write_file(directory / _CACHE, encoded, preserve=False)


def _cached(directory):
    path = directory / _CACHE
    if not path.exists():
        return {}
    if path.is_symlink() or path.stat().st_size > _CACHE_LIMIT:
        raise ValueError("Invalid Offline collection cache.")
    return json.loads(path.read_bytes())


def photo(snapshot, photo_id, adb=None, serial=None):
    """Serve only local, known gallery entries, never an arbitrary client path."""
    from PIL import Image

    slot = _index(snapshot).get(photo_id)
    if type(photo_id) is not int or not slot:
        raise ValueError("Unknown Offline photo.")
    sources = _images(adb, serial, [slot], _IMAGE_LIMIT) if adb else snapshot.get("pictures", {})
    data = sources.get(str(slot))
    if not data:
        raise ValueError("Open the Offline game to see this photo.")
    payload = base64.b64decode(data, validate=True)
    if not 0 < len(payload) <= _IMAGE_LIMIT:
        raise ValueError("Invalid Offline picture size.")
    with Image.open(BytesIO(payload)) as picture:
        if picture.format != "JPEG" or max(picture.size) > 4096:
            raise ValueError("Invalid Offline JPEG.")
        picture.load()
    return {"mime": "image/jpeg", "data": data}


def offline_collection(directory, apk, english, snapshot, *, live=False):
    from types import SimpleNamespace
    from local_costume_inventory import CostumeInventory
    from local_profile import GRAVURE_ITEMS
    from local_quest import quest_fixtures
    from player_collection import collection, configure_collection
    from revival_catalog import RevivalDex, load_revival_catalog
    from revival_profile_data import load_revival_profile_data

    with zipfile.ZipFile(apk) as package, package.open("classes.dex") as stream:
        dex = RevivalDex(stream.read(34_000_000))
    defaults = load_revival_profile_data(dex)
    profiles = SimpleNamespace(
        starter_replies=defaults, starter_cards=snapshot.get("cards", []),
        wardrobe=CostumeInventory(defaults[GRAVURE_ITEMS]["data"]["data"]),
        quests=None, ranks=None, capacity_shop=False, stamina_max=None, affinity=None, precious=None,
        recent_sessions=snapshot.get("sessions"),
    )
    catalog = load_revival_catalog(dex)
    if directory.name == "offline-device":
        from local_item_icons import prepare_icons
        prepare_icons(directory.parent, apk, catalog)
    if english:
        from revival_english import apply_english_catalog, ENGLISH_VERSION
        cache = directory.parent / "localization" / "en" / f"v{ENGLISH_VERSION}" / "catalog.json"
        if cache.is_file():
            catalog = apply_english_catalog(catalog, cache)
    configure_collection(profiles, catalog, apk)
    if english:
        from revival_review_english import REVIEWED_CATALOG_TEXT
        for stage in profiles.collection_stages.values():
            for key in ("name", "area"):
                stage[key] = REVIEWED_CATALOG_TEXT.get(stage[key], stage[key])
        for items in profiles.collection_tables.values():
            for row in items.values():
                for field in ("name", "card_name", "cos_name", "description", "cos_description"):
                    if field in row and row[field] in REVIEWED_CATALOG_TEXT:
                        row[field] = REVIEWED_CATALOG_TEXT[row[field]]
    measured = _load(directory / MEASURED, {})
    settings = _load(directory / SETTINGS, {})
    account = {
        "name": snapshot.get("name") or "Offline",
        "leader_card_id": snapshot.get("leader"), "character_selections": snapshot.get("characters", {}),
        "items": {**settings.get("items", {}), **measured.get("items", {}), **snapshot.get("items", {})},
    }
    if "gems" in snapshot or "gems" in settings:
        account["gems"] = snapshot.get("gems", settings.get("gems"))
    result = collection(profiles, "", account)
    plans = quest_fixtures(dex)["plans"]
    # Legacy measured snapshots only contain stage IDs, not played counts.
    cleared = snapshot.get("stages", {str(key): 0 for key in measured.get("clearedStages", ())})
    result["progress"].update(
        cleared=len(cleared), totalStages=len(plans),
        wins=sum(n for stage, n in cleared.items() if plans.get(stage, {}).get("kind") == "battle"),
    )
    indexes = _index(snapshot)
    available = {k for k, slot in indexes.items() if live or str(slot) in snapshot.get("pictures", {})}
    for row in result["gallery"] + result["cards"]:
        row["hasPhoto"] = row["id"] in available
    result["gallery"].extend(
        {"id": key, "name": f"Photo #{slot}", "hasPhoto": True, "characterId": 0, "character": "",
         "outfit": 0, "pose": 0, "background": 0, "accessory": 0, "createdAt": 0}
        for key, slot in indexes.items() if key < 0 and key in available
    )
    result["offline"] = True
    result["live"] = live
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--revival-apk", type=Path, required=True)
    parser.add_argument("--english", action="store_true")
    parser.add_argument("--adb", type=Path)
    parser.add_argument("--serial")
    parser.add_argument("--photo", type=int)
    args = parser.parse_args()
    try:
        if bool(args.adb) != bool(args.serial):
            raise ValueError("Invalid Offline endpoint.")
        snapshot = _device(args.adb, args.serial) if args.adb else _cached(args.directory)
        if args.photo is not None:
            result = photo(snapshot, args.photo, args.adb, args.serial)
        else:
            result = offline_collection(args.directory, args.revival_apk, args.english, snapshot, live=bool(args.adb))
    except (IndexError, ValueError, RuntimeError, OSError, KeyError, TypeError,
            subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        result = {"error": str(exc)}
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
