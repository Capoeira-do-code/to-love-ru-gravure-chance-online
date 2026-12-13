"""Evaluate local card enhancements using the pinned donor's growth data."""

from collections import Counter
from collections.abc import Mapping
from random import randrange
from uuid import uuid4

from local_costume_inventory import earned_costume_template, owns_base_item
from local_card_creation import CARD_GROWTH, all_profile_cards
from revival_catalog import RevivalCatalogError, RevivalDex
from revival_profile_data import _read_fixtures


CARD_ADD_PARAM = "/api/MemberCardAddParam"
CARD_ADD_SKILL = "/api/MemberCardAddSkill"
PENDING_CARD_SKILL_SLOT = "pending_card_skill_slot"
COSTUME_MATERIAL = 1
CARD_MATERIAL = 7
EGG_MATERIAL = 8
COIN_ITEM_ID = 1
COINS_PER_MATERIAL_LEVEL = 100
SLOT_COUNT = 10
PLUS_FIELDS = ("plus_hp", "plus_attack", "plus_recovery")
GROWTH_FIELDS = ("level", "experience", "skill_level", *PLUS_FIELDS)
_SKILL_SLOT_FIELDS = ("u_id", "slot_idx", "add_kind", "add_uid")


class EnhancementRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _selection(parameters: Mapping[str, object]) -> tuple[int, int, list[int]]:
    target = parameters.get("u_id")
    kind = parameters.get("add_kind")
    if type(target) is not int or target <= 0:
        raise EnhancementRequestError("invalid_enhancement_target")
    if type(kind) is not int or kind not in (COSTUME_MATERIAL, CARD_MATERIAL, EGG_MATERIAL):
        raise EnhancementRequestError("unsupported_enhancement_material_kind")
    if any(key.startswith("add_uid") and key not in _MATERIAL_SLOTS for key in parameters):
        raise EnhancementRequestError("invalid_enhancement_slot")

    materials = []
    empty_slot = False
    for slot in _MATERIAL_SLOTS:
        value = parameters.get(slot, 0)
        if type(value) is not int or value < 0 or (empty_slot and value):
            raise EnhancementRequestError("invalid_enhancement_slot")
        if value == 0:
            empty_slot = True
        else:
            materials.append(value)
    if not materials or (kind != EGG_MATERIAL and len(materials) != len(set(materials))):
        raise EnhancementRequestError("invalid_enhancement_materials")
    return target, kind, materials


_MATERIAL_SLOTS = tuple(f"add_uid{index}" for index in range(SLOT_COUNT))


def owned_cards(starter_cards: list[dict], account: dict) -> list[dict]:
    consumed = set(account.get("consumed_cards", ()))
    return [card for card in all_profile_cards(starter_cards, account) if card["u_id"] not in consumed]


def _growth_reply(card: dict) -> dict[str, int]:
    return {"lv": card["level"], "skill_lv": card["skill_level"], **{
        field: card[field] for field in ("experience", *PLUS_FIELDS)
    }}


def _weighted_index(weights: list[int]) -> int:
    total = sum(weights)
    if not 0 < total < 2**31 or any(weight < 0 for weight in weights):
        raise EnhancementRequestError("invalid_skill_slot_weights")
    ticket = randrange(total)
    for index, weight in enumerate(weights):
        if ticket < weight:
            return index
        ticket -= weight
    raise RuntimeError("Skill slot draw fell outside the verified pool.")


class CardEnhancement:
    def __init__(self, fixture: dict):
        self._costumes = {int(key): row for key, row in fixture["enhance_costumes"].items()}
        self._eggs = {int(key): row for key, row in fixture["enhance_eggs"].items()}
        self._thresholds = {int(key): rows for key, rows in fixture["enhance_thresholds"].items()}
        self._owned_costumes = {
            int(key.removeprefix("1:")): value for key, value in fixture["owned"].items()
            if key.startswith("1:")
        }
        self._extension_items = {int(key): weights for key, weights in fixture["extension_items"].items()}
        self._extension_pools = {int(key): pools for key, pools in fixture["extension_pools"].items()}

    def _level_cap(self, card: dict, costume: dict) -> int:
        evolution = card["evolution"]
        if not 0 <= evolution <= min(3, costume["max_evo_level"]):
            raise EnhancementRequestError("invalid_card_evolution")
        return costume["max_level"] + sum(
            costume[f"max_level_{step}"] for step in range(1, evolution + 1)
        )

    def growth_limits(self, card: dict) -> tuple[int, int]:
        costume = self._costumes[card["costume_id"]]
        return self._level_cap(card, costume), costume["max_skill_level"]

    def minimum_experience(self, card: dict, level: int) -> int:
        costume = self._costumes[card["costume_id"]]
        if type(level) is not int or not 1 <= level <= self._level_cap(card, costume):
            raise EnhancementRequestError("invalid_card_level")
        return self._thresholds[costume["rarity"]][level - 1][1]

    def effective_level(self, card: dict) -> int:
        costume = self._costumes[card["costume_id"]]
        return self._level_for(costume["rarity"], self._level_cap(card, costume), card["experience"])

    def _material_costume(self, account: dict, instance: int) -> int | None:
        template = self._owned_costumes.get(instance)
        if template is None:
            return earned_costume_template(account, instance)
        return template if owns_base_item(account, COSTUME_MATERIAL, template) else None

    def apply(
        self, account: dict, starter_cards: list[dict], balances: dict[int, int],
        parameters: Mapping[str, object],
    ) -> dict:
        target_id, kind, materials = _selection(parameters)
        # A spent card or costume instance cannot participate in another enhancement.
        # Egg IDs denote item types and can legitimately recur in later requests.
        receipt_id = ":".join(str(value) for value in (target_id, kind, *materials))
        receipts = account.get("card_enhancement_receipts", {})
        if kind != EGG_MATERIAL and receipt_id in receipts:
            return receipts[receipt_id]

        cards = {card["u_id"]: card for card in owned_cards(starter_cards, account)}
        target = cards.get(target_id)
        if target is None:
            raise EnhancementRequestError("unknown_enhancement_target")
        target_costume = self._costumes[target["costume_id"]]
        consumed_costumes = {str(instance) for instance in account.get("consumed_costumes", ())}
        disabled_costumes = set(account.get("gravure_disabled", ()))
        egg_counts = Counter(materials) if kind == EGG_MATERIAL else {}
        if any(item not in self._eggs or balances.get(item, 0) < count for item, count in egg_counts.items()):
            raise EnhancementRequestError("insufficient_enhancement_materials")

        experience = 0
        skill_rates = []
        plus_fields = {field: target[field] for field in PLUS_FIELDS}
        wrong_attribute_skill_egg = False
        for material_id in materials:
            material_level = 1
            if kind == CARD_MATERIAL:
                material_card = cards.get(material_id)
                if material_card is None or material_id == target_id:
                    raise EnhancementRequestError("invalid_enhancement_card")
                if material_id == account.get("leader_card_id") or material_card.get("favorite"):
                    raise EnhancementRequestError("protected_enhancement_card")
                material = self._costumes[material_card["costume_id"]]
                material_level = self.effective_level(material_card)
                for field in PLUS_FIELDS:
                    plus_fields[field] = min(99, plus_fields[field] + material_card[field])
            elif kind == COSTUME_MATERIAL:
                costume_id = self._material_costume(account, material_id)
                if costume_id not in self._costumes or str(material_id) in consumed_costumes:
                    raise EnhancementRequestError("unknown_enhancement_costume")
                if f"1:{costume_id}" in disabled_costumes:
                    raise EnhancementRequestError("unavailable_enhancement_costume")
                material = self._costumes[costume_id]
            else:
                material = self._eggs[material_id]

            gain = material["material_exp"] * material_level
            same_attribute = target_costume["attr_1"] == material["attr_1"]
            experience += gain * 120 // 100 if same_attribute and target_costume["attr_1"] > 0 else gain
            if kind == EGG_MATERIAL:
                rate = material["skill_up_rate"]
                if rate and not same_attribute:
                    wrong_attribute_skill_egg = True
                    rate = 0
            else:
                rate = 40 if target_costume["skill"] == material["skill"] else 0
            if rate and target_costume["skill"] > 0 and target["skill_level"] < target_costume["max_skill_level"]:
                skill_rates.append(rate)

        old = _growth_reply(target)
        if wrong_attribute_skill_egg and not experience and not skill_rates:
            return {"data": {"data": {"old": old, "new": old, "success": 0}}}

        rarity = target_costume["rarity"]
        cap = self._level_cap(target, target_costume)
        max_experience = self._thresholds[rarity][cap - 1][1]
        new_experience = max(target["experience"], min(target["experience"] + experience, max_experience))
        new_skill = target["skill_level"]
        for rate in skill_rates:
            if new_skill < target_costume["max_skill_level"] and randrange(100) < rate:
                new_skill += 1
        target.update(
            level=self._level_for(rarity, cap, new_experience),
            experience=new_experience,
            skill_level=new_skill,
            **plus_fields,
        )
        new = _growth_reply(target)
        if old == new and not skill_rates:
            raise EnhancementRequestError("enhancement_grants_no_growth")
        # The original preview charges per selected material at the card's old level.
        coin_cost = COINS_PER_MATERIAL_LEVEL * len(materials) * old["lv"]
        coins = balances.get(COIN_ITEM_ID, 0)
        if coins < coin_cost:
            raise EnhancementRequestError("insufficient_enhancement_coins")

        reply = {"data": {"data": {"old": old, "new": new, "success": 0}}}
        account.setdefault(CARD_GROWTH, {}).setdefault(str(target_id), {}).update(
            (field, target[field]) for field in GROWTH_FIELDS
        )
        items = account.setdefault("items", {})
        items[str(COIN_ITEM_ID)] = coins - coin_cost
        if kind == EGG_MATERIAL:
            items.update({
                str(item): balances[item] - count for item, count in egg_counts.items()
            })
        elif kind == CARD_MATERIAL:
            account.setdefault("consumed_cards", []).extend(materials)
        else:
            account.setdefault("consumed_costumes", []).extend(materials)
        if kind != EGG_MATERIAL:
            account.setdefault("card_enhancement_receipts", {})[receipt_id] = reply
        return reply

    def change_skill_slot(
        self, account: dict, starter_cards: list[dict], balances: Mapping[int, int],
        parameters: Mapping[str, object],
    ) -> dict:
        if set(parameters) != set(_SKILL_SLOT_FIELDS):
            raise EnhancementRequestError("invalid_skill_slot_fields")
        selection = [parameters[field] for field in _SKILL_SLOT_FIELDS]
        if any(type(value) is not int for value in selection):
            raise EnhancementRequestError("invalid_skill_slot_selection")
        target_id, slot, kind, material_id = selection
        if not (0 < target_id < 2**64 and 0 < material_id < 2**64 and 0 <= slot < SLOT_COUNT):
            raise EnhancementRequestError("invalid_skill_slot_selection")
        if kind not in (COSTUME_MATERIAL, CARD_MATERIAL, EGG_MATERIAL):
            raise EnhancementRequestError("unsupported_skill_slot_material_kind")

        pending = account.get(PENDING_CARD_SKILL_SLOT)
        if pending is not None:
            if pending["selection"] != selection:
                raise EnhancementRequestError("skill_slot_refresh_required")
            return {"data": {"ex_skill": pending["ex_skill"]}}

        cards = {card["u_id"]: card for card in owned_cards(starter_cards, account)}
        target = cards.get(target_id)
        if target is None or target["costume_id"] not in self._costumes:
            raise EnhancementRequestError("unknown_skill_slot_target")
        target_costume = self._costumes[target["costume_id"]]
        evolution = target["evolution"]
        if not 0 <= evolution <= min(3, target_costume["max_evo_level"]):
            raise EnhancementRequestError("invalid_card_evolution")
        open_slots = target_costume["slot_num"] + sum(
            target_costume[f"evo{step}_slot_num"] for step in range(1, evolution + 1)
        )
        if not slot < open_slots <= SLOT_COUNT:
            raise EnhancementRequestError("locked_skill_slot")

        pool_costume = target["costume_id"]
        tier = 0
        if kind == EGG_MATERIAL:
            weights = self._extension_items.get(material_id)
            balance = balances.get(material_id, 0)
            if weights is None or balance <= 0:
                raise EnhancementRequestError("unavailable_skill_slot_orb")
            tier = _weighted_index(weights)
        elif kind == CARD_MATERIAL:
            material_card = cards.get(material_id)
            if material_card is None or material_id == target_id:
                raise EnhancementRequestError("invalid_skill_slot_card")
            if (material_id == account.get("leader_card_id") or material_card.get("favorite")
                    or any(entry["u_id"] == material_id for entry in account.get("photo_practice_entries", {}).values())):
                raise EnhancementRequestError("protected_skill_slot_card")
            pool_costume = material_card["costume_id"]
        else:
            pool_costume = self._material_costume(account, material_id)
            if (pool_costume is None or str(material_id) in {str(item) for item in account.get("consumed_costumes", ())}
                    or f"1:{pool_costume}" in account.get("gravure_disabled", ())):
                raise EnhancementRequestError("unavailable_skill_slot_costume")

        pools = self._extension_pools.get(pool_costume)
        if pools is None:
            raise EnhancementRequestError("unknown_skill_slot_pool")
        pool = pools[tier]
        field = f"ex_skill_{slot:02d}"
        skill = pool[_weighted_index([weight for _, weight in pool])][0] or target[field]
        # An older inventory read must never acknowledge a later identical draw.
        receipt = {"receipt_id": uuid4().hex, "selection": selection, "ex_skill": skill, "card_read": False}
        account.setdefault(CARD_GROWTH, {}).setdefault(str(target_id), {})[field] = skill
        if kind == EGG_MATERIAL:
            account.setdefault("items", {})[str(material_id)] = balance - 1
        elif kind == CARD_MATERIAL:
            account.setdefault("consumed_cards", []).append(material_id)
        else:
            account.setdefault("consumed_costumes", []).append(material_id)
        account[PENDING_CARD_SKILL_SLOT] = receipt
        return {"data": {"ex_skill": skill}}

    def _level_for(self, rarity: int, cap: int, experience: int) -> int:
        return max(level for level, threshold in self._thresholds[rarity][:cap] if threshold <= experience)


def load_card_enhancement(dex: RevivalDex) -> CardEnhancement:
    """Load enhancement rules and ownership IDs from the verified donor DEX."""
    fixture = _read_fixtures(dex, "EmbeddedCardFixtures")
    try:
        return CardEnhancement(fixture)
    except (KeyError, AttributeError, TypeError, ValueError):
        raise RevivalCatalogError("Invalid embedded card enhancement data.") from None
