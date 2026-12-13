"""Local guest profile responses for the original 1.11.2 test client."""

import base64
import hashlib
import hmac
import re
from collections import Counter
from contextlib import nullcontext
from functools import partial
from datetime import datetime, timezone
from collections.abc import Callable, Mapping
from pathlib import Path
from struct import Struct
from time import time

import msgpack
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from local_activity import activity, friend_activity, inventory_edit, quest_activity
from local_affinity import AFFINITY_GIFT, PENDING_AFFINITY_GIFT, Affinity
from local_card_creation import (
    CARD_CREATE, CARD_GROWTH, CARD_PHOTO_OVERRIDES, CREATED_CARDS, CREATE_ONE_CHANCE, ONE_CHANCE_ROUTES,
    PENDING_RETAKE, CardCreation, all_profile_cards, shot_signature,
)
from local_card_enhancement import (
    CARD_ADD_PARAM, CARD_ADD_SKILL, COIN_ITEM_ID, PENDING_CARD_SKILL_SLOT, CardEnhancement, owned_cards,
)
from local_card_sale import CARD_SELL, PENDING_CARD_SALE, CardSale
from local_costume_inventory import COSTUME_REWARD_RECEIPTS, CostumeInventory, progressive_inventory
from local_friend_gacha import BUY_FRIEND_GACHA, PENDING_FRIEND_DRAW, buy_friend_gacha, friend_gacha_offers
from local_custom_gacha import PENDING_CUSTOM_DRAW, is_custom_offer
from local_costume_gacha import (
    COSTUME_GACHA_OFFER, COSTUME_GACHA_BATCH, PENDING_COSTUME_DRAW, buy_costume_draw, costume_gacha_offers,
)
from local_friends import FRIEND_ROUTES, LocalFriends
from local_game_settings import LiveSettings, ShopPolicy
from local_item_shop import PENDING_ITEM_PURCHASE, LocalItemShop, buy_item, is_item_shop_offer
from local_login_bonus import LocalLoginBonus
from local_missions import MISSION_LIST, MISSION_ROUTES, LocalMissions
from local_photo_contest import (
    CONTEST_ROUTES, PRACTICE_RANKING_ID, PRACTICE_SEASON_ID, TUTORIAL_SEASON_ID,
    RESET_ENTRY, SET_ENTRY, contest_reply, contest_scope, public_season_ids, save_contest_scope, shared_practice_photos,
)
from local_photo_practice import PRACTICE_PUBLIC_ROUTES, LocalPhotoPractice
from local_server_events import scheduled_contest
from local_precious_time import PRECIOUS_TIME_SET, PreciousTime
from local_present import BOX_LIST, BOX_MUTATIONS, mutate_present, present_list, queue_costume_present
from local_quest import QUEST_HELPER, QUEST_ROUTES, QUEST_START, QUEST_SUCCESS, LocalQuests
from local_shop_capacity import (
    CAPACITY_PURCHASES, CARD_CAPACITY, COSTUME_CAPACITY, PENDING_CAPACITY_PURCHASE, STARTING_CAPACITIES,
    capacity, purchase_capacity,
)
from local_stamina import (
    GEM_ITEM_IDS, STAMINA_AMOUNT, STAMINA_ANCHOR, STAMINA_HEAL, debit_stamina, heal_stamina, stamina_at,
)
from local_ticket_exchange import BUY_TICKET_EXCHANGE, SHOP_LIST, TICKET_EXCHANGE_ROUTES, ticket_exchange_reply
from profile_store import (
    AccountError, GUEST_ID, GUIDED_TUTORIAL, MAX_BALANCE, MAX_TRANSFER_ENCODED_BYTES, MAX_TRANSFER_SAVE_BYTES,
    QUEST_EXPERIENCE, ProfileStore, set_gravure_availability, valid_name,
)


REGISTER = "/api/MemberCreate"
CREATE_TRANSFER_CODE = "/api/MemberGetChangeMachineCode"
REDEEM_TRANSFER_CODE = "/api/MemberSetChangeMachineCode"
PROFILE = "/api/MemberGetMyState"
LOGIN = "/api/MemberLogin"
SET_NAME = "/api/MemberSetName"
CHECK_MAINTENANCE = "/api/MemberCheckMaintenance"
CREATE_FIRST_ITEM = "/api/MemberCreateFirstItem"
DEVICE_TOKEN = "/api/MemberSetDeviceToken"
TUTORIAL_STATE = "/api/MemberGetTutorial"
TUTORIAL_READ = "/api/MemberSetTutorial"
COSTUME_RECORD = "/api/MemberGetCostumeRecord"
CHARACTER_LIST = "/api/MemberGetCharacter"
COMMUNICATION_ROUTES = {
    "/api/MemberSetCharaCommuCostume": "costume_model_id",
    "/api/MemberSetCharaCommuBackground": "background_master_id",
}
SET_LEADER = "/api/MemberCardSetLeader"
CARD_LIST = "/api/MemberCardGetList"
GRAVURE_ITEMS = "/api/MemberGetGravureItems"
PROFILE_LISTS = frozenset((
    BOX_LIST,
    CARD_LIST,
    "/api/MemberCheckMissionClear",
    CHARACTER_LIST,
    "/api/MemberGetCommonItem",
    GRAVURE_ITEMS,
    "/api/MemberQuestGetList",
    "/api/MemberFriendGetList",
    "/api/MemberFriendGetRequestList",
))
PROFILE_ACKS = frozenset((
    CHECK_MAINTENANCE, CREATE_FIRST_ITEM, DEVICE_TOKEN,
    "/api/MemberCheckCommonItem", "/api/MemberPresentCheck", TUTORIAL_READ, "/api/MemberResetMission",
))
PROFILE_ROUTES = (
    frozenset((REGISTER, CREATE_TRANSFER_CODE, REDEEM_TRANSFER_CODE, PROFILE, LOGIN, SET_NAME,
               TUTORIAL_STATE, MISSION_LIST, SET_LEADER))
    | PROFILE_ACKS | PROFILE_LISTS
)
CUSTOM_BASE64 = re.compile(rb"[A-Za-z0-9_-]+\.{0,2}")
TRANSFER_SAVE_SLOTS = frozenset((1, 4, 7, 9, 12, 13, 24, 31, 32, 33))
TRANSFER_SLOT_HEADER = Struct("<BI")
INVALID_TRANSFER_CODE = 30002
TRANSFER_DEVICE_CONFLICT = 30003
COMMON_ITEMS = "/api/MemberGetCommonItem"
_QUEST_AWARD_RECEIPTS = "quest_common_award_receipts"
_QUEST_AFFINITY_RECEIPTS = "quest_affinity_receipts"
_QUEST_GEAR_RECEIPTS = "quest_gear_award_receipts"
_QUEST_ACCESSORY_RECEIPTS = "quest_enemy_accessory_receipts"
TUTORIAL_STORY_STAGE = 1100001
TUTORIAL_BATTLE_STAGE = 1100100
MAX_TUTORIAL_COUNT = 7
MAX_TUTORIAL_MARKER = (1 << 32) - 1


class ProfileRequestError(ValueError):
    def __init__(self, reason: str, *, api_error_code: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = api_error_code


def _encode_base64(data: bytes) -> bytes:
    return base64.urlsafe_b64encode(data).replace(b"=", b".")


def _decode_base64(data: bytes) -> bytes:
    if not CUSTOM_BASE64.fullmatch(data):
        raise ValueError("Invalid client Base64")
    return base64.b64decode(data.replace(b".", b"="), altchars=b"-_", validate=True)


def _registration_key(user_id: str) -> bytes:
    raw_id = user_id.encode("ascii")
    key = bytes(raw_id[(8 + 5 * index) % 32] for index in range(32))
    iv = bytes(raw_id[(5 + 7 * index) % 32] for index in range(16))
    return key + iv


def _cipher(key_material: bytes) -> Cipher:
    if len(key_material) != 48:
        raise ValueError("Invalid client key material")
    key = bytes(key_material[(4 + 3 * index) % 32] for index in range(32))
    iv = bytes(key_material[32 + (3 + 3 * index) % 16] for index in range(16))
    return Cipher(algorithms.AES(key), modes.CBC(iv))


def _token(fields: bytes) -> bytes:
    return hashlib.sha256(fields).hexdigest().encode("ascii")


def encode_response(data: dict[str, object], key_material: bytes) -> bytes:
    """Encode the MessagePack envelope for the native client."""
    return encode_messagepack_response(msgpack.packb(data, use_bin_type=False), key_material)


def encode_messagepack_response(payload: bytes, key_material: bytes) -> bytes:
    """Wrap a recovered MessagePack envelope without rewriting its payload."""
    fields = b"data=" + _encode_base64(payload)
    payload = fields + b"&token=" + _token(fields)
    padder = padding.PKCS7(128).padder()
    encryptor = _cipher(key_material).encryptor()
    padded = padder.update(payload) + padder.finalize()
    return _encode_base64(encryptor.update(padded) + encryptor.finalize())


def decode_request(body: bytes, key_material: bytes) -> dict[str, object]:
    """Decode an original client's form body and validate its plaintext token."""
    if not body.startswith(b"data="):
        raise ValueError("Missing client form data")
    decryptor = _cipher(key_material).decryptor()
    unpadder = padding.PKCS7(128).unpadder()
    ciphertext = _decode_base64(body[5:])
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    payload = unpadder.update(padded) + unpadder.finalize()
    if payload.startswith(b"token="):
        fields, token = b"", payload[6:]
    else:
        fields, separator, token = payload.rpartition(b"&token=")
        if not separator:
            raise ValueError("Missing client request token")
    if not hmac.compare_digest(token, _token(fields)):
        raise ValueError("Invalid client request token")

    parameters = {}
    for field in fields.split(b"&") if fields else ():
        raw_name, separator, value = field.partition(b"=")
        name = raw_name.decode("ascii")
        if not name or not separator or name in parameters:
            raise ValueError("Invalid client request field")
        # The native field encoder includes its C-string terminator in the signed form.
        parameters[name] = msgpack.unpackb(_decode_base64(value.removesuffix(b"\x00")), raw=False)
    return parameters


def _profile_parameters(body: bytes, key: bytes) -> dict[str, object]:
    try:
        return decode_request(body, key)
    except (ValueError, msgpack.UnpackException) as error:
        reason = {
            "Missing client form data": "request_form",
            "Invalid padding bytes.": "request_padding",
            "Missing client request token": "request_token_missing",
            "Invalid client request token": "request_token_invalid",
            "Invalid client request field": "request_field",
            "Invalid client Base64": "request_base64",
        }.get(str(error), "request_encoding")
        raise ProfileRequestError(reason) from error


def _validate_transfer_save(data: bytes) -> None:
    # The client restores only these local save slots. Its credentials use a separate slot.
    if not 4 <= len(data) <= MAX_TRANSFER_SAVE_BYTES:
        raise ProfileRequestError("transfer_save_size", api_error_code=INVALID_TRANSFER_CODE)
    count = int.from_bytes(data[:4], "little")
    if not 1 <= count <= len(TRANSFER_SAVE_SLOTS):
        raise ProfileRequestError("transfer_save_count", api_error_code=INVALID_TRANSFER_CODE)
    offset = 4
    seen = set()
    for _ in range(count):
        if offset + TRANSFER_SLOT_HEADER.size > len(data):
            raise ProfileRequestError("transfer_save_header", api_error_code=INVALID_TRANSFER_CODE)
        slot, size = TRANSFER_SLOT_HEADER.unpack_from(data, offset)
        offset += TRANSFER_SLOT_HEADER.size + size
        if slot not in TRANSFER_SAVE_SLOTS or slot in seen or not size or offset > len(data):
            raise ProfileRequestError("transfer_save_slot", api_error_code=INVALID_TRANSFER_CODE)
        seen.add(slot)
    if offset != len(data):
        raise ProfileRequestError("transfer_save_trailing_data", api_error_code=INVALID_TRANSFER_CODE)


def common_balances(starter_replies: Mapping[str, dict], account: dict) -> dict[int, int]:
    reply = starter_replies.get(COMMON_ITEMS, {"data": {"data": []}})
    amounts = {row["item_id"]: row["item_count"] for row in reply["data"]["data"]}
    amounts.update((int(item_id), amount) for item_id, amount in account.get("items", {}).items())
    if "gems" in account:
        paid, free, total = GEM_ITEM_IDS
        amounts.update({paid: 0, free: account["gems"], total: account["gems"]})
    return amounts


def gravure_item_key(row: Mapping[str, object]) -> str:
    return f"{row['kind']}:{row['item_id']}"


def character_state(profiles, account: dict, original: dict) -> dict:
    """Keep character progress and equipment in sync across the game and Club."""
    character = int(original["character_id"])
    key = str(character)
    row = {**original, **account.get("character_selections", {}).get(key, {})}
    if progressive_inventory(account):
        for field in COMMUNICATION_ROUTES.values():
            if row.get(field) and not profiles.available_selection(account, character, field, row[field]):
                row[field] = 0
    if profiles.affinity is not None:
        points = profiles.affinity.points(account, key)
        row.update(closeness=points, closeness_level=profiles.affinity.level(points))
    if profiles.precious is not None:
        row = profiles.precious.character_row(account, row)
    return row


def _credit_quest_awards(
    starter_replies: Mapping[str, dict],
    account: dict,
    awards: Mapping[int | str, tuple[tuple[int, int], ...]],
) -> None:
    delivered = account.setdefault(_QUEST_AWARD_RECEIPTS, [])
    receipts = set(delivered)
    # First-clear receipts are stage numbers. Repeatable drops use the
    # successful session's token, so old profiles keep their integer receipts.
    pending = {key: rewards for key, rewards in awards.items() if key not in receipts}
    if not pending:
        return

    quantities = Counter()
    for rewards in pending.values():
        for item_id, quantity in rewards:
            quantities[item_id] += quantity
    balances = common_balances(starter_replies, account)
    changes = {
        str(item_id): min(MAX_BALANCE, balances.get(item_id, 0) + quantity)
        for item_id, quantity in quantities.items()
    }
    paid, free, total = GEM_ITEM_IDS
    if free in quantities:
        if "gems" in account:
            account["gems"] = changes.pop(str(free))
        else:
            changes[str(total)] = min(MAX_BALANCE, balances[paid] + changes[str(free)])
    account.setdefault("items", {}).update(changes)
    delivered.extend(pending)


def _delivered_quest_gear(account: Mapping[str, object]) -> set[int | str]:
    return set(account.get(_QUEST_GEAR_RECEIPTS, ())) | set(account.get(_QUEST_ACCESSORY_RECEIPTS, ()))


def _credit_quest_gear(account: dict, awards: Mapping[int | str, list[dict[str, int]]]) -> None:
    receipts = _delivered_quest_gear(account)
    pending = [key for key in awards if key not in receipts]
    if not pending:
        return
    set_gravure_availability(account, {
        gravure_item_key(item): True for key in pending for item in awards[key]
    })
    for key in pending:
        field = _QUEST_GEAR_RECEIPTS if isinstance(key, int) else _QUEST_ACCESSORY_RECEIPTS
        account.setdefault(field, []).append(key)


class LocalProfiles:
    """Serve guest profiles and the recovered starter inventory."""

    def __init__(
        self,
        state_dir: Path,
        starter_replies: Mapping[str, dict[str, object]] | None = None,
        costume_records: Mapping[int, dict[str, object]] | None = None,
        quests: LocalQuests | None = None,
        *,
        missions: LocalMissions | None = None,
        login_bonus: LocalLoginBonus | None = None,
        guest_slot: str | None = None,
        card_creation: CardCreation | None = None,
        card_enhancement: CardEnhancement | None = None,
        card_sale: CardSale | None = None,
        affinity: Affinity | None = None,
        precious: PreciousTime | None = None,
        friends: bool = False,
        communication_options: Mapping[str, Mapping[int, frozenset[int]]] | None = None,
        costume_models: Mapping[int, tuple[int, ...]] | None = None,
        welcome_gift: bool = False,
        photo_contest: bool = False,
        photo_practice_locale: str | None = None,
        preserve_guided_tutorial: bool = False,
        ticket_exchange_locale: str | None = None,
        friend_gacha_locale: str | None = None,
        item_shop: LocalItemShop | None = None,
        stamina: bool = False,
        capacity_shop: bool = False,
        shop_policy: ShopPolicy = ShopPolicy(),
    ):
        self.store = ProfileStore(state_dir)
        self.activity_stages, self.activity_items = {}, {}
        self.photo_revisions = {}
        self.live_settings = LiveSettings(state_dir)
        self.live_settings.read()
        self.guest_slot = guest_slot
        self.starter_replies = starter_replies or {}
        self.wardrobe = CostumeInventory(self.starter_replies.get(GRAVURE_ITEMS, {"data": {"data": []}})["data"]["data"])
        self.costume_records = costume_records or {}
        self.quests = quests
        self.missions = missions
        self.login_bonus = login_bonus
        self.ranks = quests.ranks if stamina and quests is not None else None
        self.card_creation = card_creation
        self.card_enhancement = card_enhancement
        self.card_sale = card_sale
        self.affinity = affinity
        self.precious = precious
        self.friends = (
            LocalFriends(self.store, self.starter_replies, affinity=affinity, ranks=self.ranks,
                         live_settings=self.live_settings) if friends else None
        )
        self.communication_options = communication_options or {}
        self.costume_models = costume_models or {}
        self.welcome_gift = welcome_gift
        self.photo_contest = photo_contest
        self.photo_practice = (LocalPhotoPractice(state_dir, english=photo_practice_locale == "en")
                               if photo_contest and photo_practice_locale is not None else None)
        self.timed_contest = LocalPhotoPractice(state_dir, english=friend_gacha_locale == "en") if photo_contest else None
        self.preserve_guided_tutorial = preserve_guided_tutorial or self.store.progressive_start
        self.capacity_shop = capacity_shop
        self.shop_policy = shop_policy
        self.custom_gachas = None
        self.ticket_exchange_locale = ticket_exchange_locale
        self.friend_gacha_locale = friend_gacha_locale
        self.item_shop = item_shop
        self.stamina_max = self.starter_replies.get(PROFILE, {}).get("data", {}).get("stamina_max") if stamina else None
        if stamina and (self.quests is None or type(self.stamina_max) is not int or self.stamina_max <= 0):
            raise ValueError("Stamina requires local quests and the verified profile stamina capacity.")
        self.starter_cards = self.starter_replies.get(CARD_LIST, {"data": {"data": []}})["data"]["data"]

    def _costume_capacity(self, account: dict) -> int:
        defaults = self.starter_replies.get(PROFILE, {}).get("data", {})
        initial = defaults.get(COSTUME_CAPACITY, STARTING_CAPACITIES[COSTUME_CAPACITY])
        return min(capacity(account, COSTUME_CAPACITY, initial), self.live_settings.limits()[COSTUME_CAPACITY])

    def _owned_card_costumes(self, profile: dict) -> dict[int, int]:
        consumed = set(profile.get("consumed_cards", ()))
        return {
            card["u_id"]: card["costume_id"] for card in all_profile_cards(self.starter_cards, profile)
            if card["u_id"] not in consumed
        }

    def _character_costumes(self, account: dict, character: int) -> list[int]:
        # A photograph consumes an outfit instance. Its owned card still
        # represents an unlocked look for this character.
        owned = {int(row["item_id"]) for row in self.wardrobe.rows(account) if int(row["kind"]) == 1}
        owned.update(self._owned_card_costumes(account).values())
        blocked = set(account.get("gravure_disabled", ()))
        return [item for item in self.costume_records[character]["data"]["data"]
                if item in owned and f"1:{item}" not in blocked]

    def available_selection(self, account: dict, character: int, field: str, selection: int) -> bool:
        if not progressive_inventory(account):
            return True
        if field == "background_master_id":
            return any(int(row["kind"]) == 5 and int(row["item_id"]) == selection
                       for row in self.wardrobe.rows(account))
        return character in self.costume_records and any(
            selection in self.costume_models.get(item, ())
            for item in self._character_costumes(account, character)
        )

    def _check_purchase(self, path: str, parameters: dict) -> None:
        # A cached shop or a retried request must never bypass the server's
        # current policy. Reject it before reconciling receipts or quest rewards.
        if path in CAPACITY_PURCHASES or (path == STAMINA_HEAL and "item_id" not in parameters):
            field = "purchases_enabled"
        elif path == BUY_FRIEND_GACHA:
            field = "friend_gacha_enabled"
        elif path == BUY_TICKET_EXCHANGE:
            offer = parameters.get("shop_id")
            if is_item_shop_offer(offer):
                field = "item_shop_enabled"
            elif is_custom_offer(offer):
                field = "purchases_enabled"
            elif offer in (COSTUME_GACHA_OFFER, COSTUME_GACHA_BATCH):
                field = "ssr_gacha_enabled"
            else:
                field = "ticket_exchange_enabled"
        else:
            return
        if not self.shop_policy.allows(field):
            raise ProfileRequestError("purchase_disabled", api_error_code=23000)

    def reply(self, path: str, headers: Mapping[str, str], body: bytes, *,
              verified: Callable[[str, bytes], None] | None = None) -> bytes | None:
        has_costumes = path == COSTUME_RECORD and bool(self.costume_records)
        has_quest = self.quests is not None and path in QUEST_ROUTES
        has_mission = self.missions is not None and path in MISSION_ROUTES
        has_creation = self.card_creation is not None and path == CARD_CREATE
        has_one_chance = self.card_creation is not None and self.quests is not None and path in ONE_CHANCE_ROUTES
        has_enhancement = self.card_enhancement is not None and path == CARD_ADD_PARAM
        has_skill_slot = self.card_enhancement is not None and path == CARD_ADD_SKILL
        has_sale = self.card_sale is not None and path == CARD_SELL
        has_affinity_gift = self.affinity is not None and path == AFFINITY_GIFT
        has_precious_time = self.precious is not None and path == PRECIOUS_TIME_SET
        has_friends = self.friends is not None and path in FRIEND_ROUTES
        has_contest = self.photo_contest and path in CONTEST_ROUTES
        has_ticket_exchange = self.ticket_exchange_locale is not None and path in TICKET_EXCHANGE_ROUTES
        has_friend_gacha = self.friend_gacha_locale is not None and path == BUY_FRIEND_GACHA
        has_item_shop_purchase = path == BUY_TICKET_EXCHANGE and (
            self.item_shop is not None or not self.shop_policy.allows("item_shop_enabled") or self.custom_gachas is not None)
        has_shop = path == SHOP_LIST and (has_ticket_exchange or self.friend_gacha_locale is not None or self.item_shop is not None)
        has_stamina = self.stamina_max is not None and path in (PROFILE, QUEST_START, STAMINA_HEAL)
        has_capacity_purchase = self.capacity_shop and path in CAPACITY_PURCHASES
        has_present_mutation = self.welcome_gift and path in BOX_MUTATIONS
        communication_field = COMMUNICATION_ROUTES.get(path)
        options = self.communication_options.get(communication_field) if communication_field else None
        if (
            path not in PROFILE_ROUTES and path not in self.starter_replies
            and not (has_costumes or has_quest or has_creation or has_one_chance or has_enhancement or has_skill_slot or has_sale
                     or has_affinity_gift or has_precious_time or has_present_mutation or has_contest
                     or has_ticket_exchange or has_friend_gacha or has_shop or has_stamina or has_friends or has_mission
                     or has_capacity_purchase or has_item_shop_purchase)
            and options is None
        ):
            return None
        user_id = next((value for name, value in headers.items() if name.lower() == "x-user-id"), "")
        if not GUEST_ID.fullmatch(user_id):
            raise ProfileRequestError(f"user_id_format_{len(user_id)}")
        if path == REGISTER:
            return self._register(user_id, body, verified)
        if path == REDEEM_TRANSFER_CODE:
            return self._redeem_transfer(user_id, body, verified)

        authenticated = self.store.authenticate_device(user_id.lower(), guest_slot=self.guest_slot)
        if authenticated is None:
            raise ProfileRequestError("unknown_local_profile")
        # Gameplay and social data belong to the account, even after its device has changed.
        device = user_id.lower()
        user_id, profile = authenticated
        key = bytes.fromhex(profile["key_material"])
        parameters = _profile_parameters(body, key)
        if verified is not None:
            verified(device, key)
        if self.friends is not None:
            self.friends.note_activity(user_id)
        if path == CREATE_TRANSFER_CODE:
            response = self._create_transfer(user_id, key, parameters)
            activity(self.store, user_id, "Transfer code issued")
            return response
        self._check_purchase(path, parameters)
        buy_shop_item = has_item_shop_purchase and is_item_shop_offer(parameters.get("shop_id"))
        buy_custom = path == BUY_TICKET_EXCHANGE and is_custom_offer(parameters.get("shop_id"))
        if path == SET_NAME:
            if parameters.keys() != {"user_name"}:
                raise ProfileRequestError("name_fields")
            try:
                self.store.set_client_name(user_id.lower(), parameters["user_name"], guest_slot=self.guest_slot)
            except AccountError as error:
                raise ProfileRequestError(str(error)) from error
            activity(self.store, user_id, "Name changed")
            return encode_response({"data": {}}, key)
        if has_mission:
            client_id = user_id.lower()
            if path == MISSION_LIST:
                return encode_response(self.missions.list(client_id, profile), key)
            with inventory_edit(self, client_id, path, parameters) as account:
                reply = self.missions.claim(client_id, account, parameters)
                response = encode_response(reply, key)
            return response
        if has_friends:
            reply = self.friends.reply(path, user_id.lower(), parameters, guest_slot=self.guest_slot)
            friend_activity(self.store, user_id, path)
            return encode_response(reply, key)
        friend_helpers = ()
        helper_points = None
        if has_quest and self.friends is not None:
            if path == QUEST_HELPER:
                friend_helpers = self.friends.quest_helpers(user_id.lower(), guest_slot=self.guest_slot)
            elif path == QUEST_START:
                helper_points = partial(self.friends.quest_helper_points, user_id.lower())
        if self.quests is not None and (
            path in (PROFILE, COMMON_ITEMS, GRAVURE_ITEMS, CHARACTER_LIST, BOX_LIST) or has_present_mutation
            or has_creation or (has_one_chance and path == CREATE_ONE_CHANCE)
            or has_enhancement or has_skill_slot or has_sale or has_affinity_gift
            or (has_ticket_exchange and path == BUY_TICKET_EXCHANGE) or has_friend_gacha or buy_shop_item or buy_custom
            or (has_stamina and path == STAMINA_HEAL) or has_capacity_purchase
        ):
            profile = self._sync_quest_awards(user_id.lower(), profile)
        ranked_clear = (
            has_quest and path == QUEST_SUCCESS and self.ranks is not None and QUEST_EXPERIENCE in profile
        )
        if ranked_clear:
            client_id = user_id.lower()
            with inventory_edit(self, client_id, path, parameters) as account:
                self._apply_quest_progress(client_id, account)
                reply = self.quests.reply(
                    path, client_id, parameters, rank_context=(account[QUEST_EXPERIENCE], int(time())),
                )
                self._apply_quest_progress(client_id, account)
            self._sync_quest_awards(client_id, account)
            quest_activity(self, user_id, path, parameters)
            return encode_response(reply, key)

        if has_stamina:
            client_id = user_id.lower()
            with inventory_edit(self, client_id, path, parameters) as account:
                now = int(time())
                maximum = self._apply_quest_progress(client_id, account)
                if path == QUEST_START:
                    amount, _ = stamina_at(account, maximum, now)
                    reply = self.quests.reply(
                        path, client_id, parameters, owned_card_costumes=self._owned_card_costumes(account),
                        stamina_budget=min(amount, maximum), stamina_epoch=now,
                        helper_points=helper_points,
                    )
                    self._apply_stamina_debits(client_id, account, maximum)
                    return encode_response(reply, key)
                if path == STAMINA_HEAL:
                    reply = heal_stamina(account, parameters, common_balances(self.starter_replies, account),
                                         maximum=maximum, now=now)
                    return encode_response(reply, key)
                profile = account
        if self.welcome_gift and path == BOX_LIST:
            subjects = tuple(source.gift_subject for source in (self.login_bonus, self.missions) if source is not None)
            return encode_response(present_list(profile, subject_renderers=subjects), key)
        if has_present_mutation:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = mutate_present(
                    path, account, parameters, common_balances(self.starter_replies, account),
                    wardrobe=self.wardrobe, costume_max=self._costume_capacity(account),
                )
                response = encode_response(reply, key)
            return response

        if has_capacity_purchase:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = purchase_capacity(path, parameters, account, self.starter_replies[PROFILE]["data"],
                                          common_balances(self.starter_replies, account), ceilings=self.live_settings.limits())
                response = encode_response(reply, key)
            return response

        if has_creation or has_one_chance:
            client_id = user_id.lower()
            with inventory_edit(self, client_id, path, parameters) as account:
                old_photos = account.get(CARD_PHOTO_OVERRIDES)
                old_count = len(account.get(CREATED_CARDS, ()))
                max_cards = None
                if self.capacity_shop:
                    max_cards = min(capacity(account, CARD_CAPACITY, self.starter_replies[PROFILE]["data"][CARD_CAPACITY]),
                                    self.live_settings.limits()[CARD_CAPACITY])
                if has_one_chance:
                    reply = self.card_creation.one_chance(
                        path, account, self.starter_cards, parameters, self.quests.latest_one_chance(client_id),
                        max_cards=max_cards,
                    )
                else:
                    reply = self.card_creation.create(
                        account, self.starter_cards, parameters, balances=common_balances(self.starter_replies, account),
                        max_cards=max_cards,
                    )
                response = encode_response(reply, key)
                # Derive the target from committed server mutations. A cache slot,
                # a costume and the client-provided picture ID are not card IDs.
                changed = [card["u_id"] for card in account.get(CREATED_CARDS, ())[old_count:]]
                changed.extend(int(uid) for uid, scene in account.get(CARD_PHOTO_OVERRIDES, {}).items()
                               if (old_photos or {}).get(uid) != scene)
            # Notify only after the save was committed, never on a replay,
            # a rejected photo or a declined One Chance shot.
            if len(changed) == 1 and not self.guest_slot:
                from time import monotonic
                from uuid import uuid4
                uid = changed[0]
                card = next(c for c in all_profile_cards(self.starter_cards, account) if c["u_id"] == uid)
                self.photo_revisions[client_id] = (monotonic(), uuid4().hex, uid, shot_signature(card))
            return response

        if has_enhancement:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                balances = common_balances(self.starter_replies, account)
                reply = self.card_enhancement.apply(account, self.starter_cards, balances, parameters)
                if (self._uses_guided_tutorial(account) and account.get("tutorial_count") == 5
                        and account.get(CREATED_CARDS) and self.quests is not None):
                    growth = reply["data"]["data"]
                    remaining_coins = account.get("items", {}).get(str(COIN_ITEM_ID), balances[COIN_ITEM_ID])
                    if (remaining_coins < balances[COIN_ITEM_ID]
                            and growth["new"]["experience"] > growth["old"]["experience"]
                            and self.quests.has_cleared(user_id.lower(), TUTORIAL_BATTLE_STAGE)):
                        account["tutorial_count"] = 6
                response = encode_response(reply, key)
            return response

        if has_skill_slot:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = self.card_enhancement.change_skill_slot(
                    account, self.starter_cards, common_balances(self.starter_replies, account), parameters,
                )
                response = encode_response(reply, key)
            return response

        if has_sale:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = self.card_sale.apply(
                    account, self.starter_cards, common_balances(self.starter_replies, account), parameters,
                )
                response = encode_response(reply, key)
            return response

        if has_affinity_gift:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = self.affinity.use_gift(account, common_balances(self.starter_replies, account), parameters)
                response = encode_response(reply, key)
            return response

        if has_precious_time:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                response = encode_response(self.precious.set_scene(account, parameters), key)
            return response

        if has_contest:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                event = scheduled_contest(self.live_settings.read())
                practice = self.photo_practice
                season = parameters.get("season_id")
                scoped = account
                if event is not None and season != TUTORIAL_SEASON_ID:
                    if type(season) is not int or season not in (event.season, event.season + 1):
                        raise ProfileRequestError("unknown_contest_season")
                    practice = self.timed_contest
                    parameters = dict(parameters, season_id=PRACTICE_SEASON_ID if season == event.season else PRACTICE_RANKING_ID)
                    scoped = contest_scope(account, event.season)
                tutorial_ready = (
                    parameters.get("season_id") == TUTORIAL_SEASON_ID
                    and self._contest_tutorial_ready(user_id.lower(), account)
                )
                if (practice is not None and path in PRACTICE_PUBLIC_ROUTES
                        and parameters.get("season_id") in (PRACTICE_SEASON_ID, PRACTICE_RANKING_ID)):
                    if account.get("tutorial_count", MAX_TUTORIAL_COUNT) != MAX_TUTORIAL_COUNT:
                        raise ProfileRequestError("local_photo_practice_locked")
                    voter = account.get("guest_slot", user_id.lower())
                    if event:
                        voter = f"{event.season}:{voter}"
                    shares = shared_practice_photos(self.store.records(self.store.directory), self.starter_cards,
                                                    owned_cards, season=event.season if event else None)
                    reply = practice.reply(path, parameters, voter, shares)
                else:
                    reply = contest_reply(
                        path, parameters, scoped, tutorial_ready=tutorial_ready,
                        owned_cards=owned_cards(self.starter_cards, account),
                        share_practice=practice is not None,
                    )
                if scoped is not account:
                    if path in (SET_ENTRY, RESET_ENTRY):
                        save_contest_scope(account, scoped, event.season)
                    public_season_ids(reply, event.season)
                response = encode_response(reply, key)
            return response

        if has_shop:
            reply = (
                ticket_exchange_reply(path, parameters, profile, balances={}, english=self.ticket_exchange_locale == "en")
                if has_ticket_exchange and self.shop_policy.allows("ticket_exchange_enabled")
                else {"data": {"data": []}}
            )
            if has_ticket_exchange and self.shop_policy.allows("ssr_gacha_enabled"):
                reply["data"]["data"].extend(costume_gacha_offers(parameters, english=self.ticket_exchange_locale == "en"))
            if self.friend_gacha_locale is not None and self.shop_policy.allows("friend_gacha_enabled"):
                reply["data"]["data"].extend(friend_gacha_offers(parameters, english=self.friend_gacha_locale == "en"))
            if self.item_shop is not None and self.shop_policy.allows("item_shop_enabled"):
                limited = profile if self.store.server_economy else None
                reply["data"]["data"].extend(self.item_shop.list(parameters, limited_account=limited))
            if self.custom_gachas is not None:
                reply["data"]["data"].extend(self.custom_gachas.offers(profile, parameters))
            return encode_response(reply, key)

        if has_friend_gacha:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = buy_friend_gacha(account, common_balances(self.starter_replies, account), parameters)
                response = encode_response(reply, key)
            return response

        if buy_custom:
            if self.custom_gachas is None:
                raise ProfileRequestError("custom_draw_closed", api_error_code=23000)
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                reply = self.custom_gachas.buy(account, common_balances(self.starter_replies, account), parameters,
                                               self.wardrobe, self._costume_capacity(account))
                response = encode_response(reply, key)
            return response

        if buy_shop_item or (has_item_shop_purchase and not has_ticket_exchange):
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                stock = self.item_shop.current() if self.item_shop is not None else ()
                reply = buy_item(account, common_balances(self.starter_replies, account), parameters,
                                 stock=stock, limit_ssr=self.store.server_economy)
                response = encode_response(reply, key)
            return response

        if has_ticket_exchange:
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                balances = common_balances(self.starter_replies, account)
                english = self.ticket_exchange_locale == "en"
                if parameters.get("shop_id") in (COSTUME_GACHA_OFFER, COSTUME_GACHA_BATCH):
                    reply = buy_costume_draw(
                        account, balances, parameters, wardrobe=self.wardrobe,
                        costume_max=self._costume_capacity(account), english=english,
                    )
                else:
                    reply = ticket_exchange_reply(path, parameters, account, balances=balances, english=english)
                response = encode_response(reply, key)
            return response

        if has_quest:
            costumes = self._owned_card_costumes(profile) if path == QUEST_START else None
            with self.store.locked() if helper_points is not None else nullcontext():
                reply = self.quests.reply(
                    path, user_id.lower(), parameters, owned_card_costumes=costumes, friend_helpers=friend_helpers,
                    helper_points=helper_points,
                )
            if reply is not None:
                if path == QUEST_SUCCESS:
                    self._sync_quest_awards(user_id.lower(), profile)
                quest_activity(self, user_id, path, parameters)
                return encode_response(reply, key)

        if has_costumes:
            character_id = parameters.get("character_id")
            if type(character_id) is not int or character_id not in self.costume_records:
                raise ProfileRequestError("unknown_character_id")
            if progressive_inventory(profile):
                return encode_response({"data": {"data": self._character_costumes(profile, character_id)}}, key)
            return encode_response(self.costume_records[character_id], key)

        if options is not None:
            character_id = parameters.get("character_id")
            if type(character_id) is not int or character_id not in options:
                raise ProfileRequestError("unknown_character_id")
            selection = parameters.get(communication_field)
            if type(selection) is not int or selection not in options[character_id]:
                raise ProfileRequestError("unavailable_character_selection")
            with inventory_edit(self, user_id.lower(), path, parameters) as account:
                if not self.available_selection(account, character_id, communication_field, selection):
                    raise ProfileRequestError("unavailable_character_selection")
                selections = account.setdefault("character_selections", {})
                selections.setdefault(str(character_id), {})[communication_field] = selection
            return encode_response({"data": {}}, key)

        if path == SET_LEADER:
            card_id = parameters.get("u_id")
            if type(card_id) is not int or (card_id != 0 and card_id not in self._owned_card_costumes(profile)):
                raise ProfileRequestError("unknown_leader_card")
            self.store.set_leader(user_id.lower(), card_id)
            activity(self.store, user_id, "Leader changed", f"Card #{card_id}" if card_id else "None")
            return encode_response({"data": {}}, key)

        if self.quests is not None and "tutorial_count" in profile:
            if path == TUTORIAL_STATE:
                count = self._tutorial_count(user_id.lower(), profile)
                return encode_response({"data": {"tuto_cnt": count, "reg_time": profile["registered_at"]}}, key)
            if path == TUTORIAL_READ:
                marker = parameters.get("tuto_cnt")
                if type(marker) is not int or not 1 <= marker <= MAX_TUTORIAL_MARKER:
                    raise ProfileRequestError("invalid_tutorial_count")
                # Legacy clients also send marker 7 at login. Acknowledge it without
                # granting progress: TUTORIAL_STATE infers milestones from saved play.
                return encode_response({"data": {}}, key)

        if path == COMMON_ITEMS:
            pending_operations = (PENDING_CARD_SALE, PENDING_AFFINITY_GIFT, PENDING_FRIEND_DRAW)
            pending_item = profile.get(PENDING_ITEM_PURCHASE)
            pending_costume = profile.get(PENDING_COSTUME_DRAW)
            pending_custom = profile.get(PENDING_CUSTOM_DRAW)
            pending_capacity = profile.get(PENDING_CAPACITY_PURCHASE) if self.capacity_shop else None
            capacity_seen = pending_capacity is not None and pending_capacity["profile_read"]
            pending_slot = profile.get(PENDING_CARD_SKILL_SLOT)
            slot_seen = pending_slot is not None and pending_slot["card_read"]
            pending_retake = profile.get(PENDING_RETAKE)
            retake_seen = pending_retake is not None and pending_retake["card_read"]
            if (pending_item is not None or pending_costume is not None or pending_custom is not None
                    or capacity_seen or slot_seen or retake_seen
                    or any(operation in profile for operation in pending_operations)):
                # Native inventory actions refresh here before an identical
                # request can represent a new action.
                with self.store.edit_inventory(user_id.lower(), guest_slot=self.guest_slot) as account:
                    for operation in pending_operations:
                        if operation in profile:
                            account.pop(operation, None)
                    if pending_item is not None and account.get(PENDING_ITEM_PURCHASE) == pending_item:
                        account.pop(PENDING_ITEM_PURCHASE)
                    if pending_costume is not None and account.get(PENDING_COSTUME_DRAW) == pending_costume:
                        account.pop(PENDING_COSTUME_DRAW)
                    if pending_custom is not None and account.get(PENDING_CUSTOM_DRAW) == pending_custom:
                        account.pop(PENDING_CUSTOM_DRAW)
                    if capacity_seen and account.get(PENDING_CAPACITY_PURCHASE) == pending_capacity:
                        account.pop(PENDING_CAPACITY_PURCHASE)
                    if slot_seen and account.get(PENDING_CARD_SKILL_SLOT) == pending_slot:
                        account.pop(PENDING_CARD_SKILL_SLOT)
                    if retake_seen and account.get(PENDING_RETAKE) == pending_retake:
                        account.pop(PENDING_RETAKE)
                    profile = account
            rows = [
                {"item_id": item_id, "item_count": count}
                for item_id, count in sorted(common_balances(self.starter_replies, profile).items())
            ]
            return encode_response({"data": {"data": rows}}, key)
        if path == CARD_LIST:
            unread = {
                field: receipt for field in (PENDING_CARD_SKILL_SLOT, PENDING_RETAKE)
                if (receipt := profile.get(field)) is not None and not receipt["card_read"]
            }
            if unread:
                # The native skill change and Retake refresh cards before common items.
                with self.store.edit_inventory(user_id.lower(), guest_slot=self.guest_slot) as account:
                    for field, receipt in unread.items():
                        if account.get(field) == receipt:
                            account[field] = dict(receipt, card_read=True)
                    profile = account
            return encode_response({"data": {"data": owned_cards(self.starter_cards, profile)}}, key)
        reply = self.starter_replies.get(path)
        if reply is not None:
            if path == CHARACTER_LIST:
                rows = [character_state(self, profile, row) for row in reply["data"]["data"]]
                return encode_response({"data": {"data": rows}}, key)
            if path == GRAVURE_ITEMS:
                return encode_response({"data": {"data": self.wardrobe.rows(profile)}}, key)
            if path == PROFILE:
                pending_capacity = profile.get(PENDING_CAPACITY_PURCHASE) if self.capacity_shop else None
                if pending_capacity is not None and not pending_capacity["profile_read"]:
                    with self.store.edit_inventory(user_id.lower(), guest_slot=self.guest_slot) as account:
                        pending_capacity = account.get(PENDING_CAPACITY_PURCHASE)
                        if pending_capacity is not None:
                            pending_capacity["profile_read"] = True
                        profile = account
                state = dict(
                    reply["data"], name=profile["name"],
                    last_staminatime=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                )
                if self.capacity_shop:
                    limits = self.live_settings.limits()
                    state.update((field, min(capacity(profile, field, reply["data"][field]), limits[field]))
                                 for field in STARTING_CAPACITIES)
                if self.friends is not None:
                    state.update(self.friends.profile_fields(user_id.lower(), guest_slot=self.guest_slot))
                if has_stamina:
                    rank = self.ranks.at(profile[QUEST_EXPERIENCE]) if self.ranks is not None and QUEST_EXPERIENCE in profile else None
                    if rank is not None:
                        state.update(
                            lv=rank.level, experience=profile[QUEST_EXPERIENCE], experience_next=rank.next_experience,
                            stamina_max=maximum, cost_max=rank.deck_cost,
                        )
                    amount, anchor = stamina_at(profile, maximum, now)
                    # The connected guest uses UTC because the native parser reads this as local time.
                    state.update(
                        stamina=amount,
                        last_staminatime=datetime.fromtimestamp(anchor, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    )
                if "gems" in profile:
                    state["charge_point"] = profile["gems"]
                elif str(GEM_ITEM_IDS[2]) in profile.get("items", {}):
                    state["charge_point"] = profile["items"][str(GEM_ITEM_IDS[2])]
                if "1" in profile.get("items", {}):
                    state["money_point"] = profile["items"]["1"]
                return encode_response({"data": state}, key)
            if path == LOGIN:
                if self.friends is not None:
                    self.friends.note_login(user_id.lower(), guest_slot=self.guest_slot)
                login = dict(reply["data"])
                login.setdefault("loginbonus_flg", 0)
                if self.login_bonus is not None:
                    login["loginbonus"] = []
                    now = int(time())
                    if profile.get("tutorial_count", MAX_TUTORIAL_COUNT) == MAX_TUTORIAL_COUNT:
                        with self.store.edit_inventory(user_id.lower(), guest_slot=self.guest_slot) as account:
                            bonus = self.login_bonus.award(account, now)
                            if bonus is not None:
                                login.update(loginbonus_flg=1, loginbonus=[bonus])
                            response = encode_response({"data": login}, key)
                        summary = f"Day {bonus['day']} · Item #{bonus['id']} × {bonus['num']} sent to Gifts" if bonus else ""
                        activity(self.store, user_id, "Login", summary)
                        return response
                activity(self.store, user_id, "Login")
                return encode_response({"data": login}, key)
            return encode_response(reply, key)

        if path == PROFILE:
            return encode_response({"data": {"name": profile["name"], "member_id": 1, "lv": 1}}, key)
        if path == LOGIN:
            activity(self.store, user_id, "Login")
            return encode_response({"data": {"loginbonus_flg": 0}}, key)
        if path == TUTORIAL_STATE:
            return encode_response({"data": {"tuto_cnt": 7}}, key)
        if path == MISSION_LIST:
            return encode_response({"data": {"acount_record_mission": []}}, key)
        if path in PROFILE_LISTS:
            return encode_response({"data": {"data": []}}, key)
        return encode_response({"data": {}}, key)

    def _sync_quest_awards(self, user_id: str, profile: dict) -> dict:
        awards, gear = self.quests.awards(user_id)
        costumes = self.quests.costume_awards(user_id)
        affinity = self.quests.affinity_awards(user_id) if self.affinity is not None else {}
        if (
            awards.keys() <= set(profile.get(_QUEST_AWARD_RECEIPTS, ()))
            and gear.keys() <= _delivered_quest_gear(profile)
            and costumes.keys() <= profile.get(COSTUME_REWARD_RECEIPTS, {}).keys()
            and affinity.keys() <= set(profile.get(_QUEST_AFFINITY_RECEIPTS, ()))
        ):
            return profile
        with self.store.edit_inventory(user_id, guest_slot=self.guest_slot) as account:
            if awards:
                _credit_quest_awards(self.starter_replies, account, awards)
            _credit_quest_gear(account, gear)
            if costumes:
                receipts = account.setdefault(COSTUME_REWARD_RECEIPTS, {})
                maximum = self._costume_capacity(account)
                space = self.wardrobe.space(account, maximum)
                for key, (template, timestamp) in costumes.items():
                    if key in receipts:
                        continue
                    if space:
                        (instance,) = self.wardrobe.grant(account, (template,), timestamp=timestamp, maximum=maximum)
                        receipts[key] = {"instance_id": instance}
                        space -= 1
                    else:
                        receipts[key] = {"gift_id": queue_costume_present(account, template, timestamp)}
            if affinity:
                delivered = account.setdefault(_QUEST_AFFINITY_RECEIPTS, [])
                applied = set(delivered)
                pending = {token: gains for token, gains in affinity.items() if token not in applied}
                totals = Counter()
                for gains in pending.values():
                    for character, amount in gains:
                        totals[character] += amount
                self.affinity.credit(account, totals)
                delivered.extend(pending)
        return account

    def _apply_quest_progress(self, user_id: str, account: dict) -> int:
        if self.ranks is None or QUEST_EXPERIENCE not in account:
            self._apply_stamina_debits(user_id, account, self.stamina_max)
            return self.stamina_max

        experience = account[QUEST_EXPERIENCE]
        rank = self.ranks.at(experience)
        # A new Start reconciles progression first, so outstanding old charges
        # were created at the account's current recorded rank.
        self._apply_stamina_debits(user_id, account, rank.stamina)
        pending = self.quests.pending_rank_award(user_id, experience)
        if pending is not None:
            after, epoch = pending
            new_rank = self.ranks.at(after)
            if new_rank.level != rank.level:
                amount, anchor = stamina_at(account, rank.stamina, epoch)
                account.update({
                    STAMINA_AMOUNT: max(amount, new_rank.stamina), STAMINA_ANCHOR: max(anchor, epoch),
                })
            account[QUEST_EXPERIENCE] = after
            return new_rank.stamina
        return rank.stamina

    def _apply_stamina_debits(self, user_id: str, account: dict, maximum: int) -> None:
        applied = set(account.get("quest_stamina_receipts", ()))
        for token, amount, epoch in self.quests.stamina_debits(user_id):
            if token not in applied:
                debit_stamina(account, maximum, amount, epoch)
                account.setdefault("quest_stamina_receipts", []).append(token)

    def _contest_tutorial_ready(self, user_id: str, profile: dict) -> bool:
        return (
            self.quests is not None
            and profile.get("tutorial_count") == 6
            and bool(profile.get(CREATED_CARDS))
            and any(growth.get("experience", 0) > 0 for growth in profile.get(CARD_GROWTH, {}).values())
            and self.quests.has_cleared(user_id, TUTORIAL_BATTLE_STAGE)
        )

    def _tutorial_count(self, user_id: str, profile: dict) -> int:
        if profile["tutorial_count"] == MAX_TUTORIAL_COUNT:
            return MAX_TUTORIAL_COUNT
        if self._uses_guided_tutorial(profile):
            return self._guided_tutorial_count(user_id, profile)
        if self.photo_contest and self._contest_tutorial_ready(user_id, profile):
            return 6
        inferred = 1
        if self.quests.has_cleared(user_id, TUTORIAL_STORY_STAGE):
            if (
                profile.get("leader_card_id") in self._owned_card_costumes(profile)
                or self.quests.has_cleared(user_id, TUTORIAL_BATTLE_STAGE)
            ):
                # At tutorial count 3 the original build can leave Start highlighted
                # without submitting a quest. The regular menu still launches the
                # same battle and displays its in-battle controls guide.
                inferred = MAX_TUTORIAL_COUNT
            else:
                inferred = 2
        return self.store.advance_tutorial(user_id, inferred)

    def _uses_guided_tutorial(self, profile: Mapping[str, object]) -> bool:
        return self.preserve_guided_tutorial and profile.get(GUIDED_TUTORIAL) is True

    def _guided_tutorial_count(self, user_id: str, profile: dict) -> int:
        count = profile["tutorial_count"]
        if count == 0 and profile.get(CREATED_CARDS):
            count = 1
        if count == 1 and self.quests.has_cleared(user_id, TUTORIAL_STORY_STAGE):
            count = 2
        if count == 2 and profile.get("leader_card_id") in self._owned_card_costumes(profile):
            count = 3
        if count in (3, 4):
            state = self.quests.stage_resume_state(user_id, TUTORIAL_BATTLE_STAGE)
            if state == "cleared":
                count = 5
            elif state == "active":
                count = 4
            elif count == 4:
                # Marker 4 opens the active puzzle directly. After abort/failure, offer quest selection again.
                return 3
        return self.store.advance_tutorial(user_id, count)

    def _create_transfer(self, user_id: str, key: bytes, parameters: dict) -> bytes:
        serialized = parameters.get("serialize_data")
        if (parameters.keys() != {"serialize_data"} or not isinstance(serialized, str)
                or not 1 <= len(serialized) <= MAX_TRANSFER_ENCODED_BYTES):
            raise ProfileRequestError("transfer_save_fields", api_error_code=INVALID_TRANSFER_CODE)
        try:
            save_data = _decode_base64(serialized.encode("ascii"))
        except ValueError as error:
            raise ProfileRequestError("transfer_save_encoding", api_error_code=INVALID_TRANSFER_CODE) from error
        _validate_transfer_save(save_data)
        if self.friends is None:
            raise ProfileRequestError("transfer_player_id_unavailable", api_error_code=INVALID_TRANSFER_CODE)
        try:
            friend_code = self.friends.profile_fields(user_id, guest_slot=self.guest_slot)["friend_code"]
            code = self.store.create_transfer(user_id, key, friend_code, serialized, guest_slot=self.guest_slot)
        except AccountError as error:
            raise ProfileRequestError(str(error), api_error_code=INVALID_TRANSFER_CODE) from error
        return encode_response({"data": {"code": code}}, key)

    def _redeem_transfer(self, device_id: str, body: bytes, verified=None) -> bytes:
        # Like MemberCreate, a fresh client uses its own ID for the bootstrap request.
        # It sends the new device key separately, which is also the response key.
        parameters = _profile_parameters(body, _registration_key(device_id))
        friend_code = parameters.get("friend_code")
        code = parameters.get("code")
        encoded_key = parameters.get("enc_key")
        if (parameters.keys() != {"friend_code", "code", "enc_key"} or type(friend_code) is not int
                or not 1 <= friend_code <= 0xFFFFFFFF or not isinstance(code, str)
                or not isinstance(encoded_key, str) or len(encoded_key) != 64):
            raise ProfileRequestError("transfer_redeem_fields", api_error_code=INVALID_TRANSFER_CODE)
        try:
            key = _decode_base64(encoded_key.encode("ascii"))
        except ValueError as error:
            raise ProfileRequestError("transfer_key_encoding", api_error_code=INVALID_TRANSFER_CODE) from error
        if len(key) != 48:
            raise ProfileRequestError("transfer_key_size", api_error_code=INVALID_TRANSFER_CODE)
        try:
            serialized = self.store.redeem_transfer(device_id.lower(), key, friend_code, code, guest_slot=self.guest_slot)
        except AccountError as error:
            api_error = TRANSFER_DEVICE_CONFLICT if str(error) == "transfer_device_conflict" else INVALID_TRANSFER_CODE
            raise ProfileRequestError(str(error), api_error_code=api_error) from error
        if verified is not None:
            verified(device_id.lower(), key)
        transferred = self.store.authenticate_device(device_id.lower(), guest_slot=self.guest_slot)
        if transferred is not None:
            activity(self.store, transferred[0], "Account transferred")
        return encode_response({"data": {"serialize_data": serialized}}, key)

    def _register(self, user_id: str, body: bytes, verified=None) -> bytes:
        parameters = _profile_parameters(body, _registration_key(user_id))
        name = parameters.get("user_name")
        encoded_key = parameters.get("enc_key")
        if not isinstance(name, str) or not isinstance(encoded_key, str):
            raise ProfileRequestError("registration_fields")
        if name and not valid_name(name):
            raise ProfileRequestError("registration_name")
        try:
            key = _decode_base64(encoded_key.encode("ascii"))
        except ValueError as error:
            raise ProfileRequestError("registration_key_encoding") from error
        if len(key) != 48:
            raise ProfileRequestError("registration_key_size")

        try:
            self.store.register(
                user_id.lower(), key, name or "Local Guest",
                guided_start=self.quests is not None and bool(self.starter_cards),
                preserve_guided_tutorial=self.preserve_guided_tutorial,
                ranked_start=self.ranks is not None, starter_affinity=self.affinity is not None,
                initial_capacities=STARTING_CAPACITIES if self.capacity_shop else None,
                guest_slot=self.guest_slot,
            )
        except AccountError as error:
            raise ProfileRequestError(str(error)) from error
        if verified is not None:
            verified(user_id.lower(), key)
        activity(self.store, user_id.lower(), "Registered", receipt="registration")
        return encode_response({"data": {}}, key)
