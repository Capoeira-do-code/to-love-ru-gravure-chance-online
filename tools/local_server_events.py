"""Server-clock notices, timed contests and free gem allowances."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from time import time

from profile_store import AccountError, MAX_BALANCE
from local_notice import description as notice_description


NOTICE_LIST = "/api/SysInfoGetList"


def _id(data) -> int:
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")
    return int.from_bytes(sha256(encoded).digest()[:4], "big") % 1_000_000_000 + 100_000


def _utc(stamp: int) -> str:
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def active_notices(options: dict, now: int | None = None) -> list:
    stamp = int(time()) if now is None else now
    return [n for n in options["notices"] if n.get("published", 0) <= stamp
            and (not n["expires"] or n["expires"] > stamp)]


def notice_reply(options: dict, now: int | None = None) -> bytes:
    from local_master import MASTER_TRANSPORT_SEED
    from local_profile import encode_response

    # Stock SysInfoGetList merges the read flag by sysinfo_id. Keep it
    # stable across reconnects and assign edited notices a new identity.
    rows = [{
        "sysinfo_id": _id(n), "kind": 1, "subject": n["title"], "description": notice_description(n),
        # The native notice list parses decimal epoch seconds, even though
        # several other APIs use human-readable dates.
        "public_time": str(n.get("published") or 1), "end_time": str(n["expires"] or 2147483647),
        "pict_url": "",
    } for n in active_notices(options, now)]
    return encode_response({"data": {"data": rows}}, MASTER_TRANSPORT_SEED)


@dataclass(frozen=True)
class TimedContest:
    title: str
    description: str
    start: int
    end: int

    @property
    def season(self) -> int:
        return _id([self.start, self.title])

    @property
    def revision(self) -> int:
        return 1 + _id([self.season, self.description, self.end]) % 300_000_000


def scheduled_contest(options: dict, now: int | None = None) -> TimedContest | None:
    now = int(time()) if now is None else now
    start = options["contest_start"]
    if not options["contest_title"] or now < start:
        return None
    duration = options["contest_days"] * 86400
    if options["contest_repeat"]:
        start += (now - start) // duration * duration
    end = min(start + duration, 2147483647)
    if now >= end:
        return None
    return TimedContest(options["contest_title"], options["contest_description"], start, end)


def _boundaries(now: int) -> dict[str, int]:
    today = datetime.fromtimestamp(now, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    return {
        "day": int((today + timedelta(days=1)).timestamp()),
        "week": int((today + timedelta(days=7 - today.weekday())).timestamp()),
        "month": int(next_month.timestamp()),
    }


def gem_request(account: dict, defaults: dict, options: dict, request: dict, *, enabled: bool, now=None) -> dict:
    """Run inside the account lock. A debit against the quota and credit are one file edit."""
    from local_profile import GEM_ITEM_IDS, common_balances

    if (request.get("action") not in ("gems", "buy_gems")
            or request.keys() - {"action", "amount", "receipt", "nonce", "key"}):
        raise AccountError("Only free gem claims are supported.")
    resets = _boundaries(int(time()) if now is None else now)
    period, limit = options["gem_period"], options["free_gems"]
    enabled = enabled and options.get("purchases_enabled", True) and limit > 0
    ledger = account.get("gem_allowance", {})
    # Tally all three periods even when a different period is selected. Changing
    # the operator's policy must not reset the current week's or month's claims.
    consumed = {
        key: ledger.get(key, {}).get("used", 0) if ledger.get(key, {}).get("reset") == reset else 0
        for key, reset in resets.items()
    }
    remaining = max(limit - consumed[period], 0) if enabled else 0
    paid, free, total = GEM_ITEM_IDS
    amounts = common_balances(defaults, account)
    balance = amounts[total]
    if request["action"] == "buy_gems":
        amount = request.get("amount")
        receipt = request.get("receipt")
        if (type(amount) is not int or amount <= 0 or not isinstance(receipt, str)
                or not re.fullmatch("[0-9a-f]{32}", receipt)):
            raise AccountError("Choose a positive whole number of gems and a valid receipt.")
        history = ledger.get("receipts", {})
        if receipt in history:
            if history[receipt] != amount:
                raise AccountError("This receipt was already used for a different order.")
        else:
            if not enabled:
                raise AccountError("Free gems are disabled on this server.")
            if amount > remaining or balance + amount > MAX_BALANCE:
                raise AccountError("This exceeds your remaining allowance or gem balance limit.")
            if amounts[paid] + amounts[free] != balance:
                raise AccountError("The gem balance needs an administrator's review.")
            balance += amount
            remaining -= amount
            if "gems" in account:
                account["gems"] = balance
            else:
                account.setdefault("items", {}).update({str(free): amounts[free] + amount, str(total): balance})
            ledger = {key: {"reset": reset, "used": consumed[key] + amount} for key, reset in resets.items()}
            ledger["receipts"] = dict(list(history.items())[-255:] + [(receipt, amount)])
            account["gem_allowance"] = ledger
    # Display-only catalog. No payment or grant action accepts a pack or its price.
    return {"gem_packs": options.get("gem_packs", []), "pack_currency": options.get("pack_currency", "EUR"),
            "balance": balance, "remaining": remaining, "limit": limit, "period": period,
            "reset": resets[period], "enabled": enabled}
