"""Expose the recovered Precious Time scenes through the connected local catalog."""

from dataclasses import replace
from types import MappingProxyType

import msgpack

from local_affinity import Affinity
from local_costume_inventory import progressive_inventory
from profile_store import set_gravure_availability
from revival_catalog import MasterTable, RevivalCatalog, RevivalCatalogError, RevivalDex
from revival_precious_english import english_precious_rows, read_precious_rows


PRECIOUS_TIME_SET = "/api/MemberSetPreciousTime"
PRECIOUS_TIME_MASTER_ID = 29
_AFFINITY_REWARD_MASTER_ID = 3
_SCENE_CHARACTERS = range(1, 9)
_SCENES_PER_CHARACTER = 6
_FIRST_LEVEL = 1


class PreciousTimeRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _table_data(catalog: RevivalCatalog, master_id: int) -> dict:
    return msgpack.unpackb(catalog.tables[master_id].payload, raw=False, strict_map_key=False)["data"]


def with_precious_time(
    catalog: RevivalCatalog, dex: RevivalDex, *, english: bool, progressive: bool = False,
) -> RevivalCatalog:
    """Keep the original scenes and optionally unlock one per affinity level, starting at two."""
    if PRECIOUS_TIME_MASTER_ID in catalog.tables:
        raise RevivalCatalogError("Precious Time is already present in the local catalog.")
    rows = read_precious_rows(dex)
    identities = [(row["id"], row["character_id"], row["index"]) for row in rows]
    expected = [
        (character * 100 + index, character, index)
        for character in _SCENE_CHARACTERS
        for index in range(1, _SCENES_PER_CHARACTER + 1)
    ]
    if identities != expected:
        raise RevivalCatalogError("Unexpected signed Precious Time scene identities.")

    count = msgpack.unpackb(catalog.master_count_payload, raw=False, strict_map_key=False)
    table_ids = count["data"]["id"]
    if len(table_ids) != len(catalog.tables) or set(table_ids) != catalog.tables.keys():
        raise RevivalCatalogError("The local master index does not match the catalog.")
    # MasterCount caches the highest revision. Keep this change distinct from
    # the previous level-one catalog and the seasonal missions flag (+1).
    revision = str(max(int(table.revision) for table in catalog.tables.values()) + (1001 if progressive else 1))
    reward_data = _table_data(catalog, _AFFINITY_REWARD_MASTER_ID)
    last_level = _FIRST_LEVEL + (_SCENES_PER_CHARACTER if progressive else 0)
    for level in range(_FIRST_LEVEL, last_level + 1):
        matching = [row for row in reward_data["data"] if row["id"] == level]
        if len(matching) != 1:
            raise RevivalCatalogError(f"Missing or duplicate affinity reward level {level}.")
        reward, = matching
        for character in _SCENE_CHARACTERS:
            field = f"chara{character}"
            if reward[field]:
                raise RevivalCatalogError(f"Affinity reward level {level} is already populated.")
            reward[field] = ",".join(
                f"10:{scene_id}:1" for scene_id, owner, index in identities
                if owner == character and (not progressive or level == _FIRST_LEVEL + index)
            )
    reward_data["last_date"] = revision

    if english:
        rows = english_precious_rows(rows)
    tables = dict(catalog.tables)
    tables[_AFFINITY_REWARD_MASTER_ID] = replace(
        tables[_AFFINITY_REWARD_MASTER_ID],
        revision=revision,
        payload=msgpack.packb({"data": reward_data}, use_bin_type=False),
    )
    tables[PRECIOUS_TIME_MASTER_ID] = MasterTable(
        PRECIOUS_TIME_MASTER_ID, revision, len(rows),
        msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False),
    )
    count["data"]["id"].append(PRECIOUS_TIME_MASTER_ID)
    return RevivalCatalog(msgpack.packb(count, use_bin_type=False), MappingProxyType(tables))


class PreciousTime:
    def __init__(self, catalog: RevivalCatalog, starter_gravure: list[dict], affinity: Affinity):
        rows = _table_data(catalog, PRECIOUS_TIME_MASTER_ID)["data"]
        self._scenes = {row["id"]: row for row in rows}
        self._by_character = {
            character: tuple(sorted(row["id"] for row in rows if row["character_id"] == character))
            for character in _SCENE_CHARACTERS
        }
        if len(self._scenes) != 48 or any(len(ids) != _SCENES_PER_CHARACTER for ids in self._by_character.values()):
            raise RevivalCatalogError("The recovered Precious Time table is incomplete.")

        if affinity.defaults.keys() != {str(character) for character in self._by_character}:
            raise RevivalCatalogError("Recovered Precious Time recipients do not match the active characters.")
        self._affinity = affinity
        known_poses = {row["id"] for row in _table_data(catalog, 4)["data"]}
        owned_poses = {row["item_id"] for row in starter_gravure if row["kind"] == 3}
        available_poses = known_poses & owned_poses
        if any(row["reward_pose_id"] not in available_poses for row in rows):
            raise RevivalCatalogError("A Precious Time reward pose is absent from the recovered inventory.")

        unlocks = {}
        for reward in _table_data(catalog, _AFFINITY_REWARD_MASTER_ID)["data"]:
            for character in self._by_character:
                for entry in reward[f"chara{character}"].split(","):
                    if not entry.startswith("10:"):
                        continue
                    _, scene, quantity = entry.split(":")
                    scene = int(scene)
                    if quantity != "1" or scene not in self._by_character[character] or scene in unlocks:
                        raise RevivalCatalogError("Invalid Precious Time affinity unlock.")
                    unlocks[scene] = reward["id"]
        if unlocks.keys() != self._scenes.keys():
            raise RevivalCatalogError("Precious Time has missing affinity unlocks.")
        self._unlocks = unlocks

    def progress(self, account: dict, character_id: int) -> int:
        scenes = self._by_character.get(character_id)
        if scenes is None:
            raise PreciousTimeRequestError("unknown_precious_character")
        selections = account.get("character_selections", {}).get(str(character_id), {})
        # Existing profiles keep their replay collection and any recorded progress.
        value = selections.get("precious_id", 0 if progressive_inventory(account) else scenes[-1])
        if type(value) is not int or (value != 0 and value not in scenes):
            raise PreciousTimeRequestError("invalid_precious_progress")
        return value

    def character_row(self, account: dict, row: dict) -> dict:
        """Project the donor's replay availability or exact saved progress into a character row."""
        character_id = row["character_id"]
        if character_id not in self._by_character:
            return row
        return dict(row, precious_id=self.progress(account, character_id))

    def set_scene(self, account: dict, parameters: dict) -> dict:
        """Acknowledge a replay or advance one native eligible memory under the profile lock."""
        character_id, scene_id = (parameters.get(field) for field in ("character_id", "precious_id"))
        if (
            type(character_id) is not int or type(scene_id) is not int
            or character_id not in self._by_character or scene_id not in self._by_character[character_id]
        ):
            raise PreciousTimeRequestError("invalid_precious_scene")
        current = self.progress(account, character_id)
        if scene_id <= current:
            return {"data": {}}
        affinity_level = self._affinity.level(self._affinity.points(account, str(character_id)))
        next_scene = next((
            scene for scene in self._by_character[character_id]
            if scene > current and (not progressive_inventory(account) or self._unlocks[scene] <= affinity_level)
        ), None)
        if scene_id != next_scene:
            raise PreciousTimeRequestError("precious_scene_unavailable")

        character = account.setdefault("character_selections", {}).setdefault(str(character_id), {})
        character["precious_id"] = scene_id
        pose_id = self._scenes[scene_id]["reward_pose_id"]
        set_gravure_availability(account, {f"3:{pose_id}": True})
        return {"data": {}}

