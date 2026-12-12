"""Workshop objectives for the original client's Missions menu."""

from collections.abc import Mapping
from dataclasses import dataclass
from time import time
from types import MappingProxyType

import msgpack

from local_present import queue_present
from local_quest import LocalQuests
from revival_catalog import MasterTable, RevivalCatalog, RevivalCatalogError


MISSION_LIST = "/api/MemberGetMission"
MISSION_CLAIM = "/api/MemberSetMissionGetRewardFlg"
MISSION_ROUTES = frozenset((MISSION_LIST, MISSION_CLAIM))

_MISSION_MASTER = 31
_GROUP_MASTER = 32
_GROUP_ID = 1
_SEASON_GROUP_ID = 2
NEW_YEAR_AREA = 5100000
_EXPIRY = "2037-12-31 23:59:59"
_REVISION_OFFSET = 17010
_CLAIMS_KEY = "local_mission_claims"


@dataclass(frozen=True, slots=True)
class _Objective:
    id: int
    stage: int | None
    target: int
    reward_id: int
    reward_count: int
    title: tuple[str, str]
    description: tuple[str, str]
    seasonal_area: int | None = None

    def gift_subject(self, english: bool) -> str:
        return f"Workshop reward: {self.title[0]}" if english else f"ミッション報酬：{self.title[1]}"

    @property
    def record_id(self) -> int:
        return self.id + 10_000_000


_OBJECTIVES = (
    _Objective(9300101, 1100001, 1, 4001, 1,
               ("Opening Story", "プロローグ"), ("Clear Introduction in Tutorial.", "チュートリアルの「プロローグ」をクリアしよう。")),
    _Objective(9300102, 1100100, 1, 1001, 1,
               ("First Victory", "初めての勝利"), ("Win the Tutorial Stage battle.", "チュートリアルのバトルに勝利しよう。")),
    _Objective(9300103, None, 3, 4002, 1,
               ("Three Wins", "3回勝利"), ("Win any 3 quest battles.", "クエストのバトルに3回勝利しよう。")),
    _Objective(9300104, 5100100, 1, 1005, 1,
               ("New Year Day 1", "お正月クエスト 初日"), ("Clear Day 1 in New Year Quest.", "お正月クエストの初日をクリアしよう。"),
               seasonal_area=NEW_YEAR_AREA),
)


class MissionRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _visible_objectives(hidden_quest_areas: frozenset[int]) -> tuple[_Objective, ...]:
    return tuple(goal for goal in _OBJECTIVES if goal.seasonal_area not in hidden_quest_areas)


def with_local_missions(
    catalog: RevivalCatalog, *, english: bool, hidden_quest_areas: frozenset[int] = frozenset(),
) -> RevivalCatalog:
    """Advertise the locally authored objectives in the native two-table format."""
    if {_MISSION_MASTER, _GROUP_MASTER} & catalog.tables.keys():
        raise RevivalCatalogError("Expected a donor without mission definitions.")
    items = msgpack.unpackb(catalog.tables[18].payload, raw=False)["data"]["data"]
    known = {row["id"] for row in items}
    if any(goal.reward_id not in known for goal in _OBJECTIVES):
        raise RevivalCatalogError("A Workshop mission reward is missing from the catalog.")

    language = 0 if english else 1
    common = {"over_public_time": _EXPIRY, "update_date": "2020-01-01 00:00:00", "debug_fg": 0}
    objectives = _visible_objectives(hidden_quest_areas)
    seasonal = any(goal.seasonal_area is not None for goal in objectives)
    missions = [{
        "id": goal.id, "parent_id": 0,
        "group_id": _SEASON_GROUP_ID if goal.seasonal_area is not None else _GROUP_ID,
        "sort": index, "kind": 1, "reset_type": 0,
        "title": goal.title[language], "description": goal.description[language],
        "clear_param": str(goal.target), "reward_item": f"8:{goal.reward_id}:{goal.reward_count}", **common,
    } for index, goal in enumerate(objectives, 1)]
    group = [{"id": _GROUP_ID, "name": "Workshop" if english else "ワークショップ", **common}]
    if seasonal:
        group.append({"id": _SEASON_GROUP_ID, "name": "Seasonal" if english else "季節イベント", **common})
    tables = dict(catalog.tables)
    revision = str(max(int(table.revision) for table in tables.values()) + _REVISION_OFFSET + int(seasonal))
    for table_id, rows in ((_MISSION_MASTER, missions), (_GROUP_MASTER, group)):
        body = msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False)
        tables[table_id] = MasterTable(table_id, revision, len(rows), body)
    count = msgpack.unpackb(catalog.master_count_payload, raw=False)["data"]["id"]
    count = msgpack.packb({"data": {"id": [*count, _MISSION_MASTER, _GROUP_MASTER]}}, use_bin_type=False)
    return RevivalCatalog(count, MappingProxyType(tables))


class LocalMissions:
    def __init__(
        self, quests: LocalQuests, *, english: bool, member_id: int,
        hidden_quest_areas: frozenset[int] = frozenset(),
    ):
        self._quests = quests
        self._english = english
        self._member_id = member_id
        self._goals = {goal.record_id: goal for goal in _OBJECTIVES}
        self._visible_goals = {goal.record_id: goal for goal in _visible_objectives(hidden_quest_areas)}

    def gift_subject(self, row: Mapping[str, object]) -> str | None:
        gift_id = row.get("id")
        goal = self._goals.get(gift_id) if type(gift_id) is int else None
        if goal is None or row.get("subject") != goal.gift_subject(not self._english):
            return None
        reward = (row.get("item_kind"), row.get("item_id"), row.get("item_num"))
        return goal.gift_subject(self._english) if reward == (8, goal.reward_id, goal.reward_count) else None

    @staticmethod
    def _progress(goal: _Objective, cleared: frozenset[int], wins: int) -> int:
        if goal.stage is None:
            return min(wins, goal.target)
        return int(goal.stage in cleared)

    def list(self, profile_id: str, account: dict) -> dict:
        cleared, wins = self._quests.mission_progress(profile_id)
        claimed = set(account.get(_CLAIMS_KEY, ()))
        rows = []
        for goal in self._visible_goals.values():
            redeemed = goal.record_id in claimed
            progress = goal.target if redeemed else self._progress(goal, cleared, wins)
            rows.append({
                "id": goal.record_id, "member_id": self._member_id, "mission_id": goal.id,
                "progress": progress, "clear_flg": progress == goal.target, "get_reward_flg": redeemed,
            })
        return {"data": {"acount_record_mission": rows}}

    def claim(self, profile_id: str, account: dict, parameters: dict) -> dict:
        record_id = parameters.get("acount_record_mission_id")
        if type(record_id) is not int or record_id not in self._goals:
            raise MissionRequestError("unknown_mission_record")
        claimed = account.get(_CLAIMS_KEY, ())
        if record_id in claimed:
            return {"data": {}}
        goal = self._visible_goals.get(record_id)
        if goal is None:
            raise MissionRequestError("mission_unavailable")
        if self._progress(goal, *self._quests.mission_progress(profile_id)) != goal.target:
            raise MissionRequestError("mission_not_cleared")
        subject = goal.gift_subject(self._english)
        queue_present(account, record_id, subject, goal.reward_id, goal.reward_count, int(time()))
        account.setdefault(_CLAIMS_KEY, []).append(record_id)
        return {"data": {}}
