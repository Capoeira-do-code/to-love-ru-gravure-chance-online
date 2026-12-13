"""Serve the local photo contest preview and the recovered tutorial vote."""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime, timezone
from math import isfinite
import re
from types import MappingProxyType
from uuid import uuid4

import msgpack

from revival_catalog import MasterTable, RevivalCatalog
from local_server_events import TimedContest, _utc


CONTEST_MASTER_ID = 34
TUTORIAL_SEASON_ID = 9999
PRACTICE_SEASON_ID = 9900
PRACTICE_RANKING_ID = 9901
SET_CONTEST = "/api/MemberSetContest"
GET_CONTEST = "/api/MemberGetContest"
CHECK_CONTEST = "/api/MemberCheckContestData"
PICK_UP = "/api/MemberGetContestPickUp"
VOTE = "/api/MemberVoteContest"
ENTRIES = "/api/MemberGetContestCard"
SET_ENTRY = "/api/MemberSetContestCard"
RESET_ENTRY = "/api/MemberResetContestCard"
RANKING = "/api/MemberGetContestRanking"
_ENTRY_ROUTES = frozenset({ENTRIES, SET_ENTRY, RESET_ENTRY})
CONTEST_ROUTES = frozenset({SET_CONTEST, GET_CONTEST, CHECK_CONTEST, PICK_UP, VOTE, RANKING}) | _ENTRY_ROUTES

_REVISION_OFFSET = 1000
_PRACTICE_ENTRIES = "photo_practice_entries"
_PRACTICE_SHARES = "photo_practice_shares"
_PHOTO_FIELDS = (
    "costume_id", "pose_id", "background_id", "accessory_id", "expression_id",
    "pose_play_time", "pose_play_pos_x", "pose_play_pos_y", "pose_play_pos_z", "pose_play_rot_y",
    "face_target_x", "face_target_y", "face_target_z", "eye_target_x", "eye_target_y", "eye_target_z",
    "camera_pos_x", "camera_pos_y", "camera_pos_z", "camera_target_x", "camera_target_y", "camera_target_z",
    "mepati_trig", "mepati_anim",
)
_PRACTICE_FRAMES = frozenset(str(frame) for frame in range(1, 6))
_TUTORIAL_STATE = "tutorial_contest"
_TUTORIAL_START = 6
_TUTORIAL_END = 7
_SAMPLES = ((900001, 40200100, 1001, "Offline sample A"), (900002, 20023100, 2001, "Offline sample B"))
_SAMPLE_IDS = frozenset(row[0] for row in _SAMPLES)
_POSE_ID = 1
_BACKGROUND_ID = 2
_ACCESSORY_ID = 1


class ContestRequestError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _uint32(parameters: Mapping[str, object], field: str) -> int:
    value = parameters.get(field)
    if type(value) is not int or not 0 <= value < 2**32:
        raise ContestRequestError(f"invalid_contest_{field}")
    return value


def _valid_card_id(value: object) -> bool:
    return type(value) is int and 0 < value < 2**64


def _timestamp(now: datetime | None) -> str:
    instant = datetime.now(timezone.utc) if now is None else now
    return instant.strftime("%Y-%m-%d %H:%M:%S")


def _contestant(record_id: int, costume_id: int, expression_id: int, name: str) -> dict:
    # Scene and framing match EmbeddedContest.contestant in the pinned donor.
    row = dict.fromkeys((
        "frame_num", "match_cnt", "win_cnt", "non_payment_cnt", "update_time",
        "experience", "evolution", "picture_id", "picture_create_time", "picture_update_time", "contest_rank",
        "plus_hp", "plus_attack", "plus_recovery", "angle_bonus_flg", "situation_bonus_00",
        "situation_bonus_01", "situation_bonus_02", "mepati_trig",
        *(f"ex_skill_{index:02d}" for index in range(10)),
    ), 0)
    row.update(dict.fromkeys((
        "pose_play_time", "pose_play_pos_x", "pose_play_pos_y", "pose_play_pos_z", "pose_play_rot_y",
        "face_target_x", "eye_target_x", "camera_pos_x", "camera_target_x", "camera_target_z", "mepati_anim",
    ), 0.0))
    row.update({
        "id": record_id, "member_id": record_id, "u_id": record_id, "season_id": TUTORIAL_SEASON_ID,
        "costume_id": costume_id, "pose_id": _POSE_ID, "background_id": _BACKGROUND_ID,
        "accessory_id": _ACCESSORY_ID, "expression_id": expression_id, "level": 1, "skill_level": 1,
        "favorite": False, "new_card": False, "lock_reshot_flg": False, "update_picture": True,
        "face_target_y": 10.0, "eye_target_y": 10.0, "camera_pos_y": 10.0,
        "face_target_z": 25.0, "eye_target_z": 25.0, "camera_pos_z": 25.0, "camera_target_y": 9.0,
    })
    return {"contest_card": row, "name": name, "friend_code": record_id}


def _contest_status(season: int, *, points: int, entrants: int, timestamp: str) -> dict:
    return {"data": {
        "acount_record_contest": {
            "id": 1, "member_id": 1, "season_id": season, "vote_point": points,
            "recover_point_time": timestamp, "update_time": timestamp,
        },
        "total_contest_card_num": entrants,
    }}


def _tutorial_state(account: Mapping[str, object]) -> dict | None:
    if _TUTORIAL_STATE not in account:
        return None
    state = account[_TUTORIAL_STATE]
    if (
        not isinstance(state, dict)
        or type(state.get("offered")) is not bool
        or type(state.get("vote_done")) is not bool
        or any(type(state.get(key)) is not int for key in ("vote_point", "winner", "loser"))
        or not isinstance(state.get("update_time"), str)
        or not state["update_time"]
    ):
        raise ContestRequestError("invalid_tutorial_contest_state")
    if state["vote_done"]:
        valid = state["offered"] and state["vote_point"] == 4 and {state["winner"], state["loser"]} == _SAMPLE_IDS
    else:
        valid = state["vote_point"] == 5 and state["winner"] == state["loser"] == 0
    if not valid:
        raise ContestRequestError("invalid_tutorial_contest_state")
    return state


def _entries(account: Mapping[str, object]) -> dict:
    entries = account.get(_PRACTICE_ENTRIES, {})
    if not isinstance(entries, dict) or entries.keys() - _PRACTICE_FRAMES:
        raise ContestRequestError("invalid_photo_practice_entries")
    for entry in entries.values():
        if (
            not isinstance(entry, dict) or not _valid_card_id(entry.get("u_id"))
            or type(entry.get("update_time")) is not int or not 0 <= entry["update_time"] < 2**63
        ):
            raise ContestRequestError("invalid_photo_practice_entries")
    if len({entry["u_id"] for entry in entries.values()}) != len(entries):
        raise ContestRequestError("invalid_photo_practice_entries")
    return dict(entries)


def contest_scope(account: dict, season: int) -> dict:
    """Keep practice entries private when a timed event starts, and vice versa."""
    scoped = dict(account)
    scoped.pop(_PRACTICE_ENTRIES, None)
    scoped.pop(_PRACTICE_SHARES, None)
    timed = account.get("scheduled_contest", {})
    if timed.get("season") == season:
        for key in (_PRACTICE_ENTRIES, _PRACTICE_SHARES):
            if key in timed:
                scoped[key] = dict(timed[key])
    return scoped


def save_contest_scope(account: dict, scoped: dict, season: int) -> None:
    event = {"season": season}
    for key in (_PRACTICE_ENTRIES, _PRACTICE_SHARES):
        if key in scoped:
            event[key] = scoped[key]
    account["scheduled_contest"] = event


def public_season_ids(row, season: int) -> None:
    """Translate the two practice aliases in every nested status and card row."""
    if isinstance(row, dict):
        if row.get("season_id") in (PRACTICE_SEASON_ID, PRACTICE_RANKING_ID):
            row["season_id"] = season + int(row["season_id"] == PRACTICE_RANKING_ID)
        for child in row.values():
            public_season_ids(child, season)
    elif isinstance(row, list):
        for child in row:
            public_season_ids(child, season)


def shared_practice_photos(accounts, starter_cards, effective_cards, *, season=None):
    """Read only explicitly published photos from registered, still-owning accounts."""
    for path, account in accounts:
        if season is not None:
            account = contest_scope(account, season)
        shares = account.get(_PRACTICE_SHARES)
        if (not isinstance(shares, dict) or not shares or "key_material" not in account
                or account.get("tutorial_count", _TUTORIAL_END) != _TUTORIAL_END):
            continue
        entries = _entries(account)
        owned = {card["u_id"] for card in effective_cards(starter_cards, account)}
        for frame, share in shares.items():
            entry = entries.get(frame)
            if (entry is None or not isinstance(share, dict) or entry["u_id"] not in owned
                    or share.get("u_id") != entry["u_id"]):
                continue
            submission, photo = share.get("id"), share.get("photo")
            if not isinstance(submission, str) or not re.fullmatch(r"[0-9a-f]{32}", submission):
                continue
            if (not isinstance(photo, dict) or photo.keys() != set(_PHOTO_FIELDS)
                    or type(photo["costume_id"]) is not int or photo["costume_id"] <= 0
                    or any(type(value) not in (int, float) or not -1e8 < value < 1e8 or not isfinite(value)
                           for value in photo.values())):
                continue
            # A pre-created profile can have a storage filename different from
            # its authenticated player ID. Match the voter used by LocalProfiles.
            player = account.get("guest_slot") or account.get("client_id", path.stem)
            owner = player if season is None else f"{season}:{player}"
            yield submission, owner, int(frame), photo


def _withdraw_practice_photo(account: dict, frame: str) -> None:
    shares = account.get(_PRACTICE_SHARES)
    if shares is not None:
        shares.pop(frame, None)
        if not shares:
            account.pop(_PRACTICE_SHARES)


def _share_practice_photo(account: dict, frame: str, card: Mapping[str, object]) -> None:
    shares = account.setdefault(_PRACTICE_SHARES, {})
    photo = {field: card.get(field, 0) for field in _PHOTO_FIELDS}
    previous = shares.get(frame)
    if previous is None or (previous["u_id"], previous["photo"]) != (card["u_id"], photo):
        shares[frame] = {"id": uuid4().hex, "u_id": card["u_id"], "photo": photo}


def _practice_entry_reply(
    path: str, parameters: Mapping[str, object], account: dict,
    owned_cards: Iterable[Mapping[str, object]], now: datetime | None, *, share_practice: bool,
) -> dict:
    entries = _entries(account)
    cards = {card["u_id"]: card for card in owned_cards}
    if path == GET_CONTEST:
        total = sum(entry["u_id"] in cards for entry in entries.values())
        return _contest_status(PRACTICE_SEASON_ID, points=0, entrants=total, timestamp=_timestamp(now))
    if path == ENTRIES:
        rows = [
            dict(
                cards[entry["u_id"]], id=int(frame), member_id=1, season_id=PRACTICE_SEASON_ID,
                frame_num=int(frame), match_cnt=0, win_cnt=0, non_payment_cnt=0,
                update_time=entry["update_time"], contest_rank=0,
            )
            for frame, entry in sorted(entries.items()) if entry["u_id"] in cards
        ]
        return {"data": {"acount_record_contest_card": rows}}

    frame = str(_uint32(parameters, "frame_num"))
    if frame not in _PRACTICE_FRAMES:
        raise ContestRequestError("invalid_contest_frame_num")
    if path == RESET_ENTRY:
        _withdraw_practice_photo(account, frame)
        if frame in entries:
            del entries[frame]
            if entries:
                account[_PRACTICE_ENTRIES] = entries
            else:
                account.pop(_PRACTICE_ENTRIES)
        return {"data": {}}

    card_id = parameters.get("u_id")
    if not _valid_card_id(card_id):
        raise ContestRequestError("invalid_contest_u_id")
    if _uint32(parameters, "clear_mission_id"):
        raise ContestRequestError("photo_practice_mission_unavailable")
    if card_id not in cards:
        raise ContestRequestError("photo_practice_card_not_owned")
    if entries.get(frame, {}).get("u_id") == card_id:
        if share_practice:
            _share_practice_photo(account, frame, cards[card_id])
        return {"data": {}}
    if any(entry["u_id"] == card_id for entry in entries.values()):
        raise ContestRequestError("photo_practice_card_already_entered")

    instant = datetime.now(timezone.utc) if now is None else now
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    entries[frame] = {"u_id": card_id, "update_time": int(instant.timestamp())}
    account[_PRACTICE_ENTRIES] = entries
    if share_practice:
        _share_practice_photo(account, frame, cards[card_id])
    else:
        _withdraw_practice_photo(account, frame)
    return {"data": {}}


def _practice_reply(path: str) -> dict:
    if path == VOTE:
        raise ContestRequestError("no_local_contest_matchup")
    if path == CHECK_CONTEST:
        return {"data": {"get_point": 0}}
    if path == RANKING:
        return {"data": {"tops": [], "min": []}}
    return {"data": {}}


def contest_reply(
    path: str, parameters: Mapping[str, object], account: dict, *,
    owned_cards: Iterable[Mapping[str, object]] = (),
    tutorial_ready: bool = False, now: datetime | None = None, share_practice: bool = False,
) -> dict:
    """Dispatch under the authenticated guest's inventory lock.

    The caller supplies effective owned cards from the same account draft, and
    verified completion of battle and growth for the donor tutorial.
    """
    if path not in CONTEST_ROUTES:
        raise KeyError(path)
    season = _uint32(parameters, "season_id")
    if path == PICK_UP and not isinstance(parameters.get("excluded_ids"), str):
        raise ContestRequestError("invalid_contest_excluded_ids")
    marker = account.get("tutorial_count", _TUTORIAL_END)
    if season == PRACTICE_SEASON_ID or (path, season) == (RANKING, PRACTICE_RANKING_ID):
        if marker != _TUTORIAL_END:
            raise ContestRequestError("local_photo_practice_locked")
        if path in _ENTRY_ROUTES or path == GET_CONTEST:
            return _practice_entry_reply(path, parameters, account, owned_cards, now, share_practice=share_practice)
        return _practice_reply(path)
    if season != TUTORIAL_SEASON_ID or path in _ENTRY_ROUTES or path == RANKING:
        raise ContestRequestError("unknown_contest_season")

    state = _tutorial_state(account)
    if path == VOTE:
        winner = _uint32(parameters, "win_record_id")
        loser = _uint32(parameters, "lose_record_id")
        if {winner, loser} != _SAMPLE_IDS:
            raise ContestRequestError("invalid_tutorial_contest_matchup")
        if state is not None and state["vote_done"]:
            if (winner, loser) != (state["winner"], state["loser"]):
                raise ContestRequestError("tutorial_contest_already_voted")
            return {"data": {}}
    post_vote_read = (
        marker == _TUTORIAL_END and state is not None and state["vote_done"]
        and path in (PICK_UP, CHECK_CONTEST, GET_CONTEST)
    )
    if (not tutorial_ready or marker != _TUTORIAL_START) and not post_vote_read:
        raise ContestRequestError("tutorial_contest_locked")

    if path == VOTE:
        if state is None or not state["offered"]:
            raise ContestRequestError("tutorial_contest_matchup_not_offered")
        account[_TUTORIAL_STATE] = dict(
            state, vote_point=4, vote_done=True, winner=winner, loser=loser, update_time=_timestamp(now),
        )
        account["tutorial_count"] = _TUTORIAL_END
        return {"data": {}}

    if state is None:
        state = {
            "vote_point": 5, "offered": False, "vote_done": False, "winner": 0, "loser": 0,
            "update_time": _timestamp(now),
        }
        account[_TUTORIAL_STATE] = state
    if path == GET_CONTEST:
        return _contest_status(
            season, points=state["vote_point"], entrants=len(_SAMPLES), timestamp=state["update_time"],
        )
    if path == CHECK_CONTEST:
        return {"data": {"get_point": 0}}
    if path == PICK_UP:
        # The client refreshes the match after accepting the final tutorial vote.
        if not state["offered"]:
            state["offered"] = True
        return {"data": {
            "first_contest_card": _contestant(*_SAMPLES[0]),
            "second_contest_card": _contestant(*_SAMPLES[1]),
        }}
    return {"data": {}}


def _season(*, season_id: int, title: str, description: str, deadline: str, previous: int) -> dict:
    return {
        "id": season_id, "title": title,
        "character_id": "0", "costume_id": "0", "pose_id": "0", "background_id": "0", "accessory_id": "0",
        "old_season_id": previous, "description": description, "contest_start_time": "2017-11-15 15:00:00",
        "contest_end_time": deadline, "open_ranking_time": deadline, "over_public_time": deadline, "debug_fg": 0,
    }


def timed_season_rows(rows: list, event: TimedContest) -> list:
    """The original Ranking button queries the open season's previous ID."""
    season = _season(season_id=event.season, title=event.title, description=event.description,
                     deadline=_utc(event.end), previous=event.season + 1)
    season["contest_start_time"] = _utc(event.start)
    ranking = _season(season_id=event.season + 1, title=event.title, description=event.description,
                      deadline=_utc(event.start - 1), previous=0)
    ranking["contest_start_time"] = _utc(max(0, event.start - 86400))
    return [next(row for row in rows if row["id"] == TUTORIAL_SEASON_ID), season, ranking]


def with_photo_contest(catalog: RevivalCatalog, *, english: bool, local_practice: bool = False) -> RevivalCatalog:
    """Append the recovered tutorial season and the local practice season."""
    count = msgpack.unpackb(catalog.master_count_payload, raw=False, strict_map_key=False)
    table_ids = count["data"]["id"]
    if (
        not isinstance(table_ids, list) or any(type(value) is not int for value in table_ids)
        or len(table_ids) != len(catalog.tables) or set(table_ids) != catalog.tables.keys()
        or CONTEST_MASTER_ID in catalog.tables
    ):
        raise ValueError("Expected the unextended Revival master table index.")

    required = {
        1: {row[1] for row in _SAMPLES},
        4: {_POSE_ID}, 5: {row[2] for row in _SAMPLES}, 6: {_BACKGROUND_ID}, 7: {_ACCESSORY_ID},
    }
    tables = {}
    for table_id in table_ids:
        table = catalog.tables[table_id]
        data = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)
        if table_id in required and not required[table_id] <= {row["id"] for row in data["data"]["data"]}:
            raise ValueError(f"Missing source templates for the photo contest in master table {table_id}.")
        # Existing clients compare the catalog revision before asking for new IDs.
        revision = str(int(table.revision) + _REVISION_OFFSET + int(local_practice))
        data["data"]["last_date"] = revision
        tables[table_id] = replace(table, revision=revision, payload=msgpack.packb(data, use_bin_type=False))
    if not required.keys() <= tables.keys():
        raise ValueError("Missing source master tables for the photo contest.")

    rows = [
        _season(
            season_id=TUTORIAL_SEASON_ID, title="Tutorial Contest" if english else "チュートリアルコンテスト",
            description="", deadline="9999-12-31 23:59:00", previous=1,
        ),
        _season(
            season_id=PRACTICE_SEASON_ID,
            title="Local Photo Practice" if english else "ローカル撮影練習",
            description=(
                ("Enter a photo to share it locally." if english else "参加すると写真をローカルで共有します。")
                if local_practice else
                ("Local preview of the Photo Contest." if english else "グラビアコンテストのローカルプレビューです。")
            ),
            deadline="2037-12-31 23:59:00", previous=PRACTICE_RANKING_ID if local_practice else 0,
        ),
    ]
    if local_practice:
        # While 9900 is open, the stock Ranking control asks for its previous season ID.
        # This expired display row is a local alias for active practice standings.
        rows.append(_season(season_id=PRACTICE_RANKING_ID,
                            title="Practice Standings" if english else "練習ランキング",
                            description="", deadline="2017-11-16 00:00:00", previous=0))
    revision = tables[table_ids[0]].revision
    payload = msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False)
    tables[CONTEST_MASTER_ID] = MasterTable(CONTEST_MASTER_ID, revision, len(rows), payload)
    extended_count = msgpack.packb({"data": {"id": [*table_ids, CONTEST_MASTER_ID]}}, use_bin_type=False)
    return RevivalCatalog(extended_count, MappingProxyType(tables))
