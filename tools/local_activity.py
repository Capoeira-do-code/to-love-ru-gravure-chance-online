"""Server-only activity ledger. Record summaries, never request bodies, chat or keys."""

from contextlib import closing, contextmanager
from hashlib import sha256
import logging
import sqlite3
from time import time

import msgpack

from profile_store import AccountError, ProfileStore, read_record
from revival_item_english import ITEM_TEXT_OVERRIDES


_DATABASE = "activity.sqlite3"
_PAGE = 100
_LOG = logging.getLogger(__name__)
_SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    player TEXT NOT NULL,
    time INTEGER NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL,
    receipt TEXT,
    UNIQUE (player, action, receipt)
)
"""


def activity(store: ProfileStore, player: str, action: str, detail: str = "", *, receipt: str | None = None):
    """Best effort after commit. A busy ledger cannot turn a successful debit into a retry."""
    digest = None if receipt is None else sha256(receipt.encode("utf-8")).hexdigest()
    try:
        database = store.directory.parent / _DATABASE
        if database.is_symlink():
            _LOG.warning("Skipping a linked activity file.")
            return
        with closing(sqlite3.connect(database, timeout=1)) as db, db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute(_SCHEMA)
            db.execute("CREATE INDEX IF NOT EXISTS timeline ON activity(player, id)")
            db.execute(
                "INSERT OR IGNORE INTO activity(player,time,action,detail,receipt) VALUES (?,?,?,?,?)",
                (player, int(time()), action[:64], detail[:450], digest),
            )
    except (OSError, sqlite3.Error):
        _LOG.warning("Player activity could not be recorded.", exc_info=True)


def history(store: ProfileStore, account_id: str, before=None) -> dict:
    if before is not None and (type(before) is not int or not 1 <= before < 1 << 63):
        raise AccountError("Invalid history cursor.")
    path = store.account_path(account_id)
    with store.locked():
        record = read_record(path)
        if record is None:
            raise AccountError("The selected player no longer exists.")
        player = record.get("client_id", path.stem)
    database = store.directory.parent / _DATABASE
    result = {"history": [], "has_more": False}
    if not database.exists():
        return result
    if database.is_symlink() or not database.is_file():
        raise AccountError("The activity file is unavailable.")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA query_only = ON")
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT id, time, substr(action,1,64) AS action, substr(detail,1,450) AS detail FROM activity "
            "WHERE player IN (?,?) AND id > 0 AND id < ? AND typeof(id)='integer' "
            "AND typeof(time)='integer' AND time BETWEEN 0 AND 253402214399 "
            "AND typeof(action)='text' AND typeof(detail)='text' ORDER BY id DESC LIMIT ?",
            (player, "admin:" + path.stem, before or (1 << 63) - 1, _PAGE + 1),
        ).fetchall()
    return {"history": [dict(row) for row in rows[:_PAGE]], "has_more": len(rows) > _PAGE}


_QUEST = {
    "/api/MemberQuestStart": ("active", "Quest started"),
    "/api/MemberQuestFail": ("failed", "Quest failed"),
    "/api/MemberQuestSuccess": ("cleared", "Quest cleared"),
    "/api/MemberQuestAbort": ("aborted", "Quest abandoned"),
}


def catalog_labels(catalog) -> tuple[dict, dict]:
    def rows(table_id):
        return msgpack.unpackb(catalog.tables[table_id].payload, raw=False, strict_map_key=False)["data"]["data"]

    areas = {row["area_id"]: row["area_name"] for row in rows(24)}
    stages = {row["id"]: " · ".join(filter(None, (areas.get(row["area_id"]), row["stage_name"]))) for row in rows(10)}
    items = {row["id"]: ITEM_TEXT_OVERRIDES.get(row["name"], row["name"]) for row in rows(18)}
    return stages, items


def quest_activity(profiles, player: str, path: str, parameters: dict):
    if path not in _QUEST:
        return
    store = profiles.store
    database = store.directory.parent / "quests.sqlite3"
    if not database.exists():
        return
    state, action = _QUEST[path]
    query = "SELECT stage_id, token FROM local_quest_sessions WHERE profile=? AND state=?"
    values = [player, state]
    if state in ("cleared", "failed"):
        query += " AND token=?"
        values.append(parameters.get("session_data"))
    try:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            row = db.execute(query + " ORDER BY rowid DESC LIMIT 1", values).fetchone()
        if row:
            stage = profiles.activity_stages.get(row[0], "Stage")
            activity(store, player, action, f"{stage} #{row[0]}", receipt=row[1])
    except sqlite3.Error:
        _LOG.warning("Quest activity could not be recorded.", exc_info=True)


_ACTIONS = {
    "SetMissionGetRewardFlg": "Mission reward", "BoxToHand": "Gift collected",
    "BoxToHandAll": "Gifts collected", "BoxDelete": "Gift deleted",
    "BuyHealing": "Energy restored", "BuyUnitSlot": "Storage expanded",
    "BuyFriendSlot": "Friend slots expanded", "BuyGachaFriend": "Friend Gacha",
    "BuyGachaRare": "Ticket exchange", "CreateCard": "Photo card created",
    "CreateCardOneChance": "One Chance photo", "CardAddParam": "Card enhanced",
    "CardAddSkill": "Card skill changed", "CardSell": "Cards sold",
    "PresentCharaCommu": "Character gift", "SetPreciousTime": "Precious Time",
    "SetCharaCommuCostume": "Outfit changed", "SetCharaCommuBackground": "Background changed",
    "SetContest": "Contest joined", "SetContestCard": "Photo entered",
    "ResetContestCard": "Photo withdrawn", "VoteContest": "Contest vote",
    "FriendSend": "Friend request sent", "FriendAnswer": "Friend request answered",
    "FriendCancel": "Friend removed", "FriendRequestCancel": "Friend request withdrawn",
    "FriendSetMessage": "Friend status updated",
}
_CURRENCY = {1: "Coins", 2: "Friend Points", 3: "Paid Gems", 4: "Free Gems", 5: "Gems", 7001: "Tickets", 7002: "SSR tickets"}
_DRAW = {"pending_item_purchase": "Item purchase", "pending_custom_draw": "Custom Gacha",
         "pending_costume_draw": "SSR Gacha"}


def friend_activity(store, player, path):
    label = _ACTIONS.get(path.removeprefix("/api/Member"))
    if label:
        activity(store, player, label)


@contextmanager
def inventory_edit(profiles, player, path, parameters):
    """Capture before/after data under the same lock as the game mutation."""
    from local_profile import common_balances

    route = path.removeprefix("/api/Member")
    label = _ACTIONS.get(route)
    with profiles.store.edit_inventory(player, guest_slot=profiles.guest_slot) as account:
        if label:
            before = common_balances(profiles.starter_replies, account)
            pending_custom = account.get("pending_custom_draw")
            if route.startswith("Box"):
                unclaimed = _pending(account)
        if route == "SetPreciousTime":
            character = str(parameters.get("character_id"))
            previous = account.get("character_selections", {}).get(character, {}).get("precious_id")
        yield account
    if route == "SetPreciousTime" and getattr(profiles, "precious", None):
        scene = profiles.precious._scenes.get(parameters.get("precious_id"))
        current = account.get("character_selections", {}).get(character, {}).get("precious_id")
        if scene and previous != current and current == parameters["precious_id"]:
            from club_community import native_reward
            native_reward(profiles, player, [(3, scene["reward_pose_id"])])
    if route == "QuestStart":
        quest_activity(profiles, player, path, parameters)
    if not label:
        return
    after = common_balances(profiles.starter_replies, account)
    changes = {key: value - before.get(key, 0) for key, value in after.items()
               if key != 5 and value != before.get(key, 0)}
    custom = account.get("pending_custom_draw")
    if route.startswith("Buy") and not changes and pending_custom == custom:
        return  # replaying an already-paid receipt
    parts = []
    if route.startswith("Box"):
        count = unclaimed - _pending(account)
        if count <= 0:
            return
        parts.append("1 gift" if count == 1 else f"{count} gifts")
    for field, title in (("shop_id", "Offer"), ("season_id", "Season"), ("character_id", "Character"),
                         ("u_id", "Card"), ("mission_id", "Mission")):
        if type(value := parameters.get(field)) is int and 0 < value < 1 << 64:
            parts.append(f"{title} #{value}")
    if route == "BuyGachaRare":
        for field, title in _DRAW.items():
            draw = account.get(field, {})
            if draw.get("shop_id") == parameters.get("shop_id"):
                label = title
                if draw.get("title"):
                    parts.insert(0, draw["title"])
                if draw.get("cost"):
                    currency = _CURRENCY.get(draw["currency"], f"Item #{draw['currency']}")
                    parts.append(f"Cost {draw['cost']} {currency}")
                if draw.get("units"):
                    from club_community import native_reward
                    native_reward(profiles, player, [(u["category"],u["master_id"]) for u in draw["units"]])
                    parts.append("Draws " + ", ".join(f"#{unit['master_id']}" for unit in draw["units"][:10]))
                break
    for key, change in sorted(changes.items()):
        item = _CURRENCY.get(key, profiles.activity_items.get(key, f"Item #{key}"))
        parts.append(f"{item} {change:+d}")
    activity(profiles.store, player, label, " · ".join(parts))


def _pending(account):
    return int("local_welcome_gift" not in account) + sum(
        "state" not in row for row in account.get("local_presents", {}).values()
    )
