"""Player-facing views of the native inventory and server-authorized draws.

Callers authenticate the session and select visible sections before invoking
these functions. They hold ProfileStore.locked() and pass a fresh account.
No raw account, party save, player key or device identifier is returned.
"""

from collections import Counter
from copy import deepcopy
from functools import lru_cache
import math
import re
from time import time

import msgpack

from local_activity import activity
from local_card_creation import _SHOT_COORDINATES as PICTURE_COORDINATES
from local_card_enhancement import owned_cards
from local_costume_gacha import (
    COSTUME_GACHA_OFFER, PENDING_COSTUME_DRAW, buy_costume_draw, costume_gacha_offers,
)
from local_costume_inventory import SSR_DRAW_COSTUMES
from local_custom_gacha import PENDING_CUSTOM_DRAW, is_custom_offer
from local_friend_gacha import (
    PENDING_FRIEND_DRAW, _PRIZES as FRIEND_PRIZES, buy_friend_gacha, friend_gacha_offers,
)
from local_item_icons import stock_icons
from local_item_shop import item_description
from local_present import present_list
from local_profile import CHARACTER_LIST, PROFILE, character_state, common_balances
from local_shop_capacity import STARTING_CAPACITIES, capacity
from local_stamina import stamina_at
from local_ticket_exchange import (
    BUY_TICKET_EXCHANGE, SHOP_LIST, TICKET_EXCHANGE_OFFER_ID, _RED_EGG as TICKET_PRIZE, ticket_exchange_reply,
)
from profile_store import AccountError, QUEST_EXPERIENCE, write_record


OWNER_SECTIONS = frozenset(("wallet", "gifts", "missions", "teams", "history"))
SECTIONS = OWNER_SECTIONS.union(("progress", "characters", "cards", "inventory", "equipment", "gallery"))
_STATES = frozenset(("active", "cleared", "failed", "aborted"))
_TABLES = {-1: 2, 0: 18, 1: 1, 3: 4, 5: 6, 6: 7}
_SCENE_ITEMS = (("outfit", "costume_id", 1), ("pose", "pose_id", 3),
                ("background", "background_id", 5), ("accessory", "accessory_id", 6))
_LABELS = {-1: "Character", 0: "Item", 1: "Outfit", 3: "Pose", 5: "Background", 6: "Accessory"}
_CURRENCIES = {1: "Coins", 2: "Friend Points", 5: "Gems", 7001: "Tickets", 7002: "SSR Tickets"}
_GROUPS = {"shop_group_id0": 1, "shop_group_id1": 2}
_RECEIPTS = "web_gacha_receipts"


def configure_collection(profiles, catalog, apk):
    """Reuse the running server's localized masters and lazily decode its sprites."""
    def rows(table):
        return msgpack.unpackb(catalog.tables[table].payload, raw=False)["data"]["data"]

    profiles.collection_tables = {
        kind: {int(row["id"]): row for row in rows(table)} for kind, table in _TABLES.items()
    }
    # Native expressions reference master table 5. They are scene metadata,
    # outside the public icon and inventory kinds in _TABLES.
    profiles.collection_tables[4] = {int(row["id"]): row for row in rows(5)}
    areas = {r["area_id"]: r["area_name"] for r in rows(24)}
    profiles.collection_stages = {
        r["id"]: {"stage": r["id"], "name": r["stage_name"], "area": areas.get(r["area_id"], ""),
                  "kind": "battle" if r["battle_count"] else "story"} for r in rows(10)
    }
    profiles.collection_missions = {r["id"]: r for r in rows(31)} if 31 in catalog.tables else {}
    profiles.collection_icons = lru_cache(maxsize=1)(lambda: stock_icons(apk, catalog))


def icon(profiles, kind: int, item_id: int) -> bytes | None:
    if type(kind) is not int or type(item_id) is not int or kind not in _TABLES:
        return None
    load = getattr(profiles, "collection_icons", None)
    return load().get((kind, item_id)) if load else None


def _meta(profiles, kind, item):
    return getattr(profiles, "collection_tables", {}).get(kind, {}).get(item, {})


def _name(profiles, kind, item):
    row = _meta(profiles, kind, item)
    label = row.get("cos_name" if kind == 1 else "name")
    if not label and kind == 0:
        label = getattr(profiles, "activity_items", {}).get(item) or _CURRENCIES.get(item)
    return label or f"{_LABELS.get(kind, 'Item')} #{item}"


def _rank(profiles, account):
    if profiles.ranks is not None and QUEST_EXPERIENCE in account:
        return profiles.ranks.at(account[QUEST_EXPERIENCE])
    return None


def level(profiles, account) -> int:
    """In-memory only, for the launcher header and rankings."""
    rank = _rank(profiles, account)
    if rank is not None:
        return rank.level
    return profiles.starter_replies.get(PROFILE, {}).get("data", {}).get("lv", 1)


def experience(profiles, account) -> int:
    if profiles.ranks is not None and QUEST_EXPERIENCE in account:
        return account[QUEST_EXPERIENCE]
    return profiles.starter_replies.get(PROFILE, {}).get("data", {}).get("experience", 0)


def summary(profiles, client: str, account: dict) -> dict:
    base = profiles.starter_replies.get(PROFILE, {}).get("data", {})
    rank = _rank(profiles, account)
    maximum = rank.stamina if rank else base.get("stamina_max", 0)
    energy = (stamina_at(account, maximum, int(time()))[0] if profiles.stamina_max and maximum
              else base.get("stamina", maximum))
    result = {
        "name": account["name"], "level": level(profiles, account),
        "xp": experience(profiles, account),
        "nextXp": rank.next_experience if rank else base.get("experience_next", 0),
        "energy": energy, "maxEnergy": maximum,
        "maxCost": rank.deck_cost if rank else base.get("cost_max", 0),
        "cleared": 0, "totalStages": 0, "wins": 0,
    }
    if profiles.quests is not None:
        result.update(profiles.quests.player_progress(client))
    caps = profiles.live_settings.limits() if profiles.capacity_shop else {}
    for key, name in (("unit_max", "maxCards"), ("costume_max", "maxOutfits"), ("friend_max", "maxFriends")):
        initial = base.get(key, STARTING_CAPACITIES[key])
        result[name] = min(capacity(account, key, initial), caps[key]) if key in caps else initial
    return result


def _wallet(amounts):
    return {"coins": amounts.get(1, 0), "gems": amounts.get(5, 0), "points": amounts.get(2, 0)}


def _item(profiles, kind, item):
    row = _meta(profiles, kind, item)
    return {"id": item, "name": _name(profiles, kind, item), "kind": kind, "rarity": row.get("rarity", 0)}


def _entry(profiles, kind, item):
    row = _meta(profiles, kind, item)
    if kind == 0:
        return {**_item(profiles, kind, item), "description": item_description(item, row)}
    return {**_item(profiles, kind, item),
            "description": (row.get("cos_description" if kind == 1 else "description") or "").strip()}


def _equipment(profiles, record, extras=None):
    item, kind = int(record["item_id"]), int(record["kind"])
    meta = _meta(profiles, kind, item)
    return {
        **_entry(profiles, kind, item), "level": int(record.get("item_level", 0)),
        **({"count": 1 + extras[f"{kind}:{item}"]} if extras and f"{kind}:{item}" in extras else {}),
        "instance": int(record["id"]), "xp": int(record.get("item_exp", 0)),
        "characterId": meta.get("use_chara_id", 0),
    }


def _character(profiles, account, original):
    character = int(original["character_id"])
    row = character_state(profiles, account, original)
    return {
        "id": character, "name": _name(profiles, -1, character),
        "level": row.get("closeness_level", 0), "affinity": row.get("closeness", 0),
        "outfit": row.get("costume_model_id", 0), "background": row.get("background_master_id", 0),
        "precious": row.get("precious_id", 0),
    }


def leader_icon(profiles, account):
    """Same fallback portrait as the Club hero, independent of gallery visibility."""
    leader = account.get("leader_card_id")
    if leader:
        for card in owned_cards(profiles.starter_cards, account):
            if card["u_id"] == leader:
                character = _meta(profiles, 1, card["costume_id"]).get("use_chara_id")
                if character:
                    return f"-1:{character}"
                break
    characters = profiles.starter_replies.get(CHARACTER_LIST, {}).get("data", {}).get("data", ())
    return f"-1:{characters[0]['character_id']}" if characters else None


def _scene(profiles, card):
    # A card stores a 3D scene, not a JPEG. Never send the raw record or use
    # a shared temporary Share image as another card's picture.
    outfit = int(card["costume_id"])
    costume = _meta(profiles, 1, outfit)
    character = int(costume.get("use_chara_id", 0))
    result = {
        "id": int(card["u_id"]), "name": costume.get("card_name") or _name(profiles, 1, outfit),
        "characterId": character, "character": _name(profiles, -1, character),
        "createdAt": int(card.get("picture_create_time", 0)), "hasPhoto": False,
        "expression": int(card.get("expression_id", 0)),
    }
    for field, attr, kind in _SCENE_ITEMS:
        item = int(card.get(attr, 0))
        result[field] = item
        result[field + "Name"] = _name(profiles, kind, item) if item else ""
    return result


def picture_coordinates(card):
    """Keep only finite camera, look and pose values from a native card."""
    return {k: card[k] for k in PICTURE_COORDINATES if type(card.get(k)) in (int, float)
            and abs(card[k]) <= 1e8 and math.isfinite(card[k])}


def scene_equipment(profiles, kind, item):
    """Local renderer asset indices from the same masters as the saved card."""
    meta = _meta(profiles, kind, item)
    if kind == 1:
        return {"model": meta.get("cos_type", 0), "color": meta.get("cos_color", 0)}
    if kind == 3:
        return {"motion": meta.get("motion", 0)}
    if kind == 5:
        return {"model": meta.get("model", 0)}
    if kind == 6:
        return {"model": meta.get("model", 0), "equipPoint": meta.get("equip_point", 0)}
    return {}


def picture_scene(profiles, card):
    """Resolve saved template IDs and render assets without inventing legacy camera settings."""
    ids = {k: int(card.get(k, 0)) for k in (
        "costume_id", "pose_id", "background_id", "accessory_id", "expression_id",
        "picture_create_time", "picture_update_time", "mepati_trig",
    )}
    costume = _meta(profiles, 1, ids["costume_id"])
    accessory = _meta(profiles, 6, ids["accessory_id"])
    return {
        **ids, **picture_coordinates(card),
        "character_id": costume.get("use_chara_id", 0),
        "costume_model": costume.get("cos_type", 0),
        "costume_color": costume.get("cos_color", 0),
        "motion": _meta(profiles, 3, ids["pose_id"]).get("motion", 0),
        "expression_motion": _meta(profiles, 4, ids["expression_id"]).get("motion", 1) - 1,
        "background_model": _meta(profiles, 5, ids["background_id"]).get("model", 0),
        "accessory_model": accessory.get("model", 0),
        "equip_point": accessory.get("equip_point", 0),
    }


def _card(profiles, account, card, scene):
    meta = _meta(profiles, 1, scene["outfit"])
    return {
        **scene,
        "leader": card["u_id"] == account.get("leader_card_id"), "favorite": bool(card.get("favorite")),
        "level": card.get("level", 1), "xp": card.get("experience", 0),
        "skillLevel": card.get("skill_level", 1), "evolution": card.get("evolution", 0),
        "rarity": meta.get("rarity", 0), "maxLevel": meta.get("max_level", 0), "cost": meta.get("cost", 0),
        "plusHp": card.get("plus_hp", 0), "plusAttack": card.get("plus_attack", 0),
        "plusRecovery": card.get("plus_recovery", 0),
        "skillSlots": [card[f"ex_skill_{i:02}"] for i in range(10) if card.get(f"ex_skill_{i:02}")],
    }


def card_scene(profiles, account, uid):
    """Single current take for the authenticated launcher owner, independent of the gallery."""
    saved = next((row for row in owned_cards(profiles.starter_cards, account) if row["u_id"] == uid), None)
    if saved is None:
        raise AccountError("This card is no longer in your collection.")
    card = _card(profiles, account, saved, _scene(profiles, saved))
    card["scene"] = picture_scene(profiles, saved)
    if not card["characterId"] or not card["scene"]["costume_model"]:
        raise AccountError("This card's outfit is unavailable.")
    pieces = []
    for field, _, kind in _SCENE_ITEMS:
        item = card[field]
        if item:
            pieces.append({**_item(profiles, kind, item), **scene_equipment(profiles, kind, item),
                           "characterId": _meta(profiles, kind, item).get("use_chara_id", 0), "count": 1})
    return {"mine": True, "cards": [card], "equipment": pieces,
            "characters": [{"id": card["characterId"], "name": card["character"]}]}


def _reward(profiles, kind, item, quantity):
    kind = 0 if kind == 8 else kind
    return {"id": item, "kind": kind, "name": _name(profiles, kind, item), "quantity": quantity}


def _gifts(profiles, account):
    # Use the same inbox filter and translation as the in-game gift list.
    renderers = tuple(source.gift_subject for source in (profiles.login_bonus, profiles.missions)
                      if source is not None)
    inbox = present_list(account, subject_renderers=renderers)["data"]["data"]
    return [
        {"subject": row["subject"], "createdAt": row["reg_time"],
         **_reward(profiles, row["item_kind"], row["item_id"], row["item_num"])}
        for row in sorted(inbox, key=lambda row: row["reg_time"], reverse=True)
    ]


def _missions(profiles, client, account):
    records = profiles.missions.list(client, account)["data"]["acount_record_mission"]
    result = []
    for row in records:
        goal = profiles.collection_missions.get(row["mission_id"])
        if goal:
            kind, item, quantity = map(int, goal["reward_item"].split(":"))
            result.append({
                "title": goal["title"], "description": goal["description"],
                "progress": row["progress"], "target": int(goal["clear_param"]),
                "claimed": row["get_reward_flg"], "reward": _reward(profiles, kind, item, quantity),
            })
    return result


def _sessions(quests, client):
    # The server stores selected cards in quest starts. It does not own the
    # client's named team presets. Read only this player's latest selections.
    with quests._transaction() as db:
        rows = db.execute(
            "SELECT stage_id,state,substr(parameters,1,1024) FROM local_quest_sessions "
            "WHERE profile=? ORDER BY rowid DESC LIMIT 50", (client,)
        ).fetchall()
    for stage, status, parameters in rows:
        # Parameters are (stage, cards, helper code, support costume). Never
        # project helper details, battle tokens or pre-rolled rewards.
        try:
            request = msgpack.unpackb(parameters, raw=False)
        except (ValueError, TypeError):
            request = None
        # A legacy record can still identify the stage without a formation.
        units = request[1] if isinstance(request, list) and len(request) >= 2 and request[0] == stage else []
        yield stage, status, units


def _recent(profiles, rows, owned):
    history, teams, seen = [], [], set()
    for stage, status, units in rows:
        meta = profiles.collection_stages.get(stage)
        if not meta or status not in _STATES:
            continue
        if len(history) < 20:
            history.append({**meta, "status": status})
        if meta["kind"] != "battle" or len(teams) >= 10 or not isinstance(units, (list, tuple)) or len(units) != 3:
            continue
        cards = tuple(uid if type(uid) is int and uid in owned else None for uid in units)
        if any(cards) and cards not in seen:
            seen.add(cards)
            teams.append({"stage": stage, "name": meta["name"], "area": meta["area"], "cards": list(cards)})
    return history, teams


def collection(profiles, client: str, account: dict, sections=None) -> dict:
    """Only materialize authorized sections, including an explicit empty selection."""
    selected = SECTIONS if sections is None else frozenset(sections)
    if not selected <= SECTIONS:
        raise AccountError("Unknown profile section.")
    result = {}
    if "progress" in selected:
        result["progress"] = summary(profiles, client, account)
    if "characters" in selected:
        rows = profiles.starter_replies.get(CHARACTER_LIST, {}).get("data", {}).get("data", ())
        result["characters"] = [_character(profiles, account, row) for row in rows]
    if "equipment" in selected:
        extras = account.get("trade_gear_extra", {})
        result["equipment"] = [_equipment(profiles, row, extras) for row in profiles.wardrobe.rows(account)]
    if selected & {"wallet", "inventory"}:
        amounts = common_balances(profiles.starter_replies, account)
        if "inventory" in selected:
            result["inventory"] = [
                {**_entry(profiles, 0, item), "count": amount}
                for item, amount in sorted(amounts.items()) if item not in (3, 4, 5)
            ]
        if "wallet" in selected:
            result["wallet"] = _wallet(amounts)
    if "gifts" in selected and getattr(profiles, "welcome_gift", False):
        result["gifts"] = _gifts(profiles, account)
    if "missions" in selected and getattr(profiles, "missions", None) is not None:
        result["missions"] = _missions(profiles, client, account)
    cards = owned_cards(profiles.starter_cards, account) if selected & {"cards", "gallery", "teams"} else []
    if selected & {"history", "teams"}:
        rows = (_sessions(profiles.quests, client) if profiles.quests is not None
                else getattr(profiles, "recent_sessions", None))
        if rows is not None:
            history, teams = _recent(profiles, rows, {card["u_id"] for card in cards})
            if "history" in selected:
                result["history"] = history
            if "teams" in selected:
                result["teams"] = teams
    if selected & {"cards", "gallery"}:
        cards.sort(key=lambda card: (card.get("picture_create_time", 0), card["u_id"]), reverse=True)
        scenes = [_scene(profiles, card) for card in cards]
        if "cards" in selected:
            result["cards"] = [_card(profiles, account, card, scene) for card, scene in zip(cards, scenes)]
        if "gallery" in selected:
            result["gallery"] = scenes
    return result


def shot_keys(profiles, account, ids):
    """Only captured scenes of cards still present in this save may be shown."""
    from local_card_creation import shot_signature
    if not ids:
        return {}
    return {c["u_id"]: shot_signature(c) for c in owned_cards(profiles.starter_cards, account)
            if c["u_id"] in ids}


def photo(profiles, client, account, photo_id, db, *, thumbnail=False, include_private=False):
    signature = shot_keys(profiles, account, {photo_id}).get(photo_id)
    if signature is None:
        return None
    field = "thumb" if thumbnail else "data"
    if include_private:
        private = db.execute(
            f"SELECT {field} FROM card_album WHERE owner=? AND card=? AND scene=?",
            (client, photo_id, signature)
        ).fetchone()
        if private:
            return private[0], "image/jpeg"
    row = db.execute(
        f"SELECT p.{field} FROM card_captures c JOIN game_photos p ON p.id=c.photo AND p.owner=c.owner "
        "WHERE c.owner=? AND c.card=? AND c.scene=?", (client, photo_id, signature)
    ).fetchone()
    return (row[0], "image/jpeg") if row else None


def _prize(profiles, kind, item, quantity=1, weight=1):
    return {**_item(profiles, 0 if kind == 8 else kind, item), "weight": weight, "quantity": quantity}


def _offers(profiles, account):
    options = profiles.live_settings.read()

    def enabled(key):
        return (profiles.shop_policy.allows(key) and options.get("purchases_enabled", True)
                and options.get(key, True))

    if not enabled("purchases_enabled"):
        return
    now = int(time())
    friend = profiles.friend_gacha_locale
    rare = profiles.ticket_exchange_locale
    if friend is not None and enabled("friend_gacha_enabled"):
        single, batch = friend_gacha_offers(_GROUPS, english=friend == "en")
        if single["stime"] <= now < single["etime"]:
            yield single, batch, [_prize(profiles, 8, i) for i in FRIEND_PRIZES], None, "none"
    if rare is not None and enabled("ssr_gacha_enabled"):
        offers = costume_gacha_offers(_GROUPS, english=rare == "en")
        if offers:
            yield offers[0], offers[1], [_prize(profiles, 1, i) for i in SSR_DRAW_COSTUMES], None, "none"
    if rare is not None and enabled("ticket_exchange_enabled"):
        rows = ticket_exchange_reply(SHOP_LIST, _GROUPS, account, balances={}, english=rare == "en")["data"]["data"]
        if rows:
            yield rows[0], None, [_prize(profiles, 8, TICKET_PRIZE)], 1, "total"
    if profiles.custom_gachas is not None:
        custom = profiles.custom_gachas
        available = {offer["sid"]: offer for offer in custom.offers(account, _GROUPS)}
        for draw in custom.current():
            if draw.sid not in available:
                continue
            remaining = draw.usage(account, now)[2] if draw.limit else None
            period = ("day" if draw.period == "day" else "total") if draw.limit else "none"
            pool = [_prize(profiles, p.kind, p.id, p.quantity, p.weight) for p in draw.prizes]
            yield available[draw.sid], available.get(draw.sid + 1), pool, remaining, period


def gachas(profiles, account) -> list[dict]:
    amounts = common_balances(profiles.starter_replies, account)
    outfits = Counter(int(row["item_id"]) for row in profiles.wardrobe.rows(account) if int(row["kind"]) == 1)
    offers = []
    for single, batch, pool, left, period in _offers(profiles, account):
        offer = single["sid"]
        draw_type = ("ssr" if offer == COSTUME_GACHA_OFFER else "ticket" if offer == TICKET_EXCHANGE_OFFER_ID
                     else "custom" if is_custom_offer(offer) else "friend")
        balance = amounts.get(single["pid"], 0)
        limit = batch["max"] if batch else 1
        weight = sum(prize["weight"] for prize in pool)
        for prize in pool:
            kind, item = prize["kind"], prize["id"]
            prize.update(
                description=_entry(profiles, kind, item)["description"],
                owned=(outfits if kind == 1 else amounts).get(item, 0),
                chance=100 * prize["weight"] / weight,
            )
        offers.append({
            "id": offer, "name": single["sbj"], "description": single["dsc"], "type": draw_type,
            "currency": _name(profiles, 0, single["pid"]), "currencyId": single["pid"],
            "cost": single["pnum"], "min": 1, "max": limit, "maxAffordable": min(limit, balance // single["pnum"]),
            "balance": balance, "remaining": left, "period": period, "prizes": pool,
        })
    return offers


def _settle(profiles, draft, offer, quantity):
    active = next((row for row in _offers(profiles, draft) if row[0]["sid"] == offer), None)
    if active is None:
        raise AccountError("This draw is no longer available. Refresh the Gacha page.")
    single, batch, pool, remaining, _ = active
    if quantity > (batch["max"] if batch else 1) or (remaining is not None and quantity > remaining):
        raise AccountError("This draw exceeds the current limit.")
    amounts = common_balances(profiles.starter_replies, draft)
    currency = single["pid"]
    cost = quantity * single["pnum"]
    if amounts.get(currency, 0) < cost:
        raise AccountError("Not enough " + _name(profiles, 0, currency) + ".")
    parameters = {"shop_id": (single if quantity == 1 else batch)["sid"], "num": quantity}
    # Native pending receipts belong to a game request, never to a web click.
    # Preserve them exactly so an outstanding native retry can still replay.
    pending = {}
    for key in (PENDING_FRIEND_DRAW, PENDING_COSTUME_DRAW, PENDING_CUSTOM_DRAW):
        if key in draft:
            pending[key] = draft.pop(key)
    if offer == COSTUME_GACHA_OFFER:
        result = buy_costume_draw(draft, amounts, parameters, wardrobe=profiles.wardrobe,
                                  costume_max=profiles._costume_capacity(draft),
                                  english=profiles.ticket_exchange_locale == "en")
    elif offer == TICKET_EXCHANGE_OFFER_ID:
        result = ticket_exchange_reply(BUY_TICKET_EXCHANGE, parameters, draft, balances=amounts,
                                       english=profiles.ticket_exchange_locale == "en")
    elif is_custom_offer(offer):
        result = profiles.custom_gachas.buy(draft, amounts, parameters, profiles.wardrobe,
                                             profiles._costume_capacity(draft))
    else:
        result = buy_friend_gacha(draft, amounts, parameters)
    for key in (PENDING_FRIEND_DRAW, PENDING_COSTUME_DRAW, PENDING_CUSTOM_DRAW):
        draft.pop(key, None)
    draft.update(pending)
    quantities = {(p["kind"], p["id"]): p["quantity"] for p in pool}
    awards = []
    for unit in result["data"]["unit"]:
        item = unit["master_id"]
        kind = 0 if unit["category"] == 8 else unit["category"]
        awards.append([kind, item, quantities[kind, item], bool(unit["to_box"])])
    return {"offer": offer, "quantity": quantity, "awards": awards, "name": single["sbj"],
            "cost": cost, "currency": currency}


def draw(profiles, client: str, path, account: dict, offer: int, quantity: int, receipt: str) -> dict:
    """Settle once under the same account lock as the game, including overflow gifts."""
    if (type(offer) is not int or type(quantity) is not int or not 1 <= quantity <= 10
            or not isinstance(receipt, str) or not re.fullmatch("[0-9a-f]{32}", receipt)):
        raise AccountError("Invalid draw request.")
    history = account.get(_RECEIPTS, {})
    purchase = history.get(receipt)
    replayed = purchase is not None
    if replayed:
        if purchase["offer"] != offer or purchase["quantity"] != quantity:
            raise AccountError("This receipt belongs to a different draw.")
    else:
        draft = deepcopy(account)
        try:
            purchase = _settle(profiles, draft, offer, quantity)
        except AccountError:
            raise
        except ValueError as exc:
            raise AccountError("Could not complete the draw. Check the current offer and your inventory.") from exc
        draft[_RECEIPTS] = dict(list(history.items())[-255:] + [(receipt, purchase)])
        write_record(path, draft)
        account.clear()
        account.update(draft)
        currency = _name(profiles, 0, purchase["currency"])
        activity(profiles.store, client, "Web Gacha",
                 f"{purchase['name']} × {quantity} · −{purchase['cost']} {currency}",
                 receipt="web-gacha-" + receipt)
    rewards = [
        {**_entry(profiles, kind, item), "quantity": count, "toBox": gift}
        for kind, item, count, gift in purchase["awards"]
    ]
    return {"rewards": rewards, "replayed": replayed, "gachas": gachas(profiles, account),
            "wallet": _wallet(common_balances(profiles.starter_replies, account))}
