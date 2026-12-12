"""Serve recovered read-only catalog data to the isolated 1.11.2 client."""

from functools import lru_cache
from hashlib import sha256

import msgpack

from local_photo_contest import CONTEST_MASTER_ID, timed_season_rows
from local_server_events import scheduled_contest
from local_rewards import schedule_master, schedule_revision
from local_item_shop import is_item_shop_offer

from local_profile import (
    ProfileRequestError,
    _profile_parameters,
    encode_messagepack_response,
    encode_response,
)
from revival_catalog import RevivalCatalog


MASTER_COUNT = "/api/MasterCount"
MASTER_DOWNLOAD = "/api/MasterDownload"
SYSTEM_BONUS_LIST = "/api/SysBonusGetList"
MASTER_ROUTES = frozenset((MASTER_COUNT, MASTER_DOWNLOAD, SYSTEM_BONUS_LIST))

# The original APK uses this fixed bootstrap transport seed for both routes.
# Unlike a guest's key, it is independent of registration and the local account.
MASTER_TRANSPORT_SEED = b"59357dc599b6b48b9e6a8117087de7455ed41d21a62598c2"


class LocalMasters:
    def __init__(self, catalog: RevivalCatalog, bonuses: dict[str, object], *, revision_offset: int = 0):
        self.count = encode_messagepack_response(catalog.master_count_payload, MASTER_TRANSPORT_SEED)
        self.up_to_date = encode_response({"data": {"id": []}}, MASTER_TRANSPORT_SEED)
        self.bonuses = encode_response(bonuses, MASTER_TRANSPORT_SEED)
        # The client stores the first advertised table's date after importing
        # the catalog. Advance that date when any table has a newer revision.
        self.revision = str(max(int(table.revision) for table in catalog.tables.values()) + revision_offset)
        first = next(iter(catalog.tables.values()))
        self.live_settings = None
        self.custom_gachas = None
        self.item_shop = None
        self._timed_tables = {key: table.payload for key, table in catalog.tables.items()
                              if key in (first.master_id, CONTEST_MASTER_ID, 19, 20, 21)}
        self.downloads = {}
        for table_id, table in catalog.tables.items():
            payload = table.payload
            if table_id == first.master_id and table.revision != self.revision:
                body = msgpack.unpackb(payload, raw=False, strict_map_key=False)
                body["data"]["last_date"] = self.revision
                payload = msgpack.packb(body, use_bin_type=False)
            self.downloads[table_id] = encode_messagepack_response(payload, MASTER_TRANSPORT_SEED)

    @lru_cache(maxsize=10)
    def _timed_download(self, event, draws, schedule, stock, table_id, revision):
        data = msgpack.unpackb(self._timed_tables[table_id], raw=False, strict_map_key=False)
        if table_id == CONTEST_MASTER_ID and event:
            data["data"]["data"] = timed_season_rows(data["data"]["data"], event)
        if table_id in (19, 20) and stock is not None:
            key = "gacha_id" if table_id == 19 else "gacha_tbl_id"
            rows = [r for r in data["data"]["data"] if not is_item_shop_offer(r[key])]
            rows.extend(self.item_shop.rows(stock)[table_id - 18])
            data["data"]["data"] = rows
        if table_id in (19, 20) and draws:
            data["data"]["data"].extend(self.custom_gachas.rows(draws, table_id))
        if table_id == 21 and schedule:
            data["data"]["data"] = schedule_master(self.live_settings.path.parent, data["data"]["data"])
        data["data"]["last_date"] = revision
        return encode_response(data, MASTER_TRANSPORT_SEED)

    def reply(self, path: str, body: bytes) -> bytes:
        parameters = _profile_parameters(body, MASTER_TRANSPORT_SEED)
        if path == SYSTEM_BONUS_LIST:
            return self.bonuses
        event = scheduled_contest(self.live_settings.read()) if self.live_settings is not None else None
        schedule = schedule_revision(self.live_settings.path.parent) if self.live_settings is not None else 0
        draws = self.custom_gachas.current() if self.custom_gachas is not None else ()
        stock = self.item_shop.edited() if self.item_shop is not None else None
        revision = str(int(self.revision) + event.revision) if event else self.revision
        if draws or schedule or stock is not None:
            # MasterCount compares dates for equality. Keep the composite
            # revision stable across restarts and within a signed 32-bit date.
            signature = (revision, schedule, tuple(d.sid for d in draws), stock)
            digest = sha256(repr(signature).encode("ascii")).digest()
            revision = str(int(self.revision) + 1 + int.from_bytes(digest[:4], "big") % 300_000_000)
        if path == MASTER_COUNT:
            if parameters.get("last_date") == revision:
                return self.up_to_date
            return self.count
        table_id = parameters.get("master_id")
        if type(table_id) is not int or table_id not in self.downloads:
            raise ProfileRequestError("unknown_master_id")
        if (event or draws or schedule or stock is not None) and table_id in self._timed_tables:
            return self._timed_download(event, draws, schedule, stock, table_id, revision)
        return self.downloads[table_id]
