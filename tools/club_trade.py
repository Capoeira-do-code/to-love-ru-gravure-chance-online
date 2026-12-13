"""Server-owned Club marketplace and bilateral trades.

The caller holds ProfileStore.locked() across every request. SQLite is the
commit point for offers, receipts and the changes to the native JSON profiles.
A short-lived marker makes a failed multi-profile write recoverable before any
later game, launcher or admin request can see a half-completed transaction.
"""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from functools import cached_property
from hashlib import sha256
import json
import os
import re
import sqlite3
from time import time
from uuid import uuid4

from item_shop_settings import RESALE, MAX_PRICE
from local_activity import activity
from local_costume_inventory import (
    CostumeInventoryError, EARNED_COSTUMES, GRAVURE_UNLOCKED, communication_models, owns_base_item, progressive_inventory,
)
from local_profile import CHARACTER_LIST, common_balances
from local_stamina import StaminaError, debit_virtual_gem
from profile_store import AccountError, GUEST_ID, MAX_BALANCE, read_record, write_record

_MUTATIONS = {
    "marketList": {"item", "quantity", "price"},
    "marketWithdraw": {"listing"},
    "marketBuy": {"listing", "quantity", "price"},
    "tradeOffer": {"code", "give", "giveCount", "want", "wantCount"},
    "tradeCounter": {"offer", "give", "giveCount", "want", "wantCount"},
    "tradeAccept": {"offer"},
    "tradeDecline": {"offer"},
    "tradeCancel": {"offer"},
    "coinExchange": {"gems", "coins"},
}
OPS = frozenset(_MUTATIONS) | {"market", "trades", "topTrades", "coinRates"}
_OPTIONAL = {"marketList": {"kind"}, "tradeOffer": {"giveKind", "wantKind"},
             "tradeCounter": {"giveKind", "wantKind"}}
_KINDS = {0: "Item", 1: "Outfit", 3: "Pose", 5: "Background", 6: "Accessory"}
# The low 32 bits hold the master ID. Original common-item records (kind 0)
# and receipts remain valid. Clients send kind and id as separate integers.
_BASE = 1 << 32
_GEAR_FIELDS = (EARNED_COSTUMES, "consumed_costumes", "gravure_disabled", GRAVURE_UNLOCKED,
                "trade_gear_sold", "trade_gear_extra")
_WEEK = 7 * 86400
_COIN_PACKS = {1: 1000, 5: 5000, 10: 10000}
_STOCK_LIMIT = 40
_OFFER_LIMIT = 30
_INBOX_LIMIT = 50
_PAGE_SIZE = 50
_MAX_UNITS = 999
_SCHEMA = """
CREATE TABLE IF NOT EXISTS market_listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, seller TEXT NOT NULL, item INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity >= 0), price INTEGER NOT NULL CHECK(price > 0),
    created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS open_listings ON market_listings(seller,id) WHERE quantity > 0;
CREATE TABLE IF NOT EXISTS market_outfits (
    listing INTEGER PRIMARY KEY REFERENCES market_listings(id), instances TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_sales (
    id INTEGER PRIMARY KEY, listing INTEGER NOT NULL REFERENCES market_listings(id),
    buyer TEXT NOT NULL, quantity INTEGER NOT NULL, created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS buyer_history ON market_sales(buyer,id);
CREATE INDEX IF NOT EXISTS listing_history ON market_sales(listing,id);
CREATE INDEX IF NOT EXISTS recent_sales ON market_sales(created);
CREATE TABLE IF NOT EXISTS trade_offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT NOT NULL,
    give INTEGER NOT NULL, give_count INTEGER NOT NULL, want INTEGER NOT NULL,
    want_count INTEGER NOT NULL, created INTEGER NOT NULL, status TEXT NOT NULL,
    updated INTEGER NOT NULL, previous INTEGER REFERENCES trade_offers(id)
);
CREATE INDEX IF NOT EXISTS sent_offers ON trade_offers(sender,status,id);
CREATE INDEX IF NOT EXISTS received_offers ON trade_offers(recipient,status,id);
CREATE INDEX IF NOT EXISTS accepted_offers ON trade_offers(updated) WHERE status='accepted';
CREATE TABLE IF NOT EXISTS trade_receipts (
    owner TEXT NOT NULL, receipt TEXT NOT NULL, fingerprint TEXT NOT NULL,
    result TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(owner,receipt)
);
CREATE INDEX IF NOT EXISTS trade_requests ON trade_receipts(owner,created);
CREATE TABLE IF NOT EXISTS trade_updates (
    profile TEXT PRIMARY KEY, client TEXT NOT NULL, before_rev TEXT, after_rev TEXT NOT NULL,
    patch TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL
);
"""


def _sync_directory(directory):
    if os.name != "nt":
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _apply(store, db):
    """Apply absolute values at most once, retaining the journal on I/O failure."""
    for profile, client, old, revision, patch, action, detail in db.execute(
        "SELECT profile,client,before_rev,after_rev,patch,action,detail FROM trade_updates"
    ).fetchall():
        if not GUEST_ID.fullmatch(profile):
            raise AccountError("Invalid pending trade account.")
        path = store.account_path(profile)
        record = read_record(path)
        if (not record or record.get("client_id", profile) != client or "key_material" not in record
                or record.get("trade_revision") not in (old, revision)):
            raise AccountError("A pending trade needs administrator attention.")
        if record.get("trade_revision") != revision:
            _revision(record, json.loads(patch), revision)
            write_record(path, record)
        # Re-open after os.replace() so a crash cannot lose the profile while
        # leaving the SQLite receipt permanently marked as complete.
        with path.open("r+b") as output:
            os.fsync(output.fileno())
        activity(store, client, action, detail, receipt="trade-" + revision)
    _sync_directory(store.directory)
    db.execute("DELETE FROM trade_updates")
    db.commit()
    (store.directory / ".trade-pending").unlink(missing_ok=True)


def recover(store):
    """Called under the cross-process profile lock before loading any accounts."""
    path = store.directory.parent / "club.sqlite3"
    if not path.is_file() or path.is_symlink():
        raise AccountError("Club trade journal is missing.")
    try:
        with closing(sqlite3.connect(path, timeout=3)) as db, db:
            db.execute("PRAGMA trusted_schema = OFF")
            _apply(store, db)
    except sqlite3.Error as error:
        raise AccountError("The server could not recover a player trade.") from error


def _number(value, maximum=2**31 - 1, minimum=1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise AccountError(f"Choose a whole number between {minimum:,} and {maximum:,}.")
    return value


def _wallet(amounts):
    return {"coins": amounts.get(1, 0), "gems": amounts.get(5, 0), "points": amounts.get(2, 0)}


def _revision(account, patch, revision):
    account.setdefault("items", {}).update(patch["items"])
    if "gems" in patch:
        account["gems"] = patch["gems"]
    for field in _GEAR_FIELDS:
        if field in patch:
            account[field] = patch[field]
    account["trade_revision"] = revision


class _Exchange:
    def __init__(self, club, db, entries, actor, person, relation):
        self.social, self.profiles = club.social, club.profiles
        self.db, self.entries, self.actor = db, entries, actor
        self.person, self.relation = person, relation
        self.now = int(time())
        self.edits = {}
        self.tables = getattr(self.profiles, "collection_tables", {})
        catalog = self.tables.get(0, {})
        # Gold Taiyaki is excluded from NPC offers by their price ceiling,
        # but it is a real item. Category 0 holds balances and event counters.
        self.ids = (RESALE.keys() | {5003}) & catalog.keys() if catalog else RESALE.keys()
        self.names = getattr(self.profiles, "activity_items", {})
        settings = self.social.settings.read()
        self.enabled = (self.social.purchases_enabled and self.profiles.shop_policy.allows("item_shop_enabled")
                        and settings.get("purchases_enabled", True) and settings.get("item_shop_enabled", True))

    @cached_property
    def gear(self):
        # Master ids can be equal across poses, backgrounds and accessories.
        # Only known native templates may enter the economy, never photo cards.
        result = {}
        for row in self.profiles.wardrobe.rows({}):
            kind, item = int(row["kind"]), int(row["item_id"])
            if kind in (1, 3, 5, 6) and item in self.tables.get(kind, {}):
                result[kind * _BASE + item] = row
        return result

    def name(self, key):
        import player_collection
        kind, item = divmod(key, _BASE)
        return (self.names.get(item) if not kind else None) or player_collection._name(self.profiles, kind, item)

    def describe(self, key):
        kind, item = divmod(key, _BASE)
        meta = self.tables.get(kind, {}).get(item, {})
        return {"id": item, "kind": kind, "name": self.name(key), "rarity": meta.get("rarity", 0)}

    def check(self, key):
        if key not in self.ids and key not in self.gear:
            raise AccountError("This item cannot be exchanged.")
        return key

    def item(self, item, kind=0):
        return self.check(_number(kind, 6, 0) * _BASE + _number(item))

    def balances(self, client):
        return common_balances(self.social.defaults, self.entries[client][1])

    def stock(self, account):
        """Return transferable unit counts and unspent native outfit instances."""
        instances = defaultdict(list)
        counts = {}
        extras = account.get("trade_gear_extra", {})
        for row in self.profiles.wardrobe.rows(account):
            kind, item = int(row["kind"]), int(row["item_id"])
            key = kind * _BASE + item
            if key not in self.gear:
                continue
            if kind == 1:
                # Only standard, interchangeable units. Never erase growth
                # or pass a personal instance id to a different account.
                if int(row.get("item_level", 1)) == 1 and not int(row.get("item_exp", 0)):
                    instances[key].append(int(row["id"]))
                    counts[key] = len(instances[key])
            else:
                counts[key] = 1 + extras.get(f"{kind}:{item}", 0)
        # Keep the last usable pose and background as well as an equipped
        # communication outfit or background. Surplus copies remain sellable.
        reserve = set()
        for kind in (3, 5):
            choices = [key for key in counts if key // _BASE == kind]
            if len(choices) == 1:
                reserve.add(choices[0])
        selected = {}
        for row in self.social.defaults.get(CHARACTER_LIST, {}).get("data", {}).get("data", ()):
            selected[str(row["character_id"])] = dict(row)
        for char, row in account.get("character_selections", {}).items():
            selected.setdefault(char, {}).update(row)
        worn = set()
        for char, row in selected.items():
            if row.get("background_master_id"):
                reserve.add(5 * _BASE + int(row["background_master_id"]))
            if row.get("costume_model_id"):
                worn.add((int(char), int(row["costume_model_id"])))
        if worn:
            for key in instances:
                meta = self.tables[1][key % _BASE]
                char = meta.get("use_chara_id")
                if (char, meta.get("model")) in worn or (
                    progressive_inventory(account) and "model" in meta
                    and any((char, model) in worn for model in communication_models(meta))
                ):
                    reserve.add(key)
        for key in reserve & counts.keys():
            counts[key] -= 1
        return counts, instances

    def inventory(self, client, *, items=True, equipment=True):
        balances = self.balances(client)
        gear_counts = self.stock(self.entries[client][1])[0] if equipment else {}
        result = []
        # A hidden section contributes public catalog entries without counts.
        # This lets friends request an item without probing who owns it.
        for keys, values, visible in ((self.ids, balances, items), (self.gear, gear_counts, equipment)):
            for key in sorted(keys):
                if not visible:
                    result.append(self.describe(key))
                elif values.get(key, 0) > 0:
                    result.append(dict(self.describe(key), count=values[key]))
        return result

    def _eligible(self, peer):
        if peer not in self.entries or self.relation(self.actor, peer) != "friend":
            raise AccountError("Trades require a confirmed friend.")

    def _peer(self, code):
        code = _number(code)
        peer = next((p for p in self.entries if self.relation(self.actor, p) == "friend"
                     and self.person(p)["code"] == code), None)
        self._eligible(peer)
        return peer

    def move_gear(self, draft, key, amount, returning):
        kind, item = divmod(self.check(key), _BASE)
        name = f"{kind}:{item}"
        disabled = set(draft.get("gravure_disabled", ()))
        sold = set(draft.get("trade_gear_sold", ()))
        if name in disabled and name not in sold and not returning:
            raise AccountError("This wardrobe item is currently unavailable.")
        if amount < 0:
            stock, outfits = self.stock(draft)
            if stock.get(key, 0) < -amount:
                raise AccountError("This item is equipped, reserved or no longer available.")
        if kind == 1:
            used = list(draft.get("consumed_costumes", ()))
            if amount < 0:
                ids = outfits[key][amount:]
                draft["consumed_costumes"] = [*used, *ids]
                return ids
            maximum = self.profiles._costume_capacity(draft)
            if returning:
                # Withdrawing an unpurchased listing releases the exact IDs
                # placed in escrow. Sold instances stay spent in this profile.
                if (len(set(returning)) != amount or not set(returning).issubset(used)
                        or self.profiles.wardrobe.space(draft, maximum) < amount):
                    raise AccountError("Check your available outfit slots before withdrawing this listing.")
                held = set(returning)
                draft["consumed_costumes"] = [u for u in used if u not in held]
            else:
                try:
                    self.profiles.wardrobe.receive(draft, (item,) * amount, timestamp=self.now, maximum=maximum)
                except CostumeInventoryError as error:
                    raise AccountError("Not enough outfit storage for this exchange.") from error
        else:
            # Poses, backgrounds and accessories are native one-time unlocks.
            # Store only additional copies in the Club, keeping a single native
            # row. Selling the last copy hides that row until it is reacquired.
            extras = dict(draft.get("trade_gear_extra", {}))
            unlocked = owns_base_item(draft, kind, item)
            count = (1 if unlocked and name not in disabled else 0) + extras.get(name, 0) + amount
            if not 0 <= count <= MAX_BALANCE:
                raise AccountError("Check the available wardrobe quantity.")
            if count > 1:
                extras[name] = count - 1
            else:
                extras.pop(name, None)
            if count:
                if not unlocked:
                    # The draft is shallow. Replace the mapping so the first
                    # unlock is journaled and stays invisible until commit.
                    draft[GRAVURE_UNLOCKED] = {**draft[GRAVURE_UNLOCKED], name: self.now}
                disabled.discard(name)
                sold.discard(name)
            else:
                disabled.add(name)
                sold.add(name)
            draft.update(gravure_disabled=sorted(disabled), trade_gear_sold=sorted(sold), trade_gear_extra=extras)
        return []

    def stage(self, client, changes, action, detail, *, gems=0, returning=None):
        """Check all debits, credits and capacity before altering either save."""
        current = self.entries[client][1]
        balances = self.balances(client)
        patch = {"items": {}}
        draft = dict(current)
        held = []
        if gems:
            # Use the same free-first deduction as native spending, including
            # old saves which keep paid, free and total balances separately.
            try:
                for _ in range(gems):
                    draft.update(debit_virtual_gem(draft, common_balances(self.social.defaults, draft),
                                                   purpose="exchange"))
            except StaminaError as error:
                raise AccountError("Not enough gems for this exchange.") from error
            if "gems" in draft:
                patch["gems"] = draft["gems"]
            else:
                patch["items"].update((k, v) for k, v in draft["items"].items()
                                      if current.get("items", {}).get(k) != v)
        # Debit first so an outfit swap can reuse a slot in a full wardrobe.
        for item, amount in sorted(changes.items(), key=lambda change: change[1]):
            if item >= _BASE:
                held.extend(self.move_gear(draft, item, amount, returning))
                continue
            value = balances.get(item, 0)
            if type(value) is not int or not 0 <= value <= MAX_BALANCE:
                raise AccountError("The inventory could not be verified.")
            if value + amount < 0:
                raise AccountError("Not enough coins." if item == 1 else "These items are no longer available.")
            if value + amount > MAX_BALANCE:
                raise AccountError("Free some space before completing this transaction.")
            patch["items"][str(item)] = value + amount
        patch.update((key, draft[key]) for key in _GEAR_FIELDS if key in draft and draft[key] != current.get(key))
        self.edits[client] = (uuid4().hex, patch, action, detail)
        return held

    def commit(self):
        if not self.edits:
            self.db.commit()
            return
        store = self.social.store
        for client, (revision, patch, action, detail) in self.edits.items():
            path, account = self.entries[client]
            self.db.execute("INSERT INTO trade_updates VALUES(?,?,?,?,?,?,?)", (
                path.stem, client, account.get("trade_revision"), revision, json.dumps(patch), action, detail))
        # The marker is durable before the SQL commit. A crash before commit
        # leaves an empty journal. A crash after commit replays the same edits.
        with (store.directory / ".trade-pending").open("xb") as marker:
            marker.write(b"1")
            marker.flush()
            os.fsync(marker.fileno())
        _sync_directory(store.directory)
        self.db.commit()
        _apply(store, self.db)
        for client, (revision, patch, _, _) in self.edits.items():
            _revision(self.entries[client][1], patch, revision)

    def market(self, args):
        tab = args.get("tab", "browse")
        start = _number(args.get("start", 0), minimum=0)
        query = args.get("search", "")
        order = args.get("order", "newest")
        kind = args.get("kind")
        rarity = args.get("rarity")
        if kind is not None and _number(kind, 6, 0) not in _KINDS:
            raise AccountError("Invalid item category.")
        if rarity is not None:
            _number(rarity, 4, 0)
        if (tab not in ("browse", "mine", "history") or order not in ("newest", "low", "high")
                or not isinstance(query, str) or len(query) > 60):
            raise AccountError("Invalid market filter.")
        ordering = {"newest": "", "low": "price ASC,", "high": "price DESC,"}[order]
        if tab == "history":
            rows = self.db.execute(
                "SELECT s.id,m.seller,m.item,s.quantity,m.price,s.created,s.buyer "
                "FROM market_sales s JOIN market_listings m ON m.id=s.listing "
                f"WHERE m.seller=? OR s.buyer=? ORDER BY {ordering}s.id DESC",
                (self.actor, self.actor))
        else:
            compare = "=" if tab == "mine" else "<>"
            rows = self.db.execute(
                "SELECT id,seller,item,quantity,price,created,NULL FROM market_listings "
                f"WHERE seller{compare}? AND quantity>0 ORDER BY {ordering}id DESC", (self.actor,))
        matches = []
        total = 0
        term = query.strip().casefold()
        for key, seller, item, count, price, created, buyer in rows:
            if seller not in self.entries and tab != "history":
                continue
            category, master_id = divmod(item, _BASE)
            if kind is not None and category != kind:
                continue
            if rarity is not None and self.tables.get(category, {}).get(master_id, {}).get("rarity", 0) != rarity:
                continue
            peer = buyer if buyer and seller == self.actor else seller
            peer_name = self.entries[peer][1]["name"] if peer in self.entries else ""
            if term.startswith("#") and term[1:].isdigit():
                if term != f"#{master_id}":
                    continue
            elif term and term not in f"{self.name(item)} {master_id} {peer_name}".casefold():
                continue
            total += 1
            if total <= start or len(matches) >= _PAGE_SIZE:
                continue
            # Only load portraits and privacy settings for the requested page.
            player = self.person(peer) if peer in self.entries else None
            matches.append({**self.describe(item), "id": key, "player": player, "item": master_id, "quantity": count,
                            "price": price, "created": created, "sold": bool(buyer and seller == self.actor)})
        return {"rows": matches, "total": total, "limit": _PAGE_SIZE,
                "inventory": self.inventory(self.actor) if args.get("includeInventory") is not False else [],
                "maxPrice": MAX_PRICE, "maxUnits": _MAX_UNITS}

    def listing(self, args):
        item = self.item(args.get("item"), args.get("kind", 0))
        count = _number(args.get("quantity"), _MAX_UNITS)
        price = _number(args.get("price"), MAX_PRICE)
        if self.db.execute("SELECT COUNT(*) FROM market_listings WHERE seller=? AND quantity>0",
                           (self.actor,)).fetchone()[0] >= _STOCK_LIMIT:
            raise AccountError("Withdraw a listing before adding another.")
        held = self.stage(self.actor, {item: -count}, "Market listing",
                          f"{self.name(item)} × {count} · {price:,} coins each")
        ticket = self.db.execute("INSERT INTO market_listings(seller,item,quantity,price,created) VALUES(?,?,?,?,?)",
                                 (self.actor, item, count, price, self.now)).lastrowid
        if held:
            self.db.execute("INSERT INTO market_outfits VALUES(?,?)", (ticket, json.dumps(held)))
        return {"listing": ticket}

    def sale(self, args, withdraw):
        ticket = _number(args.get("listing"))
        row = self.db.execute("SELECT seller,item,quantity,price FROM market_listings WHERE id=? AND quantity>0",
                              (ticket,)).fetchone()
        if not row or row[0] not in self.entries:
            raise AccountError("This listing is no longer available.")
        seller, item, available, price = row
        held = None
        if item // _BASE == 1:
            escrow = self.db.execute("SELECT instances FROM market_outfits WHERE listing=?", (ticket,)).fetchone()
            held = json.loads(escrow[0]) if escrow else []
            used = set(self.entries[seller][1].get("consumed_costumes", ()))
            if len(held) != available or len(set(held)) != available or not set(held).issubset(used):
                raise AccountError("The reserved outfits could not be verified.")
        if withdraw:
            if self.actor != seller:
                raise AccountError("Only the seller can withdraw this listing.")
            count = available
            self.stage(seller, {item: count}, "Listing withdrawn", f"{self.name(item)} × {count}", returning=held)
        else:
            self.check(item)
            count = _number(args.get("quantity"), _MAX_UNITS)
            if (self.actor == seller or count > available or _number(args.get("price"), MAX_PRICE) != price):
                raise AccountError("Check the seller, quantity and unit price of this listing.")
            cost = count * price
            detail = f"{self.name(item)} × {count} · {cost:,} coins"
            self.stage(self.actor, {1: -cost, item: count}, "Market purchase", detail)
            self.stage(seller, {1: cost}, "Market sale", detail)
            self.db.execute("INSERT INTO market_sales(listing,buyer,quantity,created) VALUES(?,?,?,?)",
                            (ticket, self.actor, count, self.now))
        self.db.execute("UPDATE market_listings SET quantity=quantity-? WHERE id=?", (count, ticket))
        if held:
            if available == count:
                self.db.execute("DELETE FROM market_outfits WHERE listing=?", (ticket,))
            else:
                self.db.execute("UPDATE market_outfits SET instances=? WHERE listing=?",
                                (json.dumps(held[count:]), ticket))
        return {"listing": ticket, "quantity": count}

    def trades(self, args):
        from player_club import _allowed, _page

        friends = [self.person(client) for client in self.entries if self.relation(self.actor, client) == "friend"]
        friends.sort(key=lambda f: (not f["online"], f["name"].casefold(), f["code"]))
        code = args.get("code")
        selected = self._peer(code) if code is not None else (self._peer(friends[0]["code"]) if friends else None)
        offers = []
        for key, sender, target, give, q1, want, q2, created, status, previous in self.db.execute(
            "SELECT id,sender,recipient,give,give_count,want,want_count,created,status,previous "
            "FROM trade_offers WHERE sender=? OR recipient=? ORDER BY "
            "(status='open' AND created>?) DESC, id DESC LIMIT 100",
            (self.actor, self.actor, self.now - _WEEK),
        ):
            mine = sender == self.actor
            peer = target if mine else sender
            if peer not in self.entries:
                continue
            if status == "open" and created <= self.now - _WEEK:
                status = "expired"
            first, second = (dict(self.describe(item), count=n)
                             for item, n in ((give, q1), (want, q2)))
            offers.append({"id": key, "mine": mine, "player": self.person(peer),
                           "give": first if mine else second, "want": second if mine else first,
                           "status": status, "created": created, "previous": previous})
        if args.get("inbox") is True:
            return {"offers": offers}
        requested, visible = [], False
        if selected:
            page = _page(self.db, selected)
            items = _allowed(page, "inventory", False, True)
            equipment = _allowed(page, "equipment", False, True)
            visible = items and (equipment or not self.gear)
            requested = self.inventory(selected, items=items, equipment=equipment)
        return {"friends": friends, "offers": offers, "selected": self.person(selected) if selected else None,
                "inventory": self.inventory(self.actor), "requested": requested, "visible": visible,
                "maxUnits": _MAX_UNITS}

    def offer(self, args, peer, prior=None):
        self._eligible(peer)
        give, want = (self.item(args.get(key), args.get(key + "Kind", 0)) for key in ("give", "want"))
        q1, q2 = (_number(args.get(key), _MAX_UNITS) for key in ("giveCount", "wantCount"))
        if give == want:
            raise AccountError("Choose different items on each side.")
        stock = self.stock(self.entries[self.actor][1])[0] if give >= _BASE else self.balances(self.actor)
        if stock.get(give, 0) < q1:
            raise AccountError("You no longer have enough items to offer.")
        # Do not leak a private inventory by testing the requested side.
        # Both inventories are checked together when the friend accepts.
        open_count = self.db.execute(
            "SELECT COUNT(*) FROM trade_offers WHERE sender=? AND status='open' AND created>?",
            (self.actor, self.now - _WEEK)).fetchone()[0]
        if open_count >= _OFFER_LIMIT:
            raise AccountError("Cancel an open trade before sending another one.")
        if self.db.execute("SELECT COUNT(*) FROM trade_offers WHERE recipient=? AND status='open' AND created>?",
                           (peer, self.now - _WEEK)).fetchone()[0] >= _INBOX_LIMIT:
            raise AccountError("Your friend has too many open offers. Please try again later.")
        if self.db.execute("SELECT COUNT(*) FROM trade_offers WHERE sender=? AND recipient=? "
                           "AND status='open' AND created>?", (self.actor, peer, self.now - _WEEK)).fetchone()[0] >= 5:
            raise AccountError("You already have five open offers for this friend.")
        key = self.db.execute(
            "INSERT INTO trade_offers(sender,recipient,give,give_count,want,want_count,created,status,updated,previous) "
            "VALUES(?,?,?,?,?,?,?,'open',?,?)", (self.actor, peer, give, q1, want, q2, self.now, self.now, prior)
        ).lastrowid
        return {"offer": key}

    def respond(self, op, args):
        key = _number(args.get("offer"))
        row = self.db.execute(
            "SELECT sender,recipient,give,give_count,want,want_count FROM trade_offers "
            "WHERE id=? AND status='open' AND created>?", (key, self.now - _WEEK)).fetchone()
        if not row or self.actor != row[0 if op == "tradeCancel" else 1]:
            raise AccountError("That offer is unavailable. Refresh your trades.")
        sender, target, give, q1, want, q2 = row
        if op == "tradeAccept":
            self._eligible(sender)
            self.check(give)
            self.check(want)
            a, b = f"{self.name(give)} × {q1}", f"{self.name(want)} × {q2}"
            self.stage(sender, {give: -q1, want: q2}, "Player trade", f"Sent {a} · Received {b}")
            self.stage(target, {give: q1, want: -q2}, "Player trade", f"Sent {b} · Received {a}")
        status = {"tradeAccept": "accepted", "tradeDecline": "declined",
                  "tradeCancel": "cancelled", "tradeCounter": "countered"}[op]
        self.db.execute("UPDATE trade_offers SET status=?,updated=? WHERE id=?", (status, self.now, key))
        # Never change terms in place. A stale Accept for the previous ID cannot
        # possibly authorize the replacement terms, even after a second counter.
        if op == "tradeCounter":
            return self.offer(args, sender, key)
        return {"offer": key}

    def top_items(self):
        rows = self.db.execute(
            "SELECT item, COUNT(*), SUM(q) FROM ("
            "SELECT give AS item,give_count AS q FROM trade_offers WHERE status='accepted' AND updated>? "
            "UNION ALL SELECT want,want_count FROM trade_offers WHERE status='accepted' AND updated>? "
            "UNION ALL SELECT m.item,s.quantity FROM market_sales s JOIN market_listings m "
            "ON s.listing=m.id WHERE s.created>?) GROUP BY item ORDER BY 2 DESC,3 DESC,item LIMIT 50",
            (self.now - _WEEK,) * 3)
        return {"days": 7, "items": [{**self.describe(item), "trades": n, "quantity": q}
                                     for item, n, q in rows]}

    def settle(self, op, args):
        actor = self.actor
        receipt = args.get("receipt")
        if (not isinstance(receipt, str) or not re.fullmatch("[0-9a-f]{32}", receipt)
                or args.keys() - _OPTIONAL.get(op, set()) != _MUTATIONS[op] | {"receipt"}
                or any(type(args[key]) is not int for key in args.keys() - {"receipt"})):
            raise AccountError("Invalid transaction. Refresh this page.")
        fingerprint = sha256(json.dumps([op, args], sort_keys=True).encode()).hexdigest()
        previous = self.db.execute("SELECT fingerprint,result FROM trade_receipts WHERE owner=? AND receipt=?",
                                   (actor, receipt)).fetchone()
        if previous:
            if previous[0] != fingerprint:
                raise AccountError("This receipt belongs to a different order.")
            return {**json.loads(previous[1]), "replayed": True}
        if not self.enabled and op not in ("marketWithdraw", "tradeCancel", "tradeDecline"):
            raise AccountError("Trading and purchases are currently disabled by this server.")
        if self.db.execute("SELECT COUNT(*) FROM trade_receipts WHERE owner=? AND created>?",
                           (actor, self.now - 60)).fetchone()[0] >= 60:
            raise AccountError("Too many transactions. Please wait a minute.")
        if op == "coinExchange":
            cost = _number(args["gems"])
            coins = _number(args["coins"])
            if _COIN_PACKS.get(cost) != coins:
                raise AccountError("This exchange rate is no longer available.")
            self.stage(actor, {1: coins}, "Coin exchange", f"−{cost} gems · +{coins:,} coins", gems=cost)
            result = {"coins": coins, "gems": cost}
        elif op == "marketList":
            result = self.listing(args)
        elif op in ("marketWithdraw", "marketBuy"):
            result = self.sale(args, op == "marketWithdraw")
        elif op == "tradeOffer":
            result = self.offer(args, self._peer(args["code"]))
        else:
            result = self.respond(op, args)
        self.db.execute("INSERT INTO trade_receipts VALUES(?,?,?,?,?)",
                        (actor, receipt, fingerprint, json.dumps(result), self.now))
        self.commit()
        if not self.edits:
            action = {"tradeOffer": "Trade offered", "tradeCancel": "Trade cancelled",
                      "tradeDecline": "Trade declined", "tradeCounter": "Counteroffer sent"}[op]
            activity(self.social.store, actor, action, f"Offer #{result['offer']}", receipt=receipt)
        return {**result, "replayed": False}


def handle(club, db, op, args, entries, viewer, person, relation):
    if op != "topTrades" and viewer not in entries:
        raise AccountError("Connect your player account first.")
    if not getattr(club, "trading_initialized", False):
        db.executescript(_SCHEMA)
        club.trading_initialized = True
    exchange = _Exchange(club, db, entries, viewer, person, relation)
    if op == "topTrades":
        return exchange.top_items()
    if op == "market":
        result = exchange.market(args)
    elif op == "trades":
        result = exchange.trades(args)
    elif op == "coinRates":
        result = {"rates": [{"gems": gems, "coins": coins} for gems, coins in _COIN_PACKS.items()]}
    elif op in _MUTATIONS:
        result = exchange.settle(op, args)
    else:
        raise AccountError("Unknown trade action.")
    return {**result, "enabled": exchange.enabled, "wallet": _wallet(exchange.balances(viewer))}
