"""Read the compatible master catalog embedded in the pinned Revival APK."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping
from urllib.parse import parse_qsl

import msgpack


REVIVAL_APK_SHA256 = "0a28603191d9aee0208bf1273a6d9cb8f3aec082d573f476cc99c6b93a01926d"
REVIVAL_APK_SIZE = 531_688_420
_REVIVAL_DEX_SHA256 = "45151a6c03f8936e18486963f1be4845cb16bcac2d987a7e16d6b9b3fa2d785c"
_REVIVAL_DEX_SIZE = 33_967_404
_MASTER_CLASS = "Llib/smart/frame/game/EmbeddedMasters;"
_STRING_BUILDER = "Ljava/lang/StringBuilder;"
_MASTER_IDS = (*range(1, 19), 24, 28, 30)


class RevivalCatalogError(ValueError):
    """Invalid input or unexpected embedded catalog."""


@dataclass(frozen=True, slots=True)
class RevivalDex:
    """Read-only access to the methods and strings used by the embedded replies."""

    _data: bytes

    def __post_init__(self) -> None:
        if (
            not isinstance(self._data, bytes)
            or len(self._data) != _REVIVAL_DEX_SIZE
            or self._data[:8] != b"dex\n035\0"
            or hashlib.sha256(self._data).hexdigest() != _REVIVAL_DEX_SHA256
        ):
            raise RevivalCatalogError("The classes.dex file does not match the pinned Revival APK.")

    def string(self, index: int) -> str:
        """Resolve a DEX string literal or identifier."""
        if not 0 <= index < self._word(0x38):
            raise RevivalCatalogError("Embedded DEX string index is out of range.")
        offset = self._word(self._word(0x3C) + index * 4)
        _, offset = self._uleb(offset)
        end = self._data.index(b"\0", offset)
        return self._data[offset:end].decode("utf-8")

    def method_reference(self, index: int) -> tuple[str, str]:
        """Return the owning descriptor and name referenced by a DEX invoke."""
        if not 0 <= index < self._word(0x58):
            raise RevivalCatalogError("Embedded DEX method index is out of range.")
        owner, _, name = struct.unpack_from("<HHI", self._data, self._word(0x5C) + index * 8)
        return self._type(owner), self.string(name)

    def method_code(self, class_descriptor: str, name: str) -> memoryview:
        """Return the instruction bytes for an unambiguous method in a class."""
        class_data = None
        for index in range(self._word(0x60)):
            offset = self._word(0x64) + index * 32
            if self._type(self._word(offset)) == class_descriptor:
                class_data = self._word(offset + 24)
                break
        if not class_data:
            raise RevivalCatalogError(f"Missing embedded DEX class {class_descriptor}.")

        sizes = []
        offset = class_data
        for _ in range(4):
            size, offset = self._uleb(offset)
            sizes.append(size)
        static_fields, instance_fields, direct_methods, virtual_methods = sizes
        for _ in range(2 * (static_fields + instance_fields)):
            _, offset = self._uleb(offset)
        matches = []
        for count in (direct_methods, virtual_methods):
            method = 0
            for _ in range(count):
                delta, offset = self._uleb(offset)
                method += delta
                _, offset = self._uleb(offset)
                code, offset = self._uleb(offset)
                if self.method_reference(method) == (class_descriptor, name):
                    matches.append(code)
        if len(matches) != 1 or not matches[0]:
            raise RevivalCatalogError(f"Expected one defined method {class_descriptor} {name}.")

        code = matches[0]
        start = code + 16
        end = start + 2 * self._word(code + 12)
        if end > len(self._data) or start == end:
            raise RevivalCatalogError(f"Invalid bytecode range for {class_descriptor} {name}.")
        return memoryview(self._data)[start:end]

    def concatenated_string(
        self, class_descriptor: str, name: str, *, trailing_decode: tuple[str, str] | None = None
    ) -> str:
        """Read literal chunks, validating an optional decoder call without executing it."""
        code = self.method_code(class_descriptor, name)
        offset = 0

        def take_word() -> int:
            nonlocal offset
            if offset + 2 > len(code):
                raise RevivalCatalogError(f"Truncated instruction in {name}.")
            result = struct.unpack_from("<H", code, offset)[0]
            offset += 2
            return result

        def expect(word: int) -> None:
            if take_word() != word:
                raise RevivalCatalogError(f"Unexpected bytecode in {name}.")

        def invoke(opcode: int, target: tuple[str, str], registers: int) -> None:
            expect(opcode)
            if self.method_reference(take_word()) != target:
                raise RevivalCatalogError(f"Unexpected invocation in {name}.")
            expect(registers)

        expect(0x0022)  # new-instance v0
        if self._type(take_word()) != _STRING_BUILDER:
            raise RevivalCatalogError(f"Missing StringBuilder in {name}.")
        invoke(0x1070, (_STRING_BUILDER, "<init>"), 0x0000)

        chunks = []
        opcode = take_word()
        while opcode in (0x011A, 0x011B):  # const-string[/jumbo] v1
            index = take_word()
            if opcode == 0x011B:
                index |= take_word() << 16
            chunks.append(self.string(index))
            invoke(0x206E, (_STRING_BUILDER, "append"), 0x0010)
            opcode = take_word()
        if not chunks or opcode != 0x106E or self.method_reference(take_word()) != (_STRING_BUILDER, "toString"):
            raise RevivalCatalogError(f"Missing complete StringBuilder reply in {name}.")
        expect(0x0000)
        expect(0x000C)  # move-result-object v0
        if trailing_decode is not None:
            invoke(0x1071, trailing_decode, 0x0000)
            expect(0x000C)
        expect(0x0011)  # return-object v0
        if offset != len(code):
            raise RevivalCatalogError(f"Unexpected trailing instructions in {name}.")
        return "".join(chunks)

    def _type(self, index: int) -> str:
        return self.string(self._word(self._word(0x44) + index * 4))

    def _word(self, offset: int) -> int:
        return struct.unpack_from("<I", self._data, offset)[0]

    def _uleb(self, offset: int) -> tuple[int, int]:
        value = 0
        for shift in range(0, 32, 7):
            part = self._data[offset]
            offset += 1
            value |= (part & 127) << shift
            if part < 128:
                return value, offset
        raise RevivalCatalogError("Invalid LEB128 value in the embedded DEX.")


@contextmanager
def verified_revival_apk(apk_path: Path | str):
    """Open the pinned package after verifying its exact on-disk bytes."""
    with Path(apk_path).open("rb") as file:
        if file.seek(0, 2) != REVIVAL_APK_SIZE:
            raise RevivalCatalogError("The file does not match the pinned tologra-revival-v014.apk.")
        file.seek(0)
        if hashlib.file_digest(file, "sha256").hexdigest() != REVIVAL_APK_SHA256:
            raise RevivalCatalogError("The file does not match the pinned tologra-revival-v014.apk.")
        file.seek(0)
        with zipfile.ZipFile(file) as apk:
            yield apk


def read_revival_dex(apk_path: Path | str) -> RevivalDex:
    """Open local APK bytes and verify both the package and DEX digests."""
    with verified_revival_apk(apk_path) as apk:
        matches = [entry for entry in apk.infolist() if entry.filename == "classes.dex"]
        if len(matches) != 1 or matches[0].file_size != _REVIVAL_DEX_SIZE:
            raise RevivalCatalogError("Expected one verified classes.dex in the Revival APK.")
        return RevivalDex(apk.read(matches[0]))


def _base64(value: str) -> bytes:
    padded = value + "=" * (-len(value) % 4)
    return base64.b64decode(padded, altchars=b"-_", validate=True)


def _reply_payload(literal: str) -> bytes:
    try:
        form = parse_qsl(
            _base64(literal).decode("ascii"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=2,
        )
        fields = dict(form)
        if len(form) != len(fields) or set(fields) not in ({"data"}, {"data", "token"}):
            raise ValueError
        # The token belongs to the donor wire envelope. Only its data is reusable.
        return _base64(fields["data"])
    except (ValueError, UnicodeError):
        raise RevivalCatalogError("Invalid Revival reply envelope.") from None


def _unpack_reply(payload: bytes) -> dict[str, object]:
    try:
        response = msgpack.unpackb(payload, raw=False, strict_map_key=False)
    except (ValueError, msgpack.UnpackException):
        raise RevivalCatalogError("Invalid MessagePack in the embedded Revival reply.") from None
    if not isinstance(response, dict) or set(response) != {"data"}:
        raise RevivalCatalogError("An embedded Revival reply is missing its data wrapper.")
    return response


def decode_revival_reply(literal: str) -> dict[str, object]:
    """Decode a donor reply without retaining its original transport token."""
    return _unpack_reply(_reply_payload(literal))


@dataclass(frozen=True, slots=True)
class MasterTable:
    master_id: int
    revision: str
    row_count: int
    payload: bytes


@dataclass(frozen=True, slots=True)
class RevivalCatalog:
    master_count_payload: bytes
    tables: Mapping[int, MasterTable]


def load_revival_catalog(source: Path | str | RevivalDex) -> RevivalCatalog:
    """Load a complete catalog with immutable, prevalidated MessagePack bytes."""
    dex = source if isinstance(source, RevivalDex) else read_revival_dex(source)
    count_payload = _reply_payload(dex.concatenated_string(_MASTER_CLASS, "masterCount"))
    count = _unpack_reply(count_payload)["data"]
    if (
        not isinstance(count, dict)
        or set(count) != {"id"}
        or not isinstance(count["id"], list)
        or any(type(item) is not int for item in count["id"])
        or tuple(count["id"]) != _MASTER_IDS
    ):
        raise RevivalCatalogError("The embedded MasterCount reply does not match the expected master IDs.")

    tables: dict[int, MasterTable] = {}
    for master_id in _MASTER_IDS:
        payload = _reply_payload(dex.concatenated_string(_MASTER_CLASS, f"table{master_id}"))
        contents = _unpack_reply(payload)["data"]
        if not isinstance(contents, dict) or set(contents) != {"data", "last_date"}:
            raise RevivalCatalogError(f"Unexpected fields in master table {master_id}.")
        rows, revision = contents["data"], contents["last_date"]
        if (
            not isinstance(rows, list)
            or not rows
            or any(not isinstance(row, dict) for row in rows)
            or not isinstance(revision, str)
            or not revision
        ):
            raise RevivalCatalogError(f"Invalid records or revision in master table {master_id}.")
        tables[master_id] = MasterTable(master_id, revision, len(rows), payload)
    return RevivalCatalog(count_payload, MappingProxyType(tables))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", required=True, type=Path, help="Path to the pinned Revival APK")
    args = parser.parse_args()
    try:
        catalog = load_revival_catalog(args.apk)
    except (RevivalCatalogError, OSError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({
        "tables": [
            {"id": table.master_id, "last_date": table.revision, "rows": table.row_count}
            for table in catalog.tables.values()
        ],
        "total_rows": sum(table.row_count for table in catalog.tables.values()),
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
