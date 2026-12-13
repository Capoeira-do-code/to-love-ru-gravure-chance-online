"""Club activity, group attachments and reactions. Media always refers to a native game export."""
from base64 import b64encode
from contextlib import closing
import logging
import sqlite3
from time import time

import player_collection as game
from profile_store import AccountError

# Auxiliary tables let existing profiles and group messages remain readable.
SCHEMA = """
CREATE TABLE IF NOT EXISTS play_time (
    owner TEXT PRIMARY KEY, seconds INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feed (
    id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, created INTEGER NOT NULL,
    kind INTEGER NOT NULL, item INTEGER, photo INTEGER UNIQUE REFERENCES photos(id) ON DELETE CASCADE,
    receipt TEXT, UNIQUE(owner,receipt));
CREATE INDEX IF NOT EXISTS feed_owner ON feed(owner,id);
CREATE TABLE IF NOT EXISTS hidden_photos (
    event INTEGER PRIMARY KEY REFERENCES feed(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS feed_likes (
    event INTEGER REFERENCES feed(id) ON DELETE CASCADE, sender TEXT NOT NULL, created INTEGER NOT NULL,
    PRIMARY KEY(event,sender));
CREATE INDEX IF NOT EXISTS weekly_likes ON feed_likes(created,event);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, event INTEGER REFERENCES feed(id) ON DELETE CASCADE,
    sender TEXT NOT NULL, body TEXT NOT NULL, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS discussion ON comments(event,id);
CREATE TABLE IF NOT EXISTS comment_likes (
    comment INTEGER REFERENCES comments(id) ON DELETE CASCADE, sender TEXT NOT NULL,
    PRIMARY KEY(comment,sender));
CREATE TABLE IF NOT EXISTS post_likes (
    post INTEGER REFERENCES posts(id) ON DELETE CASCADE, sender TEXT NOT NULL,
    PRIMARY KEY(post,sender));
CREATE TABLE IF NOT EXISTS group_art (
    club INTEGER PRIMARY KEY REFERENCES clubs(id) ON DELETE CASCADE,
    portrait INTEGER REFERENCES photos(id) ON DELETE SET NULL,
    cover INTEGER REFERENCES photos(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS group_crops (
    club INTEGER REFERENCES group_art(club) ON DELETE CASCADE,
    slot TEXT NOT NULL, photo INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    x INTEGER NOT NULL, y INTEGER NOT NULL, zoom INTEGER NOT NULL, preview BLOB NOT NULL,
    PRIMARY KEY(club,slot));
CREATE TABLE IF NOT EXISTS post_media (
    post INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE, kind INTEGER NOT NULL, item INTEGER,
    photo INTEGER REFERENCES photos(id) ON DELETE CASCADE);
"""
FEED_OPS = frozenset(("feed", "topPhotos", "photo", "react", "comment", "comments", "removeComment", "removeEvent"))


def gallery(db, owner, viewer):
    """Return reaction summaries without exposing the underlying media or card links."""
    return [{"id": photo, "source": "game", "caption": caption, "created": created,
             "event": event, "likes": likes, "liked": bool(liked), "count": comments}
            for photo, caption, created, event, likes, liked, comments in db.execute("""
                SELECT p.id,p.caption,p.created,f.id,
                       (SELECT count(*) FROM feed_likes WHERE event=f.id),
                       EXISTS(SELECT 1 FROM feed_likes WHERE event=f.id AND sender=?),
                       (SELECT count(*) FROM comments WHERE event=f.id)
                FROM game_photos p JOIN feed f ON f.photo=p.id AND p.owner=f.owner
                WHERE p.owner=? ORDER BY p.id DESC""", (viewer, owner))]


def record_draw(db, profiles, owner, units, receipt=None):
    """Only callers settling a genuine reward can publish a rare item."""
    for position, (kind, item) in enumerate(units):
        if kind not in (1, 3, 5, 6) or game._meta(profiles, kind, item).get("rarity", 0) < 4:
            continue
        key = f"{receipt}:{position}" if receipt else None
        db.execute("INSERT OR IGNORE INTO feed(owner,created,kind,item,receipt) VALUES(?,?,?,?,?)",
                   (owner, int(time()), kind, item, key))


def native_reward(profiles, owner, rewards):
    """Best effort after the inventory write. A feed error cannot invalidate a paid draw."""
    if not getattr(profiles, "collection_tables", None) or getattr(profiles, "guest_slot", None):
        return
    from player_club import initialize_database
    try:
        with closing(sqlite3.connect(profiles.store.directory.parent / "club.sqlite3", timeout=1)) as db, db:
            initialize_database(db)
            record_draw(db, profiles, owner, rewards)
    except (OSError, sqlite3.Error):
        logging.getLogger(__name__).exception("Could not record a game reward in the Club")


def played(db, owner):
    row = db.execute("SELECT seconds FROM play_time WHERE owner=?", (owner,)).fetchone()
    return row[0] if row else 0


def _reaction(db, table, column, target, viewer, args):
    value = args.get("liked")
    if type(value) is not bool:
        raise AccountError("Choose like or unlike.")
    if not value:
        db.execute(f"DELETE FROM {table} WHERE {column}=? AND sender=?", (target, viewer))
    elif table == "feed_likes":
        db.execute("INSERT OR IGNORE INTO feed_likes VALUES(?,?,?)", (target, viewer, int(time())))
    else:
        db.execute(f"INSERT OR IGNORE INTO {table} VALUES(?,?)", (target, viewer))
    return _likes(db, table, column, target, viewer)


def _likes(db, table, column, target, viewer):
    count, liked = db.execute(f"SELECT count(*),max(sender=?) FROM {table} WHERE {column}=?",
                              (viewer, target)).fetchone()
    return {"likes": count, "liked": bool(liked)}


def feed(service, db, op, args, viewer, accounts, relation, person, *, owner=None):
    from player_club import _number, _text, _allowed, _page, _choice
    pages = {}

    def visible(author, photo):
        if author not in accounts:
            return False
        if author not in pages:
            pages[author] = _page(db, author)
        return _allowed(pages[author], "gallery" if photo else "equipment", viewer == author,
                        relation(viewer, author) == "friend")

    def discussion(event, owner, limit, before=2**63-1):
        rows = db.execute("SELECT id,sender,body,created FROM comments WHERE event=? AND id<? "
                          "ORDER BY id DESC LIMIT ?", (event,before,limit))
        return [{"id": c, "author": person(sender), "text": text, "time": t,
                 "canDelete": viewer in (sender, owner), **_likes(db, "comment_likes", "comment", c, viewer)}
                for c,sender,text,t in rows if sender in accounts][::-1]

    if op == "photo":
        photo = _number(args.get("id"))
        row = db.execute("""
            SELECT f.id,p.owner,p.caption,p.created,h.event IS NULL
            FROM game_photos p JOIN feed f ON p.id=f.photo AND p.owner=f.owner
            LEFT JOIN hidden_photos h ON h.event=f.id WHERE p.id=?""", (photo,)).fetchone()
        if not row or not visible(row[1], photo):
            raise AccountError("Photo unavailable or private.")
        event, author, caption, created, listed = row
        mine = viewer == author
        result = {"id": event, "author": person(author), "photo": photo, "caption": caption,
                  "time": created, "mine": mine, "listed": bool(listed),
                  "count": db.execute("SELECT count(*) FROM comments WHERE event=?", (event,)).fetchone()[0],
                  "comments": discussion(event, author, 50), **_likes(db, "feed_likes", "event", event, viewer)}
        if _allowed(pages[author], "cards", mine, relation(viewer, author) == "friend"):
            links = dict(db.execute("SELECT card,scene FROM card_captures WHERE owner=? AND photo=?",
                                    (author, photo)))
            if links:
                keys = game.shot_keys(service.profiles, accounts[author], set(links))
                cards = game.collection(service.profiles, author, accounts[author], {"cards"})["cards"]
                result["card"] = next((dict(c, hasPhoto=True) for c in cards
                                       if c["id"] in links and keys.get(c["id"]) == links[c["id"]]), None)
        return result

    if op in ("feed", "topPhotos"):
        top = op == "topPhotos"
        before = _number(args.get("before", 2**53-1), 1, 2**53-1)
        category = _choice(args.get("filter", "all"), ("all", "rare", "photos"))
        select = "SELECT f.id,f.owner,f.created,f.kind,f.item,f.photo"
        if top:
            # A weekly ranking is based on reactions in the last seven days, including older shots.
            rows = db.execute(select + """,count(l.sender) FROM feed f LEFT JOIN feed_likes l
                ON l.event=f.id AND l.created>=? WHERE f.photo IS NOT NULL
                AND f.id NOT IN (SELECT event FROM hidden_photos) GROUP BY f.id
                ORDER BY count(l.sender) DESC, f.id DESC""", (int(time()) - 604800,))
        else:
            restrict = {"all": "", "rare": " AND f.photo IS NULL", "photos": " AND f.photo IS NOT NULL"}[category]
            params = (before,)
            if owner is not None:
                restrict += " AND f.owner=?"
                params += (owner,)
            rows = db.execute(select + ",0 FROM feed f WHERE f.id<? AND f.id NOT IN (SELECT event FROM hidden_photos)"
                              + restrict + " ORDER BY f.id DESC", params)
        events = []
        for event,author,created,kind,item,pic,score in rows:
            if not visible(author, pic):
                continue
            if len(events) == (30 if top else 16):
                return {"events": events, "more": not top}
            entry = {"id":event, "author":person(author), "time":created, "mine":viewer == author,
                     "count":db.execute("SELECT count(*) FROM comments WHERE event=?", (event,)).fetchone()[0],
                     **_likes(db, "feed_likes", "event", event, viewer)}
            if pic:
                entry["photo"] = pic
                entry["weekly"] = score
            else:
                entry["item"] = game._item(service.profiles, kind, item)
            if not top:
                entry["comments"] = discussion(event, author, 3)
            events.append(entry)
        return {"events":events,"more":False}

    event = _number(args.get("event"))
    record = db.execute("SELECT owner,photo FROM feed WHERE id=?", (event,)).fetchone()
    if not record or not visible(*record):
        raise AccountError("Post unavailable.")
    author = record[0]
    if op == "removeEvent":
        if viewer != author:
            raise AccountError("Only the author can remove a post.")
        if record[1]:
            # Hiding a photo in Feed leaves its gallery discussion intact.
            db.execute("INSERT OR IGNORE INTO hidden_photos VALUES(?)", (event,))
        else:
            db.execute("DELETE FROM feed WHERE id=?", (event,))
        return {"ok":True}
    if op == "react" and "comment" not in args:
        return _reaction(db, "feed_likes", "event", event, viewer, args)
    if op in ("react","removeComment"):
        key = _number(args.get("comment"))
        row = db.execute("SELECT sender FROM comments WHERE id=? AND event=?", (key,event)).fetchone()
        if not row:
            raise AccountError("Comment unavailable.")
        if op == "react":
            return _reaction(db, "comment_likes", "comment", key, viewer, args)
        if viewer not in (author, row[0]):
            raise AccountError("Only the post or comment author can remove this comment.")
        db.execute("DELETE FROM comments WHERE id=?", (key,))
    elif op == "comment":
        now = int(time())
        if db.execute("SELECT 1 FROM comments WHERE sender=? AND created>?", (viewer, now-2)).fetchone():
            raise AccountError("Wait a moment before commenting again.")
        db.execute("INSERT INTO comments(event,sender,body,created) VALUES(?,?,?,?)",
                   (event,viewer,_text(args.get("text"),500),now))
    return {"comments": discussion(event, author, 50, _number(args.get("before", 2**53-1),1,2**53-1)),
            "count": db.execute("SELECT count(*) FROM comments WHERE event=?", (event,)).fetchone()[0]}


def owned_photo(db, owner, photo):
    from player_club import _number
    if not db.execute("SELECT 1 FROM game_photos WHERE owner=? AND id=?", (owner, _number(photo))).fetchone():
        raise AccountError("Choose a photo from your game gallery.")
    return photo


def group_images(db, group):
    row = db.execute("SELECT portrait,cover FROM group_art WHERE club=?", (group,)).fetchone()
    if not row:
        return {}
    result = {"portrait":row[0], "cover":row[1]}
    for slot, x, y, zoom in db.execute("SELECT slot,x,y,zoom FROM group_crops WHERE club=?", (group,)):
        result[slot + "Crop"] = {"x": x, "y": y, "zoom": zoom}
    return result


def group_media(db, group, viewer, args):
    """A group cover is public by explicit choice. Post attachments stay inside the group."""
    from player_club import _number
    photo = _number(args.get("id"))
    post = args.get("post")
    if post is None:
        # Public requests receive only the rendered crop, even when both
        # slots use the same private original. Keep legacy covers readable.
        slot = args.get("slot")
        if slot not in ("portrait", "cover", None):
            raise AccountError("Invalid image.")
        row = db.execute("""SELECT coalesce(r.preview,p.thumb) FROM group_art g
            JOIN clubs c ON g.club=c.id JOIN game_photos p ON p.owner=c.owner
            JOIN (SELECT 'portrait' slot UNION ALL SELECT 'cover') s
              ON p.id=CASE s.slot WHEN 'portrait' THEN g.portrait ELSE g.cover END
            LEFT JOIN group_crops r ON r.club=g.club AND r.slot=s.slot AND r.photo=p.id
            WHERE g.club=? AND p.id=? AND (? IS NULL OR s.slot=?) LIMIT 1""",
            (group, photo, slot, slot)).fetchone()
    else:
        row = db.execute("""SELECT p.thumb FROM post_media a JOIN posts b ON b.id=a.post
            JOIN members m ON m.club=b.club AND m.person=? JOIN game_photos p ON p.owner=b.sender
            AND p.id=a.photo WHERE a.post=? AND b.club=? AND p.id=?""",
            (viewer,_number(post),group,photo)).fetchone()
    if not row:
        raise AccountError("Image unavailable.")
    return {"mime":"image/jpeg","data":b64encode(row[0]).decode()}


def _group_preview(data, slot, crop):
    from io import BytesIO
    from PIL import Image
    from player_club import _jpeg

    # Mirror object-fit:cover and the chosen transform origin in the editor.
    with Image.open(BytesIO(data), formats=("JPEG",)) as original:
        ratio = 1 if slot == "portrait" else 5
        width = min(original.width, ratio * original.height) * 100 / crop["zoom"]
        height = width / ratio
        x = (original.width - width) * crop["x"] / 1000
        y = (original.height - height) * crop["y"] / 1000
        picture = original.crop((x, y, x + width, y + height))
        return _jpeg(picture, 240 if slot == "portrait" else 1000, 90)


def edit_group(db, group, viewer, args):
    from player_club import _text, _crop
    portrait, cover = args.get("portrait"), args.get("cover")
    for value in (portrait,cover):
        if value is not None:
            owned_photo(db, viewer, value)
    existing = group_images(db, group)
    db.execute("INSERT OR REPLACE INTO group_art VALUES(?,?,?)", (group,portrait,cover))
    for slot, photo in (("portrait", portrait), ("cover", cover)):
        if photo is None:
            continue
        key = slot + "Crop"
        fallback = existing.get(key) if existing.get(slot) == photo else None
        crop = _crop(args.get(key, fallback or {"x":500, "y":500, "zoom":100}))
        data = db.execute("SELECT data FROM game_photos WHERE owner=? AND id=?", (viewer, photo)).fetchone()[0]
        db.execute("INSERT INTO group_crops VALUES(?,?,?,?,?,?,?)",
                   (group, slot, photo, crop["x"], crop["y"], crop["zoom"], _group_preview(data, slot, crop)))
    try:
        db.execute("UPDATE clubs SET name=?,about=? WHERE id=? AND owner=?",
                   (_text(args.get("name"),36),_text(args.get("about"),200,True),group,viewer))
    except sqlite3.IntegrityError:
        raise AccountError("That group name is taken.") from None


def attach(profiles, db, post, viewer, account, media):
    from player_club import _number, _choice
    if not isinstance(media,dict):
        raise AccountError("Choose a photo, pose or item.")
    kind = _choice(media.get("type"), ("photo","pose","item"))
    item = _number(media.get("id"))
    if kind == "photo":
        owned_photo(db, viewer, item)
        db.execute("INSERT INTO post_media(post,kind,photo) VALUES(?,9,?)", (post,item))
        return
    section, category = ("equipment",3) if kind == "pose" else ("inventory",0)
    if (category == 0 and item <= 5 or not any(r["id"] == item and r["kind"] == category and
            r.get("count",1)>0 for r in game.collection(profiles,viewer,account,[section])[section])):
        raise AccountError("Choose a pose or item from your own inventory.")
    db.execute("INSERT INTO post_media(post,kind,item) VALUES(?,?,?)", (post,category,item))


def post_info(profiles, db, post, viewer):
    result = _likes(db, "post_likes", "post", post, viewer)
    row = db.execute("SELECT kind,item,photo FROM post_media WHERE post=?", (post,)).fetchone()
    if row:
        if row[2]:
            result["photo"] = row[2]
        else:
            result["item"] = game._item(profiles, row[0], row[1])
    return result


def like_post(db, group, viewer, args):
    from player_club import _number
    post = _number(args.get("post"))
    if not db.execute("SELECT 1 FROM posts WHERE club=? AND id=?", (group,post)).fetchone():
        raise AccountError("Post unavailable.")
    return _reaction(db, "post_likes", "post", post, viewer, args)
