"""Read and atomically save the administrator's game server settings."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from secrets import token_hex
from threading import Lock

from profile_store import write_record
from local_notice import checked_format


PURCHASE_SWITCHES = {
    "purchases_enabled": "--disable-purchases",
    "item_shop_enabled": "--disable-item-shop",
    "friend_gacha_enabled": "--disable-friend-gacha",
    "ticket_exchange_enabled": "--disable-ticket-exchange",
    "ssr_gacha_enabled": "--disable-ssr-gacha",
}
PACK_CURRENCIES = ("EUR", "USD", "GBP", "CAD", "AUD", "MXN", "BRL", "CHF")
LIVE_DEFAULTS = {
    "gem_packs": [], "pack_currency": "EUR",
    "notices": [], "free_gems": 0, "gem_period": "day",
    "friend_limit": 100, "storage_limit": 500, "costume_limit": 1000,
    "contest_title": "", "contest_description": "", "contest_start": 0, "contest_days": 7,
    "contest_repeat": False,
}
DEFAULT_GAME_SETTINGS = {
    "seasonal_events": "all", "include_training_events": False, "local_photo_practice": False,
    **dict.fromkeys(PURCHASE_SWITCHES, True),
    **LIVE_DEFAULTS,
}
_RESTART_FILE = "game-restart.json"


@dataclass(frozen=True)
class ShopPolicy:
    """Keep the per-offer preferences when the server closes the whole shop."""
    purchases_enabled: bool = True
    item_shop_enabled: bool = True
    friend_gacha_enabled: bool = True
    ticket_exchange_enabled: bool = True
    ssr_gacha_enabled: bool = True

    def __post_init__(self):
        for name in PURCHASE_SWITCHES:
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be true or false.")

    def allows(self, name: str) -> bool:
        return self.purchases_enabled and getattr(self, name)

    @property
    def revision_offset(self) -> int:
        # Native MasterCount tests equality, so returning to an earlier policy
        # forces a refresh too. Reserve distinct ranges above all local revisions.
        mask = sum(1 << index for index, field in enumerate(PURCHASE_SWITCHES) if getattr(self, field))
        return (1 + mask) * 1_000_000


def _integer(value, field, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{field} must be a whole number between {minimum} and {maximum}.")


def _text(value, field, limit, *, multiline=False, optional=False):
    if (not isinstance(value, str) or len(value) > limit or not (optional or value.strip())
            or any(not c.isprintable() and not (multiline and c == "\n") for c in value)):
        raise ValueError(f"Invalid {field}. Use up to {limit} printable characters.")


def checked_game_settings(settings: object) -> dict:
    if (not isinstance(settings, dict) or settings.keys() - DEFAULT_GAME_SETTINGS.keys()
            or not {"seasonal_events", "include_training_events"} <= settings.keys()):
        raise ValueError("Invalid game-settings.json fields.")
    settings = {**DEFAULT_GAME_SETTINGS, **settings}
    seasons = settings["seasonal_events"]
    if not isinstance(seasons, str) or not re.fullmatch(r"(?:all|none|[0-9]{7}(?:,[0-9]{7})*)", seasons):
        raise ValueError("Seasonal events must be all, none, or comma-separated seven-digit area IDs.")
    if type(settings["include_training_events"]) is not bool:
        raise ValueError("include_training_events must be true or false.")
    if type(settings["local_photo_practice"]) is not bool:
        raise ValueError("local_photo_practice must be true or false.")
    ShopPolicy(**{key: settings[key] for key in PURCHASE_SWITCHES})
    for key in ("friend_limit", "storage_limit", "costume_limit"):
        _integer(settings[key], key, 1, LIVE_DEFAULTS[key])
    _integer(settings["free_gems"], "free_gems", 0, 999999)
    if settings["pack_currency"] not in PACK_CURRENCIES:
        raise ValueError("Invalid gem shop currency.")
    packs = settings["gem_packs"]
    if not isinstance(packs, list) or len(packs) > 12:
        raise ValueError("Use up to 12 gem packs.")
    amounts = set()
    for pack in packs:
        if not isinstance(pack, dict) or set(pack) != {"gems", "cents"}:
            raise ValueError("Only gems and a display price are supported.")
        _integer(pack["gems"], "gems", 1, 999999)
        _integer(pack["cents"], "cents", 1, 9999999)
        if pack["gems"] in amounts:
            raise ValueError("Each pack must contain a different number of gems.")
        amounts.add(pack["gems"])
    settings["gem_packs"] = sorted(packs, key=lambda pack: pack["gems"])
    if settings["gem_period"] not in ("day", "week", "month"):
        raise ValueError("Select day, week or month for free gem resets.")
    _text(settings["contest_title"], "contest title", 48, optional=True)
    if isinstance(settings["contest_description"], str):
        settings["contest_description"] = settings["contest_description"].replace("\r\n", "\n")
    _text(settings["contest_description"], "contest description", 180, optional=True, multiline=True)
    _integer(settings["contest_days"], "contest_days", 1, 365)
    _integer(settings["contest_start"], "contest_start", 0, 2147483646)
    if type(settings["contest_repeat"]) is not bool:
        raise ValueError("contest_repeat must be true or false.")
    if settings["contest_title"] and (not settings["contest_title"].strip() or not settings["contest_start"]):
        raise ValueError("Set the contest title and start date.")
    notices = settings["notices"]
    if not isinstance(notices, list) or len(notices) > 12:
        raise ValueError("Up to 12 notices are supported.")
    settings["notices"] = []
    for notice in notices:
        if (not isinstance(notice, dict)
                or notice.keys() - {"published", "markup", "image1", "image2"} != {"title", "body", "expires"}):
            raise ValueError("Invalid notice fields.")
        notice = dict(notice)
        if isinstance(notice["body"], str):
            notice["body"] = notice["body"].replace("\r\n", "\n")
        _text(notice["title"], "notice title", 60)
        _text(notice["body"], "notice text", 800, multiline=True)
        if notice.get("markup"):
            _text(notice["markup"], "notice formatting", 2400, multiline=True)
        notice = checked_format(notice)
        _integer(notice["expires"], "expires", 0, 2147483647)
        _integer(notice.get("published", 0), "published", 0, 2147483646)
        if notice["expires"] and notice["expires"] <= notice.get("published", 0):
            raise ValueError("Expiry must follow the notice date.")
        if notice in settings["notices"]:
            raise ValueError("Duplicate notice.")
        settings["notices"].append(notice)
    return settings


def read_game_settings(path: Path, *, defaults: dict | None = None) -> dict:
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        settings = DEFAULT_GAME_SETTINGS if defaults is None else defaults
    return checked_game_settings(settings)


class LiveSettings:
    """Notices, gem previews, quotas, limits and contest schedules can change without a reboot."""

    def __init__(self, state_dir: Path):
        self.path = state_dir / "game-settings.json"
        self._lock = Lock()
        self._stamp = None
        self._values = LIVE_DEFAULTS

    def read(self) -> dict:
        with self._lock:
            try:
                stamp = self.path.stat().st_mtime_ns
                if self._stamp != stamp:
                    settings = read_game_settings(self.path)
                    for notice in settings["notices"]:
                        if not notice.get("published"):
                            notice["published"] = stamp // 1_000_000_000
                    self._values = {key: settings[key] for key in (*LIVE_DEFAULTS, *PURCHASE_SWITCHES)}
                    self._stamp = stamp
            except FileNotFoundError:
                self._values, self._stamp = LIVE_DEFAULTS, None
            except (OSError, ValueError):
                # Never replace working limits with defaults on a malformed edit.
                if self._stamp is None:
                    raise
            return self._values

    def limits(self) -> dict[str, int]:
        settings = self.read()
        return {"unit_max": settings["storage_limit"], "friend_max": settings["friend_limit"],
                "costume_max": settings["costume_limit"]}


def save_game_settings(path: Path, settings: dict) -> None:
    write_record(path, checked_game_settings(settings))


def game_settings_version(settings: dict) -> str:
    return sha256(json.dumps(checked_game_settings(settings), sort_keys=True).encode("utf-8")).hexdigest()


def request_game_restart(state_dir: Path) -> None:
    write_record(state_dir / _RESTART_FILE, {"token": token_hex(16)})


def read_game_restart(state_dir: Path) -> str | None:
    try:
        with (state_dir / _RESTART_FILE).open("rb") as source:
            data = source.read(256)
        if len(data) == 256:
            return None
        request = json.loads(data)
    except (OSError, ValueError):
        return None
    if not isinstance(request, dict) or request.keys() != {"token"}:
        return None
    token = request["token"]
    return token if isinstance(token, str) and re.fullmatch(r"[a-f0-9]{32}", token) else None
