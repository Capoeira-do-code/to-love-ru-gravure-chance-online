"""Save new photos, retakes, and Pro Shots using normal Gravure metadata."""

import hashlib
import math
import time
from collections.abc import Mapping
from uuid import uuid4

import msgpack

from local_card_evolution import PRO_SHOT, CardEvolution
from local_costume_inventory import earned_costume_template, owns_base_item, progressive_inventory
from local_quest import OneChanceOffer
from revival_catalog import RevivalCatalogError, RevivalDex
from revival_profile_data import _read_fixtures


CARD_CREATE = "/api/MemberCreateCard"
CHECK_ONE_CHANCE = "/api/MemberCheckOnechanceshotRecord"
CREATE_ONE_CHANCE = "/api/MemberCreateCardOneChance"
ONE_CHANCE_ROUTES = frozenset({CHECK_ONE_CHANCE, CREATE_ONE_CHANCE})
ONE_CHANCE_RECEIPTS = "one_chance_receipts"
CREATED_CARDS = "created_cards"
CARD_PHOTO_OVERRIDES = "card_photo_overrides"
CARD_GROWTH = "card_growth"
PENDING_RETAKE = "pending_retake"

_EVOLUTION_RECEIPTS = "card_evolution_receipts"
_PHOTO_COSTUME_RECEIPTS = "photo_costume_receipts"
_UINT32_MAX = (1 << 32) - 1
_MEMORY_RETAKE = 2
_RETAKE_FILMS = {_MEMORY_RETAKE: 8001, 4: 8002}
_EQUIPMENT_KINDS = {"costume_id": 1, "pose_id": 3, "background_id": 5, "accessory_id": 6}
_TEMPLATE_FIELDS = (*_EQUIPMENT_KINDS, "expression_id")
_SHOT_INTEGERS = (
    *_TEMPLATE_FIELDS, "angle_bonus_flg", "situation_bonus_00", "situation_bonus_01",
    "situation_bonus_02", "mepati_trig",
)
_SHOT_COORDINATES = (
    "pose_play_time", "pose_play_pos_x", "pose_play_pos_y", "pose_play_pos_z", "pose_play_rot_y",
    "face_target_x", "face_target_y", "face_target_z",
    "eye_target_x", "eye_target_y", "eye_target_z",
    "camera_pos_x", "camera_pos_y", "camera_pos_z",
    "camera_target_x", "camera_target_y", "camera_target_z", "mepati_anim",
)
_GROWTH_FIELDS = ("level", "experience", "evolution", "skill_level")
_ZERO_FIELDS = ("plus_hp", "plus_attack", "plus_recovery", *(f"ex_skill_{i:02d}" for i in range(10)))


class CardCreationError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _check_equipment(account: dict, field: str, template: int, *, earned: bool = False) -> None:
    kind = _EQUIPMENT_KINDS[field]
    if (f"{kind}:{template}" in account.get("gravure_disabled", ())
            or (template and not earned and not owns_base_item(account, kind, template))):
        raise CardCreationError(f"unavailable_{field}")


def _photo_integer(parameters: Mapping[str, object], field: str) -> int:
    value = parameters.get(field, 0)
    if type(value) is float:
        if not value.is_integer():
            raise CardCreationError(f"invalid_{field}")
        value = int(value)
    if type(value) is not int:
        raise CardCreationError(f"invalid_{field}")
    if not 0 <= value <= _UINT32_MAX:
        raise CardCreationError("photo_integer_outside_uint32_range")
    return value


def _photo_coordinate(parameters: Mapping[str, object], field: str) -> float:
    value = parameters.get(field, 0)
    if type(value) not in (int, float):
        raise CardCreationError(f"invalid_{field}")
    try:
        coordinate = float(value)
    except OverflowError:
        raise CardCreationError("photo_coordinates_must_be_finite") from None
    if not math.isfinite(coordinate):
        raise CardCreationError("photo_coordinates_must_be_finite")
    return coordinate


def shot_signature(card):
    """Stable through levelling, invalidated on a retake or a different saved scene."""
    fields = ("u_id", "picture_create_time", "picture_update_time", *_SHOT_INTEGERS, *_SHOT_COORDINATES)
    return hashlib.sha256(msgpack.packb([card.get(field) for field in fields])).digest()


def all_profile_cards(starter_cards: list[dict], account: Mapping[str, object]) -> list[dict]:
    """Return distinct copies of current card records before consumption filtering."""
    # The seven donor photos are examples, not cards made by this player.
    initial = () if progressive_inventory(account) else starter_cards
    cards = [*initial, *account.get(CREATED_CARDS, ())]
    photos = account.get(CARD_PHOTO_OVERRIDES, {})
    growth = account.get(CARD_GROWTH, {})
    return [
        {**card, **photos.get(str(card["u_id"]), {}), **growth.get(str(card["u_id"]), {})}
        for card in cards
    ]


class CardCreation:
    def __init__(self, fixture: dict, *, evolution: CardEvolution | None = None):
        self._evolution = evolution
        self._valid = {field: frozenset(fixture["valid"][field]) for field in _TEMPLATE_FIELDS}
        self._owned = dict(fixture["owned"])
        self._instances = {}
        for alias, template_id in self._owned.items():
            kind, instance_id = alias.split(":")
            self._instances[f"{kind}:{template_id}"] = instance_id
        expected = {
            f"{kind}:{template_id}"
            for field, kind in _EQUIPMENT_KINDS.items()
            for template_id in self._valid[field] if template_id != 0
        }
        if self._instances.keys() != expected or len(self._instances) != len(self._owned):
            raise ValueError("Expected one starting inventory instance per photo template.")
        self._growth = {
            int(costume_id): {field: values[field] for field in _GROWTH_FIELDS}
            for costume_id, values in fixture["growth"].items()
        }
        if self._growth.keys() != self._valid["costume_id"]:
            raise ValueError("Missing initial card growth data.")

    def _photo(
        self, parameters: Mapping[str, object], previous_scene: Mapping[str, object] | None = None,
        *, one_chance: bool = False,
    ) -> dict:
        photo = {field: _photo_integer(parameters, field) for field in _SHOT_INTEGERS}
        photo.update({field: _photo_coordinate(parameters, field) for field in _SHOT_COORDINATES})
        for field, kind in _EQUIPMENT_KINDS.items():
            if not one_chance or field == "accessory_id":
                photo[field] = self._owned.get(f"{kind}:{photo[field]}", photo[field])
            if previous_scene is not None and photo[field] == 0:
                photo[field] = previous_scene[field]
        for field in _TEMPLATE_FIELDS:
            if photo[field] not in self._valid[field]:
                raise CardCreationError(f"unknown_{field}")
        return photo

    @staticmethod
    def _target_card(account: dict, starter_cards: list[dict], parameters: Mapping[str, object]) -> dict:
        card_id = _photo_integer(parameters, "card_id")
        card = next((row for row in all_profile_cards(starter_cards, account) if row["u_id"] == card_id), None)
        if card is None or card_id in account.get("consumed_cards", ()):
            raise CardCreationError("unknown_card_id")
        return card

    def _retake(
        self, account: dict, starter_cards: list[dict], parameters: Mapping[str, object], shoot_kind: int,
        balances: Mapping[int, int] | None, timestamp: int | None,
    ) -> dict:
        card = self._target_card(account, starter_cards, parameters)
        card_id = str(card["u_id"])
        if card.get("lock_reshot_flg"):
            raise CardCreationError("card_retake_locked")

        memory_film = shoot_kind == _MEMORY_RETAKE
        photo = self._photo(parameters, card if memory_film else None)
        if photo["costume_id"] != card["costume_id"]:
            raise CardCreationError("retake_cannot_change_costume")
        film = _RETAKE_FILMS[shoot_kind]
        pending = account.get(PENDING_RETAKE)
        if pending is not None:
            if pending["card_id"] == card_id and pending["film"] == film and pending["photo"] == photo:
                return {"data": {}}
            raise CardCreationError("refresh_retake_inventory")

        for field in _EQUIPMENT_KINDS:
            if photo[field] == card[field]:
                continue
            if memory_film:
                raise CardCreationError("memory_film_requires_same_scene")
            _check_equipment(account, field, photo[field])

        balance = 0 if balances is None else balances.get(film, 0)
        if type(balance) is not int or balance <= 0:
            raise CardCreationError("insufficient_retake_film")

        stored_photo = dict(
            photo,
            picture_update_time=int(time.time()) if timestamp is None else timestamp,
            update_picture=False,
        )
        account.update({
            CARD_PHOTO_OVERRIDES: {**account.get(CARD_PHOTO_OVERRIDES, {}), card_id: stored_photo},
            "items": {**account.get("items", {}), str(film): balance - 1},
            PENDING_RETAKE: {"id": uuid4().hex, "card_id": card_id, "film": film, "photo": photo, "card_read": False},
        })
        return {"data": {}}

    def _pro_shot(
        self, account: dict, starter_cards: list[dict], parameters: Mapping[str, object],
        balances: Mapping[int, int], timestamp: int | None,
    ) -> dict:
        card = self._target_card(account, starter_cards, parameters)
        card_id = str(card["u_id"])
        photo = self._photo(parameters, card)
        if any(photo[field] != card[field] for field in _EQUIPMENT_KINDS):
            raise CardCreationError("pro_shot_requires_same_scene")

        receipts = account.get(_EVOLUTION_RECEIPTS, {})
        receipt = receipts.get(card_id)
        post_state = {field: card[field] for field in ("evolution", "experience", "picture_update_time")}
        # A second evolution requires reaching the higher XP cap first. An
        # identical request for the just-saved photo acknowledges the first one.
        if receipt == post_state and all(card[field] == value for field, value in photo.items()):
            return {"data": {}}

        next_evolution, remaining_items = self._evolution.plan(card, balances)
        photo.update(picture_update_time=int(time.time()) if timestamp is None else timestamp, update_picture=False)
        post_state.update(evolution=next_evolution, picture_update_time=photo["picture_update_time"])
        growth = account.get(CARD_GROWTH, {})
        account.update({
            CARD_PHOTO_OVERRIDES: {**account.get(CARD_PHOTO_OVERRIDES, {}), card_id: photo},
            CARD_GROWTH: {**growth, card_id: {**growth.get(card_id, {}), "evolution": next_evolution}},
            _EVOLUTION_RECEIPTS: {**receipts, card_id: post_state},
        })
        if remaining_items:
            account.setdefault("items", {}).update((str(item_id), count) for item_id, count in remaining_items.items())
        return {"data": {}}

    def create(
        self, account: dict, starter_cards: list[dict], parameters: Mapping[str, object],
        *, balances: Mapping[int, int] | None = None, timestamp: int | None = None,
        max_cards: int | None = None,
    ) -> dict:
        """Apply a photo request to the caller's locked draft and item balances."""
        shoot_kind = _photo_integer(parameters, "shoot_kind")
        if shoot_kind in _RETAKE_FILMS:
            return self._retake(account, starter_cards, parameters, shoot_kind, balances, timestamp)
        if shoot_kind == PRO_SHOT and self._evolution is not None:
            return self._pro_shot(account, starter_cards, parameters, balances or {}, timestamp)
        if shoot_kind != 1:
            raise CardCreationError("unsupported_shoot_kind")

        selected_id = _photo_integer(parameters, "costume_id")
        earned_template = earned_costume_template(account, selected_id)
        photo = self._photo({**parameters, "costume_id": earned_template} if earned_template is not None else parameters)

        created_cards = account.get(CREATED_CARDS, ())
        consumed_costumes = account.get("consumed_costumes", ())
        costume_instance = str(selected_id) if earned_template is not None else self._instances[f"1:{photo['costume_id']}"]
        receipts = account.get(_PHOTO_COSTUME_RECEIPTS, {})
        if costume_instance in {str(item_id) for item_id in consumed_costumes}:
            receipt = receipts.get(costume_instance)
            if receipt is not None and receipt["photo"] == photo:
                return {"data": {}}
            if receipt is None and earned_template is None:
                # A recorded photo for another instance is never a legacy retry.
                recorded = {entry["card_id"] for entry in receipts.values()}
                if any(
                    card["u_id"] not in recorded and not card.get("lock_reshot_flg")
                    and all(card.get(key) == value for key, value in photo.items())
                    for card in created_cards
                ):
                    return {"data": {}}
            raise CardCreationError("unavailable_costume_id")

        for field in _EQUIPMENT_KINDS:
            _check_equipment(account, field, photo[field],
                             earned=field == "costume_id" and earned_template is not None)

        card = self._new_card(account, starter_cards, photo, max_cards, timestamp=timestamp)
        account.update({
            CREATED_CARDS: [*created_cards, card],
            "consumed_costumes": [*consumed_costumes, int(costume_instance)],
            _PHOTO_COSTUME_RECEIPTS: {**receipts, costume_instance: {"photo": photo, "card_id": card["u_id"]}},
        })
        return {"data": {}}

    def one_chance(
        self, path: str, account: dict, starter_cards: list[dict], parameters: Mapping[str, object],
        offer: OneChanceOffer | None, *, max_cards: int | None,
    ) -> dict:
        """Accept or decline the latest eligible cleared quest's one-time photo."""
        receipts = account.get(ONE_CHANCE_RECEIPTS, {})
        if path == CHECK_ONE_CHANCE:
            if parameters:
                raise CardCreationError("unexpected_one_chance_check_fields")
            if offer is not None and offer.token not in receipts:
                account[ONE_CHANCE_RECEIPTS] = {**receipts, offer.token: {"card_id": 0}}
            return {"data": {}}

        if set(parameters) != {*_SHOT_INTEGERS, *_SHOT_COORDINATES}:
            raise CardCreationError("invalid_one_chance_photo_fields")
        photo = self._photo(parameters, one_chance=True)
        signature = hashlib.sha256(msgpack.packb(photo, use_bin_type=True)).hexdigest()
        if any(receipt.get("photo") == signature for receipt in receipts.values()):
            # The stock request carries no quest token. Treat an identical
            # earlier photo as a retry even when a later quest is eligible.
            return {"data": {}}
        if offer is None or any(photo[field] != expected for field, expected in offer.scene.items()):
            raise CardCreationError("no_matching_one_chance_offer")
        if offer.token in receipts:
            raise CardCreationError("one_chance_offer_already_settled")
        # The quest supplies the scene, but the player supplies the accessory.
        _check_equipment(account, "accessory_id", photo["accessory_id"])

        card = self._new_card(account, starter_cards, photo, max_cards, retake_locked=True)
        account.update({
            CREATED_CARDS: [*account.get(CREATED_CARDS, ()), card],
            ONE_CHANCE_RECEIPTS: {**receipts, offer.token: {"card_id": card["u_id"], "photo": signature}},
        })
        return {"data": {}}

    def _new_card(
        self, account: dict, starter_cards: list[dict], photo: dict, max_cards: int | None,
        *, timestamp: int | None = None, retake_locked: bool = False,
    ) -> dict:
        existing_ids = {card["u_id"] for card in all_profile_cards(starter_cards, account)}
        consumed_ids = set(account.get("consumed_cards", ()))
        if max_cards is not None and len(existing_ids - consumed_ids) >= max_cards:
            raise CardCreationError("card_storage_full")
        previous_id = max(max(existing_ids, default=0), max(consumed_ids, default=0))
        if previous_id >= _UINT32_MAX:
            raise CardCreationError("no_available_card_id")
        created_at = int(time.time()) if timestamp is None else timestamp
        return {
            **self._growth[photo["costume_id"]],
            **dict.fromkeys(_ZERO_FIELDS, 0),
            **photo,
            "u_id": previous_id + 1,
            "favorite": False,
            "new_card": True,
            "lock_reshot_flg": retake_locked,
            "picture_id": 0,
            "contest_rank": 0,
            "picture_create_time": created_at,
            "picture_update_time": created_at,
            "update_picture": False,
        }


def load_card_creation(dex: RevivalDex) -> CardCreation:
    """Load the pinned donor's photo templates, instance IDs, and growth defaults."""
    fixture = _read_fixtures(dex, "EmbeddedCardFixtures")
    try:
        return CardCreation(fixture, evolution=CardEvolution(fixture))
    except (KeyError, AttributeError, TypeError, ValueError):
        raise RevivalCatalogError("Invalid embedded card creation data.") from None
