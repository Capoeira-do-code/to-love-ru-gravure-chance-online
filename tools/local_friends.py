"""Local Friends directory and atomic relations for the original client."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
import json
from pathlib import Path
from threading import Lock
from time import monotonic, time

from local_affinity import Affinity
from local_card_enhancement import owned_cards
from local_quest_rank import PlayerRanks
from local_shop_capacity import FRIEND_CAPACITY, capacity
from profile_store import QUEST_EXPERIENCE, GUEST_ID, ProfileStore, write_record


FRIEND_LIST = "/api/MemberFriendGetList"
FRIEND_INCOMING = "/api/MemberFriendGetRequestList"
FRIEND_OUTGOING = "/api/MemberFriendGetInviteList"
FRIEND_SEARCH = "/api/MemberSearchByFriendCode"
FRIEND_SEND = "/api/MemberFriendSend"
FRIEND_ANSWER = "/api/MemberFriendAnswer"
FRIEND_REMOVE = "/api/MemberFriendCancel"
FRIEND_WITHDRAW = "/api/MemberFriendRequestCancel"
FRIEND_MESSAGE = "/api/MemberFriendSetMessage"
FRIENDSHIPS_FILE = "friendships.json"
_LIST_ROUTES = frozenset((FRIEND_LIST, FRIEND_INCOMING, FRIEND_OUTGOING))
FRIEND_ROUTES = _LIST_ROUTES | frozenset((
    FRIEND_SEARCH, FRIEND_SEND, FRIEND_ANSWER, FRIEND_REMOVE, FRIEND_WITHDRAW, FRIEND_MESSAGE,
))

# The original search dialog only accepts exactly nine decimal digits.
_FIRST_CODE = 100_000_000
_LAST_CODE = 999_999_999
_MAX_MESSAGE_BYTES = 120
_QUEST_FRIEND_POINTS = 20
_ERROR_CODES = {
    "friend_not_found": 22000,
    "friend_request_already_sent": 22001,
    "local_friend_limit": 22002,
    "peer_friend_limit": 22003,
    "friend_request_already_incoming": 22004,
    "missing_friend": 22007,
}


class FriendRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = _ERROR_CODES.get(reason)


class LocalFriends:
    def __init__(
        self, store: ProfileStore, starter_replies: Mapping[str, dict], *,
        affinity: Affinity | None = None, ranks: PlayerRanks | None = None, live_settings=None,
    ):
        self._store = store
        self._affinity = affinity
        self._ranks = ranks
        self._path = store.directory / FRIENDSHIPS_FILE
        self._starter_cards = starter_replies["/api/MemberCardGetList"]["data"]["data"]
        defaults = starter_replies["/api/MemberGetMyState"]["data"]
        self._default_level = defaults["lv"]
        self._friend_limit = defaults["friend_max"]
        self._live_settings = live_settings
        self._default_message = defaults["friend_message"]
        self._presence: dict[str, float] = {}
        self._presence_lock = Lock()

    def note_activity(self, client: str) -> None:
        """Only authenticated native requests and linked launcher heartbeats count."""
        with self._presence_lock:
            self._presence[client] = monotonic()

    def online(self) -> set[str]:
        with self._presence_lock:
            cutoff = monotonic() - 90
            self._presence = {key: at for key, at in self._presence.items() if at >= cutoff}
            return set(self._presence)

    def launcher_locked(self, accounts: dict[str, dict], client: str, remove: int | None = None) -> dict:
        """Use the native friend directory under the caller's profile lock."""
        state = self._read()
        changed = False
        for key in accounts:
            if self._register(state, key, int(time()) if key == client else 0):
                changed = True
        if remove is not None:
            peer = next((key for key in accounts if state["members"][key]["code"] == remove), None)
            if not peer or peer == client:
                raise FriendRequestError("missing_friend")
            self._mutate(FRIEND_REMOVE, client, peer, {}, state, accounts)
            changed = True
        if changed:
            write_record(self._path, state)
        return state

    def change_locked(self, client, peer, action, state, accounts):
        """Share native invitations, limits and acceptance rules with the player site."""
        route = {"add": FRIEND_SEND, "withdraw": FRIEND_WITHDRAW, "remove": FRIEND_REMOVE,
                 "accept": FRIEND_ANSWER, "decline": FRIEND_ANSWER}[action]
        self._mutate(route, client, peer, {"answer": int(action == "accept")}, state, accounts)
        write_record(self._path, state)

    @staticmethod
    def read_file(path: Path) -> dict:
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"version": 1, "next_code": _FIRST_CODE, "members": {}, "relations": {}}
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise FriendRequestError("invalid_friends_store") from error
        if (
            not isinstance(state, dict) or state.get("version") != 1
            or type(state.get("next_code")) is not int
            or not _FIRST_CODE <= state["next_code"] <= _LAST_CODE + 1
            or not isinstance(state.get("members"), dict) or not isinstance(state.get("relations"), dict)
        ):
            raise FriendRequestError("invalid_friends_store")
        codes = set()
        for client, entry in state["members"].items():
            if (
                not GUEST_ID.fullmatch(client) or not isinstance(entry, dict)
                or type(entry.get("code")) is not int or not _FIRST_CODE <= entry["code"] < state["next_code"]
                or entry["code"] in codes or not isinstance(entry.get("message"), str)
                or type(entry.get("last_seen")) is not int or entry["last_seen"] < 0
            ):
                raise FriendRequestError("invalid_friends_store")
            codes.add(entry["code"])
        for pair, edge in state["relations"].items():
            first, separator, second = pair.partition(":")
            if (
                not separator or first >= second or first not in state["members"] or second not in state["members"]
                or not isinstance(edge, dict) or edge.get("sender") not in (first, second)
                or type(edge.get("accepted")) is not bool or type(edge.get("at")) is not int or edge["at"] < 0
            ):
                raise FriendRequestError("invalid_friends_store")
        return state

    def _read(self) -> dict:
        return self.read_file(self._path)

    def _current_account(self, client_id: str, guest_slot: str | None) -> None:
        if not GUEST_ID.fullmatch(client_id):
            raise FriendRequestError("unknown_local_profile")
        entry = self._store.find_client(self._store.directory, client_id)
        if entry is None or entry[1].get("guest_slot") != guest_slot:
            raise FriendRequestError("unknown_local_profile")

    def _active_accounts(self) -> dict[str, dict]:
        return {
            record.get("client_id", path.stem): record
            for path, record in self._store.records(self._store.directory)
            if "key_material" in record
        }

    def review_locked(self, records: Iterable[tuple[Path, dict]]) -> dict[str, dict]:
        """Return administrator summaries keyed by account file ID under the profile lock."""
        active = {
            record.get("client_id", path.stem): (path.stem, record["name"])
            for path, record in records if "key_material" in record
        }
        state = self._read()
        reviews = {
            client: {"code": member["code"], "last_seen": member["last_seen"], "relations": []}
            for client, member in state["members"].items() if client in active
        }
        for pair, edge in state["relations"].items():
            first, second = pair.split(":")
            if first not in reviews or second not in reviews:
                continue
            for client, peer in ((first, second), (second, first)):
                status = "outgoing" if edge["sender"] == client else "incoming"
                if edge["accepted"]:
                    status = "accepted"
                reviews[client]["relations"].append({
                    "name": active[peer][1], "code": reviews[peer]["code"], "status": status, "at": edge["at"],
                })
        for review in reviews.values():
            review["relations"].sort(key=lambda row: (-row["at"], row["code"]))
        return {active[client][0]: review for client, review in reviews.items()}

    def _register(self, state: dict, client_id: str, seen_at: int) -> bool:
        if client_id in state["members"]:
            return False
        code = state["next_code"]
        if code > _LAST_CODE:
            raise FriendRequestError("local_friend_codes_exhausted")
        state["members"][client_id] = {"code": code, "message": self._default_message, "last_seen": seen_at}
        state["next_code"] += 1
        return True

    def profile_fields(self, client_id: str, *, guest_slot: str | None) -> dict:
        with self._store.locked():
            self._current_account(client_id, guest_slot)
            state = self._read()
            now = int(time())
            changed = self._register(state, client_id, now)
            member = state["members"][client_id]
            if member["last_seen"] == 0:
                # Older directories may have issued a code before storing any activity.
                member["last_seen"] = now
                changed = True
            if changed:
                write_record(self._path, state)
            return {"friend_code": member["code"], "friend_message": member["message"]}

    def note_login(self, client_id: str, *, guest_slot: str | None) -> None:
        with self._store.locked():
            self._current_account(client_id, guest_slot)
            state = self._read()
            now = int(time())
            created = self._register(state, client_id, now)
            member = state["members"][client_id]
            if created or now > member["last_seen"]:
                member["last_seen"] = now
                write_record(self._path, state)

    def _owned_leader(self, account: dict) -> dict | None:
        cards = owned_cards(self._starter_cards, account)
        if not cards:
            return None
        leader = account.get("leader_card_id")
        return next((card for card in cards if card["u_id"] == leader), cards[0])

    def _row(self, account: dict, member: dict, card: dict, registered: int | None = None) -> dict:
        if registered is None:
            created = account.get("registered_at")
            registered = 0
            if isinstance(created, str):
                try:
                    date = datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
                    registered = int(date.replace(tzinfo=timezone.utc).timestamp())
                except ValueError:
                    pass
        level = self._default_level
        if self._ranks is not None and QUEST_EXPERIENCE in account:
            level = self._ranks.at(account[QUEST_EXPERIENCE]).level
        return {
            "name": account["name"], "friend_message": member["message"], "friend_code": member["code"],
            "friendmember_lv": level, "card": card, "closeness": 0,
            "login_time": member["last_seen"], "reg_time": registered,
        }

    def _list(
        self, path: str, client_id: str, state: dict, accounts: dict[str, dict], *, for_quest: bool = False,
    ) -> dict:
        rows = []
        for pair, edge in state["relations"].items():
            first, second = pair.split(":")
            if client_id not in (first, second):
                continue
            peer = second if client_id == first else first
            if peer not in accounts:
                continue
            route = FRIEND_LIST if edge["accepted"] else FRIEND_OUTGOING if edge["sender"] == client_id else FRIEND_INCOMING
            if path == route:
                card = self._owned_leader(accounts[peer])
                if card is not None:
                    account = accounts[peer]
                    row = self._row(account, state["members"][peer], card, edge["at"])
                    if for_quest:
                        # The native cache keys helpers by UID, while accounts
                        # can own different cards with the same raw 32-bit UID.
                        points = self._affinity.costume_points(account, card["costume_id"]) if self._affinity else 0
                        row.update(
                            card=dict(card, u_id=(row["friend_code"] << 32) | card["u_id"]),
                            closeness=points, is_friend=True, point_flg=True,
                        )
                    rows.append(row)
        return {"data": {"data": sorted(rows, key=lambda row: row["friend_code"])}}

    def quest_helpers(self, client_id: str, *, guest_slot: str | None) -> tuple[dict, ...]:
        with self._store.locked():
            self._current_account(client_id, guest_slot)
            reply = self._list(FRIEND_LIST, client_id, self._read(), self._active_accounts(), for_quest=True)
            return tuple(reply["data"]["data"])

    def quest_helper_points(self, client_id: str, code: int, costume_id: int) -> int | None:
        """Return the clear reward for a selection while the caller holds the profile lock."""
        if not _FIRST_CODE <= code <= _LAST_CODE:
            return 0
        state = self._read()
        peer = next((key for key, member in state["members"].items() if member["code"] == code), None)
        if peer is None or peer == client_id:
            return None
        relation = state["relations"].get(":".join(sorted((client_id, peer))))
        if relation is None or not relation["accepted"]:
            return None
        entry = self._store.find_client(self._store.directory, peer)
        if entry is None:
            return None
        # The client sends the costume of the card it already loaded. A friend
        # changing leaders need not invalidate a previously selected, still-owned card.
        cards = owned_cards(self._starter_cards, entry[1])
        return _QUEST_FRIEND_POINTS if any(card["costume_id"] == costume_id for card in cards) else None

    def _accepted_count(self, client: str, state: dict, accounts: dict[str, dict]) -> int:
        count = 0
        for pair, edge in state["relations"].items():
            first, second = pair.split(":")
            if edge["accepted"] and client in (first, second) and first in accounts and second in accounts:
                count += 1
        return count

    def _check_capacity(self, client: str, peer: str, state: dict, accounts: dict[str, dict]) -> None:
        limit = self._live_settings.limits()[FRIEND_CAPACITY] if self._live_settings else 2**32
        if self._accepted_count(client, state, accounts) >= min(limit, capacity(accounts[client], FRIEND_CAPACITY, self._friend_limit)):
            raise FriendRequestError("local_friend_limit")
        if self._accepted_count(peer, state, accounts) >= min(limit, capacity(accounts[peer], FRIEND_CAPACITY, self._friend_limit)):
            raise FriendRequestError("peer_friend_limit")

    def _mutate(
        self, path: str, client_id: str, peer: str, parameters: Mapping[str, object],
        state: dict, accounts: dict[str, dict],
    ) -> None:
        pair = ":".join(sorted((client_id, peer)))
        edges = state["relations"]
        edge = edges.get(pair)
        now = int(time())
        if path == FRIEND_SEND:
            if edge is not None:
                if edge["accepted"]:
                    raise FriendRequestError("already_friends")
                if edge["sender"] == client_id:
                    raise FriendRequestError("friend_request_already_sent")
                raise FriendRequestError("friend_request_already_incoming")
            if self._owned_leader(accounts[client_id]) is None or self._owned_leader(accounts[peer]) is None:
                raise FriendRequestError("unavailable_friend_leader")
            self._check_capacity(client_id, peer, state, accounts)
            edges[pair] = {"sender": client_id, "accepted": False, "at": now}
        elif path == FRIEND_ANSWER:
            answer = parameters.get("answer")
            if type(answer) is not int or answer not in (0, 1):
                raise FriendRequestError("invalid_friend_answer")
            if edge is None or edge["sender"] != peer:
                raise FriendRequestError("missing_incoming_friend_request")
            if edge["accepted"]:
                if answer:
                    return
                raise FriendRequestError("missing_incoming_friend_request")
            if answer:
                self._check_capacity(client_id, peer, state, accounts)
                edges[pair] = dict(edge, accepted=True, at=now)
            else:
                del edges[pair]
        elif path == FRIEND_REMOVE:
            if edge is None or not edge["accepted"]:
                raise FriendRequestError("missing_friend")
            del edges[pair]
        elif path == FRIEND_WITHDRAW:
            if edge is None or edge["accepted"] or edge["sender"] != client_id:
                raise FriendRequestError("missing_outgoing_friend_request")
            del edges[pair]
        else:
            raise FriendRequestError("unknown_friend_operation")

    def reply(
        self, path: str, client_id: str, parameters: Mapping[str, object], *, guest_slot: str | None,
    ) -> dict:
        with self._store.locked():
            self._current_account(client_id, guest_slot)
            state = self._read()
            if path == FRIEND_MESSAGE:
                message = parameters.get("friend_message")
                if (
                    not isinstance(message, str) or len(message.encode("utf-8")) > _MAX_MESSAGE_BYTES
                    or (message and not message.isprintable())
                ):
                    raise FriendRequestError("invalid_friend_message")
                self._register(state, client_id, int(time()))
                state["members"][client_id]["message"] = message
                write_record(self._path, state)
                return {"data": {}}
            accounts = self._active_accounts()
            if path in _LIST_ROUTES:
                return self._list(path, client_id, state, accounts)
            code = parameters.get("friend_code")
            if type(code) is not int or not 0 < code < 1 << 32:
                raise FriendRequestError("invalid_friend_code")
            peer = next((
                key for key, member in state["members"].items()
                if member["code"] == code and key != client_id and key in accounts
            ), None)
            if peer is None:
                reason = "friend_not_found" if path == FRIEND_SEARCH else "unknown_friend_target"
                raise FriendRequestError(reason)
            if path == FRIEND_SEARCH:
                card = self._owned_leader(accounts[peer])
                if card is None:
                    raise FriendRequestError("friend_not_found")
                return {"data": {"data": self._row(accounts[peer], state["members"][peer], card)}}
            self._register(state, client_id, int(time()))
            self._mutate(path, client_id, peer, parameters, state, accounts)
            write_record(self._path, state)
            return {"data": {}}

