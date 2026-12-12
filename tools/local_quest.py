"""Local quest sessions backed by the stage plans in the pinned donor APK."""

from __future__ import annotations

import base64
import re
import secrets
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Set
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from random import Random
from time import time
from types import MappingProxyType
from typing import TypeVar

import msgpack

from local_affinity import Affinity
from local_costume_inventory import DROPPED_COSTUME_TEMPLATES
from local_quest_rank import PlayerRanks
from revival_catalog import RevivalCatalog, RevivalCatalogError, RevivalDex


QUEST_LIST = "/api/MemberQuestGetList"
QUEST_HELPER = "/api/MemberQuestGetHelper"
QUEST_START = "/api/MemberQuestStart"
QUEST_SESSION = "/api/MemberQuestGetSession"
QUEST_ABORT = "/api/MemberQuestAbort"
QUEST_FAIL = "/api/MemberQuestFail"
QUEST_SUCCESS = "/api/MemberQuestSuccess"
QUEST_ROUTES = frozenset({
    QUEST_LIST, QUEST_HELPER, QUEST_START, QUEST_SESSION, QUEST_ABORT, QUEST_FAIL, QUEST_SUCCESS,
})

# Quest and helper date fields use decimal epoch strings. Long availability windows hide the event countdown.
_PAST_TIMESTAMP = "946684800"  # 2000-01-01 UTC
_QUEST_END_TIME = "4102444799"  # 2099-12-31 23:59:59 UTC
_SEASONAL_CATEGORY = 5
_TRAINING_CATEGORY = 6
_UINT64_MAX = (1 << 64) - 1
_SQLITE_INTEGER_MAX = (1 << 63) - 1
_GAME_CLASS = "Llib/smart/frame/game/"
_COSTUME_KIND = 1
_COMMON_ITEM_KIND = 8
_LOCAL_FIRST_CLEAR_ITEM = 1001  # Red Egg, a verified common upgrade item.
_FRIEND_POINT_ITEM = 2
_ACCESSORY_KIND = 6
# Master12 (enemy ID, one-based slot) -> (outer chance, slot weight, template).
_COSTUME_DROP_BUCKETS = {
    (20019102, 3): (45, 3, 20013100),
    (20019103, 3): (45, 3, 20013100),
    (40209401, 1): (35, 40, 40201400),
    (40209401, 2): (35, 10, 40202400),
    (40209402, 1): (45, 20, 40201400),
    (40209402, 2): (45, 7, 40202400),
    (40209402, 3): (45, 3, 40203400),
}
_GEAR_MASTER_TABLES = {3: 4, 5: 6, 6: 7}
_FRIEND_REWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_friend_rewards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    points INTEGER NOT NULL CHECK (points > 0),
    PRIMARY KEY (profile, token)
)
"""
_AFFINITY_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_affinity_awards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    gains BLOB NOT NULL,
    PRIMARY KEY (profile, token)
)
"""
_RANK_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_rank_awards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    experience_before INTEGER NOT NULL CHECK (experience_before >= 0),
    experience_after INTEGER NOT NULL CHECK (experience_after > experience_before),
    epoch INTEGER NOT NULL CHECK (epoch >= 0),
    PRIMARY KEY (profile, token),
    UNIQUE (profile, experience_before)
)
"""
_STATE_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_sessions (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    stage_id INTEGER NOT NULL,
    parameters BLOB NOT NULL,
    result BLOB NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('active', 'cleared', 'failed', 'aborted')),
    PRIMARY KEY (profile, token)
)
"""
_ACCESS_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_access (
    profile TEXT NOT NULL,
    stage_id INTEGER NOT NULL,
    skipped INTEGER NOT NULL CHECK (skipped IN (0, 1)),
    PRIMARY KEY (profile, stage_id)
)
"""
_BATTLE_CLOCK_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_battle_clock (
    profile TEXT PRIMARY KEY,
    token TEXT NOT NULL,
    ready_at REAL NOT NULL
)
"""
_ACTIVE_INDEX = """
CREATE UNIQUE INDEX IF NOT EXISTS local_quest_active ON local_quest_sessions(profile)
WHERE state = 'active'
"""
_CLEARED_INDEX = """
CREATE INDEX IF NOT EXISTS local_quest_cleared ON local_quest_sessions(profile, stage_id)
WHERE state = 'cleared'
"""
_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_common_awards (
    profile TEXT NOT NULL,
    stage_id INTEGER NOT NULL,
    PRIMARY KEY (profile, stage_id)
)
"""
_GEAR_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_gear_awards (
    profile TEXT NOT NULL,
    stage_id INTEGER NOT NULL,
    items BLOB NOT NULL,
    PRIMARY KEY (profile, stage_id)
)
"""
_ENEMY_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_enemy_awards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    items BLOB NOT NULL,
    PRIMARY KEY (profile, token)
)
"""
_ENEMY_ACCESSORY_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_enemy_accessory_awards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    items BLOB NOT NULL,
    PRIMARY KEY (profile, token)
)
"""
_ENEMY_COSTUME_AWARD_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_enemy_costume_awards (
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    unique_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    awarded_at INTEGER NOT NULL,
    PRIMARY KEY (profile, token, unique_id)
)
"""
_STAMINA_DEBIT_TABLE = """
CREATE TABLE IF NOT EXISTS local_quest_stamina_debits (
    sequence INTEGER PRIMARY KEY,
    profile TEXT NOT NULL,
    token TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0),
    epoch INTEGER NOT NULL CHECK (epoch >= 0),
    UNIQUE (profile, token)
)
"""


class QuestRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class QuestStaminaError(QuestRequestError):
    api_error_code = 17005

    def __init__(self):
        super().__init__("insufficient_quest_stamina")


@dataclass(frozen=True, slots=True)
class _Encounter:
    enemies: tuple[int, ...]
    weight: int


@dataclass(frozen=True, slots=True)
class _EnemyReward:
    items: tuple[tuple[int, int, int], ...]
    weight: int


@dataclass(frozen=True, slots=True)
class _EnemyDropTable:
    chance: int
    outcomes: tuple[_EnemyReward, ...]


_WeightedEntry = TypeVar("_WeightedEntry", _Encounter, _EnemyReward)


@dataclass(frozen=True, slots=True)
class _Wave:
    encounter_id: int
    single_count: int
    single_weight: int
    group_weight: int
    singles: tuple[_Encounter, ...]
    groups: tuple[_Encounter, ...]


@dataclass(frozen=True, slots=True)
class _OneChance:
    percent: int
    costume: int
    pose: int
    background: int

    def scene(self) -> dict[str, int]:
        return {"costume_id": self.costume, "pose_id": self.pose, "background_id": self.background}


@dataclass(frozen=True, slots=True)
class OneChanceOffer:
    token: str
    scene: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class _Stage:
    stage_id: int
    area_id: int
    prerequisite: int
    priority: int
    waves: tuple[_Wave, ...]
    first_rewards: tuple[tuple[int, int, int], ...]
    stamina_cost: int
    player_exp: int
    closeness_exp: int
    one_chance: _OneChance | None = None

    @property
    def common_rewards(self) -> tuple[tuple[int, int], ...]:
        return tuple((item_id, quantity) for kind, item_id, quantity in self.first_rewards if kind == _COMMON_ITEM_KIND)


_FIRST_CLEAR_GEMS = ("各ステージの初回報酬は無償ジェム5個", "Earn 5 gems per first clear.")
_LOCAL_STAGE_DESCRIPTIONS = {
    4000100: ("ポーズ「座り3」が手に入ります", "Earn the Sitting 3 pose."),
    4000200: ("ポーズと強化タマゴが手に入ります", "Earn a pose and upgrade egg."),
    4000300: ("ポーズとガチショット素材を獲得", "Pose and Pro Shot materials."),
    4015100: ("初回クリアでラヴMAXドリンク5個", "Earn 5 Love Max Drinks."),
    4015200: ("初回クリアでラヴMAXドリンク10個", "Earn 10 Love Max Drinks."),
}
_LOCAL_AREA_DESCRIPTIONS = {
    **dict.fromkeys(range(5001000, 5014000, 1000), _FIRST_CLEAR_GEMS),
    3006001: ("各ステージの初回クリアで100コイン", "Earn 100 coins per first clear."),
    4000000: ("ポーズや背景、強化素材が手に入ります", "Poses, backdrops, and materials."),
    4001001: ("バトルでレッドエッグが手に入ります", "Red eggs can drop in battle."),
    4002001: ("バトルでブルーエッグが手に入ります", "Blue eggs can drop in battle."),
    4003001: ("バトルでグリーンエッグが手に入ります", "Green eggs can drop in battle."),
    4004001: ("バトルでイエローエッグが手に入ります", "Yellow eggs can drop in battle."),
    4005001: ("バトルでパープルエッグが手に入ります", "Purple eggs can drop in battle."),
    4006001: ("各ステージの初回クリアで100コイン", "Earn 100 coins per first clear."),
    4007001: ("各ステージの初回クリアで100コイン", "Earn 100 coins per first clear."),
    4015000: ("ラヴMAXドリンクと無償ジェムが手に入ります", "Earn Love Max Drinks and gems."),
    5014000: ("初回報酬は無償ジェムやSSR確定チケット", "First-clear gems and SSR ticket."),
    5100000: ("ステージごとに報酬が異なります", "Each stage has different rewards."),
}


def with_local_quest_rewards(catalog: RevivalCatalog, *, english: bool) -> RevivalCatalog:
    """Advertise first-clear rewards that the connected server can deliver."""
    revision = str(max(int(table.revision) for table in catalog.tables.values()) + 2)
    costume_ids = _master_ids(catalog, 1, "id")
    if _LOCAL_FIRST_CLEAR_ITEM not in _master_ids(catalog, 18, "id"):
        raise RevivalCatalogError("Missing Red Egg for local first-clear rewards.")
    language_index = 1 if english else 0
    local_reward_note = "Red Egg is the local reward." if english else "ローカル報酬でレッドエッグを獲得"
    tables = dict(catalog.tables)
    for master_id, key, descriptions in (
        (10, "stage_id", _LOCAL_STAGE_DESCRIPTIONS),
        (24, "area_id", _LOCAL_AREA_DESCRIPTIONS),
    ):
        table = tables[master_id]
        reply = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)
        for row in reply["data"]["data"]:
            labels = descriptions.get(row[key])
            if labels is not None:
                row["description"] = labels[language_index]
            if master_id == 10:
                specification = row["reward_item"]
                rewards = ",".join(
                    f"{_COMMON_ITEM_KIND}:{_LOCAL_FIRST_CLEAR_ITEM}:{quantity}"
                    if kind == _COSTUME_KIND and item_id not in costume_ids and quantity > 0 else entry
                    for entry, (kind, item_id, quantity) in
                    zip(specification.split(","), _reward_entries(specification), strict=True)
                )
                if rewards != specification:
                    row["reward_item"] = rewards
                    detail = row["description"]
                    if english and detail == "Many red and yellow enemies appear.":
                        detail = "Many red and yellow foes."
                    row["description"] = (
                        local_reward_note if detail in ("", "-") else f"{detail}\n{local_reward_note}"
                    )
        reply["data"]["last_date"] = revision
        tables[master_id] = replace(table, revision=revision, payload=msgpack.packb(reply, use_bin_type=False))
    return RevivalCatalog(catalog.master_count_payload, MappingProxyType(tables))


def hidden_quest_areas(
    catalog: RevivalCatalog, *, seasonal_events: str, include_training_events: bool,
) -> frozenset[int]:
    """Use Master 24 categories to select which areas the server currently offers."""
    areas = msgpack.unpackb(catalog.tables[24].payload, raw=False)["data"]["data"]
    seasonal = {row["area_id"] for row in areas if row["category_id"] == _SEASONAL_CATEGORY}
    if seasonal_events == "all":
        enabled = seasonal
    elif seasonal_events == "none":
        enabled = set()
    else:
        if not re.fullmatch(r"[0-9]{7}(?:,[0-9]{7})*", seasonal_events):
            raise ValueError("Seasonal events must be all, none, or comma-separated seven-digit area IDs.")
        enabled = {int(area_id) for area_id in seasonal_events.split(",")}
        unknown = enabled - seasonal
        if unknown:
            raise ValueError("Unknown seasonal area IDs: " + ", ".join(map(str, sorted(unknown))))

    hidden = seasonal - enabled
    if not include_training_events:
        hidden.update(row["area_id"] for row in areas if row["category_id"] == _TRAINING_CATEGORY)
    return frozenset(hidden)


def _positive_integers(values: object) -> bool:
    return isinstance(values, list) and all(type(value) is int and value > 0 for value in values)


def _master_ids(catalog: RevivalCatalog, table_id: int, key: str) -> set[int]:
    table = msgpack.unpackb(catalog.tables[table_id].payload, raw=False)["data"]["data"]
    return {record[key] for record in table}


def _reward_entries(specification: str) -> Iterator[tuple[int, int, int]]:
    if not isinstance(specification, str):
        raise RevivalCatalogError("Missing rewards in a recovered stage master.")
    for entry in specification.split(","):
        if re.fullmatch(r"[0-9]+:[0-9]+:[0-9]+", entry) is None:
            raise RevivalCatalogError("Invalid reward in a recovered stage master.")
        kind, item_id, quantity = map(int, entry.split(":"))
        yield kind, item_id, quantity


def _stage_rewards(
    specification: str, common_ids: set[int], gear_ids: set[tuple[int, int]],
) -> tuple[tuple[int, int, int], ...]:
    rewards = []
    for kind, item_id, quantity in _reward_entries(specification):
        if kind == _COMMON_ITEM_KIND:
            if item_id not in common_ids or not 0 < quantity <= _UINT64_MAX:
                raise RevivalCatalogError("Unknown common reward in a recovered stage master.")
        elif quantity != 1 or (kind, item_id) not in gear_ids:
            continue
        rewards.append((kind, item_id, quantity))
    return tuple(rewards)


def _load_enemy_drop_tables(
    catalog: RevivalCatalog, inventory: set[int],
    gear_inventory: frozenset[tuple[int, int]] = frozenset(),
) -> dict[int, _EnemyDropTable]:
    enemies = msgpack.unpackb(catalog.tables[12].payload, raw=False)["data"]["data"]
    common_ids = _master_ids(catalog, 18, "id") & inventory
    accessory_ids = _master_ids(catalog, _GEAR_MASTER_TABLES[_ACCESSORY_KIND], "id") & {
        item_id for kind, item_id in gear_inventory if kind == _ACCESSORY_KIND
    }
    costume_ids = _master_ids(catalog, 1, "id") & DROPPED_COSTUME_TEMPLATES & {
        item_id for kind, item_id in gear_inventory if kind == _COSTUME_KIND
    }
    rewards = {}
    for row in enemies:
        chance = row["item_get_percentage"]
        if type(chance) is not int or not 0 < chance <= 100:
            continue
        weights = [row[f"item{index}_percentage"] for index in range(1, 6)]
        if any(type(weight) is not int or weight < 0 for weight in weights) or sum(weights) != 100:
            continue
        pool = []
        for index, weight in enumerate(weights, 1):
            if not weight:
                continue
            entries = tuple(
                entry for entry in _reward_entries(row[f"item{index}_id"]) if entry != (0, 0, 0)
            )
            one_costume = len(entries) == 1 and entries[0][0] == _COSTUME_KIND
            if one_costume:
                _, item_id, quantity = entries[0]
                if (quantity != 1 or item_id not in costume_ids
                        or _COSTUME_DROP_BUCKETS.get((row["id"], index)) != (chance, weight, item_id)):
                    entries = ()
            elif not entries or any(
                not (
                    (kind == _COMMON_ITEM_KIND and item_id in common_ids and 0 < quantity <= _UINT64_MAX)
                    or (kind == _ACCESSORY_KIND and item_id in accessory_ids and quantity == 1)
                )
                for kind, item_id, quantity in entries
            ):
                # Unsupported outcomes still participate in the original draw.
                entries = ()
            pool.append(_EnemyReward(entries, weight))
        if any(outcome.items for outcome in pool):
            rewards[row["id"]] = _EnemyDropTable(chance, tuple(pool))
    return rewards


def quest_fixtures(dex: RevivalDex) -> dict:
    """Read the same pinned quest plans for the server and offline progress controls."""
    text = dex.concatenated_string(
        _GAME_CLASS + "EmbeddedQuestFixtures;",
        "bytes",
        trailing_decode=(_GAME_CLASS + "EmbeddedWire;", "decode64"),
    )
    raw = base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)
    fixtures = msgpack.unpackb(raw, raw=False)
    if not isinstance(fixtures, dict) or set(fixtures) != {"areas", "plans", "menu"}:
        raise RevivalCatalogError("Invalid Revival quest fixtures.")
    plans = fixtures["plans"]
    if not isinstance(plans, dict) or len(plans) != 304:
        raise RevivalCatalogError("Expected the complete Revival stage plan set.")
    return fixtures


def _load_stages(
    dex: RevivalDex, catalog: RevivalCatalog, gear_inventory: frozenset[tuple[int, int]] = frozenset(),
) -> tuple[dict[int, _Stage], tuple[int, ...]]:
    fixtures = quest_fixtures(dex)
    plans = fixtures["plans"]

    stage_rows = msgpack.unpackb(catalog.tables[10].payload, raw=False)["data"]["data"]
    common_ids = _master_ids(catalog, 18, "id")
    gear_ids = {
        (kind, item_id)
        for kind, table_id in _GEAR_MASTER_TABLES.items()
        for item_id in _master_ids(catalog, table_id, "id")
        if (kind, item_id) in gear_inventory
    }
    rewards = {row["id"]: _stage_rewards(row["reward_item"], common_ids, gear_ids) for row in stage_rows}
    stamina_costs = {row["id"]: row.get("need_stamina") for row in stage_rows}
    player_experience = {row["id"]: row.get("player_exp") for row in stage_rows}
    closeness_experience = {row["id"]: row.get("closeness_exp") for row in stage_rows}
    shot_percentages = {row["id"]: row["onechanceshot_percent"] for row in stage_rows}
    shot_templates = {field: _master_ids(catalog, table, "id") for field, table in (
        ("costume", 1), ("pose", 4), ("background", 6),
    )}
    encounter_ids = _master_ids(catalog, 11, "id")
    enemy_ids = _master_ids(catalog, 12, "id")
    area_order = tuple(int(area_id) for area_id in fixtures["areas"])
    area_ids = set(area_order)
    prerequisites = rewards.keys() | {0}
    stages: dict[int, _Stage] = {}

    def pool(entries: list[dict], *, single: bool) -> tuple[_Encounter, ...]:
        result = []
        for entry in entries:
            ids = entry["enemy_ids"]
            weight = entry["weight"]
            if (
                not _positive_integers(ids) or not ids or not set(ids) <= enemy_ids
                or (single and ids != [entry["source_id"]])
                or type(weight) is not int or weight <= 0
            ):
                raise RevivalCatalogError("Invalid enemy pool in a recovered quest plan.")
            result.append(_Encounter(tuple(ids), weight))
        return tuple(result)

    for plan in plans.values():
        stage_id = plan["stage_id"]
        area_id = plan["area_id"]
        prerequisite = plan["prerequisite"]
        priority = plan["stage_priority"]
        stamina_cost = stamina_costs.get(stage_id)
        player_exp = player_experience.get(stage_id)
        closeness_exp = closeness_experience.get(stage_id)
        if (
            stage_id not in rewards or stage_id in stages or area_id not in area_ids
            or type(prerequisite) is not int or prerequisite not in prerequisites
            or type(priority) is not int or priority <= 0
            or type(stamina_cost) is not int or not 0 <= stamina_cost <= _SQLITE_INTEGER_MAX
            or type(player_exp) is not int or not 0 <= player_exp < (1 << 31)
            or type(closeness_exp) is not int or not 0 <= closeness_exp < (1 << 31)
            or plan["kind"] not in ("story", "battle")
            or bool(plan["waves"]) != (plan["kind"] == "battle")
        ):
            raise RevivalCatalogError("Recovered stage plan does not match the master catalog.")
        if plan["source_blockers"] or plan["asset_blockers"]:
            continue

        shot = plan.get("onechance")
        one_chance = None
        if shot is not None:
            if (
                not isinstance(shot, dict) or set(shot) != {"percent", *shot_templates}
                or type(shot["percent"]) is not int or not 1 <= shot["percent"] <= 100
                or shot["percent"] != shot_percentages[stage_id] or plan["kind"] != "battle"
                or any(type(shot[key]) is not int or shot[key] not in ids for key, ids in shot_templates.items())
            ):
                raise RevivalCatalogError("Invalid recovered One Chance Shot selection.")
            one_chance = _OneChance(**shot)

        waves = []
        for wave in plan["waves"]:
            encounter_id = wave["encounter_id"]
            count = wave["count"]
            single_weight = wave["single_percentage"]
            group_weight = wave["group_percentage"]
            singles = pool(wave["singles"], single=True)
            groups = pool(wave["groups"], single=False)
            if (
                encounter_id not in encounter_ids or type(count) is not int or count < 0
                or type(single_weight) is not int or type(group_weight) is not int
                or min(single_weight, group_weight) < 0 or not (single_weight or group_weight)
                or (single_weight > 0 and (not singles or count == 0))
                or (group_weight > 0 and not groups)
            ):
                raise RevivalCatalogError("Invalid encounter in a recovered quest plan.")
            waves.append(_Wave(encounter_id, count, single_weight, group_weight, singles, groups))
        stages[stage_id] = _Stage(
            stage_id, area_id, prerequisite, priority, tuple(waves), rewards[stage_id], stamina_cost, player_exp, closeness_exp,
            one_chance,
        )
    return stages, area_order


def _draw_from(pool: tuple[_WeightedEntry, ...]) -> _WeightedEntry:
    draw = secrets.randbelow(sum(entry.weight for entry in pool))
    for entry in pool:
        draw -= entry.weight
        if draw < 0:
            return entry
    raise AssertionError("The loaded weighted pool has an invalid weight.")


def _battle_reply(
    stage: _Stage,
    token: str,
    enemy_rewards: Mapping[int, _EnemyDropTable],
    *,
    first_clear: bool,
) -> dict[str, object]:
    enemies = []
    unique_id = 0
    for wave in stage.waves:
        if secrets.randbelow(wave.single_weight + wave.group_weight) < wave.single_weight:
            ids = [_draw_from(wave.singles).enemies[0] for _ in range(wave.single_count)]
        else:
            ids = _draw_from(wave.groups).enemies
        wave_enemies = []
        for enemy_id in ids:
            drops = ()
            table = enemy_rewards.get(enemy_id)
            # Resolve the chance and selected item when the session starts.
            # Retries and settlement use the stored result.
            if table is not None and (table.chance == 100 or secrets.randbelow(100) < table.chance):
                pool = table.outcomes
                drops = (pool[0] if len(pool) == 1 else _draw_from(pool)).items
                if drops:
                    unique_id += 1
            wave_enemies.append({
                "enemy_id": enemy_id,
                "enemy_reward": [
                    {"kind": kind, "item_id": item_id, "num": quantity, "unique_id": unique_id}
                    for kind, item_id, quantity in drops
                ],
            })
        enemies.append(wave_enemies)

    shot = stage.one_chance
    if shot is not None and Random(f"onechance:{token}").randrange(100) >= shot.percent:
        shot = None
    return {
        "session_data": token,
        "fix_encounter_id": [wave.encounter_id for wave in stage.waves],
        "fix_ary_enemy": enemies,
        "result": {
            "stage_reward": [
                {"kind": kind, "item_id": item_id, "num": quantity}
                for kind, item_id, quantity in stage.first_rewards
            ] if first_clear else [],
            "add_exp": 0,
            "execution_onechanceshot": shot is not None,
            "fix_onechanceshot_costume": shot.costume if shot is not None else 0,
            "fix_onechanceshot_pose": shot.pose if shot is not None else 0,
            "fix_onechanceshot_background": shot.background if shot is not None else 0,
        },
    }


def _clear_reply(friend_points: int, rank_delta: dict[str, int] | None) -> dict[str, object]:
    reward = (
        {"kind": _COMMON_ITEM_KIND, "id": _FRIEND_POINT_ITEM, "num": friend_points}
        if friend_points else {"kind": 0, "id": 0, "num": 0}
    )
    return {"data": {
        "reward_friend": reward,
        "exp_result": rank_delta or {"add_exp": 0, "add_lv": 0, "add_stamina": 0, "add_cost": 0, "add_friend": 0},
    }}


def _earned_enemy_rewards(
    stored: Mapping[str, object], parameters: Mapping[str, object],
) -> tuple[dict[str, int], ...]:
    rewards = [
        drop for wave in stored["fix_ary_enemy"] for enemy in wave for drop in enemy["enemy_reward"]
    ]
    if not rewards:
        return ()
    escaped = parameters.get("escape_enemy_ids", "")
    if not isinstance(escaped, str) or (
        escaped and re.fullmatch(r"[0-9]{1,10}(?:,[0-9]{1,10})*", escaped) is None
    ):
        raise QuestRequestError("invalid_quest_escape_ids")
    # The stock client sends server-assigned spawn identifiers, including 0
    # for some enemies without a drop. Only stored rewards can be granted.
    escape_ids = {int(identifier) for identifier in escaped.split(",")} if escaped else set()
    return tuple(drop for drop in rewards if drop["unique_id"] not in escape_ids)


def _unsigned(parameters: Mapping[str, object], key: str, default: object = None) -> int:
    value = parameters.get(key, default)
    if type(value) is not int or not 0 <= value <= _UINT64_MAX:
        raise QuestRequestError(f"invalid_{key}")
    return value


class LocalQuests:
    """Serve original-client quest routes after profile authentication."""

    def __init__(
        self,
        state_dir: Path,
        dex: RevivalDex,
        catalog: RevivalCatalog,
        starter_replies: Mapping[str, dict[str, object]],
        *,
        ranks: PlayerRanks | None = None,
        affinity: Affinity | None = None,
        english: bool = False,
        hidden_areas: frozenset[int] = frozenset(),
    ) -> None:
        self.ranks = ranks
        self._affinity = affinity
        self._database = Path(state_dir) / "quests.sqlite3"
        gear_items = starter_replies.get("/api/MemberGetGravureItems", {"data": {"data": []}})["data"]["data"]
        gear_inventory = frozenset((int(item["kind"]), int(item["item_id"])) for item in gear_items)
        self._stages, area_order = _load_stages(dex, catalog, gear_inventory)
        self._hidden_areas = hidden_areas
        grouped = defaultdict(list)
        for stage in self._stages.values():
            grouped[stage.area_id].append(stage)
        self._areas = {
            area: tuple(sorted(grouped[area], key=lambda stage: stage.priority))
            for area in area_order if area in grouped
        }
        item_rows = starter_replies["/api/MemberGetCommonItem"]["data"]["data"]
        inventory = {item["item_id"] for item in item_rows}
        if {item for stage in self._stages.values() for item, _ in stage.common_rewards} - inventory:
            raise RevivalCatalogError("A recovered quest reward is missing from the local common inventory.")
        self._enemy_rewards = _load_enemy_drop_tables(catalog, inventory, gear_inventory)
        cards = starter_replies["/api/MemberCardGetList"]["data"]["data"]
        if (
            not isinstance(cards, list) or not cards
            or any(not isinstance(row, dict) or type(row.get("u_id")) is not int or row["u_id"] <= 0 for row in cards)
            or len({row["u_id"] for row in cards}) != len(cards)
        ):
            raise RevivalCatalogError("Expected valid donor starter cards for quest support.")
        self._owned_costumes = {card["u_id"]: card["costume_id"] for card in cards}
        helper_name = "Local helper" if english else "助っ人"
        self._helpers = tuple({
            "name": helper_name,
            "friend_message": "",
            "friend_code": number,
            "friendmember_lv": 1,
            "card": dict(card),
            "closeness": 0,
            "is_friend": False,
            "point_flg": False,
            "reg_time": _PAST_TIMESTAMP,
            "login_time": _PAST_TIMESTAMP,
            "usable_time": _PAST_TIMESTAMP,
        } for number, card in enumerate(cards, start=1))

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._database, timeout=5)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(_STATE_TABLE)
            db.execute(_ACCESS_TABLE)
            db.execute(_BATTLE_CLOCK_TABLE)
            db.execute(_FRIEND_REWARD_TABLE)
            if self._affinity is not None:
                db.execute(_AFFINITY_AWARD_TABLE)
            if self.ranks is not None:
                db.execute(_RANK_AWARD_TABLE)
            db.execute(_ACTIVE_INDEX)
            db.execute(_CLEARED_INDEX)
            db.execute(_AWARD_TABLE)
            db.execute(_GEAR_AWARD_TABLE)
            db.execute(_ENEMY_AWARD_TABLE)
            db.execute(_ENEMY_ACCESSORY_AWARD_TABLE)
            db.execute(_ENEMY_COSTUME_AWARD_TABLE)
            yield db

    def advance(
        self, profile: str, *, skip_tutorial: bool = False, skip_gameplay: bool = False,
        unlock_quests: bool = False, reset_rank: int | None = None,
    ) -> int:
        """Grant access from the trusted admin path without fabricating wins or rewards."""
        if not isinstance(profile, str) or not re.fullmatch(r"[0-9a-f]{32}", profile):
            raise QuestRequestError("invalid_quest_profile")
        if any(type(value) is not bool for value in (skip_tutorial, skip_gameplay, unlock_quests)):
            raise QuestRequestError("invalid_quest_grant")
        if reset_rank is not None and (type(reset_rank) is not int or not 0 <= reset_rank < 2 ** 31):
            raise QuestRequestError("invalid_quest_rank")
        with self._transaction() as db:
            if self._active(db, profile) is not None:
                raise QuestRequestError("another_quest_active")
            if reset_rank is not None:
                # Rank recovery replays awards indexed by the previous XP value.
                db.execute(_RANK_AWARD_TABLE)
                db.execute(
                    "DELETE FROM local_quest_rank_awards WHERE profile = ? AND experience_before >= ?",
                    (profile, reset_rank),
                )
            previous = self._access(db, profile)
            changes = []
            for stage in self._stages.values():
                skip = (skip_tutorial and stage.stage_id in (1100001, 1100100)) or (
                    skip_gameplay and bool(stage.waves)
                )
                if (skip or unlock_quests) and previous.get(stage.stage_id, -1) < int(skip):
                    changes.append((profile, stage.stage_id, int(skip)))
            db.executemany("INSERT OR REPLACE INTO local_quest_access VALUES (?, ?, ?)", changes)
            return len(changes)

    @staticmethod
    def _access(db: sqlite3.Connection, profile: str) -> dict[int, int]:
        return dict(db.execute("SELECT stage_id, skipped FROM local_quest_access WHERE profile = ?", (profile,)))

    def mission_progress(self, profile: str) -> tuple[frozenset[int], int]:
        """Return cleared stages and the number of completed battle sessions."""
        with self._transaction() as db:
            counts = self._clear_counts(db, profile)
        wins = sum(count for stage_id, count in counts.items()
                   if stage_id in self._stages and self._stages[stage_id].waves)
        return frozenset(counts), wins

    def player_progress(self, profile: str) -> dict[str, int]:
        """Use the same visible stages and admin skips as the player's Quest menu."""
        with self._transaction() as db:
            counts = self._clear_counts(db, profile)
            grants = self._access(db, profile)
        stages = [stage for stage in self._stages.values() if stage.area_id not in self._hidden_areas]
        return {
            "cleared": sum(bool(counts.get(stage.stage_id) or grants.get(stage.stage_id)) for stage in stages),
            "totalStages": len(stages),
            "wins": sum(counts.get(stage.stage_id, 0) for stage in stages if stage.waves),
        }

    def latest_one_chance(self, profile: str) -> OneChanceOffer | None:
        """Resolve the token-less camera request against the most recent quest."""
        with self._transaction() as db:
            row = db.execute(
                "SELECT token, stage_id, result, state FROM local_quest_sessions "
                "WHERE profile = ? ORDER BY rowid DESC LIMIT 1", (profile,),
            ).fetchone()
        if row is None or row[3] != "cleared":
            return None
        token, stage_id, packed, _ = row
        stage = self._stages.get(stage_id)
        if stage is None or stage.one_chance is None:
            return None
        result = msgpack.unpackb(packed, raw=False)["result"]
        shot = stage.one_chance
        if result.get("execution_onechanceshot") is not True or (
            result.get("fix_onechanceshot_costume"),
            result.get("fix_onechanceshot_pose"),
            result.get("fix_onechanceshot_background"),
        ) != (shot.costume, shot.pose, shot.background):
            return None
        return OneChanceOffer(token, shot.scene())

    def stage_resume_state(self, profile: str, stage_id: int) -> str | None:
        with self._transaction() as db:
            row = db.execute(
                "SELECT state FROM local_quest_sessions WHERE profile = ? AND stage_id = ? "
                "AND state IN ('active', 'cleared') ORDER BY state = 'cleared' DESC LIMIT 1",
                (profile, stage_id),
            ).fetchone()
        return row[0] if row else None

    def has_cleared(self, profile: str, stage_id: int) -> bool:
        with self._transaction() as db:
            return self._has_cleared(db, profile, stage_id)

    @staticmethod
    def _has_cleared(db: sqlite3.Connection, profile: str, stage_id: int) -> bool:
        return db.execute(
            "SELECT 1 FROM local_quest_sessions WHERE profile = ? AND stage_id = ? AND state = 'cleared' LIMIT 1",
            (profile, stage_id),
        ).fetchone() is not None

    def common_awards(self, profile: str) -> dict[int | str, tuple[tuple[int, int], ...]]:
        return self.awards(profile)[0]

    def awards(self, profile: str) -> tuple[
        dict[int | str, tuple[tuple[int, int], ...]], dict[int | str, list[dict[str, int]]],
    ]:
        with self._transaction() as db:
            # The first cleared session preserves the rewards shown when the quest started.
            settled_sessions = db.execute(
                "SELECT award.stage_id, session.result FROM local_quest_common_awards AS award "
                "JOIN local_quest_sessions AS session ON session.rowid = ("
                "SELECT MIN(rowid) FROM local_quest_sessions WHERE profile = award.profile "
                "AND stage_id = award.stage_id AND state = 'cleared') "
                "WHERE award.profile = ? ORDER BY award.stage_id",
                (profile,),
            )
            first_clears = {}
            for stage_id, result in settled_sessions:
                rewards = msgpack.unpackb(result, raw=False)["result"]["stage_reward"]
                first_clears[stage_id] = tuple(
                    (item["item_id"], item["num"]) for item in rewards if item["kind"] == _COMMON_ITEM_KIND
                )
            enemy_drops = {
                token: tuple(tuple(item) for item in msgpack.unpackb(items, raw=False))
                for token, items in db.execute(
                    "SELECT token, items FROM local_quest_enemy_awards WHERE profile = ?",
                    (profile,),
                )
            }
            gear_awards = {
                stage_id: msgpack.unpackb(items, raw=False)
                for stage_id, items in db.execute(
                    "SELECT stage_id, items FROM local_quest_gear_awards WHERE profile = ? ORDER BY stage_id",
                    (profile,),
                )
            }
            enemy_accessories = {
                token: msgpack.unpackb(items, raw=False)
                for token, items in db.execute(
                    "SELECT token, items FROM local_quest_enemy_accessory_awards WHERE profile = ? ORDER BY rowid",
                    (profile,),
                )
            }
            return {**first_clears, **enemy_drops}, {**gear_awards, **enemy_accessories}

    def costume_awards(self, profile: str) -> dict[str, tuple[int, int]]:
        with self._transaction() as db:
            return {
                f"{token}:{unique_id}": (template, timestamp)
                for token, unique_id, template, timestamp in db.execute(
                    "SELECT token, unique_id, item_id, awarded_at FROM local_quest_enemy_costume_awards "
                    "WHERE profile = ? ORDER BY rowid", (profile,),
                )
            }

    def stamina_debits(self, profile: str) -> tuple[tuple[str, int, int], ...]:
        """Return committed session charges in insertion order for one profile."""
        profile = profile.lower()
        if not re.fullmatch(r"[0-9a-f]{32}", profile):
            raise QuestRequestError("invalid_quest_profile")
        with self._transaction() as db:
            db.execute(_STAMINA_DEBIT_TABLE)
            return tuple(db.execute(
                "SELECT token, amount, epoch FROM local_quest_stamina_debits "
                "WHERE profile = ? ORDER BY sequence",
                (profile,),
            ))

    def affinity_awards(self, profile: str) -> dict[str, tuple[tuple[str, int], ...]]:
        if self._affinity is None:
            return {}
        with self._transaction() as db:
            rows = db.execute(
                "SELECT a.token, a.gains FROM local_quest_affinity_awards a "
                "JOIN local_quest_sessions s ON a.profile = s.profile AND a.token = s.token "
                "WHERE a.profile = ? AND s.state = 'cleared' ORDER BY a.rowid",
                (profile,),
            )
            return {token: tuple(tuple(entry) for entry in msgpack.unpackb(gains, raw=False)) for token, gains in rows}

    def pending_rank_award(self, profile: str, experience: int) -> tuple[int, int] | None:
        """Recover a clear committed before the corresponding profile write."""
        with self._transaction() as db:
            return db.execute(
                "SELECT experience_after, epoch FROM local_quest_rank_awards "
                "WHERE profile = ? AND experience_before = ?",
                (profile, experience),
            ).fetchone()

    def reply(
        self, path: str, profile_id: str, parameters: Mapping[str, object], *,
        owned_card_ids: frozenset[int] | None = None,
        owned_card_costumes: Mapping[int, int] | None = None,
        stamina_budget: int | None = None, stamina_epoch: int | None = None,
        friend_helpers: tuple[dict, ...] = (),
        helper_points: Callable[[int, int], int | None] | None = None,
        rank_context: tuple[int, int] | None = None,
    ) -> dict[str, object] | None:
        if path not in QUEST_ROUTES:
            return None
        profile = profile_id.lower()
        if not re.fullmatch(r"[0-9a-f]{32}", profile):
            raise QuestRequestError("invalid_quest_profile")
        if path == QUEST_HELPER:
            return {"data": {"data": friend_helpers + self._helpers}}

        with self._transaction() as db:
            if path == QUEST_LIST:
                return self._quest_list(db, profile)
            if path == QUEST_START:
                costumes = self._owned_costumes if owned_card_costumes is None else owned_card_costumes
                allowed_cards = costumes.keys() if owned_card_ids is None else owned_card_ids
                return self._start(
                    db, profile, parameters, allowed_cards, stamina_budget=stamina_budget, stamina_epoch=stamina_epoch,
                    helper_points=helper_points, owned_costumes=costumes,
                )
            if path == QUEST_SESSION:
                active = self._active(db, profile)
                if active is None:
                    return {"data": {"check": False, "stage_id": 0, "session_data": ""}}
                stage_id, _, result = active
                return {"data": dict(msgpack.unpackb(result, raw=False), check=True, stage_id=stage_id)}
            if path == QUEST_ABORT:
                db.execute(
                    "UPDATE local_quest_sessions SET state = 'aborted' WHERE profile = ? AND state = 'active'",
                    (profile,),
                )
                return {"data": {}}
            if path == QUEST_FAIL:
                self._settle(db, profile, parameters, "failed")
                return {"data": {}}
            return _clear_reply(*self._settle(db, profile, parameters, "cleared", rank_context=rank_context))

    @staticmethod
    def _active(db: sqlite3.Connection, profile: str) -> tuple[int, bytes, bytes] | None:
        return db.execute(
            "SELECT stage_id, parameters, result FROM local_quest_sessions WHERE profile = ? AND state = 'active'",
            (profile,),
        ).fetchone()

    @staticmethod
    def _clear_counts(db: sqlite3.Connection, profile: str) -> dict[int, int]:
        return dict(db.execute(
            "SELECT stage_id, COUNT(*) FROM local_quest_sessions WHERE profile = ? AND state = 'cleared' GROUP BY stage_id",
            (profile,),
        ))

    def _quest_list(self, db: sqlite3.Connection, profile: str) -> dict[str, object]:
        counts = self._clear_counts(db, profile)
        grants = self._access(db, profile)
        for stage_id, skipped in grants.items():
            if skipped:
                counts.setdefault(stage_id, 1)
        menu = {}
        for area_id, stages in self._areas.items():
            if area_id in self._hidden_areas:
                continue
            rows = [
                {"stage_id": stage.stage_id, "state": 2 if counts.get(stage.stage_id) else 0,
                 "c_cnt": counts.get(stage.stage_id, 0)}
                for stage in stages
                if not stage.prerequisite or stage.prerequisite in counts or stage.stage_id in grants
            ]
            if rows:
                menu[str(area_id)] = {
                    "public_time": _PAST_TIMESTAMP,
                    "over_public_time": _QUEST_END_TIME,
                    "state": 2 if all(stage.stage_id in counts for stage in stages) else 0,
                    "stage": rows,
                }
        return {"data": {"data": menu}}

    def _start(
        self, db: sqlite3.Connection, profile: str, parameters: Mapping[str, object], owned_card_ids: Set[int],
        *, stamina_budget: int | None, stamina_epoch: int | None,
        helper_points: Callable[[int, int], int | None] | None, owned_costumes: Mapping[int, int],
    ) -> dict[str, object]:
        stage_id = _unsigned(parameters, "stage_id")
        stage = self._stages.get(stage_id)
        if stage is None:
            raise QuestRequestError("unknown_quest_stage")
        unit_ids = tuple(_unsigned(parameters, f"unit_uid{index}", 0) for index in range(3))
        selected_cards = [card_id for card_id in unit_ids if card_id]
        if any(card_id not in owned_card_ids for card_id in selected_cards):
            raise QuestRequestError("quest_card_not_owned")
        if len(set(selected_cards)) != len(selected_cards):
            raise QuestRequestError("quest_duplicate_card")
        if stage.waves and not selected_cards:
            raise QuestRequestError("quest_requires_unit")
        friend = _unsigned(parameters, "friend_code", 0)
        support = _unsigned(parameters, "support_costume_id", 0)
        request = msgpack.packb((stage_id, unit_ids, friend, support), use_bin_type=True)
        active = self._active(db, profile)
        if active is not None:
            _, previous_request, result = active
            if previous_request != request:
                raise QuestRequestError("another_quest_active")
            return {"data": msgpack.unpackb(result, raw=False)}
        if stage.area_id in self._hidden_areas:
            raise QuestRequestError("quest_area_unavailable")
        friend_points = helper_points(friend, support) if helper_points is not None else 0
        if friend_points is None:
            raise QuestRequestError("quest_helper_unavailable")

        clears = self._clear_counts(db, profile)
        if stage.prerequisite and stage.prerequisite not in clears:
            grants = self._access(db, profile)
            if stage_id not in grants and not grants.get(stage.prerequisite):
                raise QuestRequestError("quest_prerequisite_locked")

        debit = 0
        if stamina_budget is not None or stamina_epoch is not None:
            if (
                type(stamina_budget) is not int or stamina_budget < 0
                or type(stamina_epoch) is not int or not 0 <= stamina_epoch <= _SQLITE_INTEGER_MAX
            ):
                raise QuestRequestError("invalid_quest_stamina_context")
            debit = stage.stamina_cost
            if debit > stamina_budget:
                raise QuestStaminaError()

        token = secrets.token_hex(16)
        result = _battle_reply(stage, token, self._enemy_rewards, first_clear=stage_id not in clears)
        db.execute(
            "INSERT INTO local_quest_sessions VALUES (?, ?, ?, ?, ?, 'active')",
            (profile, token, stage_id, request, msgpack.packb(result, use_bin_type=True)),
        )
        if stage.waves:
            # One second per wave is a conservative floor for native transitions.
            # The stock protocol does not send an independently verifiable replay.
            db.execute(
                "INSERT OR REPLACE INTO local_quest_battle_clock VALUES (?, ?, ?)",
                (profile, token, time() + len(stage.waves)),
            )
        if self._affinity is not None and stage.waves and stage.closeness_exp:
            costumes = tuple(owned_costumes.get(card, 0) for card in unit_ids)
            gains = self._affinity.quest_gains(costumes, support if friend_points else 0, stage.closeness_exp)
            if gains:
                db.execute(
                    "INSERT INTO local_quest_affinity_awards VALUES (?, ?, ?)",
                    (profile, token, msgpack.packb(gains, use_bin_type=True)),
                )
        if friend_points and stage.waves:
            db.execute(
                "INSERT INTO local_quest_friend_rewards VALUES (?, ?, ?)",
                (profile, token, friend_points),
            )
        if debit:
            db.execute(_STAMINA_DEBIT_TABLE)
            db.execute(
                "INSERT INTO local_quest_stamina_debits (profile, token, amount, epoch) VALUES (?, ?, ?, ?)",
                (profile, token, debit, stamina_epoch),
            )
        return {"data": result}

    def _settle(
        self, db: sqlite3.Connection, profile: str, parameters: Mapping[str, object], outcome: str,
        *, rank_context: tuple[int, int] | None = None,
    ) -> tuple[int, dict[str, int] | None]:
        token = parameters.get("session_data")
        if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token):
            raise QuestRequestError("invalid_quest_session")
        row = db.execute(
            "SELECT state, stage_id, result FROM local_quest_sessions WHERE profile = ? AND token = ?",
            (profile, token),
        ).fetchone()
        state = row[0] if row else None
        # Android may retain a resume snapshot after success or a server restore.
        # Declining an ended snapshot with no active quest requires no mutation.
        if outcome == "failed" and state in (None, "cleared") and self._active(db, profile) is None:
            return 0, None
        # When the player declines the original client's resume prompt, it sends
        # Fail even if this same local session has already been aborted.
        already_aborted = outcome == "failed" and state == "aborted"
        if state not in ("active", outcome) and not already_aborted:
            raise QuestRequestError("unknown_quest_session")
        friend_points = 0
        rank_award = None
        if outcome == "cleared":
            promised = db.execute(
                "SELECT points FROM local_quest_friend_rewards WHERE profile = ? AND token = ?",
                (profile, token),
            ).fetchone()
            if promised is not None:
                friend_points = promised[0]
            if self.ranks is not None:
                rank_award = db.execute(
                    "SELECT experience_before, experience_after FROM local_quest_rank_awards "
                    "WHERE profile = ? AND token = ?",
                    (profile, token),
                ).fetchone()
        if state == "active":
            if outcome == "cleared":
                _, stage_id, result = row
                clock = db.execute(
                    "SELECT ready_at FROM local_quest_battle_clock WHERE profile = ? AND token = ?",
                    (profile, token),
                ).fetchone()
                if clock and time() < clock[0]:
                    raise QuestRequestError("quest_completed_too_soon")
                stored = msgpack.unpackb(result, raw=False)
                stage = self._stages.get(stage_id)
                if self.ranks is not None and rank_context is not None and stage is not None and stage.waves:
                    before, epoch = rank_context
                    after = min(before + stage.player_exp, self.ranks.maximum_experience)
                    if after > before:
                        rank_award = (before, after)
                        db.execute(
                            "INSERT INTO local_quest_rank_awards VALUES (?, ?, ?, ?, ?)",
                            (profile, token, before, after, epoch),
                        )
                first_rewards = stored["result"]["stage_reward"]
                if first_rewards and not self._has_cleared(db, profile, stage_id):
                    # Queue the advertised rewards with the successful state transition.
                    if any(item["kind"] == _COMMON_ITEM_KIND for item in first_rewards):
                        db.execute("INSERT INTO local_quest_common_awards VALUES (?, ?)", (profile, stage_id))
                    gear = [item for item in first_rewards if item["kind"] in _GEAR_MASTER_TABLES]
                    if gear:
                        db.execute(
                            "INSERT INTO local_quest_gear_awards VALUES (?, ?, ?)",
                            (profile, stage_id, msgpack.packb(gear, use_bin_type=True)),
                        )
                drops = _earned_enemy_rewards(stored, parameters)
                common = tuple((drop["item_id"], drop["num"]) for drop in drops if drop["kind"] == _COMMON_ITEM_KIND)
                if friend_points:
                    common += ((_FRIEND_POINT_ITEM, friend_points),)
                if common:
                    db.execute(
                        "INSERT INTO local_quest_enemy_awards VALUES (?, ?, ?)",
                        (profile, token, msgpack.packb(common, use_bin_type=True)),
                    )
                accessories = [
                    {"kind": drop["kind"], "item_id": drop["item_id"], "num": drop["num"]}
                    for drop in drops if drop["kind"] == _ACCESSORY_KIND
                ]
                if accessories:
                    db.execute(
                        "INSERT INTO local_quest_enemy_accessory_awards VALUES (?, ?, ?)",
                        (profile, token, msgpack.packb(accessories, use_bin_type=True)),
                    )
                costumes = [(drop["unique_id"], drop["item_id"]) for drop in drops
                            if drop["kind"] == _COSTUME_KIND and drop["num"] == 1
                            and drop["item_id"] in DROPPED_COSTUME_TEMPLATES]
                if costumes:
                    timestamp = int(time())
                    db.executemany(
                        "INSERT INTO local_quest_enemy_costume_awards VALUES (?, ?, ?, ?, ?)",
                        ((profile, token, unique_id, template, timestamp) for unique_id, template in costumes),
                    )
            db.execute(
                "UPDATE local_quest_sessions SET state = ? WHERE profile = ? AND token = ?",
                (outcome, profile, token),
            )
        return friend_points, self.ranks.delta(*rank_award) if rank_award is not None else None
