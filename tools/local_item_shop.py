"""Fixed-price common-item offers for the connected client's purchase flow."""

from collections.abc import Mapping
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
from uuid import uuid4

from item_shop_settings import DEFAULT_STOCK, RESALE, SHOP_FILE, read_stock
from local_card_enhancement import COIN_ITEM_ID
from local_ticket_exchange import (
    _COMMON_ITEM, _END, _END_EPOCH, _GACHA_OFFER_KIND, _START, _START_EPOCH,
    _TICKET_PAYMENT_KIND, _add_gacha_rows, _master_items,
)
from profile_store import MAX_BALANCE
from revival_catalog import RevivalCatalog


PENDING_ITEM_PURCHASE = "pending_item_purchase"
# The native client keeps the current offer open for this already-full error.
ITEM_SHOP_INVENTORY_LIMIT_ERROR = 23001
_GROUP_ID = 8
_OFFER_BASE = 99008000
_ORIGINAL_PRICES = dict(DEFAULT_STOCK)
_ITEM_INDEX = {item: index for index, item in enumerate(sorted(RESALE))}
_CUSTOM_BASE = 1_200_000_000
_BANNER = re.compile(r"/web/bnr/gacha/local-item-shop-(?:v[234]-)?([1-9][0-9]{3})\.png")


def offer_id_for(item: int, price: int) -> int:
    # The client only sends the offer ID, never the displayed price. Changing
    # the price invalidates the old offer without breaking existing receipts.
    if price == _ORIGINAL_PRICES.get(item):
        return _OFFER_BASE + item
    return _CUSTOM_BASE + _ITEM_INDEX[item] * 1_000_000 + price


class ItemShopError(ValueError):
    def __init__(self, reason: str, *, api_error_code: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.api_error_code = api_error_code


def is_item_shop_offer(value: object) -> bool:
    return type(value) is int and (value - _OFFER_BASE in _ORIGINAL_PRICES
                                   or _CUSTOM_BASE <= value < _CUSTOM_BASE + len(_ITEM_INDEX) * 1_000_000)


def _banner_path(item: int, revision: str = "v4-") -> str:
    return f"/web/bnr/gacha/local-item-shop-{revision}{item}.png"


def previous_shop_banners(name: str) -> tuple[str, ...]:
    if not name.startswith("local-item-shop-v4-"):
        return ()
    return tuple(name.replace("-v4-", suffix) for suffix in ("-v3-", "-v2-", "-"))


def item_shop_banners(catalog: RevivalCatalog, *, revival_apk: Path) -> dict[str, tuple[bytes, str]]:
    return _banners(_master_items(catalog), revival_apk, (item for item, _ in DEFAULT_STOCK))


def _banners(items, revival_apk, selection):
    """Render the item itself. Native controls supply its localized name and price."""
    from PIL import Image, ImageFilter
    from local_gacha_art import _sprites, offer_card

    sprites = _sprites(revival_apk)
    backgrounds = {1: "bg_n.png", 2: "bg_r.png", 3: "bg_sr.png", 4: "bg_ssr.png"}
    banners = {}
    for item in selection:
        # Flatten even the slightly translucent R background. A transparent
        # image can leave the stock client's loading placeholder visible.
        canvas = sprites[backgrounds[items[item]["rarity"]]].convert("RGB")
        icon = sprites[f"item_{item:05d}.png"].resize((320, 320), Image.Resampling.LANCZOS)
        mask = icon.getchannel("A")
        canvas.paste("#6e3157", (96, 102, 416, 422), mask.filter(ImageFilter.GaussianBlur(6)))
        canvas.paste(icon, (96, 92), mask)
        for x, y, size in ((121, 145, 54), (377, 139, 86), (131, 357, 78), (388, 340, 48)):
            shine = sprites["efe_kira.png"].resize((size, size), Image.Resampling.LANCZOS)
            canvas.paste(shine, (x - size // 2, y - size // 2), shine)
        # The client fetches the complete carousel at once. Match the indexed
        # 1024px native texture without sending full-color canvases.
        panel = offer_card(canvas.resize((1024, 1024), Image.Resampling.LANCZOS))
        indexed = panel.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        result = BytesIO()
        indexed.save(result, format="PNG", compress_level=2)
        banner = (result.getvalue(), "local_item_shop_banner")
        for revision in ("v4-", "v3-", "v2-", ""):
            banners[_banner_path(item, revision)] = banner
    return banners


class LocalItemShop:
    def __init__(self, catalog: RevivalCatalog, *, english: bool, state_dir=None, revival_apk=None):
        items = _master_items(catalog)
        coin = items.get(COIN_ITEM_ID)
        if coin is None or coin.get("category") != 0:
            raise ItemShopError("missing_item_shop_currency")
        self.english = english
        self.path = state_dir / SHOP_FILE if state_dir else None
        self.items = items
        self.revival_apk = revival_apk
        for item, resale in RESALE.items():
            template = items.get(item, {})
            rarity = template.get("rarity")
            name = template.get("name")
            if (template.get("category") not in range(1, 11) or type(rarity) is not int or not 1 <= rarity <= 4
                    or not isinstance(name, str) or not name.strip() or template.get("price") != resale):
                raise ItemShopError(f"invalid_item_shop_template_{item}")
        self.offers, self.masters, self.pool = self.rows(DEFAULT_STOCK)

    def current(self):
        if self.path is None:
            return DEFAULT_STOCK
        try:
            return read_stock(self.path)
        except (OSError, ValueError):
            return ()  # Fail closed on an invalid administrator file.

    def edited(self):
        stock = self.current()
        return None if stock == DEFAULT_STOCK else stock

    @lru_cache(maxsize=24)
    def _render(self, item):
        return _banners(self.items, self.revival_apk, [item])[_banner_path(item)]

    def banner(self, path):
        match = _BANNER.fullmatch(path)
        if match and int(match[1]) in dict(self.current()):
            return self._render(int(match[1]))

    @lru_cache(maxsize=8)
    def rows(self, stock):
        offers, masters, pool = [], [], []
        for priority, (item, price) in enumerate(stock, start=3):
            name, rarity = self.items[item]["name"], self.items[item]["rarity"]
            offer_id = offer_id_for(item, price)
            # The stock result heading clips the full English Master18 name.
            heading = "SSR Ticket" if self.english and item == 7002 else name
            description = (
                f"Buy 1 {name} for {price} Coins." if self.english
                else f"{price}コインで{name}を1個購入します。"
            )
            offers.append({
                "sid": offer_id, "gid": _GROUP_ID, "did": 0, "idx": 0, "info": 0,
                "url": _banner_path(item), "sbj": heading, "dsc": description,
                "iknd": _GACHA_OFFER_KIND, "iid": offer_id, "inum": 1, "max": 1,
                "pknd": _TICKET_PAYMENT_KIND, "pid": COIN_ITEM_ID, "pnum": price,
                "lflg": False, "stime": _START_EPOCH, "etime": _END_EPOCH,
                "bnum": 0, "lmax": 0, "lnum": 0, "pri": priority,
            })
            masters.append({
                "gacha_id": offer_id, "banner_id": 0, "subject": heading, "description": description,
                "gacha_kind": 0, "gacha_tbl_id": offer_id,
                **{f"rare_ratio_{rank}": int(rank == rarity) for rank in range(1, 8)},
                "limited_flg": 0, "start_time": _START, "end_time": _END, "update_date": _START,
            })
            pool.append({
                "id": offer_id, "gacha_tbl_id": offer_id, "item_kind": _COMMON_ITEM,
                "item_id": item, "weight": 1, "param_id": 0,
            })

        return offers, masters, pool

    def with_catalog(self, catalog: RevivalCatalog) -> RevivalCatalog:
        return _add_gacha_rows(catalog, self.masters, self.pool, revision_offset=31_002)

    def list(self, parameters: Mapping[str, object]) -> tuple[dict, ...]:
        groups = (parameters.get(f"shop_group_id{index}") for index in range(9))
        if not any(type(group) is int and group == _GROUP_ID for group in groups):
            return ()
        return tuple(self.rows(self.current())[0])


def _result(item: int) -> dict:
    return {"data": {"unit": [{
        "category": _COMMON_ITEM, "master_id": item, "new_flag": False, "new_chara": False,
        "to_box": False, "result_skip": False, "get_gacha_ticket": False,
    }]}}


def buy_item(account: dict, balances: Mapping[int, int], parameters: Mapping[str, object], *, stock=DEFAULT_STOCK) -> dict:
    """Debit coins and grant the chosen item in the same locked inventory edit."""
    offer_id, count = parameters.get("shop_id"), parameters.get("num")
    if parameters.keys() != {"shop_id", "num"} or not is_item_shop_offer(offer_id) or type(count) is not int or count != 1:
        raise ItemShopError("invalid_item_shop_order")
    selection = next(((item, price) for item, price in stock if offer_id_for(item, price) == offer_id), None)
    if selection is None:
        raise ItemShopError("item_shop_offer_closed", api_error_code=23000)
    item, price = selection
    pending = account.get(PENDING_ITEM_PURCHASE)
    if pending is not None:
        if pending["shop_id"] != offer_id:
            raise ItemShopError("refresh_item_shop_inventory")
        return _result(item)

    debit_and_grant(account, balances, item, price, count)
    account[PENDING_ITEM_PURCHASE] = {"shop_id": offer_id, "receipt": uuid4().hex, "item": item,
                                      "cost": price, "currency": COIN_ITEM_ID}
    return _result(item)


def debit_and_grant(account, balances, item, price, count):
    """Apply a server-selected offer while the profile lock is held."""
    if type(count) is not int or not 1 <= count <= MAX_BALANCE:
        raise ItemShopError("invalid_item_shop_quantity")
    coins, owned = balances.get(COIN_ITEM_ID, 0), balances.get(item, 0)
    if type(coins) is not int or type(owned) is not int or not 0 <= coins <= MAX_BALANCE or not 0 <= owned <= MAX_BALANCE:
        raise ItemShopError("invalid_item_shop_balance")
    if coins < price * count:
        raise ItemShopError("insufficient_item_shop_coins", api_error_code=23000)
    if owned + count > MAX_BALANCE:
        raise ItemShopError("item_shop_inventory_limit", api_error_code=ITEM_SHOP_INVENTORY_LIMIT_ERROR)
    account.setdefault("items", {}).update({str(COIN_ITEM_ID): coins - price * count, str(item): owned + count})
