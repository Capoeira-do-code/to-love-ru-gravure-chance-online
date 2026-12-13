"""Player Club access to the game's real photo contests, under the profile lock."""
from base64 import b64encode
from copy import deepcopy
from datetime import datetime, timezone
from time import time

import player_collection as game
from local_activity import activity
from local_card_enhancement import owned_cards
from local_photo_contest import (
    PRACTICE_SEASON_ID, RESET_ENTRY, SET_ENTRY, ContestRequestError,
    _entries, contest_reply, contest_scope, save_contest_scope, shared_practice_photos,
)
from local_photo_practice import (
    _MAX_VOTE_ENERGY, _PUBLIC_RECORD_BASE, _VOTE_RECOVERY_SECONDS, _energy, _scores,
)
from local_server_events import scheduled_contest
from profile_store import AccountError, write_record

OPS = frozenset(("contests", "contestEntry", "contestVote", "contestSkip"))
_PARAMS = {
    "contestEntry": {"season", "frame", "card", "previous"},
    "contestVote": {"season", "winner", "loser"},
    "contestSkip": {"season", "first", "second"},
}
_PAGE = 20
_SAFE_INT = 2**53 - 1


def _wire_id(uid):
    # Native card UIDs may exceed JavaScript's exact integer range.
    return uid if uid <= _SAFE_INT else str(uid)


def _card_id(value):
    from player_club import _number
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 20:
        uid = int(value)
        if _SAFE_INT < uid < 2**64 and str(uid) == value:
            return uid
    return _number(value, 0, _SAFE_INT)


def _submit(profiles, viewer, path, account, event, args, now):
    from player_club import _number
    frame = _number(args["frame"], 1, 5)
    card, previous = _card_id(args["card"]), _card_id(args["previous"])
    scoped = contest_scope(account, event.season) if event else account
    current = _entries(scoped).get(str(frame), {}).get("u_id", 0)
    if current == card and (not card or current != previous):
        return
    if previous != current:
        raise AccountError("This slot changed. Refresh your entries before editing it.")
    # Validate against current ownership, duplicate and slot rules in the native handler.
    draft = deepcopy(scoped)
    contest_reply(SET_ENTRY if card else RESET_ENTRY,
                  dict(season_id=PRACTICE_SEASON_ID, frame_num=frame, u_id=card, clear_mission_id=0),
                  draft, owned_cards=owned_cards(profiles.starter_cards, account),
                  share_practice=True, now=datetime.fromtimestamp(now, timezone.utc))
    if draft == scoped:
        return
    if event:
        save_contest_scope(account, draft, event.season)
    else:
        account.clear()
        account.update(draft)
    write_record(path, account)
    activity(profiles.store, viewer, "Photo entered" if card else "Photo withdrawn",
             f"{event.title if event else 'Photo practice'} · Slot {frame}")


def _history(db, viewer, start):
    # Receipts predate timestamps. Keep them, without guessing when they happened.
    where = "substr(v.voter,-32)=? AND (v.voter=? OR substr(v.voter,-33,1)=':')"
    total = db.execute("SELECT count(*) FROM contest_vote v WHERE " + where, (viewer, viewer)).fetchone()[0]
    rows = db.execute("""SELECT v.voter, v.first, v.second, v.winner, t.created FROM contest_vote v
        LEFT JOIN contest_vote_time t USING(voter,first,second) WHERE """ + where +
        " ORDER BY v.rowid DESC LIMIT ? OFFSET ?", (viewer, viewer, _PAGE, start))
    history = []
    for voter, first, second, winner, created in rows:
        season = int(voter.split(":")[0]) if ":" in voter else PRACTICE_SEASON_ID
        history.append(dict(season=season, time=created, winner=winner - _PUBLIC_RECORD_BASE,
                            other=(second if first == winner else first) - _PUBLIC_RECORD_BASE))
    return dict(history=history, total=total, start=start, size=_PAGE)


def _choices(profiles, account, viewer, club, event):
    scoped = contest_scope(account, event.season) if event else account
    choices = []
    frames = {row["u_id"]: int(frame) for frame, row in _entries(scoped).items()}
    # Only the owner sees their own card identifiers and verified capture flags.
    captures = dict(club.execute("SELECT card,scene FROM card_captures WHERE owner=?", (viewer,)))
    keys = game.shot_keys(profiles, account, set(captures))
    for card in owned_cards(profiles.starter_cards, account):
        uid = card["u_id"]
        row = game._scene(profiles, card)
        row.update(id=_wire_id(uid), frame=frames.get(uid), level=card.get("level", 1),
                   hasPhoto=uid in captures and keys.get(uid) == captures[uid] and uid <= 0xffffffff)
        choices.append(row)
    choices.sort(key=lambda c: (c["hasPhoto"], c["createdAt"]), reverse=True)
    return choices, {str(slot): _wire_id(uid) for uid, slot in frames.items()}


def _capture(club, profiles, accounts, viewer, relation, entry, event):
    """Only serve a permitted JPEG of the exact scene that was submitted."""
    from player_club import _allowed, _page
    owner = entry.owner.split(":")[-1]
    account = accounts[owner][1]
    if owner != viewer:
        page = _page(club, owner)
        friend = relation(viewer, owner) == "friend"
        if not all(_allowed(page, scope, False, friend) for scope in ("cards", "gallery")):
            return None
    scoped = contest_scope(account, event.season) if event else account
    uid = _entries(scoped)[str(entry.frame)]["u_id"]
    if uid >= 2**63:
        return None  # SQLite cannot contain a capture keyed by this unsigned UID.
    card = next((c for c in owned_cards(profiles.starter_cards, account) if c["u_id"] == uid), None)
    if card is None or any(card.get(k, 0) != value for k, value in entry.photo.items()):
        return None
    from local_card_creation import shot_signature
    return club.execute("""SELECT p.id FROM card_captures c JOIN game_photos p
                           ON p.id=c.photo AND p.owner=c.owner
                           WHERE c.owner=? AND c.card=? AND c.scene=?""",
                        (owner, uid, shot_signature(card))).fetchone()


def handle(service, club, op, args, accounts, viewer, relation):
    from player_club import _number, _choice
    profiles = service.profiles
    if viewer not in accounts:
        raise AccountError("Connect your player account first.")
    path, account = accounts[viewer]
    now = int(time())
    settings = profiles.live_settings.read()
    event = scheduled_contest(settings, now)
    practice = profiles.timed_contest if event else profiles.photo_practice
    season = event.season if event else PRACTICE_SEASON_ID
    tab = "entry" if op == "contestEntry" else "vote"
    start = 0
    if op == "contests":
        if args.keys() - {"tab", "start"}:
            raise AccountError("Invalid contest request.")
        tab = _choice(args.get("tab", tab), ("vote", "entry", "ranking", "history"))
        start = _number(args.get("start", 0), 0)
    elif op == "media":
        if args.keys() - {"contest", "id", "thumbnail"} or _number(args["contest"]) != season:
            raise AccountError("Photo unavailable.")
    elif args.keys() != _PARAMS[op] or _number(args.get("season")) != season:
        raise AccountError("This round has changed. Refresh the contest.")
    ready = account.get("tutorial_count", 7) == 7
    active = bool(profiles.photo_contest and practice and ready)
    if not active and op != "contests":
        raise AccountError("This contest is unavailable.")
    upcoming = settings["contest_start"] if settings["contest_title"] and settings["contest_start"] > now else None
    result = dict(active=active, locked=not ready, now=now, season=season if active else None,
                  title=event.title if event else "Photo practice" if practice else "Photo contest",
                  description=event.description if event else "", end=event.end if event else None,
                  upcoming=upcoming, upcomingTitle=settings["contest_title"] if upcoming else "")
    if not active:
        if tab == "history" and profiles.timed_contest:
            with profiles.timed_contest.transaction(()) as (db, _):
                result.update(_history(db, viewer, start))
        return result
    voter = f"{season}:{viewer}" if event else viewer
    try:
        if op == "contestEntry":
            _submit(profiles, viewer, path, account, event, args, now)
        shares = shared_practice_photos(accounts.values(), profiles.starter_cards, owned_cards,
                                        season=event.season if event else None)
        with practice.transaction(shares) as (db, entries):
            def picture(record):
                return _capture(club, profiles, accounts, viewer, relation, entries[record], event)

            def entry_info(record):
                # The game's public submission is a scene, not the private card or profile.
                scene = game._scene(profiles, dict(entries[record].photo, u_id=record))
                scene.pop("createdAt")
                return dict(scene, number=record - _PUBLIC_RECORD_BASE, hasPhoto=bool(picture(record)))

            if op == "media":
                record = _number(args.get("id"), 1, 0xffffffff)
                capture = picture(record) if record in entries else None
                if not capture:
                    raise AccountError("Photo unavailable.")
                field = "thumb" if args.get("thumbnail") is True else "data"
                raw = club.execute(f"SELECT {field} FROM game_photos WHERE id=?", capture).fetchone()[0]
                return {"data": b64encode(raw).decode(), "mime": "image/jpeg"}

            if op == "contestVote":
                vote = dict(win_record_id=args["winner"], lose_record_id=args["loser"])
                result["accepted"] = practice.vote(db, vote, voter, entries, now)
            energy, anchor = _energy(db, voter, now)
            result.update(energy=energy, maxEnergy=_MAX_VOTE_ENERGY, count=len(entries),
                          recovery=_VOTE_RECOVERY_SECONDS,
                          nextEnergy=anchor + _VOTE_RECOVERY_SECONDS if energy < _MAX_VOTE_ENERGY else None)
            owned = [record for record, entry in entries.items() if entry.owner == voter]
            scores = _scores(db) if owned else {}
            result["wins"] = sum(scores.get(record, (0, 0))[1] for record in owned)
            result["entered"] = len(owned)
            if tab == "vote":
                skip = None
                if op == "contestSkip":
                    skip = tuple(_number(args[k], 1, 0xffffffff) for k in ("first", "second"))
                pair = practice.offer(db, voter, entries, now, skip=skip)
                result["pair"] = [entry_info(record) for record in pair or ()]
                result["onlyPair"] = bool(skip and skip == pair)
            elif tab == "entry":
                result["choices"], result["slots"] = _choices(profiles, account, viewer, club, event)
                result["submitted"] = {str(entries[r].frame): dict(entry_info(r),
                    matches=scores.get(r, (0, 0))[0], wins=scores.get(r, (0, 0))[1]) for r in owned}
            elif tab == "ranking":
                ranks = practice._ranking(db, season, voter, entries)["data"]
                result["ranking"] = [dict(entry_info(row["id"]), rank=row["rank"], wins=row["win_cnt"],
                                          matches=row["match_cnt"], mine=row["id"] in owned)
                                     for row in ranks["tops"] + ranks["min"]]
            else:
                result.update(_history(db, viewer, start))
    except ContestRequestError as error:
        message = {
            "photo_practice_card_already_entered": "This card already has a slot.",
            "photo_practice_card_not_owned": "You no longer own this card.",
            "contest_matchup_already_voted": "You already voted on this pair.",
            "no_contest_vote_energy": "Vote energy is empty.",
        }.get(error.reason, "This matchup has changed. Refresh the contest.")
        raise AccountError(message) from error
    if result.get("accepted"):
        activity(profiles.store, viewer, "Contest vote", result["title"])
    return result
