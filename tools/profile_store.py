"""Persistent guest accounts shared by the local game server and launcher."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import time
from uuid import uuid4

from local_costume_inventory import (
    GRAVURE_UNLOCKED, initial_wardrobe, live_earned_costumes, progressive_inventory,
)


GUEST_ID = re.compile(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}", re.IGNORECASE | re.ASCII)
MAX_BALANCE = 999_999_999
ECONOMY_FILE = "economy-v1.json"
ONLINE_PROGRESSION_FILE = "online-progression-v1"
QUEST_EXPERIENCE = "quest_experience"
STARTER_AFFINITY = "starter_affinity"
GUIDED_TUTORIAL = "guided_tutorial"
LAUNCHER_KEY_HASH = "launcher_key_hash"
REGISTRATION_NAME_LIMIT = 10
_ENROLLMENT_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_ENROLLMENT_CODE = re.compile(rf"[{_ENROLLMENT_ALPHABET}]{{{REGISTRATION_NAME_LIMIT}}}")
_TRANSFER_CODE_LENGTH = 12
_TRANSFER_CODE = re.compile(rf"[A-Za-z0-9]{{{_TRANSFER_CODE_LENGTH}}}")
_TRANSFER_LIFETIME = 30 * 24 * 60 * 60
_TRANSFER_RETRY = 5 * 60
MAX_TRANSFER_SAVE_BYTES = 256 * 1024
MAX_TRANSFER_ENCODED_BYTES = ((MAX_TRANSFER_SAVE_BYTES + 2) // 3) * 4
_TRANSFER = "account_transfer"
_TRANSFER_RECEIPT = "account_transfer_receipt"
_DEVICE = "device_id"
_PREVIOUS_DEVICES = "previous_device_ids"


class AccountError(ValueError):
    pass


def valid_name(name: object) -> bool:
    return isinstance(name, str) and name.isprintable() and len(name.encode("utf-8")) <= 40


def check_registration_name(name: str) -> None:
    # The original Android name dialog uses a LengthFilter on UTF-16 input.
    if len(name.encode("utf-16-le")) > REGISTRATION_NAME_LIMIT * 2:
        raise AccountError("El registro en el juego admite nombres de hasta 10 caracteres.")


def _matches_enrollment_code(name: str, code: str | None) -> bool:
    return code is not None and name.isascii() and hmac.compare_digest(name.upper(), code)


def _transfer_save_valid(value: object) -> bool:
    return isinstance(value, str) and value.isascii() and 0 < len(value) <= MAX_TRANSFER_ENCODED_BYTES


def _transfer_friend_code_valid(value: object) -> bool:
    return type(value) is int and 100_000_000 <= value <= 999_999_999


def _valid_transfer_record(value: object) -> bool:
    return (
        isinstance(value, dict)
        and _transfer_friend_code_valid(value.get("friend_code"))
        and isinstance(value.get("code_hash"), str)
        and re.fullmatch(r"[a-f0-9]{64}", value["code_hash"]) is not None
        and type(value.get("expires")) is int
        and value["expires"] > 0
        and _transfer_save_valid(value.get("save_data"))
    )


def _matches_transfer(value: dict | None, friend_code: int, code_hash: str, now: int) -> bool:
    return (
        value is not None
        and value["friend_code"] == friend_code
        and value["expires"] > now
        and hmac.compare_digest(value["code_hash"], code_hash)
    )


def read_record(path: Path) -> dict | None:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(record, dict) or not valid_name(record.get("name")):
        raise AccountError("El nombre de un perfil guardado no es válido.")
    if "admin" in record and type(record["admin"]) is not bool:
        raise AccountError("El rol guardado no es válido.")
    if LAUNCHER_KEY_HASH in record and (
        "key_material" not in record or not isinstance(record[LAUNCHER_KEY_HASH], str)
        or not re.fullmatch("[0-9a-f]{64}", record[LAUNCHER_KEY_HASH])
    ):
        raise AccountError("La vinculación del launcher no es válida.")
    if "enrollment_code" in record and (
        not isinstance(record["enrollment_code"], str) or not _ENROLLMENT_CODE.fullmatch(record["enrollment_code"])
        or "guest_slot" in record or "key_material" in record
    ):
        raise AccountError("El código de registro guardado no es válido.")
    if "key_material" in record:
        try:
            key = bytes.fromhex(record["key_material"])
        except (ValueError, TypeError):
            key = b""
        if len(key) != 48:
            raise AccountError("La cuenta guardada tiene una clave inválida.")
    device = record.get(_DEVICE)
    if _DEVICE in record and (
        not isinstance(device, str) or not GUEST_ID.fullmatch(device) or device != device.lower()
        or "key_material" not in record
    ):
        raise AccountError("invalid_saved_device")
    if _PREVIOUS_DEVICES in record:
        previous = record[_PREVIOUS_DEVICES]
        if (
            device is None or not isinstance(previous, list)
            or any(not isinstance(value, str) or not GUEST_ID.fullmatch(value) or value != value.lower()
                   for value in previous)
            or len(previous) != len(set(previous)) or device in previous
        ):
            raise AccountError("invalid_saved_device")
    if _TRANSFER in record and ("key_material" not in record or not _valid_transfer_record(record[_TRANSFER])):
        raise AccountError("invalid_saved_transfer")
    if _TRANSFER_RECEIPT in record and (device is None or not _valid_transfer_record(record[_TRANSFER_RECEIPT])):
        raise AccountError("invalid_saved_transfer")
    return record


def write_record(path: Path, record: dict) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as handle:
        temporary = Path(handle.name)
        try:
            json.dump(record, handle, ensure_ascii=False)
            handle.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def set_gravure_availability(record: dict, changes: dict[str, bool] | None) -> None:
    if not changes:
        return
    if progressive_inventory(record):
        earned = {f"1:{item}" for item in live_earned_costumes(record)}
        now = int(time())
        for key, available in changes.items():
            if available and key not in earned:
                record[GRAVURE_UNLOCKED].setdefault(key, now)
    # A subsequent admin decision or quest award supersedes the vacancy left
    # by a sale. A trade must never undo a later administrative lock.
    if "trade_gear_sold" in record:
        record["trade_gear_sold"] = sorted(set(record["trade_gear_sold"]).difference(changes))
    disabled = set(record.get("gravure_disabled", ()))
    disabled.update(key for key, available in changes.items() if not available)
    disabled.difference_update(key for key, available in changes.items() if available)
    if disabled:
        record["gravure_disabled"] = sorted(disabled)
    else:
        record.pop("gravure_disabled", None)


class ProfileStore:
    def __init__(self, state_dir: Path):
        self.directory = (state_dir / "profiles").resolve()
        if self.directory.is_relative_to(Path(__file__).resolve().parents[1]):
            raise ValueError("Choose a state directory outside the project")
        self.retired = self.directory / "retired"

    @property
    def server_economy(self) -> bool:
        return (self.directory.parent / ECONOMY_FILE).is_file()

    @property
    def progressive_start(self) -> bool:
        return self.server_economy or (self.directory.parent / ONLINE_PROGRESSION_FILE).is_file()

    def enable_online_progression(self) -> None:
        # Also signal the separately running admin panel on this server volume.
        marker = self.directory.parent / ONLINE_PROGRESSION_FILE
        if not marker.is_file():
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()

    def initial_items(self) -> dict[str, int]:
        if not self.progressive_start:
            return {}
        from local_rewards import starter_inventory
        return starter_inventory()

    @contextmanager
    def locked(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.directory / ".lock").open("a+b") as lock:
            lock.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                # All clients (native, portal, launcher and administration)
                # enter through this lock. Finish a committed player trade
                # before a reader can observe only one side of the transfer.
                if (self.directory / ".trade-pending").exists():
                    from club_trade import recover
                    recover(self)
                yield
            finally:
                if os.name == "nt":
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def records(directory: Path):
        for path in sorted(directory.glob("*.json")):
            if GUEST_ID.fullmatch(path.stem):
                record = read_record(path)
                if record is not None:
                    yield path, record

    @staticmethod
    def find_client(directory: Path, client_id: str) -> tuple[Path, dict] | None:
        path = directory / (client_id + ".json")
        direct = read_record(path)
        if direct and "key_material" in direct and direct.get("client_id", client_id) == client_id:
            return path, direct
        return next(((path, record) for path, record in ProfileStore.records(directory)
                     if record.get("client_id") == client_id and "key_material" in record), None)

    def get_client(self, client_id: str, *, guest_slot: str | None = None) -> dict | None:
        with self.locked():
            entry = self.find_client(self.directory, client_id)
            if entry is not None and entry[1].get("guest_slot") == guest_slot:
                return entry[1]
            return None

    @staticmethod
    def _active_device(path: Path, record: dict) -> str:
        return record.get(_DEVICE, record.get("client_id", path.stem))

    def _find_device(self, directory: Path, device_id: str) -> tuple[Path, dict] | None:
        path = directory / (device_id + ".json")
        record = read_record(path)
        if record and "key_material" in record and self._active_device(path, record) == device_id:
            return path, record
        return next(((path, record) for path, record in self.records(directory)
                     if "key_material" in record and self._active_device(path, record) == device_id), None)

    def _previous_device(self, device_id: str) -> bool:
        return (
            self._find_device(self.retired, device_id) is not None
            or any(device_id in record.get(_PREVIOUS_DEVICES, ()) for directory in (self.directory, self.retired)
                   for _, record in self.records(directory))
        )

    def authenticate_device(self, device_id: str, *, guest_slot: str | None) -> tuple[str, dict] | None:
        """Resolve the current logical account for a native device ID before checking its wire key."""
        if not isinstance(device_id, str) or not GUEST_ID.fullmatch(device_id):
            return None
        with self.locked():
            entry = self._find_device(self.directory, device_id.lower())
            if entry is None or entry[1].get("guest_slot") != guest_slot:
                return None
            path, record = entry
            return record.get("client_id", path.stem), record

    def create_transfer(
        self, client_id: str, key: bytes, friend_code: int, save_data: str, *, guest_slot: str | None,
    ) -> str:
        if (
            not isinstance(client_id, str) or not GUEST_ID.fullmatch(client_id)
            or not isinstance(key, bytes) or len(key) != 48
            or not _transfer_friend_code_valid(friend_code) or not _transfer_save_valid(save_data)
        ):
            raise AccountError("invalid_transfer_request")
        with self.locked():
            entry = self.find_client(self.directory, client_id.lower())
            if (
                entry is None or entry[1].get("guest_slot") != guest_slot
                or not hmac.compare_digest(bytes.fromhex(entry[1]["key_material"]), key)
            ):
                raise AccountError("unknown_local_profile")
            path, record = entry
            code = "".join(secrets.choice(_ENROLLMENT_ALPHABET) for _ in range(_TRANSFER_CODE_LENGTH))
            record[_TRANSFER] = {
                "friend_code": friend_code,
                "code_hash": hashlib.sha256(code.encode("ascii")).hexdigest(),
                "expires": int(time()) + _TRANSFER_LIFETIME,
                "save_data": save_data,
            }
            write_record(path, record)
            return code

    def redeem_transfer(
        self, device_id: str, key: bytes, friend_code: int, code: str, *, guest_slot: str | None,
    ) -> str:
        if (
            not isinstance(device_id, str) or not GUEST_ID.fullmatch(device_id)
            or not isinstance(key, bytes) or len(key) != 48
            or not _transfer_friend_code_valid(friend_code)
            or not isinstance(code, str) or not _TRANSFER_CODE.fullmatch(code)
        ):
            raise AccountError("invalid_transfer_code")
        device_id = device_id.lower()
        code_hash = hashlib.sha256(code.upper().encode("ascii")).hexdigest()
        with self.locked():
            now = int(time())
            destination = self._find_device(self.directory, device_id)
            if destination is not None:
                _, bound = destination
                receipt = bound.get(_TRANSFER_RECEIPT)
                if bound.get("guest_slot") == guest_slot and _matches_transfer(receipt, friend_code, code_hash, now):
                    if not hmac.compare_digest(bytes.fromhex(bound["key_material"]), key):
                        raise AccountError("transfer_device_conflict")
                    return receipt["save_data"]
            for path, record in self.records(self.directory):
                transfer = record.get(_TRANSFER)
                if record.get("guest_slot") == guest_slot and _matches_transfer(transfer, friend_code, code_hash, now):
                    break
            else:
                raise AccountError("invalid_transfer_code")
            if (
                destination is not None or self._previous_device(device_id) or self.account_path(device_id).exists()
                or hmac.compare_digest(bytes.fromhex(record["key_material"]), key)
            ):
                raise AccountError("transfer_device_conflict")
            previous = [*record.get(_PREVIOUS_DEVICES, ()), self._active_device(path, record)]
            record.update({
                _DEVICE: device_id,
                _PREVIOUS_DEVICES: previous,
                _TRANSFER_RECEIPT: {**transfer, "expires": now + _TRANSFER_RETRY},
                "key_material": key.hex(),
            })
            del record[_TRANSFER]
            record.pop(LAUNCHER_KEY_HASH, None)
            record.pop("launcher_binding", None)
            write_record(path, record)
            return transfer["save_data"]

    def reserve_slot(self, account_id: str) -> None:
        path = self.account_path(account_id)
        with self.locked():
            record = read_record(path)
            if record is None:
                raise AccountError("The selected guest account no longer exists.")
            if "enrollment_code" in record:
                raise AccountError("Register this account using its code from the Web administration panel.")
            if record.get("guest_slot") == account_id:
                return
            if "key_material" in record or "guest_slot" in record:
                raise AccountError("The selected account belongs to a different Android device.")
            write_record(path, dict(record, guest_slot=account_id))

    def register(
        self, client_id: str, key: bytes, name: str, *,
        guided_start: bool = False, preserve_guided_tutorial: bool = False,
        ranked_start: bool = False, starter_affinity: bool = False,
        initial_capacities: Mapping[str, int] | None = None,
        guest_slot: str | None = None,
    ) -> None:
        with self.locked():
            previous = self._find_device(self.directory, client_id)
            if previous:
                if previous[1].get("guest_slot") != guest_slot or not hmac.compare_digest(
                    bytes.fromhex(previous[1]["key_material"]), key
                ):
                    raise AccountError("conflicting_local_profile")
                return
            if self._previous_device(client_id):
                raise AccountError("retired_local_profile")
            starting_capacities = initial_capacities or {}
            binding = {"key_material": key.hex()}
            if ranked_start:
                binding[QUEST_EXPERIENCE] = 0
            progressive = self.progressive_start
            if starter_affinity or progressive:
                binding[STARTER_AFFINITY] = True
            now = datetime.now(timezone.utc)
            if guided_start or progressive:
                binding["registered_at"] = now.strftime("%Y-%m-%d %H:%M:%S")
            if guided_start:
                binding["tutorial_count"] = 0 if preserve_guided_tutorial else 1
            if guided_start and preserve_guided_tutorial:
                binding[GUIDED_TUTORIAL] = True

            def bind(record: dict, *, pending: bool = False) -> dict:
                account = {**starting_capacities, **record, **binding}
                if pending:
                    account["client_id"] = client_id
                # Pending accounts created before the update already have a
                # wardrobe under the legacy rules. Don't reset it on enrollment.
                if progressive and (not pending or progressive_inventory(record)):
                    # Preserve explicit pre-enrollment grants, never inherit the
                    # complete offline template. Date the kit at first sign-in.
                    kit = initial_wardrobe(int(now.timestamp()))
                    account[GRAVURE_UNLOCKED] = {**record.get(GRAVURE_UNLOCKED, {}), **kit}
                    items = self.initial_items()
                    if "gems" in record:
                        for item in ("3", "4", "5"):
                            items.pop(item, None)
                    account["items"] = {**items, **record.get("items", {})}
                return account

            if guest_slot is not None:
                selected = self.account_path(guest_slot)
                record = read_record(selected)
                if record is None or record.get("guest_slot") != guest_slot or "key_material" in record:
                    raise AccountError("unavailable_guest_slot")
                if name != record["name"]:
                    raise AccountError("guest_slot_name_mismatch")
                write_record(selected, bind(record, pending=True))
                return
            for path, record in self.records(self.directory):
                if "key_material" in record:
                    continue
                code = record.get("enrollment_code")
                if _matches_enrollment_code(name, code):
                    del record["enrollment_code"]
                elif record["name"] != name:
                    continue
                elif code is not None:
                    raise AccountError("guest_enrollment_code_required")
                elif "guest_slot" in record:
                    raise AccountError("guest_name_reserved_for_slot")
                write_record(path, bind(record, pending=True))
                return
            path = self.directory / (client_id + ".json")
            if path.exists():
                raise AccountError("conflicting_local_profile")
            write_record(path, bind({"name": name}))

    def advance_tutorial(self, client_id: str, count: int) -> int:
        with self.locked():
            entry = self.find_client(self.directory, client_id)
            if entry is None:
                raise AccountError("unknown_local_profile")
            path, record = entry
            previous = record.get("tutorial_count", 7)
            if count > previous:
                write_record(path, dict(record, tutorial_count=count))
            return max(previous, count)

    def set_leader(self, client_id: str, card_id: int) -> None:
        with self.locked():
            entry = self.find_client(self.directory, client_id)
            if entry is None:
                raise AccountError("unknown_local_profile")
            path, record = entry
            if card_id in record.get("consumed_cards", ()):
                raise AccountError("unknown_leader_card")
            write_record(path, dict(record, leader_card_id=card_id))

    def set_client_name(self, client_id: str, name: object, *, guest_slot: str | None) -> None:
        if (not valid_name(name) or not name.strip()
                or len(name.encode("utf-16-le")) > REGISTRATION_NAME_LIMIT * 2):
            raise AccountError("invalid_user_name")
        with self.locked():
            entry = self.find_client(self.directory, client_id)
            if entry is None or entry[1].get("guest_slot") != guest_slot:
                raise AccountError("unknown_local_profile")
            path, record = entry
            if record["name"] != name:
                write_record(path, dict(record, name=name))

    @contextmanager
    def edit_inventory(self, client_id: str, *, guest_slot: str | None):
        with self.locked():
            entry = self.find_client(self.directory, client_id)
            if entry is None or entry[1].get("guest_slot") != guest_slot:
                raise AccountError("unknown_local_profile")
            path, record = entry
            yield record
            write_record(path, record)

    def create_pending(
        self, name: str, gems: int, items: dict[str, int], *,
        gravure: dict[str, bool] | None = None, affinity: dict[str, int] | None = None,
        capacities: Mapping[str, int] | None = None,
        require_enrollment: bool = False,
    ) -> str:
        if not valid_name(name):
            raise AccountError("Introduce un nombre de hasta 40 bytes válido para el juego.")
        check_registration_name(name)
        with self.locked():
            self.check_pending_name(name)
            account_id = uuid4().hex
            # Pending accounts use the administrator's single gems field as
            # their ledger. Do not retain a second, stale copy of that balance.
            initial = {k: v for k, v in self.initial_items().items() if k not in ("3", "4", "5")}
            record = {"name": name, "gems": gems, "items": {**initial, **items}, **(capacities or {})}
            if self.progressive_start:
                record[GRAVURE_UNLOCKED] = initial_wardrobe(int(time()))
            if require_enrollment:
                used = {name.upper()}
                for _, other in self.records(self.directory):
                    used.add(other["name"].upper())
                    if code := other.get("enrollment_code"):
                        used.add(code)
                while True:
                    code = "".join(secrets.choice(_ENROLLMENT_ALPHABET) for _ in range(REGISTRATION_NAME_LIMIT))
                    if code not in used:
                        record["enrollment_code"] = code
                        break
            if affinity:
                record["affinity"] = dict(affinity)
            set_gravure_availability(record, gravure)
            write_record(self.directory / (account_id + ".json"), record)
            return account_id

    def check_pending_name(self, name: str, account_id: str | None = None) -> None:
        if any(
            path.stem != account_id and "key_material" not in record
            and (record["name"] == name or _matches_enrollment_code(name, record.get("enrollment_code")))
            for path, record in self.records(self.directory)
        ):
            raise AccountError("Ya existe un usuario pendiente con ese nombre.")

    def account_path(self, account_id: str) -> Path:
        if not isinstance(account_id, str) or not GUEST_ID.fullmatch(account_id):
            raise AccountError("El identificador del usuario no es válido.")
        return self.directory / (account_id.lower() + ".json")

    def edit(
        self, account_id: str, name: str | None, gems: int | None, item_changes: dict[str, int],
        *, gravure: dict[str, bool] | None = None, costume_instances: dict[str, str] | None = None,
        affinity: dict[str, int] | None = None,
        capacities: Mapping[str, int] | None = None,
        validate_current: Callable[[dict], None] | None = None,
        edit_cards: Callable[[dict], bool] | None = None,
        edit_progress: Callable[[dict], None] | None = None,
    ) -> None:
        if (name is not None or validate_current is None) and not valid_name(name):
            raise AccountError("Introduce un nombre de hasta 40 bytes válido para el juego.")
        path = self.account_path(account_id)
        with self.locked():
            record = read_record(path)
            if record is None:
                raise AccountError("El usuario ya no está disponible.")
            if gravure and costume_instances:
                consumed = {str(instance) for instance in record.get("consumed_costumes", ())}
                replacements = {f"1:{template}" for template in live_earned_costumes(record)}
                if any(costume_instances.get(key) in consumed and key not in replacements for key in gravure):
                    raise AccountError("Los trajes consumidos son de solo lectura.")
            if validate_current is not None:
                validate_current(record)
            cards_changed = edit_cards(record) if edit_cards is not None else False
            if name is not None and "key_material" not in record:
                check_registration_name(name)
                self.check_pending_name(name, path.stem)
            if name is not None:
                record["name"] = name
            if gems is not None:
                record["gems"] = gems
            if item_changes or validate_current is None:
                record["items"] = dict(record.get("items", {}), **item_changes)
            if affinity:
                record.setdefault("affinity", {}).update(affinity)
            if capacities:
                record.update(capacities)
            set_gravure_availability(record, gravure)
            if edit_progress is not None:
                edit_progress(record)
            if (name is not None or gems is not None or item_changes or gravure or affinity or capacities
                    or cards_changed or edit_progress is not None):
                write_record(path, record)

    def retire(self, account_id: str) -> None:
        path = self.account_path(account_id)
        with self.locked():
            if not path.is_file():
                raise AccountError("El usuario ya no está disponible.")
            self.retired.mkdir(mode=0o700, exist_ok=True)
            destination = self.retired / path.name
            if destination.exists():
                raise AccountError("Ya existe una copia retirada de esta cuenta.")
            os.replace(path, destination)
