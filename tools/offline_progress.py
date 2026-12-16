"""Apply opt-in progress grants only to the stopped, managed Revival Android game."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import msgpack

from local_quest import quest_fixtures
from offline_profile import (
    APPLIED, SETTINGS, _encoded, _fingerprint, balances, install_items, install_wardrobe, progress_targets, settings,
    unlocked_profile,
)
from prepare_local_data import write_file
from revival_catalog import RevivalDex
from revival_profile_data import load_revival_profile_data


def progress_sql(
    dex: RevivalDex, *, skip_tutorial: bool, skip_gameplay: bool, unlock_quests: bool,
    target_stage: int = 0, target_level: int = 0, unlock_all: bool = False,
) -> str:
    plan_index = quest_fixtures(dex)["plans"]
    plans = plan_index.values()
    stages = progress_targets(plan_index, target_stage, target_level)
    if unlock_all:
        # Include final episodes and standalone event stages that are never prerequisites.
        stages.update(p["stage_id"] for p in plans)
    if stages:
        skip_tutorial = True
    if skip_tutorial:
        stages.update((1100001, 1100100))
    if skip_gameplay:
        stages.update(p["stage_id"] for p in plans if p["kind"] == "battle")
    if unlock_quests:
        # The embedded game tests the clear of the *preceding* stage.
        stages.update(p["prerequisite"] for p in plans if p["prerequisite"])
    if not stages or not stages <= {p["stage_id"] for p in plans}:
        raise ValueError("Invalid Offline stage selection.")
    values = ",".join(f"({stage})" for stage in sorted(stages))
    attach = tutorial = ""
    if skip_tutorial:
        # The guided photo step normally creates the first card. Supply exactly
        # one authentic level-one starter only when the inventory is empty.
        card = load_revival_profile_data(dex)["/api/MemberCardGetList"]["data"]["data"][0]
        starter = msgpack.packb(card, use_bin_type=True).hex()
        attach = """
ATTACH 'embedded_member.sqlite3' AS member;
ATTACH 'embedded_cards.sqlite3' AS inventory;
"""
        tutorial = f"""
CREATE TABLE IF NOT EXISTS member.tutorial (
    id INTEGER PRIMARY KEY CHECK(id=1), tuto_cnt INTEGER NOT NULL CHECK(tuto_cnt BETWEEN 0 AND 7),
    reg_time TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory.cards (id INTEGER PRIMARY KEY AUTOINCREMENT, record BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS inventory.card_leader (id INTEGER PRIMARY KEY CHECK(id=1), u_id TEXT NOT NULL);
INSERT INTO inventory.cards (id, record) SELECT 1, X'{starter}'
    WHERE NOT EXISTS (SELECT 1 FROM inventory.cards)
    AND NOT EXISTS (SELECT 1 FROM member.tutorial WHERE id=1 AND tuto_cnt=7);
INSERT OR REPLACE INTO inventory.card_leader SELECT 1, CAST(id AS TEXT) FROM inventory.cards
    WHERE NOT EXISTS (SELECT 1 FROM member.tutorial WHERE id=1 AND tuto_cnt=7)
    AND NOT EXISTS (SELECT 1 FROM inventory.card_leader l JOIN inventory.cards c ON CAST(c.id AS TEXT)=l.u_id)
    ORDER BY id LIMIT 1;
PRAGMA inventory.user_version=1;
INSERT OR IGNORE INTO member.tutorial VALUES (1, 7, datetime('now'));
UPDATE member.tutorial SET tuto_cnt=7 WHERE id=1 AND tuto_cnt<7;
"""
    # Negative rowids keep the last real session available to the native
    # One Chance handler. No active quest, reward, item or XP is manufactured.
    return f"""
{attach}
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS quest_sessions (
    token TEXT PRIMARY KEY, stage_id INTEGER NOT NULL, status TEXT NOT NULL,
    request TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TEMP TABLE eligible (idle INTEGER CHECK(idle=1));
INSERT INTO eligible SELECT NOT EXISTS (SELECT 1 FROM quest_sessions WHERE status='active');
CREATE TEMP TABLE grants (stage INTEGER PRIMARY KEY, token TEXT DEFAULT (lower(hex(randomblob(16)))));
INSERT INTO grants (stage) VALUES {values};
INSERT INTO quest_sessions (rowid,token,stage_id,status,request,payload)
    SELECT -stage*1000000, token, stage, 'cleared',
        '{{"stage_id":' || stage || ',"unit_uid0":0,"unit_uid1":0,"unit_uid2":0}}',
        '{{"fix_encounter_id":[],"fix_ary_enemy":[],"result":{{"stage_reward":[],"add_exp":0,'
        || '"execution_onechanceshot":false,"fix_onechanceshot_costume":0,"fix_onechanceshot_pose":0,'
        || '"fix_onechanceshot_background":0}},"session_data":"' || token || '"}}'
    FROM grants WHERE NOT EXISTS (
        SELECT 1 FROM quest_sessions WHERE stage_id=grants.stage AND status='cleared'
    );
SELECT changes();
{tutorial}
COMMIT;
"""


def _validated_name(value) -> str:
    # Match ClubPortrait.Save and the v014 MemberSetName UTF-8 byte limit.
    name = value.strip() if isinstance(value, str) else ""
    if (not name or len(name.encode("utf-16-le")) > 48 or len(name.encode("utf-8")) > 40
            or any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in name)):
        raise ValueError("Invalid local name.")
    return name


def club_name(path: Path) -> str | None:
    """Keep legacy or damaged Club data from blocking the offline game."""
    try:
        if (path.name != "offline-club.json" or path.parent.name != "controller"
                or path.is_symlink() or path.parent.is_symlink() or path.stat().st_size > 512 * 1024):
            raise ValueError("Invalid local Club profile.")
        data = json.loads(path.read_bytes())
        name = data.get("name") if isinstance(data, dict) else None
        return None if name is None else _validated_name(name)
    except (OSError, ValueError, RecursionError):
        print("Offline name unchanged. Review the name in Player Club (24 characters, 40 UTF-8 bytes).")
        return None


def _run_sql(adb: Path, serial: str, sql: str, *, member_only=False, skip_tutorial=False) -> str:
    if not re.fullmatch(r"emulator-[0-9]{4}", serial):
        raise ValueError("Expected the Offline emulator serial.")

    def run(*args: str, stdin: str = "") -> str:
        result = subprocess.run(
            [str(adb), "-s", serial, *args], input=stdin.encode("ascii"), capture_output=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "ADB command failed.")
        return result.stdout.decode("utf-8", "replace").strip()

    if run("emu", "avd", "name").splitlines()[:1] != ["GravureRevivalOffline28"]:
        raise ValueError("Only the managed Offline AVD can receive progress changes.")
    main = "embedded_member.sqlite3" if member_only else "embedded_quests.sqlite3"
    files = main
    if not member_only and skip_tutorial:
        files += " embedded_member.sqlite3 embedded_cards.sqlite3"
    backup = "before-rename" if member_only else "before-grants"
    quest_checks = "" if member_only else """
if [ -s embedded_quests.sqlite3 ] && [ "$(sqlite3 embedded_quests.sqlite3 "SELECT count(*) FROM quest_sessions WHERE status='active'")" -gt 0 ]; then
    echo busy
    exit 0
fi
if [ -s embedded_cards.sqlite3 ]; then
    test "$(sqlite3 embedded_cards.sqlite3 'PRAGMA user_version')" = 1
fi
"""
    # Keep SQLite and WAL handling inside Android. The first grant preserves
    # a consistent, private snapshot of each existing database on this AVD.
    shell = f"""
set -e
app=/data/data/jp.furyu.tologra
test "$(getprop ro.build.version.sdk)" = 28
test "$(settings get global airplane_mode_on)" = 1
test -z "$(pidof jp.furyu.tologra)"
uid=$(stat -c %u "$app")
test "$uid" -ge 10000
test ! -L "$app/databases"
if [ ! -d "$app/databases" ]; then
    mkdir -m 700 "$app/databases"
    chown "$uid:$uid" "$app/databases"
    restorecon "$app/databases"
fi
cd "$app/databases"
umask 077
for f in {files}; do
    for db in "$f" "$f-wal" "$f-shm" "$f-journal" "$f.{backup}"; do
        test ! -L "$db"
    done
    if [ -s "$f" ] && [ ! -e "$f.{backup}" ]; then
        sqlite3 "$f" ".backup $f.{backup}"
    fi
done
{quest_checks}
status=0
sqlite3 -bail {main} || status=$?
for f in {files}; do
    for db in "$f" "$f-wal" "$f-shm" "$f-journal"; do
        if [ -f "$db" ]; then
            chown "$uid:$uid" "$db"
            restorecon "$db"
        fi
    done
done
exit "$status"
"""
    return run("shell", "-T", shell, stdin=sql)


def apply_name(adb: Path, serial: str, name: str) -> None:
    # EmbeddedTutorial.handleAt reads this row for /api/MemberGetMyState.
    # Use a hex literal so SQL and ADB see only ASCII, even for quotes or CJK.
    encoded = _validated_name(name).encode("utf-8").hex().upper()
    sql = f"""
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, first_items INTEGER NOT NULL DEFAULT 0
);
INSERT OR IGNORE INTO profile (id, name) VALUES (1, '');
UPDATE profile SET name=CAST(X'{encoded}' AS TEXT) WHERE id=1 AND hex(name)<>'{encoded}';
COMMIT;
SELECT hex(name) FROM profile WHERE id=1;
"""
    if _run_sql(adb, serial, sql, member_only=True) != encoded:
        raise RuntimeError("The offline game did not confirm the saved player name.")


def apply(adb: Path, serial: str, sql: str, *, skip_tutorial: bool) -> bool:
    output = _run_sql(adb, serial, sql, skip_tutorial=skip_tutorial)
    if output == "busy":
        print("Offline progress deferred. Finish or abandon the active quest, then relaunch.")
        return False
    elif output.isdecimal():
        print(f"Offline progress applied. Newly skipped stages: {output}.")
    else:
        raise RuntimeError("Could not confirm Offline progress.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", type=Path, required=True)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--revival-apk", type=Path, required=True)
    parser.add_argument("--skip-tutorial", action="store_true")
    parser.add_argument("--skip-gameplay", action="store_true")
    parser.add_argument("--unlock-quests", action="store_true")
    parser.add_argument("--profile-dir", type=Path)
    parser.add_argument("--club-profile", type=Path)
    args = parser.parse_args()
    try:
        # start_local_android.ps1 verified the full APK before installation.
        # Recheck just the pinned DEX digest, avoiding a second 507 MiB read.
        with zipfile.ZipFile(args.revival_apk) as apk, apk.open("classes.dex") as stream:
            dex = RevivalDex(stream.read(34_000_000))
        if args.club_profile:
            name = club_name(args.club_profile)
            if name is not None:
                apply_name(args.adb, args.serial, name)
        selected = None
        target = level = 0
        unlock_all = False
        if args.profile_dir:
            defaults = balances(dex)
            selected = settings(args.profile_dir, dex, defaults)
            target = selected["stage"]
            level = selected.get("level", 0)
            unlock_all = selected.get("unlockAll", False)
            if not unlock_all:
                install_items(args.adb, args.serial, selected)
                install_wardrobe(args.adb, args.serial, selected, dex)
        if args.skip_tutorial or args.skip_gameplay or args.unlock_quests or target or level or unlock_all:
            sql = progress_sql(
                dex, skip_tutorial=args.skip_tutorial, skip_gameplay=args.skip_gameplay,
                unlock_quests=args.unlock_quests, target_stage=target, target_level=level, unlock_all=unlock_all,
            )
            if not apply(args.adb, args.serial, sql, skip_tutorial=bool(target or level or args.skip_tutorial or unlock_all)):
                return 0
        if unlock_all:
            updated = unlocked_profile(args.profile_dir, selected, defaults)
            install_items(args.adb, args.serial, updated)
            install_wardrobe(args.adb, args.serial, updated, dex)
            if settings(args.profile_dir, dex, defaults) != selected:
                raise ValueError("The Offline profile changed while applying the unlock. Restart offline play.")
            write_file(args.profile_dir / SETTINGS, _encoded(updated), preserve=False)
            selected = updated
        if selected is not None:
            write_file(args.profile_dir / APPLIED, _fingerprint(selected).encode("ascii"), preserve=False)
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        print(f"Offline progress: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
