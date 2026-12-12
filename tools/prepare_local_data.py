"""Fetch verified archival files and stage the local login test data."""

import argparse
import hashlib
import http.client
import json
import os
import re
import struct
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import SplitResult, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from resource_download import ResourceStream, TransferCancelled, check_stop, wait_to_retry

MANIFEST = Path(__file__).with_name("archived-title-files.json")
PROJECT = MANIFEST.resolve().parent.parent
RELEASE_TOOLS = None
# The signed Windows client stores updates beside the original distribution.
if PROJECT.parent.name == ".client-releases" and len(PROJECT.name.split(".")) == 3 and all(
        part.isdecimal() for part in PROJECT.name.split(".")):
    RELEASE_TOOLS = PROJECT / "tools"
    PROJECT = PROJECT.parent.parent
ARCHIVE_HOST = "web.archive.org"
LOOPBACK_HOSTS = frozenset(("localhost", "127.0.0.1", "::1"))
MIRROR_URL = re.compile(r"https?://[a-z0-9.\[\]:-]+(?:/[a-z0-9._~!$&'()*+,=:@/%-]*)?", re.IGNORECASE | re.ASCII)
ARCHIVE_RECORD = struct.Struct("<HHIII48s")
EMPTY_ARCHIVE = struct.pack("<II", 0x80000004, 0)


@dataclass(frozen=True)
class Download:
    name: str
    url: str
    size: int
    sha256: str

    def matches(self, data: bytes) -> bool:
        return len(data) == self.size and hashlib.sha256(data).hexdigest() == self.sha256


def require_archive_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != ARCHIVE_HOST or not parts.path.startswith("/web/"):
        raise ValueError(f"Expected an HTTPS Wayback replay: {url}")


class ArchiveRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_archive_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def require_mirror_url(url: str) -> SplitResult:
    message = "Use an HTTPS resource directory URL without credentials, query or fragment (HTTP is limited to loopback)."
    if not MIRROR_URL.fullmatch(url):
        raise ValueError(message)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise ValueError(message) from error
    host = parts.hostname
    authority = f"[{host}]" if host and ":" in host else host
    if (not host or port == 0 or not re.fullmatch(re.escape(authority) + r"(?::[0-9]+)?", parts.netloc.lower())
            or (parts.scheme == "http" and host not in LOOPBACK_HOSTS)
            or re.search(r"%(?![0-9a-f]{2})", parts.path, re.IGNORECASE)):
        raise ValueError(message)
    try:
        segments = [unquote(segment, errors="strict") for segment in parts.path.split("/")]
    except UnicodeError as error:
        raise ValueError(message) from error
    for segment in segments:
        if ((segment and not segment.rstrip(" .")) or any(char in segment for char in "/\\%;?#")
                or any(ord(char) < 32 or ord(char) == 127 for char in segment)):
            raise ValueError(message)
    return parts


def mirror_origin(parts: SplitResult) -> tuple[str, str | None, int]:
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return parts.scheme, parts.hostname, port


class MirrorRedirect(HTTPRedirectHandler):
    def __init__(self, base: SplitResult):
        self.origin = mirror_origin(base)
        self.directory = unquote(base.path)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = require_mirror_url(newurl)
        if mirror_origin(target) != self.origin or not unquote(target.path).startswith(self.directory):
            raise ValueError("The resource redirect left the configured directory or HTTPS origin.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_manifest() -> list[Download]:
    downloads = []
    names = set()
    for entry in json.loads(MANIFEST.read_text(encoding="utf-8")):
        download = Download(entry["file"], entry["url"], entry["bytes"], entry["sha256"])
        require_archive_url(download.url)
        if (
            not re.fullmatch(r"[a-z0-9_]+\.(bum|png)", download.name)
            or download.name in names
            or not isinstance(download.size, int)
            or not 0 < download.size <= 8 * 1024 * 1024
            or not re.fullmatch(r"[a-f0-9]{64}", download.sha256)
        ):
            raise ValueError(f"Invalid archive manifest record: {download.name}")
        names.add(download.name)
        downloads.append(download)
    return downloads


def read_verified(path: Path, download: Download) -> bytes | None:
    if not path.is_file():
        return None
    with path.open("rb") as file:
        data = file.read(download.size + 1)
    return data if download.matches(data) else None


def fetch(download: Download, mirror: SplitResult | None = None, *, stop_file: Path | None = None) -> bytes:
    url = download.url if mirror is None else mirror._replace(path=mirror.path + download.name).geturl()
    for attempt in range(3):
        check_stop(stop_file)
        # A timed-out attempt may still be unwinding its response or redirects.
        redirect = ArchiveRedirect() if mirror is None else MirrorRedirect(mirror)
        opener = (build_opener(ProxyHandler({}), redirect) if mirror is not None and mirror.scheme == "http"
                  else build_opener(redirect))
        request = Request(url, headers={"User-Agent": "GravureLocal/1.0", "Accept-Encoding": "identity"})
        try:
            contents = bytearray()
            limit = download.size + 1
            with ResourceStream(opener, request, timeout=20, stop_file=stop_file) as response:
                while len(contents) < limit:
                    chunk = response.read1(min(1024 * 1024, limit - len(contents)))
                    if not chunk:
                        break
                    contents.extend(chunk)
            data = bytes(contents)
            if not download.matches(data):
                raise ValueError("Downloaded resource did not match the pinned size and SHA-256")
            return data
        except (OSError, http.client.HTTPException, ValueError) as error:
            check_stop(stop_file)
            permanent_http_error = isinstance(error, HTTPError) and error.code in (400, 401, 403, 404, 410)
            if permanent_http_error or attempt == 2:
                raise ValueError(f"Could not download {download.name}: {error}") from error
            wait_to_retry(attempt + 1, stop_file)
    raise AssertionError("Unreachable download state")


def directory(path: Path) -> Path:
    if path.resolve() != path:
        raise ValueError(f"Cannot stage downloads through a redirected path: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def preserve_matching_archive(path: Path, data: bytes) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
        raise ValueError(f"Existing title archive differs and was preserved: {path}")


def write_file(path: Path, data: bytes, *, preserve: bool) -> None:
    if path.is_symlink():
        raise ValueError(f"Cannot write through a linked file: {path}")
    if preserve and path.exists():
        preserve_matching_archive(path, data)
        return

    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".title-", delete=False) as file:
        temporary = Path(file.name)
    try:
        temporary.write_bytes(data)
        if not preserve:
            temporary.replace(path)
        else:
            try:
                # Both operations publish without replacing a concurrent existing file.
                if os.name == "nt":
                    temporary.rename(path)
                else:
                    os.link(temporary, path)
            except FileExistsError:
                preserve_matching_archive(path, data)
    finally:
        temporary.unlink(missing_ok=True)


def cached_payload(download: Download, cache: Path, legacy: Path, mirror: SplitResult | None = None, *,
                   stop_file: Path | None = None) -> bytes:
    check_stop(stop_file)
    destination = cache / download.name
    if destination.is_symlink():
        raise ValueError(f"Cannot use a linked cache file: {destination}")
    data = read_verified(destination, download)
    if data is not None:
        return data
    data = read_verified(legacy / download.name, download)
    if data is None:
        source = "Wayback" if mirror is None else f"the configured resource server ({mirror.hostname})"
        print(f"Downloading {download.name} from {source}", file=sys.stderr)
        data = fetch(download, mirror, stop_file=stop_file)
    check_stop(stop_file)
    write_file(destination, data, preserve=False)
    return data


def aligned_size(size: int, alignment: int) -> int:
    return (size + alignment - 1) & -alignment


def pad(data: bytes, alignment: int) -> bytes:
    return data.ljust(aligned_size(len(data), alignment), b"\0")


def expand_compressed_archive(archive: bytes, expected_size: int) -> bytearray:
    """Expand a pinned LZS archive and verify its decoded length."""
    if len(archive) < 4 or struct.unpack_from("<I", archive)[0] != expected_size:
        raise ValueError("Unexpected compressed LZS archive size.")

    expanded = bytearray()
    ring = bytearray(4096)
    cursor, position = 4, 4078
    while cursor < len(archive) and len(expanded) < expected_size:
        flags = archive[cursor]
        cursor += 1
        for bit in range(8):
            if flags & (1 << bit):
                if cursor >= len(archive):
                    raise ValueError("Truncated LZS literal.")
                values = (archive[cursor],)
                cursor += 1
            else:
                if cursor + 2 > len(archive):
                    raise ValueError("Truncated LZS back reference.")
                low, high = archive[cursor:cursor + 2]
                cursor += 2
                offset = low | ((high & 240) << 4)
                values = (ring[(offset + index) & 4095] for index in range((high & 15) + 3))
            for value in values:
                expanded.append(value)
                ring[position] = value
                position = (position + 1) & 4095
            if len(expanded) >= expected_size:
                break
    if len(expanded) != expected_size or cursor != len(archive):
        raise ValueError("Invalid compressed LZS archive.")
    return expanded


def raw_archive(members: list[tuple[str, int, bytes]]) -> bytes:
    header = bytearray(aligned_size(ARCHIVE_RECORD.size * len(members), 128))
    body = bytearray()
    for index, (name, kind, content) in enumerate(members):
        encoded_name = (name.encode("ascii") + b"\0").ljust(48, b"\xff")
        ARCHIVE_RECORD.pack_into(
            header, index * ARCHIVE_RECORD.size, len(members) if index == 0 else 0,
            kind, len(header) + len(body), len(content), index, encoded_name,
        )
        body.extend(pad(content, 128))
    return struct.pack("<I", 0x80000000 | (len(header) + len(body))) + header + body


def chunk(tag: bytes, payload: bytes) -> bytes:
    return tag + struct.pack("<I", 8 + len(payload)) + payload


def idle_marker(name: str) -> bytes:
    # A diagnostic one-node marker with no authored animation curves or keyframes.
    metadata = (
        chunk(b"NAME", pad(name.encode("ascii") + b"\0", 4))
        + chunk(b"MPRA", struct.pack("<ffI", 0.0, 1.0, 0))
        + chunk(b"FCTN", struct.pack("<HB", 1, 5) + b"head\0")
        + chunk(b"MFAT", bytes(4))
        + chunk(b"MFCD", bytes(4))
    )
    return chunk(b".BUM", chunk(b"ANIM", chunk(b"MOTI", metadata)))


def stage_archives(payloads: dict[str, bytes], destination: Path, *, stop_file: Path | None = None) -> None:
    def originals(*names: str) -> list[tuple[str, int, bytes]]:
        return [(name, 4 if name.endswith(".png") else 0, payloads[name]) for name in names]

    # The costume table is a neutral test lookup with a single supported bit.
    costume = [("covermesh.bin", 101, struct.pack("<5I", 0, 0, 12, 0, 1))]
    idle = [(name + ".bum", 1, idle_marker(name)) for name in ("co_com_wait00", "ch_com_wait00")]
    archives = {
        "bg/bg02.lzs": raw_archive(originals("bg02_gs00.bum")),
        "ch/ch02.lzs": raw_archive(originals("ch02.bum", "tex_ch02_face_01.png", "tex_ch02_hair_01.png")),
        "co/co01.lzs": raw_archive(costume + originals("co01_nsr.bum", "tex_co01_cos_01.png", "tex_co01_skin_01.png")),
        "co/co_motion.lzs": raw_archive(idle),
        "login/login.lzs": EMPTY_ARCHIVE,
    }
    for name, content in archives.items():
        check_stop(stop_file)
        target = destination / name
        directory(target.parent)
        write_file(target, content, preserve=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True, help="Local state directory outside the repository")
    parser.add_argument("--resource-base-url", help="HTTPS mirror directory containing the pinned manifest filenames")
    parser.add_argument("--stop-file", type=Path)
    args = parser.parse_args()
    state = args.state_root.resolve()
    if state.is_relative_to(PROJECT):
        parser.exit(1, "Choose a state directory outside the repository.\n")

    try:
        check_stop(args.stop_file)
        mirror = None
        if args.resource_base_url:
            base = require_mirror_url(args.resource_base_url)
            mirror = base._replace(path=base.path.rstrip("/") + "/")
        downloads = read_manifest()
        cache = directory(state / "data" / "downloads")
        payloads = {download.name: cached_payload(download, cache, state / "evidence" / "remote", mirror,
                                                   stop_file=args.stop_file)
                    for download in downloads}
        check_stop(args.stop_file)
        destination = directory(state / "data" / "title-assets")
        stage_archives(payloads, destination, stop_file=args.stop_file)
    except TransferCancelled:
        print('{"cancelled":true}')
        return
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Unable to prepare the local app data: {error}\n")
    print(destination)


if __name__ == "__main__":
    main()
