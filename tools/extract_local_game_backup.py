"""Stage the original game asset directory from a local Android ADB backup."""

import argparse
import json
import re
import stat
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path
from typing import BinaryIO


ASSETS_ROOT = "apps/jp.furyu.tologra/r/dl/res/assets"
MENU_FILES = ("menu/cycmn_data.lzs", "menu/cyhome_data.lzs")
CHUNK_SIZE = 64 * 1024
MAX_SCAN_BYTES = 16 * (1 << 30)
MAX_ASSET_BYTES = 4 * (1 << 30)
MAX_ASSET_PATHS = 100_000
MAX_ASSET_PATH_LENGTH = 1024
TAR_BLOCK_SIZE = 512
EMPTY_BLOCK = bytes(TAR_BLOCK_SIZE)
REGULAR_TYPES = (tarfile.REGTYPE, tarfile.AREGTYPE)
TAR_TYPES = REGULAR_TYPES + (
    tarfile.DIRTYPE, tarfile.LNKTYPE, tarfile.SYMTYPE,
    tarfile.CHRTYPE, tarfile.BLKTYPE, tarfile.FIFOTYPE,
)
SEGMENT = re.compile(r"[A-Za-z0-9_.-]{1,255}")
PAX_RECORD = re.compile(rb"([1-9][0-9]{0,4}) ([^= \n]+)=")
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{kind}{index}" for kind in ("COM", "LPT") for index in range(1, 10)
}


class BackupError(Exception):
    pass


class BackupPayload:
    """Read the ADB payload in bounded chunks, including from a zlib stream."""

    def __init__(self, source: BinaryIO, compressed: bool) -> None:
        self.source = source
        self.inflater = zlib.decompressobj() if compressed else None
        self.scanned = 0

    def read(self, size: int) -> bytes:
        if self.inflater is None:
            data = self.source.read(size)
        else:
            decoded = bytearray()
            while len(decoded) < size and not self.inflater.eof:
                chunk = self.inflater.unconsumed_tail or self.source.read(CHUNK_SIZE)
                if not chunk:
                    raise BackupError("The compressed backup is truncated. Select a complete copy.")
                decoded.extend(self.inflater.decompress(chunk, size - len(decoded)))
            data = bytes(decoded)
        self.scanned += len(data)
        if self.scanned > MAX_SCAN_BYTES:
            raise BackupError("The backup exceeds 16 GiB after decompression. Use a per-app Gravure Chance backup.")
        return data

    def finish_tar(self) -> None:
        if self.read(TAR_BLOCK_SIZE) != EMPTY_BLOCK:
            raise BackupError("The backup is missing the end of its TAR payload. Select a complete copy.")
        while padding := self.read(CHUNK_SIZE):
            if padding.strip(b"\0"):
                raise BackupError("Unexpected data after the TAR payload. Select an original ADB backup.")
        if self.inflater is not None and (self.inflater.unused_data or self.source.read(1)):
            raise BackupError("Unexpected data after the compressed stream. Select an original ADB backup.")


def read_header_line(source: BinaryIO) -> bytes:
    line = source.readline(33)
    if len(line) > 32 or not line.endswith(b"\n"):
        raise BackupError("Invalid ADB backup header. Select an original .ab file.")
    return line[:-1]


def open_payload(source: BinaryIO) -> BackupPayload:
    # Android's unencrypted full backup header is the same in versions 1–5.
    if read_header_line(source) != b"ANDROID BACKUP":
        raise BackupError("Select an Android ADB backup (.ab) with an ANDROID BACKUP header.")
    if read_header_line(source) not in (b"1", b"2", b"3", b"4", b"5"):
        raise BackupError("Unsupported ADB backup version. Use an unencrypted version 1 through 5 backup.")
    compression = read_header_line(source)
    if compression not in (b"0", b"1"):
        raise BackupError("Unsupported compression flag. Select an original Android ADB backup.")
    if read_header_line(source) != b"none":
        raise BackupError("This backup is encrypted. Select an unencrypted ADB backup or import the original asset files directly.")
    return BackupPayload(source, compression == b"1")


def read_pax(payload: BackupPayload, size: int) -> dict[bytes, bytes]:
    if not 0 < size <= CHUNK_SIZE:
        raise BackupError("Invalid Android TAR extended header size.")
    padded_size = size + (-size % TAR_BLOCK_SIZE)
    block = payload.read(padded_size)
    if len(block) != padded_size:
        raise BackupError("The Android TAR extended header is truncated.")
    data = block[:size]
    attributes = {}
    offset = 0
    while offset < size:
        match = PAX_RECORD.match(data, offset)
        if not match:
            raise BackupError("Invalid Android TAR extended header.")
        length, key = match.groups()
        end = offset + int(length)
        if not match.end() < end <= size or data[end - 1] != 10 or key in attributes:
            raise BackupError("Invalid Android TAR extended header.")
        if key.startswith(b"GNU.sparse."):
            raise BackupError("Unsupported sparse TAR entry. Select an original Android ADB backup.")
        attributes[key] = data[match.end():end - 1]
        offset = end
    return attributes


def read_entry(payload: BackupPayload) -> tarfile.TarInfo | None:
    header = payload.read(TAR_BLOCK_SIZE)
    if header == EMPTY_BLOCK:
        payload.finish_tar()
        return None
    member = tarfile.TarInfo.frombuf(header, "utf-8", "surrogateescape")
    if member.type == tarfile.XHDTYPE:
        attributes = read_pax(payload, member.size)
        member = tarfile.TarInfo.frombuf(payload.read(TAR_BLOCK_SIZE), "utf-8", "surrogateescape")
        if b"path" in attributes:
            member.name = attributes[b"path"].decode("utf-8", "surrogateescape")
        if b"size" in attributes:
            size = attributes[b"size"]
            if not re.fullmatch(rb"[0-9]{1,20}", size):
                raise BackupError("Invalid size in the Android TAR extended header.")
            member.size = int(size)

    if member.type not in TAR_TYPES or member.size < 0:
        raise BackupError("Unsupported TAR entry format. Select an original Android ADB backup.")
    if member.isdir():
        # Android PAX can record the directory inode's size without storing directory data.
        member.name = member.name.removesuffix("/")
        member.size = 0
    return member


def transfer_entry(payload: BackupPayload, size: int, output: BinaryIO | None = None) -> None:
    remaining = size
    while remaining:
        block_size = min(remaining, CHUNK_SIZE)
        block = payload.read(block_size)
        if len(block) != block_size:
            raise BackupError("The TAR payload is truncated. Select a complete backup.")
        if output is not None:
            output.write(block)
        remaining -= block_size
    padding = -size % TAR_BLOCK_SIZE
    if padding and len(payload.read(padding)) != padding:
        raise BackupError("The TAR payload is truncated. Select a complete backup.")


def register_asset(relative: str, directory: bool, seen: dict[str, tuple[str, bool]]) -> list[str]:
    parts = relative.split("/")
    if len(relative) > MAX_ASSET_PATH_LENGTH or any(
        not SEGMENT.fullmatch(part) or part.endswith(".") or part.partition(".")[0].upper() in RESERVED_NAMES
        for part in parts
    ):
        raise BackupError(
            f"Unsupported asset path {relative!a}. Use only letters, digits, underscores, hyphens and dots, "
            "with no traversal, trailing dots or Windows device names. Paths must fit within 1024 characters "
            "and each component within 255 characters."
        )

    for depth in range(1, len(parts) + 1):
        path = "/".join(parts[:depth])
        key = path.casefold()
        is_directory = directory or depth < len(parts)
        previous = seen.get(key)
        if previous is not None:
            if previous != (path, is_directory):
                raise BackupError(f"Conflicting asset paths {previous[0]!a} and {path!a}. Correct the backup before importing.")
            if not is_directory:
                raise BackupError(f"Duplicate asset path {path!a}. Select a backup with one copy of each asset.")
        else:
            seen[key] = (path, is_directory)
            if len(seen) > MAX_ASSET_PATHS:
                raise BackupError("The backup has more than 100,000 game asset paths. Select a smaller backup.")
    return parts


def stage_assets(payload: BackupPayload, stage: Path) -> dict:
    seen: dict[str, tuple[str, bool]] = {}
    count = byte_count = 0
    prefix = ASSETS_ROOT + "/"
    while (member := read_entry(payload)) is not None:
        if member.name == ASSETS_ROOT and not member.isdir():
            raise BackupError("Expected a directory at the original game asset path.")
        if not member.name.startswith(prefix):
            transfer_entry(payload, member.size)
            continue

        relative = member.name[len(prefix):]
        parts = register_asset(relative, member.isdir(), seen)
        if member.isdir():
            continue
        if member.type not in REGULAR_TYPES:
            raise BackupError(f"Expected a regular asset file at {relative!a}. Linked and special files cannot be imported.")
        byte_count += member.size
        if byte_count > MAX_ASSET_BYTES:
            raise BackupError("Game assets in this backup exceed the 4 GiB staging limit. Select a smaller backup.")
        target = stage.joinpath(*parts)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                transfer_entry(payload, member.size, output)
        except OSError:
            raise BackupError(f"Could not stage asset {relative!a}. Check access, path length, and free disk space.") from None
        count += 1

    if not count:
        raise BackupError("No Gravure Chance assets found. Select a .ab from an installation that still has its downloaded game data.")
    present = [name for name in MENU_FILES if seen.get(name) == (name, False)]
    return {
        "fileCount": count,
        "byteCount": byte_count,
        "menuPresent": present,
        "menuMissing": [name for name in MENU_FILES if name not in present],
    }


def extract_backup(backup: Path, destination: Path) -> dict:
    if not backup.is_file():
        raise BackupError("Select an existing Android ADB backup file.")
    if backup.stat().st_size > MAX_SCAN_BYTES:
        raise BackupError("The backup exceeds 16 GiB. Use a per-app Gravure Chance backup.")
    try:
        info = destination.lstat()
    except FileNotFoundError:
        raise BackupError("Choose an existing, empty staging folder without links.") from None
    if not stat.S_ISDIR(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    ) or any(destination.iterdir()):
        raise BackupError("Choose an existing, empty staging folder without links.")

    with backup.open("rb") as source:
        payload = open_payload(source)
        with tempfile.TemporaryDirectory(prefix=".gravure-backup-", dir=destination.parent) as temporary:
            stage = Path(temporary) / "assets"
            stage.mkdir()
            summary = stage_assets(payload, stage)
            destination.rmdir()
            try:
                stage.rename(destination)
            except OSError:
                destination.mkdir(exist_ok=True)
                raise
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True, help="Android ADB backup (.ab)")
    parser.add_argument("--destination", type=Path, required=True, help="Existing empty staging folder")
    args = parser.parse_args()
    try:
        summary = extract_backup(args.backup, args.destination)
    except BackupError as error:
        parser.exit(1, f"{error}\n")
    except (tarfile.TarError, zlib.error):
        parser.exit(1, "The ADB backup payload is invalid or incomplete. Select an original .ab copy.\n")
    except OSError:
        parser.exit(1, "Could not read the backup or write the staging folder. Check access, path length, and free disk space.\n")
    print(json.dumps(summary, separators=(",", ":")))


if __name__ == "__main__":
    main()
