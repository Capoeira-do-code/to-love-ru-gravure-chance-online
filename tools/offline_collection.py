"""Read the managed offline player's collection without modifying Android data.

Only the offline window can ask for its local pictures. No photo is published
to the game server. The owned device's final profile capture caches a bounded
read-only view for the launcher with a separate file per native photo.
"""

import argparse
import base64
import hashlib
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
from offline_profile import _adb, _fingerprint, _load, check_device, wardrobe_counts, MAX, MEASURED, SETTINGS
from prepare_local_data import directory as make_directory, write_file
from profile_store import valid_name


_CACHE = "collection-snapshot.json"
# v014 EmbeddedTutorial.memberState returns a fixed rank even after stage grants.
_OFFLINE_LEVEL = 500
_IMAGE_LIMIT = 4 * 1024 * 1024
_CACHE_LIMIT = 16 * 1024 * 1024
_PICTURE_BUDGET = 8 * 1024 * 1024
_PHOTO_FOLDER = "collection-photos"
_CARD_FIELDS = (
    "u_id", "costume_id", "level", "favorite", "experience", "evolution", "skill_level", "pose_id", "picture_id",
    "background_id", "accessory_id", "expression_id", "picture_create_time", "picture_update_time",
    "mepati_trig", "plus_hp", "plus_attack",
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
query cards cards "BEGIN; SELECT 'CARD',hex(record) FROM cards WHERE length(record) BETWEEN 1 AND 16384 ORDER BY id LIMIT 500; SELECT 'CARD_COUNT',count(*) FROM cards; COMMIT;"
echo CARD_END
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
    from player_collection import picture_coordinates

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
            if (not 0 < card.get("u_id", 0) <= 0xffffffff or not card.get("costume_id")
                    or card["u_id"] in owned):
                raise ValueError("Invalid Offline card.")
            card.update(picture_coordinates(record))
            result["cards"].append(card)
            owned.add(card["u_id"])
        elif tag == "CARD_COUNT":
            if int(parts[0]) != len(owned):
                raise ValueError("Incomplete Offline card snapshot.")
            result["cardsRead"] = True
        elif tag == "CARD_END":
            result.setdefault("cardsRead", False)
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
    # v014 normally stores picture_id=0 in embedded_cards.sqlite3, even
    # after adding more cards. The engine allocates the lowest free slot
    # (CGameData::GetBlankPictureIdx). Recover the initial unbroken sequence
    # only when *both* the UIDs and all native slots support that mapping.
    initial = set(range(1, len(cards) + 1))
    if (cards and not any(counts) and images == initial
            and {card["u_id"] for card in cards} == initial):
        indexed.update((uid, uid) for uid in initial)
        images.clear()
    elif len(cards) == 1 and len(images) == 1 and not indexed and not cards[0].get("picture_id"):
        indexed[cards[0]["u_id"]] = images.pop()
    # Keep unmatched slots separate for old clients. The album only lists
    # positive UIDs of owned cards.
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


def _same_photo(card, previous):
    """A level change is harmless. A retake, recycled UID or new outfit is not."""
    from player_collection import PICTURE_COORDINATES

    if not previous or not card.get("picture_create_time"):
        return False
    fields = ("u_id", "costume_id", "pose_id", "background_id", "accessory_id",
              "expression_id", "picture_create_time")
    if any(card.get(k, 0) != previous.get(k, 0) for k in fields):
        return False
    # Older captures omitted update times and camera floats. Only promote an
    # old entry to the new format when the native record wasn't retaken.
    if ((card.get("picture_update_time") or card["picture_create_time"])
            != (previous.get("picture_update_time") or previous["picture_create_time"])):
        return False
    return all(card[k] == previous[k] for k in (*PICTURE_COORDINATES, "mepati_trig")
               if k in card and k in previous)


def _store_photo(photos, encoded):
    data = _validate_jpeg(encoded)
    digest = hashlib.sha256(data).hexdigest()
    path = photos / (digest + ".jpg")
    if (path.is_symlink() or not path.is_file() or path.stat().st_size != len(data)
            or path.read_bytes() != data):
        write_file(path, data, preserve=False)
    return digest


def _sources(snapshot, index, uid):
    """Return a known digest or legacy inline JPEG, never a path from JSON."""
    slot = str(index[uid]) if uid in index else None
    digest = snapshot.get("pictureFiles", {}).get(slot)
    image = snapshot.get("pictures", {}).get(slot)
    if not digest and not image and uid > 0:
        digest = snapshot.get("cardPhotos", {}).get(str(uid))
        image = snapshot.get("cardPictures", {}).get(str(uid))
    if digest and isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest):
        if isinstance(snapshot, _Snapshot):
            path = snapshot.directory / _PHOTO_FOLDER / (digest + ".jpg")
            if (path.resolve() != path.absolute() or not path.is_file()
                    or not 0 < path.stat().st_size <= _IMAGE_LIMIT):
                digest = None
    else:
        digest = None
    return digest, image


def _recover(snapshot, directory, *, photos=None):
    """Keep earlier previews by card identity, independent of temporary Android slots."""
    index = _index(snapshot)
    files = snapshot.get("pictureFiles", {})
    missing = [row for row in snapshot["cards"] if row["u_id"] not in index
               or (photos is not None and str(index[row["u_id"]]) not in files)]
    if not missing:
        return
    try:
        previous = _cached(directory)
    except (ValueError, OSError):
        # A corrupt old JSON snapshot mustn't block a fresh native read.
        return
    old = {row["u_id"]: row for row in previous.get("cards", ())}
    old_index = _index(previous)
    for row in missing:
        uid = row["u_id"]
        if not _same_photo(row, old.get(uid)):
            continue
        digest, raw = _sources(previous, old_index, uid)
        if raw and not digest:
            if photos is None:  # Live reads must not write or race the shutdown cache.
                snapshot.setdefault("cardPictures", {})[str(uid)] = raw
                continue
            try:
                digest = _store_photo(photos, raw)
            except (OSError, ValueError):
                continue
        if digest:
            snapshot.setdefault("cardPhotos", {})[str(uid)] = digest


def capture_collection(adb, serial, directory):
    snapshot = _device(adb, serial)
    if not snapshot.get("cardsRead", bool(snapshot["cards"])):
        # A missing/unmounted cards DB isn't an empty collection. Only a
        # successful SELECT count(*) can confirm that all cards were sold.
        raise ValueError("Offline card database unavailable.")
    badge = {"name": snapshot.get("name") or "Offline", "level": _OFFLINE_LEVEL}
    # v014 starter costume IDs use 200C3100 and regular ones use 40Cxxxxx.
    for row in snapshot["cards"]:
        if row["u_id"] == snapshot.get("leader"):
            costume = row["costume_id"]
            character = costume // (10000 if costume < 40000000 else 100000) % 10
            if 1 <= character <= 8:
                badge["leader"] = character
            break
    write_file(directory / "collection-badge.json", json.dumps(badge).encode("ascii"), preserve=False)
    # Keep the 8 MiB bound per exchange, not per album. Content addressing
    # prevents a recycled slot from replacing the previous card during capture.
    photos = make_directory(directory / _PHOTO_FOLDER)
    hashes = snapshot["pictureFiles"] = {}

    def store(slots):
        try:
            batch = _images(adb, serial, slots, _PICTURE_BUDGET)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            return
        missing = []
        for slot in slots:
            raw = batch.get(str(slot))
            if not raw:
                missing.append(slot)
                continue
            try:
                hashes[str(slot)] = _store_photo(photos, raw)
            except (OSError, ValueError):
                continue
        if missing and len(slots) > 2:
            for i in range(0, len(missing), 2):
                store(missing[i:i + 2])

    slots = sorted(set(snapshot["images"]), reverse=True)
    for i in range(0, len(slots), 24):
        store(slots[i:i + 24])
    _recover(snapshot, directory, photos=photos)
    encoded = json.dumps(snapshot, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if len(encoded) > _CACHE_LIMIT:
        raise ValueError("Offline collection cache is too large.")
    write_file(directory / _CACHE, encoded, preserve=False)
    if len(hashes) == len(slots):
        keep = set(hashes.values()) | set(snapshot.get("cardPhotos", {}).values())
        for path in photos.glob("*.jpg"):
            if re.fullmatch("[a-f0-9]{64}", path.stem) and path.stem not in keep and path.is_file() and not path.is_symlink():
                path.unlink(missing_ok=True)


class _Snapshot(dict):
    """Keep the trusted directory outside the deserialized data."""


def _cached(directory):
    path = directory / _CACHE
    if not path.exists():
        return {}
    if path.is_symlink() or path.stat().st_size > _CACHE_LIMIT:
        raise ValueError("Invalid Offline collection cache.")
    snapshot = _Snapshot(json.loads(path.read_bytes()))
    snapshot.directory = directory
    return snapshot


def _read_collection(directory, adb, serial):
    if not adb:
        return _cached(directory), False
    try:
        snapshot = _Snapshot(_device(adb, serial))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        # The managed device may stop between opening the profile and a
        # thumbnail request. Only fall back to this same local save.
        saved = _cached(directory)
        if not saved:
            raise
        return saved, False
    if not snapshot.get("cardsRead", bool(snapshot["cards"])):
        return _cached(directory), False
    snapshot.directory = directory
    _recover(snapshot, directory)
    return snapshot, True


def _validate_jpeg(data):
    from PIL import Image

    payload = base64.b64decode(data, validate=True)
    if not 0 < len(payload) <= _IMAGE_LIMIT:
        raise ValueError("Invalid Offline picture size.")
    with Image.open(BytesIO(payload), formats=("JPEG",)) as picture:
        if max(picture.size) > 4096:
            raise ValueError("Invalid Offline JPEG.")
        picture.load()
    return payload


def _jpeg_reply(data):
    if not data:
        raise ValueError("Open the Offline game to see this photo.")
    _validate_jpeg(data)
    return {"mime": "image/jpeg", "data": data}


def photo(snapshot, photo_id, adb=None, serial=None):
    """Serve only local, known gallery entries, never an arbitrary client path."""
    if type(photo_id) is not int:
        raise ValueError("Unknown Offline photo.")
    index = _index(snapshot)
    card = next((row for row in snapshot.get("cards", ()) if row["u_id"] == photo_id), None)
    if photo_id not in index and not card:
        raise ValueError("Unknown Offline photo.")
    slot = index.get(photo_id)
    digest, data = _sources(snapshot, index, photo_id)
    if adb and slot:
        try:
            return _jpeg_reply(_images(adb, serial, [slot], _IMAGE_LIMIT).get(str(slot)))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            data = None
        # A file listed by Android may disappear while its thumbnail is
        # loading. Only reuse the last capture of this same take.
        if card and isinstance(snapshot, _Snapshot):
            saved = _cached(snapshot.directory)
            old = next((row for row in saved.get("cards", ()) if row["u_id"] == photo_id), None)
            if _same_photo(card, old):
                return photo(saved, photo_id)
    elif digest and isinstance(snapshot, _Snapshot):
        path = snapshot.directory / _PHOTO_FOLDER / (digest + ".jpg")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == digest:
            data = base64.b64encode(raw).decode("ascii")
    return _jpeg_reply(data)


def inventory_account(settings, measured, snapshot, *, live=False):
    """Use exactly the same balances when rendering the Club and validating an addition."""
    items = {**settings.get("items", {}), **measured.get("items", {}), **snapshot.get("items", {})}
    gems = snapshot.get("gems", settings.get("gems"))
    if not live and measured.get("applied") != _fingerprint(settings):
        items.update(settings.get("items", {}))
        gems = settings.get("gems", gems)
    if settings.get("infiniteGems"):
        gems = MAX
    return {"items": items, **({"gems": gems} if gems is not None else {})}


def offline_collection(directory, apk, english, snapshot, *, live=False):
    from types import SimpleNamespace
    from local_costume_inventory import CostumeInventory
    from local_profile import CARD_LIST, GRAVURE_ITEMS
    from local_quest import quest_fixtures
    from player_collection import collection, configure_collection, picture_scene, scene_equipment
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
    settings = _load(directory / SETTINGS, {"items": {}, "stage": 0})
    account = {
        "name": snapshot.get("name") or "Offline",
        "leader_card_id": snapshot.get("leader"), "character_selections": snapshot.get("characters", {}),
        **inventory_account(settings, measured, snapshot, live=live),
    }
    result = collection(profiles, "", account)
    result["wallet"]["infiniteGems"] = bool(settings.get("infiniteGems"))
    result["inventoryVersion"] = _fingerprint([settings, measured])
    counts = wardrobe_counts(defaults, settings.get("wardrobe", {}))
    for index, row in enumerate(result["equipment"]):
        row["count"] = counts[f"{row['kind']}:{row['id']}"]
        row["starter"] = index < 11
        row.update(scene_equipment(profiles, row["kind"], row["id"]))
    plans = quest_fixtures(dex)["plans"]
    # Legacy measured snapshots only contain stage IDs, not played counts.
    cleared = snapshot.get("stages", {str(key): 0 for key in measured.get("clearedStages", ())})
    result["progress"].update(
        cleared=len(cleared), totalStages=len(plans),
        wins=sum(n for stage, n in cleared.items() if plans.get(stage, {}).get("kind") == "battle"),
    )
    indexes = _index(snapshot)
    available = set(indexes) if live else set()
    result["cachedPhotos"] = {}
    for row in result["cards"]:
        uid = row["id"]
        digest, raw = _sources(snapshot, indexes, uid)
        if digest:
            result["cachedPhotos"][str(uid)] = digest
        if digest or raw:
            available.add(uid)
    lead = next((row["characterId"] for row in result["cards"] if row.get("leader")), 1)
    result["progress"]["leaderIcon"] = f"-1:{lead or 1}"
    if english:
        from revival_english import _CHARACTER_NAMES
        for character in result["characters"]:
            if 1 <= character["id"] <= len(_CHARACTER_NAMES):
                character["name"] = _CHARACTER_NAMES[character["id"] - 1]
    names = {character["id"]: character["name"] for character in result["characters"]}
    # offline_progress installs this one exact record when skipping the
    # tutorial. Recover its original framing only on a full legacy match,
    # including the creation time. Never use a donor shot for other cards.
    starter = defaults[CARD_LIST]["data"]["data"][0]
    legacy = {key: starter[key] for key in _CARD_FIELDS if key not in ("picture_update_time", "mepati_trig")}
    scenes = {card["u_id"]: picture_scene(profiles, starter if card == legacy else card)
              for card in snapshot.get("cards", ())}
    for row in result["gallery"] + result["cards"]:
        row["hasPhoto"] = row["id"] in available
        row["scene"] = scenes[row["id"]]
        row["character"] = names.get(row["characterId"], row["character"])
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
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--photo", type=int)
    action.add_argument("--library", action="store_true")
    action.add_argument("--story-episode", type=int)
    action.add_argument("--unlock-story", type=int)
    args = parser.parse_args()
    try:
        if bool(args.adb) != bool(args.serial):
            raise ValueError("Invalid Offline endpoint.")
        if args.library or args.story_episode is not None or args.unlock_story is not None:
            from offline_library import library
            unlock = args.unlock_story is not None
            stages = _device(args.adb, args.serial)["stages"] if args.adb and not unlock else None
            result = library(args.directory, args.revival_apk, args.english, stages=stages,
                             episode=args.unlock_story if unlock else args.story_episode, unlock=unlock)
        else:
            snapshot, live = _read_collection(args.directory, args.adb, args.serial)
            if args.photo is not None:
                result = photo(snapshot, args.photo, args.adb if live else None, args.serial)
            else:
                result = offline_collection(args.directory, args.revival_apk, args.english, snapshot, live=live)
    except (IndexError, ValueError, RuntimeError, OSError, KeyError, TypeError,
            subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        result = {"error": str(exc)}
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
