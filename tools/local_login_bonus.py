"""A local ten-visit calendar for the original client's sign-in screen."""

from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType

import msgpack

from local_present import queue_present
from local_rewards import defaults, live_schedule
from revival_catalog import MasterTable, RevivalCatalog, RevivalCatalogError


_DAY_MASTER = 21
_GROUP_MASTER = 22
_GROUP = 1
_REWARDS = tuple(day["id"] for day in defaults()["days"])
_GIFT_BASE = 19_400_000
_EXPIRY = "2037-12-31 23:59:59"
_REVISION_OFFSET = 2000
_PROGRESS = "local_login_bonus"
_KIND = 8
_TITLES = ("Workshop Login Bonus", "ワークショップ ログインボーナス")


class LocalLoginBonus:
    def __init__(self, *, english: bool, state_dir: Path | None = None):
        self.state_dir = state_dir
        self.title = _TITLES[not english]
        self.lines = ("Welcome back!", "Pick up your reward in Gifts.") if english else (
            "おかえりなさい！", "プレゼントから報酬を受け取ってね。",
        )

    def gift_subject(self, row) -> str | None:
        day = row["id"] - _GIFT_BASE
        if not (1 <= day <= 1_000_000 and row.get("subject") in _TITLES):
            return None
        return self.title if row.get("item_kind") == _KIND else None

    def _reward(self, day: int) -> dict:
        return {
            "day": day, "group_num": _GROUP, "kind": _KIND, "id": _REWARDS[day - 1], "num": 1,
            "chara_lines1": self.lines[0], "chara_lines2": self.lines[1],
        }

    def with_catalog(self, catalog: RevivalCatalog) -> RevivalCatalog:
        if {_DAY_MASTER, _GROUP_MASTER} & catalog.tables.keys():
            raise RevivalCatalogError("Expected a donor without login bonus definitions.")
        items = msgpack.unpackb(catalog.tables[18].payload, raw=False)["data"]["data"]
        if set(_REWARDS) - {row["id"] for row in items}:
            raise RevivalCatalogError("A Workshop login reward is missing from the catalog.")

        days = []
        for day in range(1, len(_REWARDS) + 1):
            reward = self._reward(day)
            days.append({
                "day_id": day, "group_num": _GROUP, "present_kind": reward["kind"],
                "present_id": reward["id"], "present_num": reward["num"], "chara_lines1": reward["chara_lines1"],
                "chara_lines2": reward["chara_lines2"], "over_public_time": _EXPIRY, "debug_fg": 0,
            })
        groups = [{
            "id": _GROUP, "taget_group_num": _GROUP, "kind": 1, "character_id": 2, "costume_id": 1,
            "cos_color": 0, "background_tex_id": 0, "title_board_tex_id": 0, "title_tex_id": 0,
            "title": self.title, "over_public_time": _EXPIRY, "debug_fg": 0,
        }]
        tables = dict(catalog.tables)
        revision = str(max(int(table.revision) for table in tables.values()) + _REVISION_OFFSET)
        for table_id, rows in ((_DAY_MASTER, days), (_GROUP_MASTER, groups)):
            body = msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False)
            tables[table_id] = MasterTable(table_id, revision, len(rows), body)

        ids = msgpack.unpackb(catalog.master_count_payload, raw=False)["data"]["id"]
        count = msgpack.packb({"data": {"id": [*ids, _DAY_MASTER, _GROUP_MASTER]}}, use_bin_type=False)
        return RevivalCatalog(count, MappingProxyType(tables))

    def award(self, account: dict, now: int) -> dict | None:
        """Queue one reward and its receipt in the caller's locked profile write."""
        progress = account.get(_PROGRESS, {})
        today = datetime.fromtimestamp(now, timezone.utc).date().toordinal()
        visit = progress.get("visits", 0) + 1
        if today <= progress.get("last_day", 0):
            return None
        schedule = live_schedule(self.state_dir) if self.state_dir is not None else defaults()
        if not schedule["enabled"] or (visit > len(_REWARDS) and not schedule["repeat"]):
            return None
        day = (visit - 1) % len(_REWARDS) + 1
        reward = self._reward(day)
        item = schedule["days"][day - 1]
        reward.update(id=item["id"], num=item["quantity"])
        queue_present(account, _GIFT_BASE + visit, self.title, reward["id"], reward["num"], now)
        account[_PROGRESS] = {"visits": visit, "last_day": today}
        return reward

