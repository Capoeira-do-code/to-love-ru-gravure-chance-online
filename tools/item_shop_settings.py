"""Shared stock and price validation for the native coin shop and both admin panels."""

from hashlib import sha256
import json
from pathlib import Path

from profile_store import AccountError, write_record


SHOP_FILE = "item-shop.json"
MAX_OFFERS = 16
MAX_PRICE = 999999
DEFAULT_STOCK = (
    (1001, 120), (1002, 120), (1003, 120), (1004, 120), (1005, 120),
    (4001, 250), (4002, 430), (4003, 600),
    (6001, 300), (6016, 300), (6031, 300), (6046, 300),
    (8001, 500), (8002, 850), (7002, 2500),
)

# Verified v014 Master18 resale values, also available to the backup validator
# without loading an APK. Exclude accounting counters and the 1M-coin ingot.
RESALE = {
    **{1001 + i: (10, 100, 500, 1000)[i // 5] for i in range(20)},
    **{2001 + i: 500 for i in range(5)},
    3001: 100, 3002: 500, 3003: 1000,
    4001: 0, 4002: 0, 4003: 0, 4004: 0, 4005: 0, 4014: 0,
    5001: 10000, 5002: 100000,
    **{6001 + i: (100, 500, 1000)[(i % 15) // 5] for i in range(75)},
    7001: 0, 7002: 0, 7003: 0, 7004: 0, 8001: 0, 8002: 0,
    **{9001 + i: 0 for i in range(20)},
}


def validate_stock(data):
    if (not isinstance(data, dict) or data.keys() != {"offers"} or not isinstance(data["offers"], list)
            or len(data["offers"]) > MAX_OFFERS):
        raise AccountError(f"Choose up to {MAX_OFFERS} Item Shop offers.")
    stock = {}
    for row in data["offers"]:
        if (not isinstance(row, dict) or row.keys() != {"item", "price"} or type(row["item"]) is not int
                or row["item"] not in RESALE or row["item"] in stock):
            raise AccountError("Select each supported item only once.")
        if type(row["price"]) is not int or not RESALE[row["item"]] < row["price"] <= MAX_PRICE:
            raise AccountError("Prices must exceed resale value and cannot exceed 999999 coins.")
        stock[row["item"]] = row["price"]
    return tuple(stock.items())


def read_stock(path: Path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(16385)
    except FileNotFoundError:
        return DEFAULT_STOCK
    if len(raw) > 16384:
        raise AccountError("Item Shop settings are too large.")
    try:
        return validate_stock(json.loads(raw.decode("utf-8-sig")))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise AccountError("Invalid item-shop.json. Check the file before editing.") from error


def _version(stock):
    return sha256(repr(stock).encode("ascii")).hexdigest()


def _offers(stock):
    return [{"item": item, "price": price} for item, price in stock]


def stock_snapshot(store, names):
    stock = read_stock(store.directory.parent / SHOP_FILE)
    return {"version": _version(stock), "offers": _offers(stock), "defaults": _offers(DEFAULT_STOCK),
            "maximum": MAX_OFFERS, "price_max": MAX_PRICE,
            "items": [{"id": item, "name": names[item], "minimum": resale + 1} for item, resale in RESALE.items()]}


def save_stock(store, request):
    if not isinstance(request, dict) or request.keys() != {"version", "offers"}:
        raise AccountError("Invalid Item Shop request.")
    stock = validate_stock({"offers": request["offers"]})
    path = store.directory.parent / SHOP_FILE
    with store.locked():
        if request["version"] != _version(read_stock(path)):
            raise AccountError("The Item Shop changed elsewhere. Reload before saving.")
        write_record(path, {"offers": _offers(stock)})
    return {"version": _version(stock), "saved": True}
