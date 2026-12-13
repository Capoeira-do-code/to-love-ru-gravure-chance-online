"""Sell owned cards, costumes, accessories and items from the native collection."""

from collections import Counter
from collections.abc import Mapping
import re

import msgpack

from local_costume_inventory import earned_costume_template, owns_base_item
from local_card_enhancement import COIN_ITEM_ID, PLUS_FIELDS, CardEnhancement, owned_cards
from profile_store import MAX_BALANCE, set_gravure_availability
from revival_catalog import RevivalCatalog


CARD_SELL = "/api/MemberCardSell"
PENDING_CARD_SALE = "pending_card_sale"
_COSTUME, _ACCESSORY, _CARD, _COMMON = 1, 6, 7, 8
_ENTRY = re.compile(r"([1678]):([1-9][0-9]{0,18})")
_MAX_SELECTION = 20


class CardSaleError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _selection(parameters: Mapping[str, object]) -> Counter[tuple[int, int]]:
    value = parameters.get("str_id")
    if not isinstance(value, str) or len(value) > 22 * _MAX_SELECTION - 1:
        raise CardSaleError("invalid_sale_selection")
    entries = value.split(",")
    if len(entries) > _MAX_SELECTION:
        raise CardSaleError("invalid_sale_selection")
    selection = Counter()
    for entry in entries:
        match = _ENTRY.fullmatch(entry)
        if match is None:
            raise CardSaleError("invalid_sale_selection")
        kind, item = map(int, match.groups())
        if item >= 2**63:
            raise CardSaleError("invalid_sale_id")
        if kind != _COMMON and (kind, item) in selection:
            raise CardSaleError("duplicate_sale_instance")
        selection[kind, item] += 1
    return selection


class CardSale:
    def __init__(self, catalog: RevivalCatalog, gravure: list[dict], growth: CardEnhancement):
        def master(table_id: int) -> dict[int, dict]:
            payload = catalog.tables[table_id].payload
            rows = msgpack.unpackb(payload, raw=False, strict_map_key=False)["data"]["data"]
            return {row["id"]: row for row in rows}

        costumes = master(1)
        self._costume_prices = {item: row["price"] for item, row in costumes.items()}
        self._accessory_prices = {item: row["price"] for item, row in master(7).items()}
        self._common_prices = {item: row["price"] for item, row in master(18).items() if row["price"] > 0}
        self._gravure = {
            (row["kind"], row["id"]): row["item_id"]
            for row in gravure
            if row["kind"] in (_COSTUME, _ACCESSORY)
        }
        self._growth = growth

    def apply(
        self, account: dict, starter_cards: list[dict], balances: Mapping[int, int],
        parameters: Mapping[str, object],
    ) -> dict:
        selection = _selection(parameters)
        receipt_id = ",".join(f"{kind}:{item}:{count}" for (kind, item), count in sorted(selection.items()))
        pending = account.get(PENDING_CARD_SALE, {})
        if pending:
            if pending["selection"] != receipt_id:
                raise CardSaleError("sale_refresh_required")
            return {"data": {"sell_price": pending["price"]}}

        cards = {card["u_id"]: card for card in owned_cards(starter_cards, account)}
        protected_cards = {account.get("leader_card_id")}
        protected_cards.update(entry["u_id"] for entry in account.get("photo_practice_entries", {}).values())
        used_costumes = {str(item) for item in account.get("consumed_costumes", ())}
        disabled = set(account.get("gravure_disabled", ()))
        spent_costumes = []
        spent_cards = []
        sold_accessories = {}
        item_changes = {}
        total = 0

        for (kind, item), count in selection.items():
            if kind == _CARD:
                card = cards.get(item)
                if card is None:
                    raise CardSaleError("unknown_sale_card")
                if item in protected_cards or card.get("favorite"):
                    raise CardSaleError("protected_sale_card")
                price = self._costume_prices[card["costume_id"]] * self._growth.effective_level(card)
                total += price + 10_000 * sum(card[field] for field in PLUS_FIELDS)
                spent_cards.append(item)
            elif kind == _COMMON:
                price = self._common_prices.get(item, 0)
                balance = balances.get(item, 0)
                if price <= 0 or count > balance:
                    raise CardSaleError("unavailable_sale_item")
                total += count * price
                item_changes[str(item)] = balance - count
            else:
                template = self._gravure.get((kind, item))
                if template is not None and not owns_base_item(account, kind, template):
                    raise CardSaleError("unavailable_sale_gravure")
                if kind == _COSTUME and template is None:
                    template = earned_costume_template(account, item)
                key = f"{kind}:{template}"
                if template is None or key in disabled:
                    raise CardSaleError("unavailable_sale_gravure")
                if kind == _COSTUME:
                    if str(item) in used_costumes:
                        raise CardSaleError("unavailable_sale_costume")
                    # The native costume sale preview calculates level at zero XP.
                    # Every verified rarity starts at level 1.
                    total += self._costume_prices[template]
                    spent_costumes.append(item)
                else:
                    total += self._accessory_prices[template]
                    sold_accessories[key] = False

        current_coins = balances.get(COIN_ITEM_ID, 0)
        if total > MAX_BALANCE - current_coins:
            raise CardSaleError("sale_coin_limit")
        item_changes[str(COIN_ITEM_ID)] = current_coins + total
        account.setdefault("items", {}).update(item_changes)
        if spent_cards:
            account.setdefault("consumed_cards", []).extend(spent_cards)
        if spent_costumes:
            account.setdefault("consumed_costumes", []).extend(spent_costumes)
        set_gravure_availability(account, sold_accessories)
        account[PENDING_CARD_SALE] = {"selection": receipt_id, "price": total}
        return {"data": {"sell_price": total}}
