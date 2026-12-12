"""Player rank thresholds for connected profiles using the pinned Master 17."""

from bisect import bisect_right
from dataclasses import dataclass

import msgpack

from revival_catalog import RevivalCatalog, RevivalCatalogError


@dataclass(frozen=True, slots=True)
class PlayerRank:
    level: int
    next_experience: int
    stamina: int
    deck_cost: int


class PlayerRanks:
    def __init__(self, catalog: RevivalCatalog):
        master = msgpack.unpackb(catalog.tables[17].payload, raw=False)["data"]["data"]
        rows = sorted(master, key=lambda row: row["id"])
        if not rows or rows[0]["player"] != 0:
            raise RevivalCatalogError("Player ranks must start at zero experience.")
        self._thresholds = tuple(row["player"] for row in rows)
        if any(
            row["id"] != index + 1
            or type(row["player"]) is not int
            or not 0 <= row["player"] < (1 << 31)
            or index > 0 and row["player"] <= rows[index - 1]["player"]
            or type(row["stamina"]) is not int
            or not 0 < row["stamina"] < (1 << 31)
            or type(row["deck_cost"]) is not int
            or not 0 < row["deck_cost"] < (1 << 31)
            or index > 0 and (row["stamina"] < rows[index - 1]["stamina"] or row["deck_cost"] < rows[index - 1]["deck_cost"])
            for index, row in enumerate(rows)
        ):
            raise RevivalCatalogError("Player ranks do not match the expected Master 17 progression.")
        self.maximum_experience = self._thresholds[-1]
        next_thresholds = (*self._thresholds[1:], 0)
        self._ranks = tuple(
            PlayerRank(row["id"], threshold, row["stamina"], row["deck_cost"])
            for row, threshold in zip(rows, next_thresholds, strict=True)
        )

    def at(self, experience: int) -> PlayerRank:
        if type(experience) is not int or not 0 <= experience <= self.maximum_experience:
            raise ValueError("Invalid cumulative player experience.")
        return self._ranks[bisect_right(self._thresholds, experience) - 1]

    def delta(self, before: int, after: int) -> dict[str, int]:
        previous = self.at(before)
        current = self.at(after)
        return {
            "add_exp": after - before, "add_lv": current.level - previous.level,
            "add_stamina": current.stamina - previous.stamina,
            "add_cost": current.deck_cost - previous.deck_cost, "add_friend": 0,
        }
