"""Player pages. Caller holds the same profile lock as the native game."""
from base64 import b64encode, b64decode
from contextlib import closing, contextmanager
from hashlib import sha256
from io import BytesIO
import json
import re
import secrets
import sqlite3
from time import time, monotonic

import club_community as community

from PIL import Image
from local_activity import activity
from local_server_events import gem_request
from profile_store import AccountError, LAUNCHER_KEY_HASH, write_record

SCOPES = ("progress", "characters", "cards", "gallery", "inventory", "equipment", "friends", "groups", "wall")
THEMES = ("sakura", "ocean", "sunset", "mint", "night", "lemon")
COLORS = ("cream", "lilac", "pink", "blue", "mint", "peach")
DEFAULT = {"theme": "sakura", "bio": "", "stickers": [], "revision": 0,
           "privacy": {section: "public" for section in SCOPES}}
SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (owner TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS club_migrations (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS photos (id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL,
    caption TEXT NOT NULL, data BLOB NOT NULL, thumb BLOB NOT NULL, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS photo_owner ON photos(owner,id);
-- Existing desktop uploads are retained in storage only. A share must have
-- a matching native receipt to be visible, referenced, linked or served.
CREATE TABLE IF NOT EXISTS game_exports (
    photo INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
    owner TEXT NOT NULL, digest BLOB NOT NULL, UNIQUE(owner,digest)
);
CREATE VIEW IF NOT EXISTS game_photos AS
    SELECT p.* FROM photos p JOIN game_exports e ON e.photo=p.id AND e.owner=p.owner;
CREATE TABLE IF NOT EXISTS card_photos (
    owner TEXT NOT NULL, card INTEGER NOT NULL,
    photo INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    PRIMARY KEY(owner,card)
);
CREATE INDEX IF NOT EXISTS card_photo_source ON card_photos(photo);
-- Unverified links in the legacy card_photos table must never identify a scene.
CREATE TABLE IF NOT EXISTS card_captures (
    owner TEXT NOT NULL, card INTEGER NOT NULL, scene BLOB NOT NULL,
    photo INTEGER NOT NULL REFERENCES game_exports(photo) ON DELETE CASCADE,
    PRIMARY KEY(owner,card)
);
-- The 60-photo social gallery is independent of the number of cards a player owns.
-- Captures beyond that limit must never enter game_photos, Feed or contests.
CREATE TABLE IF NOT EXISTS card_album (
    id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, card INTEGER NOT NULL,
    scene BLOB NOT NULL, data BLOB NOT NULL, thumb BLOB NOT NULL, UNIQUE(owner,card)
);
CREATE TABLE IF NOT EXISTS clubs (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE,
    about TEXT NOT NULL, owner TEXT NOT NULL, theme TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS members (club INTEGER REFERENCES clubs(id) ON DELETE CASCADE,
    person TEXT NOT NULL, PRIMARY KEY(club,person));
CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY AUTOINCREMENT, club INTEGER REFERENCES clubs(id)
    ON DELETE CASCADE, sender TEXT NOT NULL, body TEXT NOT NULL, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS recent ON posts(club,id);
""" + community.SCHEMA


def initialize_database(db):
    """Run before the first Club request or native reward, whichever comes first."""
    db.executescript(SCHEMA)
    with db:
        if not db.execute("INSERT OR IGNORE INTO club_migrations VALUES('photo-pages-v1')").rowcount:
            return
        # An unsaved page could already contain private photos or rewards.
        # Keep those private and preserve every explicitly saved preference.
        legacy = dict(DEFAULT, privacy=dict.fromkeys(SCOPES, "private"))
        db.execute("""INSERT OR IGNORE INTO pages(owner,body)
                      SELECT owner,? FROM (SELECT owner FROM game_photos UNION SELECT owner FROM feed)""",
                   (json.dumps(legacy),))
        # Old versions deleted the feed row when its owner hid a post.
        # Restore its discussion target without listing it.
        restored = db.execute("""INSERT INTO feed(owner,created,kind,photo)
            SELECT p.owner,p.created,9,p.id FROM game_photos p
            LEFT JOIN feed f ON f.photo=p.id WHERE f.id IS NULL RETURNING id""").fetchall()
        db.executemany("INSERT INTO hidden_photos VALUES(?)", restored)


def _number(value, low=1, high=2**31 - 1):
    if type(value) is not int or not low <= value <= high:
        raise AccountError("Invalid selection. Refresh this page.")
    return value


def _crop(value):
    if not isinstance(value, dict):
        raise AccountError("Invalid crop.")
    return {"x": _number(value.get("x"), 0, 1000), "y": _number(value.get("y"), 0, 1000),
            "zoom": _number(value.get("zoom"), 100, 350)}


def _text(value, size, optional=False):
    if (type(value) is not str or len(value) > size or (not optional and not value.strip())
            or not value.replace("\n", "").isprintable() and value.strip()):
        raise AccountError(f"Use up to {size} printable characters.")
    return value.strip()


def _choice(value, choices):
    if not isinstance(value, str) or value not in choices:
        raise AccountError("Choose one of the available options.")
    return value


def _allowed(page, scope, mine, friend):
    return mine or page["privacy"][scope] == "public" or (friend and page["privacy"][scope] == "friends")


def _page(db, owner):
    row = db.execute("SELECT body FROM pages WHERE owner=?", (owner,)).fetchone()
    if not row:
        return {**DEFAULT, "stickers": [], "privacy": DEFAULT["privacy"].copy()}
    page = json.loads(row[0])
    # Pages saved before native sharing may still point to desktop uploads.
    # Keep the original data untouched and filter those references on read.
    allowed = {r[0] for r in db.execute("SELECT id FROM game_photos WHERE owner=?", (owner,))}
    for key in ("avatarId", "wallpaperId"):
        if page.get(key) not in allowed:
            page.pop(key, None)
            page.pop(key[:-2]+"Crop", None)
    page["stickers"] = [s for s in page["stickers"] if s["kind"] != "photo" or s["id"] in allowed]
    return page


def _save(db, owner, body):
    db.execute("INSERT OR REPLACE INTO pages VALUES(?,?)", (owner, json.dumps(body, separators=(",", ":"))))


def _edit(db, owner, arg):
    current = _page(db, owner)
    if _number(arg.get("revision"), 0) != current["revision"]:
        raise AccountError("Your page has changed. Reopen it before editing.")
    privacy, pieces = arg.get("privacy"), arg.get("stickers")
    if not isinstance(privacy, dict) or set(privacy) != set(SCOPES) or not isinstance(pieces, list) or len(pieces) > 24:
        raise AccountError("Check the sharing settings and keep up to 24 decorations.")
    updated = {"revision": current["revision"] + 1, "theme": _choice(arg.get("theme"), THEMES),
               "bio": _text(arg.get("bio"), 200, True), "stickers": [],
               "privacy": {k: _choice(privacy[k], ("private", "friends", "public")) for k in SCOPES}}
    for key in ("avatarId", "wallpaperId"):
        selection = arg.get(key)
        if selection is not None:
            selection = _number(selection)
            if not db.execute("SELECT 1 FROM game_photos WHERE id=? AND owner=?", (selection, owner)).fetchone():
                raise AccountError("Choose a picture from your gallery.")
            updated[key] = selection
            crop_key = key[:-2] + "Crop"
            crop = arg.get(crop_key)
            if crop is not None:
                updated[crop_key] = _crop(crop)
    for part in pieces:
        if not isinstance(part, dict):
            raise AccountError("Unknown decoration.")
        kind = _choice(part.get("kind"), ("photo", "note", "stamp"))
        item = {"kind": kind, "x": _number(part.get("x"), 0, 1000), "y": _number(part.get("y"), 0, 1000),
                "size": _number(part.get("size"), 12, 48), "tilt": _number(part.get("tilt"), -15, 15),
                "color": _choice(part.get("color"), COLORS)}
        if kind == "photo":
            item["id"] = _number(part.get("id"))
            if not db.execute("SELECT 1 FROM game_photos WHERE id=? AND owner=?", (item["id"], owner)).fetchone():
                raise AccountError("Choose a photo from your gallery.")
        else:
            item["text"] = _text(part.get("text"), 160 if kind == "note" else 8)
        updated["stickers"].append(item)
    _save(db, owner, updated)


def _jpeg(image, limit, quality):
    image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, "JPEG", quality=quality, optimize=True)
    return output.getvalue()


def _game_export(db, owner, source, capture=None):
    """Only invoked by authenticated native Share and verified card creation."""
    try:
        if not isinstance(source, str) or len(source) > 460000:
            raise ValueError
        encoded = b64decode(source, validate=True)
        if not encoded.endswith(b"\xff\xd9"):
            raise ValueError
        signature = sha256(encoded).digest()
        previous = db.execute("SELECT photo FROM game_exports WHERE owner=? AND digest=?",
                              (owner, signature)).fetchone()
        if previous:
            return {"photo": previous[0]}
        with Image.open(BytesIO(encoded), formats=("JPEG",)) as raw:
            # The game's 1024 x 1820 export is 9:16 with native/encoder rounding.
            if (not 64 <= raw.width < raw.height <= 1440 or raw.mode != "RGB"
                    or abs(16 * raw.width - 9 * raw.height) > 32):
                raise ValueError
            # Re-encode decoded pixels only. Never retain metadata or trailing bytes.
            picture = raw.convert("RGB")
            full = _jpeg(picture, 1440, 88)
            thumb = _jpeg(picture, 360, 82)
            if len(full) > 850_000:
                raise ValueError
    except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
        raise AccountError("Open Card Details and share the card again.") from None
    if db.execute("SELECT count(*) FROM game_exports WHERE owner=?", (owner,)).fetchone()[0] >= 60:
        if capture is not None:
            uid, scene = capture
            row = db.execute("INSERT OR REPLACE INTO card_album(owner,card,scene,data,thumb) VALUES(?,?,?,?,?)",
                             (owner, uid, scene, full, thumb)).lastrowid
            return {"photo": row, "private": True}
        raise AccountError("Your gallery holds 60 photos. Remove a photo to make space.")
    photo = db.execute("INSERT INTO photos(owner,caption,data,thumb,created) VALUES(?,?,?,?,?)",
                       (owner, "Photo card", full, thumb, int(time()))).lastrowid
    db.execute("INSERT INTO game_exports(photo,owner,digest) VALUES(?,?,?)", (photo, owner, signature))
    db.execute("INSERT INTO feed(owner,created,kind,photo) VALUES(?,?,9,?)", (owner, int(time()), photo))
    return {"photo": photo}


def _hash(token):
    return sha256(token.encode("ascii")).hexdigest()


class PlayerClub:
    def __init__(self, social, profiles):
        self.social, self.profiles = social, profiles
        self.file = social.store.directory.parent / "club.sqlite3"
        self.pairings, self.sessions = {}, {}
        self.initialized = False
        self.last_play = {}

    def launcher_status(self, client, account, binding=None):
        """Return a reference to the current portrait. JPEG bytes are fetched separately."""
        import player_collection as game
        with self._database() as db:
            page = _page(db, client)
            return {
                "playSeconds": self._play_seconds(db, client, binding),
                "leaderIcon": game.leader_icon(self.profiles, account),
                **{k: page[k] for k in ("avatarId", "avatarCrop") if k in page},
            }

    def play_seconds(self, client, binding=None):
        with self._database() as db:
            return self._play_seconds(db, client, binding)

    def _play_seconds(self, db, client, binding):
        # Only the launcher sync of a live, bound Android session advances
        # the clock. Cap gaps so a disconnect or sleep is never billed as play.
        if binding:
            now = monotonic()
            previous, start = self.last_play.get(client, (binding, now))
            elapsed = now - start if binding == previous else 0
            seconds = int(elapsed) if 0 < elapsed <= 30 else 0
            self.last_play[client] = (binding, start + seconds if 0 < elapsed <= 30 else now)
            if seconds:
                db.execute("INSERT INTO play_time VALUES(?,?) ON CONFLICT(owner) DO UPDATE "
                           "SET seconds=seconds+excluded.seconds", (client,seconds))
        return community.played(db, client)

    def _identity(self, action, viewer, op, args, entries, token):
        # Keep browser access separate from launcher keys and admin sessions.
        # Neither short-lived pairing codes nor sessions survive a server restart.
        now = time()
        for table in (self.pairings, self.sessions):
            for key, (client, digest, until) in list(table.items()):
                if until < now or client not in entries or entries[client][1].get(LAUNCHER_KEY_HASH) != digest:
                    del table[key]
        if action == "club":
            if op == "link":
                for key, info in list(self.pairings.items()):
                    if info[0] == viewer:
                        del self.pairings[key]
                code = secrets.token_hex(8).upper()
                self.pairings[_hash(code)] = (viewer, entries[viewer][1][LAUNCHER_KEY_HASH], now + 300)
                return {"pairing": code}
            if op == "revoke":
                for table in (self.sessions, self.pairings):
                    for key, info in list(table.items()):
                        if info[0] == viewer:
                            del table[key]
                return {"revoked": True}
            return viewer
        if op == "login":
            code = _text(args.get("pairing"), 32).upper().replace("-", "").replace(" ", "")
            pairing = self.pairings.pop(_hash(code), None) if re.fullmatch("[0-9A-F]{16}", code) else None
            if not pairing:
                raise AccountError("That code has expired or was already used. Request a new one in the launcher.")
            token = secrets.token_hex(32)
            owned = [key for key, info in self.sessions.items() if info[0] == pairing[0]]
            for key in owned[:-7]:
                del self.sessions[key]
            self.sessions[_hash(token)] = (*pairing[:2], now + 86400 * 7)
            return {"session": token}
        if token and (not isinstance(token, str) or not re.fullmatch("[0-9a-f]{64}", token)):
            raise AccountError("Invalid session.")
        key = _hash(token) if token else ""
        if op == "logout":
            self.sessions.pop(key, None)
            return {"signedOut": True}
        return self.sessions.get(key, (None,))[0]

    def request(self, request, entries, viewer=None):
        op, args = request.get("op"), request.get("params", {})
        if not isinstance(op, str) or not isinstance(args, dict):
            raise AccountError("Invalid player request.")
        identity = self._identity(request["action"], viewer, op, args, entries, request.get("session"))
        if isinstance(identity, dict):
            return identity
        viewer = identity
        if not viewer and op not in ("welcome", "profile", "people", "ranking", "media", "groups", "group", "icons", "topTrades", "topPhotos", "feed", "photo"):
            return {"signedOut": True, "error": "Connect your player account first."}
        if viewer:
            self.social.friends.note_activity(viewer)
        # A browser pairing or permission to see another player's gallery
        # never grants access to the underlying private camera and pose.
        if op == "cardScene":
            if request["action"] != "club" or not viewer or args.keys() != {"id"}:
                raise AccountError("Open your own card in the desktop launcher.")
            import player_collection as game
            return game.card_scene(self.profiles, entries[viewer][1], _number(args["id"], 1, 0xffffffff))
        with self._database() as db:
            return self._route(db, op, args, entries, viewer)

    def save_game_export(self, client, image, *, capture=None, account=None):
        # Deliberately separate from _route. Neither WebView nor browser API
        # messages can invoke this operation, even with a valid web session.
        with self._database() as db:
            if capture is None:
                return _game_export(db, client, image)
            import player_collection as game
            uid, signature = capture
            # Keep at most one private image per currently owned card. Never
            # trust a previous slot after selling, consuming or retaking a card.
            previous = dict(db.execute("SELECT card,scene FROM card_album WHERE owner=?", (client,)))
            keys = game.shot_keys(self.profiles, account, previous.keys() | {uid})
            if uid not in keys or keys[uid] != signature:
                raise AccountError("This shot no longer matches the saved card.")
            db.executemany("DELETE FROM card_album WHERE owner=? AND card=?",
                           [(client, k) for k, s in previous.items() if k == uid or keys.get(k) != s])
            saved = _game_export(db, client, image, capture)
            if not saved.get("private"):
                db.execute("INSERT OR REPLACE INTO card_captures(owner,card,scene,photo) VALUES(?,?,?,?)",
                           (client, uid, signature, saved["photo"]))
            return saved

    @contextmanager
    def _database(self):
        with closing(sqlite3.connect(self.file, timeout=3)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            if not self.initialized:
                initialize_database(db)
                self.initialized = True
            yield db

    def _route(self, db, op, args, entries, viewer):
        import player_collection as game
        social = self.social
        accounts = {c: r for c, (_, r) in entries.items()}
        if op == "icons":
            keys = args.get("keys")
            if not isinstance(keys, list) or len(keys) > 24:
                raise AccountError("Invalid icon request.")
            icons = {}
            total = 0
            for key in keys:
                if not isinstance(key, str) or not re.fullmatch(r"(-1|[01356]):[0-9]{1,9}", key):
                    continue
                image = game.icon(self.profiles, *map(int, key.split(":")))
                if image and total + len(image) < 1200000:
                    icons[key] = b64encode(image).decode()
                    total += len(image)
            return {"icons": icons}
        if viewer:
            path, account = entries[viewer]
            if op in ("gameLog", "purchaseHistory"):
                from local_activity import club_history
                return club_history(social.store, viewer, path, account, args, purchases=op == "purchaseHistory")
            if op in ("shop", "buy"):
                order = {"action": "coin_shop"}
                if op == "buy":
                    order = {"action": "buy_item", **{k: args.get(k) for k in ("offer", "quantity", "receipt")}}
                return social._coin_shop(viewer, path, account, order)
            if op in ("gems", "claim"):
                if op == "claim" and args.keys() != {"amount", "receipt"}:
                    raise AccountError("Only free gem claims are supported.")
                order = {"action": "gems"} if op == "gems" else {
                    "action": "buy_gems", "amount": args.get("amount"), "receipt": args.get("receipt")}
                result = gem_request(account, social.defaults, social.settings.read(), order, enabled=social.purchases_enabled)
                if op == "claim":
                    write_record(path, account)
                    activity(social.store, viewer, "Free Gems", f"+{order['amount']}", receipt=order["receipt"])
                return result
            if op == "gachas":
                return {"gachas": game.gachas(self.profiles, account)}
            if op == "draw":
                result = game.draw(self.profiles, viewer, path, account, args.get("offer"),
                                   args.get("quantity"), args.get("receipt"))
                if not result["replayed"]:
                    try:
                        community.record_draw(db, self.profiles, viewer,
                            [(r["kind"],r["id"]) for r in result["rewards"]], args["receipt"])
                    except sqlite3.Error:
                        import logging
                        logging.getLogger(__name__).exception("Failed to post draw to Club")
                return result
            if op == "edit":
                _edit(db, viewer, args)
                return {"ok": True}
            if op == "deletePhoto":
                photo = _number(args.get("id"))
                current = _page(db, viewer)
                if not db.execute("DELETE FROM photos WHERE id=? AND owner=? AND id IN (SELECT photo FROM game_exports)",
                                  (photo, viewer)).rowcount:
                    raise AccountError("Photo not found.")
                remaining = [s for s in current["stickers"] if s.get("id") != photo]
                page = {k:v for k,v in current.items() if not (k in ("avatarId", "wallpaperId") and v == photo)}
                for field in ("avatar","wallpaper"):
                    if field+"Id" not in page:
                        page.pop(field+"Crop", None)
                if len(remaining) < len(current["stickers"]) or page != current:
                    _save(db, viewer, dict(page, stickers=remaining, revision=current["revision"] + 1))
                return {"ok": True}

        state = social.friends.launcher_locked(accounts, viewer)
        members = state["members"]
        codes = {members[c]["code"]: c for c in accounts}
        active = social.friends.online()

        def relation(a, b):
            if not a or a == b:
                return ""
            edge = state["relations"].get(":".join(sorted((a, b))))
            if not edge:
                return ""
            return "friend" if edge["accepted"] else "sent" if edge["sender"] == a else "incoming"

        portraits = {}
        def person(client):
            person_data = {"name": accounts[client]["name"], "code": members[client]["code"],
                           "online": client in active, "relation": relation(viewer, client)}
            if client not in portraits:
                page = _page(db, client)
                portraits[client] = ({k:page[k] for k in ("avatarId","avatarCrop") if k in page}
                    if _allowed(page,"gallery",client == viewer,person_data["relation"]=="friend") else {})
            person_data.update(portraits[client])
            return person_data

        import club_contests
        if op in club_contests.OPS or (op == "media" and "contest" in args):
            return club_contests.handle(self, db, op, args, entries, viewer, relation)
        if op in community.FEED_OPS:
            owner = None
            if op == "feed" and "code" in args:
                owner = codes.get(_number(args["code"]))
                if owner is None:
                    raise AccountError("Player unavailable.")
            return community.feed(self, db, op, args, viewer, accounts, relation, person, owner=owner)
        if op == "media" and "group" in args:
            return community.group_media(db, _number(args["group"]), viewer, args)
        import club_trade
        if op in club_trade.OPS:
            return club_trade.handle(self, db, op, args, entries, viewer, person, relation)
        if op == "welcome":
            me = dict(person(viewer), **game.summary(self.profiles, viewer, accounts[viewer])) if viewer else None
            if me:
                me["playSeconds"] = community.played(db, viewer)
                me["leaderIcon"] = game.leader_icon(self.profiles, accounts[viewer])
                me["latestPhoto"] = db.execute("SELECT max(photo) FROM game_exports WHERE owner=?",
                                               (viewer,)).fetchone()[0]
                me["latestCard"] = db.execute("SELECT max(id) FROM card_album WHERE owner=?",
                                              (viewer,)).fetchone()[0]
            wallet = game.collection(self.profiles, viewer, accounts[viewer], ["wallet"])["wallet"] if me else None
            return {"me": me, "wallet": wallet,
                    "online": len(active.intersection(accounts)),
                    "players": len(accounts), "groups": db.execute("SELECT COUNT(*) FROM clubs").fetchone()[0]}
        if op in ("people", "ranking"):
            rows = []
            pages = {owner: json.loads(body) for owner, body in db.execute("SELECT owner,body FROM pages")}
            for client in accounts:
                page = pages.get(client, DEFAULT)
                visible = _allowed(page, "progress", viewer == client, relation(viewer, client) == "friend")
                if op == "ranking" and not visible:
                    continue
                item = person(client)
                if visible:
                    item["level"] = game.level(self.profiles, accounts[client])
                    if op == "ranking":
                        item["xp"] = game.experience(self.profiles, accounts[client])
                rows.append(item)
            rows.sort(key=lambda i: (-i["level"], -i["xp"], i["code"]) if op == "ranking" else
                      (not i["online"], i["name"].casefold(), i["code"]))
            if op == "ranking":
                for n, item in enumerate(rows, 1):
                    item["rank"] = n
            search = _text(args.get("search", ""), 50, True).casefold()
            matches = [r for r in rows if search in r["name"].casefold() or search in str(r["code"])]
            start = _number(args.get("start", 0), 0)
            return {"people": matches[start:start+60], "total": len(matches)}
        if op in ("friends", "friend", "send"):
            peer = codes.get(_number(args.get("code"))) if op != "friends" else None
            if op != "friends" and (not peer or peer == viewer):
                raise AccountError("Player unavailable.")
            if op == "friend":
                route = _choice(args.get("command"), ("add", "accept", "decline", "withdraw", "remove"))
                social.friends.change_locked(viewer, peer, route, state, accounts)
                activity(social.store, viewer, "Friendship", route)
            friends = [person(c) for c in accounts if relation(viewer, c)]
            allowed = {c for c in accounts if relation(viewer, c) == "friend"}
            if op == "send" and peer not in allowed:
                raise AccountError("Only confirmed friends can receive messages.")
            messages = social._messages(viewer, allowed, members, peer if op == "send" else None, args.get("text"))
            if op == "send":
                activity(social.store, viewer, "Private message sent")
            return {"friends": friends, "messages": messages}
        if op in ("groups", "group", "createGroup", "join", "leave", "post", "removePost", "deleteGroup", "editGroup", "likePost"):
            return self._groups(db, op, args, viewer, accounts, person)
        if op not in ("profile", "media"):
            raise AccountError("Unknown club action.")
        code = args.get("code")
        target = codes.get(_number(code)) if code is not None else viewer
        if not target:
            raise AccountError("Player unavailable.")
        page = _page(db, target)
        own = target == viewer
        friend = relation(viewer, target) == "friend"
        allowed = {scope for scope in SCOPES if _allowed(page, scope, own, friend)}
        if op == "media":
            if "gallery" not in allowed:
                raise AccountError("Private gallery.")
            photo_id = _number(args.get("id"), 1, 0xffffffff)
            if args.get("source") in ("card", "album"):
                if "cards" not in allowed or (args["source"] == "album" and not own):
                    raise AccountError("Private card collection.")
                result = game.photo(self.profiles, target, accounts[target], photo_id, db,
                                    thumbnail=args.get("thumbnail") is True, include_private=own)
                if not result:
                    raise AccountError("Photo unavailable.")
                return {"data": b64encode(result[0]).decode(), "mime": result[1]}
            if args.get("source", "game") != "game":
                raise AccountError("Photo unavailable.")
            row = db.execute("SELECT thumb,data FROM game_photos WHERE owner=? AND id=?", (target, photo_id)).fetchone()
            if not row:
                raise AccountError("Photo unavailable.")
            return {"data": b64encode(row[0 if args.get("thumbnail") is True else 1]).decode(), "mime":"image/jpeg"}
        result = {"person": person(target), "mine": own, "page": {"theme": page["theme"], "bio": page["bio"]}}
        if own:
            result["page"].update(revision=page["revision"], privacy=page["privacy"])
        if "wall" in allowed:
            result["page"]["stickers"] = [s for s in page["stickers"] if s["kind"] != "photo" or "gallery" in allowed]
        if "gallery" in allowed:
            if page.get("avatarId"):
                result["page"]["avatarId"] = page["avatarId"]
                if "avatarCrop" in page:
                    result["page"]["avatarCrop"] = page["avatarCrop"]
            if page.get("wallpaperId") and "wall" in allowed:
                result["page"]["wallpaperId"] = page["wallpaperId"]
                if "wallpaperCrop" in page:
                    result["page"]["wallpaperCrop"] = page["wallpaperCrop"]
            result["photos"] = community.gallery(db, target, viewer)
        if "friends" in allowed:
            result["friends"] = [person(c) for c in accounts if relation(target, c) == "friend"]
        if "groups" in allowed:
            result["groups"] = self._groups(db, "groups", {}, viewer, accounts, person, target)["groups"]
        sections = allowed.intersection(("progress","characters","cards","inventory","equipment","gallery"))
        # A visible custom gallery is not permission to enumerate a private
        # card album. Likewise, a public card must not reveal a hidden photo.
        if "cards" not in allowed:
            sections.discard("gallery")
        if own:
            # Private records are not shareable, even on a fully public page.
            sections.update(game.OWNER_SECTIONS)
        if sections:
            result.update(game.collection(self.profiles, target, accounts[target], sections=sections))
        if "progress" in result:
            result["progress"]["playSeconds"] = community.played(db, target)
        if not own and "inventory" in result:
            result["inventory"] = [row for row in result["inventory"] if row["id"] not in (1, 2)]
        if "gallery" in sections:
            links = db.execute(
                "SELECT c.card,c.photo,c.scene FROM card_captures c JOIN game_photos p ON p.id=c.photo AND p.owner=c.owner "
                "WHERE c.owner=?", (target,)).fetchall()
            private = dict(db.execute("SELECT card,scene FROM card_album WHERE owner=?", (target,))) if own else {}
            keys = game.shot_keys(self.profiles, accounts[target], {uid for uid, _, _ in links} | private.keys())
            images = {uid: photo for uid, photo, scene in links if keys.get(uid) == scene}
            album = images.keys() | {uid for uid, scene in private.items() if keys.get(uid) == scene}
            if own:
                result["photoCards"] = [card["id"] for card in result["cards"] if card["id"] in album]
            mapped = {photo: uid for uid, photo in images.items()}
            for picture in result["photos"]:
                if picture["id"] in mapped:
                    picture["card"] = mapped[picture["id"]]
            for row in result["cards"] + result["gallery"]:
                if row["id"] in album:
                    row["hasPhoto"] = True
                    if own and row["id"] in images:
                        row["photoId"] = images[row["id"]]
        return result

    def _groups(self, db, op, args, viewer, accounts, person, owner=None):
        def clubs():
            from_user = " AND EXISTS (SELECT 1 FROM members WHERE club=c.id AND person=?)" if owner else ""
            return [{"id": i, "name": n, "about": a, "theme": t, "count": count, "joined": bool(joined),
                     "owner": viewer == leader, **community.group_images(db,i)} for i,n,a,t,leader,count,joined in db.execute(
                         "SELECT c.id,c.name,c.about,c.theme,c.owner,count(m.person),max(m.person=?) "
                         "FROM clubs c LEFT JOIN members m ON m.club=c.id WHERE 1=1" + from_user +
                         " GROUP BY c.id ORDER BY count(m.person) DESC,c.id DESC", (viewer,owner) if owner else (viewer,))]
        if op == "groups":
            return {"groups": clubs()}
        if op == "createGroup":
            if db.execute("SELECT COUNT(*) FROM clubs WHERE owner=?", (viewer,)).fetchone()[0] >= 8:
                raise AccountError("You can own up to eight groups.")
            try:
                i = db.execute("INSERT INTO clubs(name,about,theme,owner,created) VALUES (?,?,?,?,?)",
                    (_text(args.get("name"), 36), _text(args.get("about"), 200, True),
                     _choice(args.get("theme"), THEMES), viewer, int(time()))).lastrowid
            except sqlite3.IntegrityError:
                raise AccountError("That group name is taken.") from None
            db.execute("INSERT INTO members VALUES(?,?)", (i,viewer))
            return {"id": i}
        i = _number(args.get("id"))
        row = db.execute("SELECT owner,name,about,theme FROM clubs WHERE id=?", (i,)).fetchone()
        if not row:
            raise AccountError("Group not found.")
        leader = row[0] == viewer
        joined = bool(db.execute("SELECT 1 FROM members WHERE club=? AND person=?", (i,viewer)).fetchone())
        if op == "join":
            db.execute("INSERT OR IGNORE INTO members VALUES(?,?)", (i,viewer))
        elif op == "leave" and not leader:
            db.execute("DELETE FROM members WHERE club=? AND person=?", (i,viewer))
        elif op == "deleteGroup" and leader:
            db.execute("DELETE FROM clubs WHERE id=?", (i,))
        elif op == "post" and joined:
            now = int(time())
            if db.execute("SELECT 1 FROM posts WHERE sender=? AND created>?", (viewer, now-2)).fetchone():
                raise AccountError("Wait a moment before posting again.")
            media = args.get("media")
            post = db.execute("INSERT INTO posts(club,sender,body,created) VALUES(?,?,?,?)",
                (i,viewer,_text(args.get("text",""),500,media is not None),now)).lastrowid
            if media is not None:
                community.attach(self.profiles, db, post, viewer, accounts[viewer], media)
        elif op == "editGroup" and leader:
            community.edit_group(db, i, viewer, args)
        elif op == "likePost" and joined:
            return community.like_post(db, i, viewer, args)
        elif op == "removePost" and joined:
            if not db.execute("DELETE FROM posts WHERE id=? AND club=? AND (sender=? OR ?)",
                              (_number(args.get("post")),i,viewer,leader)).rowcount:
                raise AccountError("You cannot remove that post.")
        elif op != "group":
            raise AccountError("This action requires group membership or ownership.")
        if op != "group":
            return {"ok": True}
        result = {"name":row[1], "about":row[2], "theme":row[3], "id":i, "owner":leader, "joined":joined,
                  "count":db.execute("SELECT count(*) FROM members WHERE club=?", (i,)).fetchone()[0]}
        result.update(community.group_images(db,i))
        if joined:
            result["members"] = [person(c) for c, in db.execute(
                "SELECT person FROM members WHERE club=? LIMIT 100",(i,)) if c in accounts]
            result["posts"] = [{"id":j, "author":person(sender), "text":body,"time":t,
                                **community.post_info(self.profiles, db, j, viewer)} for j,sender,body,t in
                               db.execute("SELECT id,sender,body,created FROM posts WHERE club=? ORDER BY id DESC LIMIT 100",
                                          (i,)) if sender in accounts]
        return result
