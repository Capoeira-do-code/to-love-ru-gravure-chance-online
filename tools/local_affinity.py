"""Apply native gift values and quest gains to a local guest's character affinity."""

from bisect import bisect_right
from collections.abc import Mapping

import msgpack

from profile_store import STARTER_AFFINITY
from revival_catalog import RevivalCatalog, RevivalCatalogError


AFFINITY_GIFT = "/api/MemberPresentCharaCommu"
AFFINITY = "affinity"
PENDING_AFFINITY_GIFT = "pending_affinity_gift"
# CYTaskCharaCommu::SQM_Present maps Master 18's present_params codes to XP.
_GIFT_XP = (10, 50, 70, 100, 50, 250, 350, 500)
_MAX_GIFT_QUANTITY = 20
_QUEST_AFFINITY_EFFECT = 2013
# The signed catalog describes these two drinks as raising everyone's affinity.
_ALL_CHARACTER_GIFTS = frozenset((9010, 9020))


class AffinityGiftError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Affinity:
    def __init__(self, catalog: RevivalCatalog, starter_characters: list[dict]):
        def rows(table_id: int) -> list[dict]:
            return msgpack.unpackb(catalog.tables[table_id].payload, raw=False, strict_map_key=False)["data"]["data"]

        ranks = sorted((row["id"], row["chara_close"]) for row in rows(17) if row["chara_close"] >= 0)
        self._thresholds = tuple(xp for _, xp in ranks)
        if (
            not ranks or ranks[0] != (1, 0)
            or tuple(level for level, _ in ranks) != tuple(range(1, len(ranks) + 1))
            or any(a >= b for a, b in zip(self._thresholds, self._thresholds[1:]))
        ):
            raise RevivalCatalogError("Invalid native affinity thresholds.")
        self.maximum = self._thresholds[-1]
        self.defaults = {str(row["character_id"]): row["closeness"] for row in starter_characters}
        if not self.defaults or any(
            type(row["closeness"]) is not int or not 0 <= row["closeness"] <= self.maximum
            or self.level(row["closeness"]) != row["closeness_level"]
            for row in starter_characters
        ):
            raise RevivalCatalogError("Invalid native initial character affinity.")
        names = {str(row["id"]): row["name"] for row in rows(2)}
        if self.defaults.keys() - names.keys():
            raise RevivalCatalogError("A native affinity character is missing from the catalog.")
        self.characters = [{"id": int(key), "name": names[key]} for key in self.defaults]
        costumes = rows(1)
        self._costume_characters = {row["id"]: str(row["use_chara_id"]) for row in costumes}
        self._costume_leaders = {row["id"]: row["leader_skill"] for row in costumes}
        used_leaders = set(self._costume_leaders.values())
        self._leader_bonuses = {}
        for row in rows(14):
            if row["id"] not in used_leaders:
                continue
            bonuses = []
            for index in range(1, row["skill_count"] + 1):
                prefix = f"eff{index}_"
                if row[prefix + "skill_effect_id"] != _QUEST_AFFINITY_EFFECT:
                    continue
                if (
                    row["type"] != 2 or row[prefix + "target_content"] != "2"
                    or row[prefix + "target_value"] != row[prefix + "max_target_value"]
                    or any(row[prefix + f"conditional_{field}"] != "0" for field in ("attr", "type", "chara"))
                ):
                    raise RevivalCatalogError("Unsupported quest affinity leader effect.")
                bonuses.append(int(row[prefix + "target_value"]))
            if bonuses:
                self._leader_bonuses[row["id"]] = tuple(bonuses)
        self._gifts = {}
        for row in rows(18):
            if row["category"] != 9:
                continue
            try:
                codes = tuple(int(value) for value in row["present_params"].split(","))
                if not codes or codes[0] != 0 or any(not 0 <= code < len(_GIFT_XP) for code in codes):
                    raise ValueError
                self._gifts[row["id"]] = {key: _GIFT_XP[codes[int(key)]] for key in self.defaults}
            except (IndexError, TypeError, ValueError):
                raise RevivalCatalogError("Invalid native affinity gift values.") from None

    def level(self, points: int) -> int:
        return bisect_right(self._thresholds, points)

    def points(self, account: Mapping[str, object], character_id: str, *, pending: bool = False) -> int:
        saved = account.get(AFFINITY, {})
        default = 0 if pending or account.get(STARTER_AFFINITY) is True else self.defaults[character_id]
        return saved.get(character_id, default)

    def quest_gains(self, costumes: tuple[int, ...], friend_costume: int, base: int) -> tuple[tuple[str, int], ...]:
        """Freeze one gain per owned character, including the two leader effects."""
        gain = base
        for costume in (costumes[0], friend_costume):
            for percent in self._leader_bonuses.get(self._costume_leaders.get(costume), ()):
                gain += gain * percent // 100
        characters = dict.fromkeys(self._costume_characters.get(costume) for costume in costumes)
        return tuple((character, gain) for character in characters if character in self.defaults)

    def credit(self, account: dict, gains: Mapping[str, int]) -> bool:
        changes = {}
        for character, amount in gains.items():
            current = self.points(account, character)
            if current < self.maximum and amount:
                changes[character] = min(current + amount, self.maximum)
        if changes:
            account.setdefault(AFFINITY, {}).update(changes)
        return bool(changes)

    def costume_points(self, account: Mapping[str, object], costume_id: int) -> int:
        character = self._costume_characters.get(costume_id)
        return self.points(account, character) if character in self.defaults else 0

    def snapshot(self, account: Mapping[str, object], *, pending: bool = False) -> dict:
        points = {key: self.points(account, key, pending=pending) for key in self.defaults}
        return {"affinity": points, "affinity_levels": {key: self.level(xp) for key, xp in points.items()}}

    def use_gift(self, account: dict, balances: Mapping[int, int], parameters: Mapping[str, object]) -> dict:
        character_id, item_id, count = (parameters.get(field) for field in ("character_id", "item_id", "item_num"))
        if any(type(value) is not int or not 0 < value < 2**32 for value in (character_id, item_id, count)):
            raise AffinityGiftError("invalid_affinity_gift")
        if count > _MAX_GIFT_QUANTITY:
            raise AffinityGiftError("invalid_affinity_gift_quantity")
        key = str(character_id)
        gift = self._gifts.get(item_id)
        if gift is None or key not in gift:
            raise AffinityGiftError("unknown_affinity_gift")
        selection = [character_id, item_id, count]
        pending = account.get(PENDING_AFFINITY_GIFT)
        if pending is not None:
            if pending != selection:
                raise AffinityGiftError("affinity_gift_refresh_required")
            return {"data": {}}

        balance = balances.get(item_id, 0)
        if count > balance:
            raise AffinityGiftError("insufficient_affinity_gifts")
        targets = gift if item_id in _ALL_CHARACTER_GIFTS else {key: gift[key]}
        if not self.credit(account, {recipient: gain * count for recipient, gain in targets.items()}):
            # The native picker still offers gifts at max affinity and
            # has no message for that condition. Refresh without spending.
            return {"data": {}}
        account.setdefault("items", {})[str(item_id)] = balance - count
        account[PENDING_AFFINITY_GIFT] = selection
        return {"data": {}}
