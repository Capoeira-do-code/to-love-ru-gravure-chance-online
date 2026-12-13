"""Shared local Photo Practice standings, offers and vote receipts."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
import re
import sqlite3

from local_photo_contest import (
    CHECK_CONTEST, GET_CONTEST, PICK_UP, PRACTICE_RANKING_ID, PRACTICE_SEASON_ID,
    RANKING, SET_CONTEST, VOTE, ContestRequestError, _contest_status, _uint32,
)


PRACTICE_PUBLIC_ROUTES = frozenset((SET_CONTEST, GET_CONTEST, CHECK_CONTEST, PICK_UP, VOTE, RANKING))
_MAX_VOTE_ENERGY = 10
_VOTE_RECOVERY_SECONDS = 3600
_TOP_RANKS = 10
_PUBLIC_RECORD_BASE = 990_000_000

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS contest_submission (
        id INTEGER PRIMARY KEY AUTOINCREMENT CHECK (id BETWEEN 1 AND 3304967295),
        submission TEXT NOT NULL UNIQUE
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_energy (
        voter TEXT PRIMARY KEY, points INTEGER NOT NULL CHECK (points BETWEEN 0 AND {_MAX_VOTE_ENERGY}),
        anchor INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS contest_offer (
        voter TEXT PRIMARY KEY, first INTEGER NOT NULL, second INTEGER NOT NULL,
        CHECK (first < second)
    )""",
    """CREATE TABLE IF NOT EXISTS contest_vote (
        voter TEXT NOT NULL, first INTEGER NOT NULL, second INTEGER NOT NULL,
        winner INTEGER NOT NULL CHECK (winner IN (first, second)),
        PRIMARY KEY (voter, first, second), CHECK (first < second)
    )""",
    # Keep the original four-column receipts readable by older game servers.
    """CREATE TABLE IF NOT EXISTS contest_vote_time (
        voter TEXT NOT NULL, first INTEGER NOT NULL, second INTEGER NOT NULL,
        created INTEGER NOT NULL, PRIMARY KEY (voter, first, second)
    )""",
    "CREATE INDEX IF NOT EXISTS contest_by_player ON contest_vote(substr(voter,-32))",
)


@dataclass(frozen=True)
class _Entry:
    owner: str
    frame: int
    photo: dict


def _time_text(instant: int) -> str:
    return datetime.fromtimestamp(instant, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _exclusions(text: object) -> set[int]:
    # The client's getContestExcludedIds appends decimal record IDs with commas.
    if not isinstance(text, str) or len(text) > 8192:
        raise ContestRequestError("invalid_contest_excluded_ids")
    ids = set()
    for part in filter(None, text.split(",")):
        if not re.fullmatch(r"[0-9]{1,10}", part) or not 0 < int(part) < 2**32:
            raise ContestRequestError("invalid_contest_excluded_ids")
        ids.add(int(part))
    return ids


def _energy(db: sqlite3.Connection, voter: str, now: int) -> tuple[int, int]:
    row = db.execute("SELECT points, anchor FROM contest_energy WHERE voter=?", (voter,)).fetchone()
    if row is None:
        return _MAX_VOTE_ENERGY, now
    points, anchor = row
    elapsed = max(now - anchor, 0) // _VOTE_RECOVERY_SECONDS
    points = min(points + elapsed, _MAX_VOTE_ENERGY)
    return points, now if points == _MAX_VOTE_ENERGY else anchor + elapsed * _VOTE_RECOVERY_SECONDS


def _scores(db: sqlite3.Connection) -> dict[int, tuple[int, int]]:
    return {record: (matches, wins) for record, matches, wins in db.execute(
        """SELECT record, COUNT(*), SUM(won) FROM (
            SELECT first AS record, first = winner AS won FROM contest_vote
            UNION ALL SELECT second, second = winner FROM contest_vote
        ) GROUP BY record"""
    )}


class LocalPhotoPractice:
    def __init__(self, state_dir: Path, *, english: bool):
        self._database = state_dir / "contest-practice.sqlite3"
        self._english = english

    @contextmanager
    def transaction(self, shares):
        """One snapshot of eligible cards and ballots for both game and Club."""
        with closing(sqlite3.connect(self._database, timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for query in _SCHEMA:
                db.execute(query)
            yield db, self._active_entries(db, shares)

    def reply(self, path: str, parameters, voter: str, shares, *, now: datetime | None = None) -> dict:
        season = _uint32(parameters, "season_id")
        if season != PRACTICE_SEASON_ID and (path, season) != (RANKING, PRACTICE_RANKING_ID):
            raise ContestRequestError("unknown_contest_season")
        if path == CHECK_CONTEST:
            # Current local voting awards ranking only. Stock checks this independent currency field.
            return {"data": {"get_point": 0}}
        if path == SET_CONTEST:
            return {"data": {}}
        instant = datetime.now(timezone.utc) if now is None else now
        stamp = int(instant.timestamp())
        with self.transaction(shares) as (db, entries):
            if path == GET_CONTEST:
                points, anchor = _energy(db, voter, stamp)
                status = _contest_status(season, points=points, entrants=len(entries), timestamp=_time_text(stamp))
                status["data"]["acount_record_contest"]["recover_point_time"] = _time_text(anchor)
                return status
            if path == RANKING:
                return self._ranking(db, season, voter, entries)
            if path == PICK_UP:
                excluded = _exclusions(parameters.get("excluded_ids"))
                pair = self.offer(db, voter, entries, stamp, excluded=excluded)
                return self._pair(entries, pair, _scores(db)) if pair else {"data": {}}
            if path == VOTE:
                self.vote(db, parameters, voter, entries, stamp)
                return {"data": {}}
        raise ContestRequestError("unknown_contest_operation")

    @staticmethod
    def _active_entries(db: sqlite3.Connection, shares) -> dict[int, _Entry]:
        entries = {}
        for submission, owner, frame, photo in shares:
            row = db.execute("SELECT id FROM contest_submission WHERE submission=?", (submission,)).fetchone()
            if row is None:
                record = db.execute("INSERT INTO contest_submission(submission) VALUES (?)", (submission,)).lastrowid
            else:
                record = row[0]
            record += _PUBLIC_RECORD_BASE
            if record in entries:
                raise ContestRequestError("duplicate_contest_submission")
            entries[record] = _Entry(owner, frame, photo)
        return entries

    def _display_name(self, record: int) -> str:
        label = "Local entry" if self._english else "作品"
        return f"{label} {record - _PUBLIC_RECORD_BASE}"

    @staticmethod
    def _card(record: int, entry: _Entry, season: int, scores: dict[int, tuple[int, int]]) -> dict:
        matches, wins = scores.get(record, (0, 0))
        return dict(entry.photo, id=record, member_id=record, season_id=season, frame_num=entry.frame,
                    match_cnt=matches, win_cnt=wins, non_payment_cnt=0,
                    u_id=record, picture_id=0, picture_create_time=0, picture_update_time=0,
                    level=1, skill_level=1, update_picture=True, update_time=0)

    def _pair(self, entries: dict[int, _Entry], pair: tuple[int, int], scores) -> dict:
        return {"data": {
            label: {"contest_card": self._card(record, entries[record], PRACTICE_SEASON_ID, scores),
                    "name": self._display_name(record), "friend_code": 0}
            for label, record in zip(("first_contest_card", "second_contest_card"), pair, strict=True)
        }}

    @staticmethod
    def offer(db, voter, entries, stamp, *, excluded=(), skip=None):
        """A Club skip rotates to the next eligible pair without recording a vote."""
        if _energy(db, voter, stamp)[0] == 0:
            return None
        eligible = {record for record, entry in entries.items() if entry.owner != voter and record not in excluded}
        voted = set(db.execute("SELECT first, second FROM contest_vote WHERE voter=?", (voter,)))
        current = db.execute("SELECT first, second FROM contest_offer WHERE voter=?", (voter,)).fetchone()
        valid = (current is not None and set(current) <= eligible and current not in voted
                 and entries[current[0]].owner != entries[current[1]].owner)
        if skip is not None and (skip != current or not valid):
            raise ContestRequestError("no_local_contest_matchup")
        if valid and not skip:
            return current
        # Walk once, wrapping around if the skipped matchup was last.
        pair = None
        for candidate in combinations(sorted(eligible), 2):
            if candidate in voted or entries[candidate[0]].owner == entries[candidate[1]].owner or candidate == skip:
                continue
            if not skip or candidate > skip:
                pair = candidate
                break
            if pair is None:
                pair = candidate
        if pair is None:
            if skip:
                return current
            if current is not None:
                db.execute("DELETE FROM contest_offer WHERE voter=?", (voter,))
            return None
        db.execute("INSERT OR REPLACE INTO contest_offer VALUES (?, ?, ?)", (voter, *pair))
        return pair

    @staticmethod
    def vote(db, parameters, voter, entries, stamp):
        winner = _uint32(parameters, "win_record_id")
        loser = _uint32(parameters, "lose_record_id")
        first, second = sorted((winner, loser))
        if first == 0 or first == second:
            raise ContestRequestError("invalid_contest_matchup")
        receipt = db.execute("SELECT winner FROM contest_vote WHERE voter=? AND first=? AND second=?",
                             (voter, first, second)).fetchone()
        if receipt is not None:
            if receipt == (winner,):
                return False
            raise ContestRequestError("contest_matchup_already_voted")
        offer = db.execute("SELECT first, second FROM contest_offer WHERE voter=?", (voter,)).fetchone()
        if offer != (first, second) or first not in entries or second not in entries:
            raise ContestRequestError("no_local_contest_matchup")
        owners = {entries[first].owner, entries[second].owner}
        if len(owners) != 2 or voter in owners:
            raise ContestRequestError("no_local_contest_matchup")
        points, anchor = _energy(db, voter, stamp)
        if not points:
            raise ContestRequestError("no_contest_vote_energy")
        db.execute("INSERT INTO contest_vote VALUES (?, ?, ?, ?)", (voter, first, second, winner))
        db.execute("INSERT INTO contest_vote_time VALUES (?, ?, ?, ?)", (voter, first, second, stamp))
        db.execute("INSERT OR REPLACE INTO contest_energy VALUES (?, ?, ?)", (voter, points - 1, anchor))
        db.execute("DELETE FROM contest_offer WHERE voter=?", (voter,))
        return True

    def _ranking(self, db, season, voter, entries):
        scores = _scores(db)
        scored = sorted((record for record in entries if record in scores),
                        key=lambda record: (-scores[record][1], record))
        tops, own = [], []
        for rank, record in enumerate(scored, start=1):
            entry = entries[record]
            if rank <= _TOP_RANKS or entry.owner == voter:
                row = dict(self._card(record, entry, season, scores), rank=rank, user_name=self._display_name(record))
                target = tops if rank <= _TOP_RANKS else own
                target.append(row)
        return {"data": {"tops": tops, "min": own}}
