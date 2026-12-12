"""Resolve the verified game packages and import resources into local state."""

import argparse
import gzip
import zlib
from contextlib import closing, contextmanager, suppress
import hashlib
import http.client
import json
import re
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from prepare_local_data import PROJECT, RELEASE_TOOLS, MirrorRedirect, directory, mirror_origin, require_mirror_url
from resource_download import ResourceStream, TransferCancelled, check_stop


GITHUB_PACKS = ("https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/"
                "releases/download/resources-v1/")
GITHUB_RELEASE_PATH = re.compile(r"/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/releases/download/[^/]+/")
GITHUB_ASSET_HOSTS = frozenset(("release-assets.githubusercontent.com", "objects.githubusercontent.com"))
RESOURCE_DIRECTORIES = ("adv", "bg", "bg_img", "ch", "co", "debug", "font", "login",
                        "menu", "message", "puzzle", "sound", "tutorial")


@dataclass(frozen=True)
class Package:
    key: str
    name: str
    size: int
    sha256: str


STOCK = Package(
    "stock", "gravure-chance-1.11.2.apk", 67_529_719,
    "8b499ebece74b5224eddc4a2ab28a298e414e1418e105cc29d313fa91cfe9c42",
)
REVIVAL = Package(
    "revival", "tologra-revival-v014.apk", 531_688_420,
    "0a28603191d9aee0208bf1273a6d9cb8f3aec082d573f476cc99c6b93a01926d",
)
PACKAGES = (STOCK, REVIVAL)


class InvalidApk(ValueError):
    """A selected APK does not match a supported release."""


class GitHubAssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != "https" or target.netloc not in GITHUB_ASSET_HOSTS:
            raise ValueError("GitHub redirected the package to an unexpected host.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def regular_file(path: Path) -> bool:
    return not path.is_symlink() and path.resolve() == path and path.is_file()


def package_matches(file, package: Package) -> bool:
    if file.seek(0, 2) != package.size:
        return False
    file.seek(0)
    return hashlib.file_digest(file, "sha256").hexdigest() == package.sha256


def matches(path: Path, package: Package) -> bool:
    if not regular_file(path) or path.stat().st_size != package.size:
        return False
    with path.open("rb") as file:
        return package_matches(file, package)


def stage_package(stream, destination: Path, package: Package, *,
                  progress: Callable[[int], None] | None = None, stop_file: Path | None = None,
                  reuse_verified_destination: bool = False) -> Path:
    if destination.is_symlink() or destination.resolve() != destination:
        raise ValueError(f"Cannot copy the APK to a linked path: {destination}.")
    temporary = None
    digest = hashlib.sha256()
    remaining = package.size
    next_report = 0.0
    # A network read1 can return available bytes without filling the whole chunk.
    read_chunk = getattr(stream, "read1", None) or stream.read
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".apk-", delete=False) as file:
            temporary = Path(file.name)
            while remaining:
                check_stop(stop_file)
                chunk = read_chunk(min(1024 * 1024, remaining))
                if not chunk:
                    break
                digest.update(chunk)
                file.write(chunk)
                remaining -= len(chunk)
                if progress is not None and remaining and (now := time.monotonic()) >= next_report:
                    progress(package.size - remaining)
                    next_report = now + 0.25
        check_stop(stop_file)
        if remaining or read_chunk(1) or digest.hexdigest() != package.sha256:
            raise InvalidApk(f"This file does not match the verified {package.name}.")
        check_stop(stop_file)
        # Concurrent preparations may publish the same verified bytes.
        if not reuse_verified_destination or not matches(destination, package):
            try:
                temporary.replace(destination)
            except PermissionError:
                if not reuse_verified_destination or not matches(destination, package):
                    raise
        return destination
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def import_package(path: Path, cache: Path, *, revival_only: bool = False) -> tuple[Package, Path]:
    path = path.absolute()
    if not regular_file(path) or path.suffix.casefold() != ".apk":
        raise InvalidApk(f"Choose a local APK file: {path}.")
    size = path.stat().st_size
    packages = (REVIVAL,) if revival_only else PACKAGES
    package = next((candidate for candidate in packages if candidate.size == size), None)
    if package is None:
        if revival_only:
            raise InvalidApk("The server requires the verified Revival v014 APK.")
        raise InvalidApk("Choose the verified original 1.11.2 APK or the Revival v014 APK.")
    destination = cache / package.name
    if path == destination or (revival_only and matches(destination, package)):
        if not matches(path, package):
            raise InvalidApk(f"This file does not match the verified {package.name}.")
        return package, destination
    with path.open("rb") as stream:
        return package, stage_package(stream, destination, package, reuse_verified_destination=revival_only)


def resource_base_url(mirror_url: str | None) -> str:
    if mirror_url:
        return mirror_url
    installed = PROJECT / "runtime" / "resource-base-url.txt"
    if installed.exists():
        if not regular_file(installed) or installed.stat().st_size > 4096:
            raise ValueError(f"Could not read the configured download source: {installed}.")
        return installed.read_text(encoding="utf-8-sig").strip()
    return GITHUB_PACKS


def package_parts(package: Package) -> list[Package]:
    # Only use a local index shipped with the launcher. Never trust remote
    # paths, lengths or hashes, including those from an alternate mirror.
    index = (RELEASE_TOOLS or PROJECT / "tools") / "resource-packs.json"
    if not index.exists():
        return []
    if not regular_file(index) or index.stat().st_size > 65536:
        raise ValueError(f"Cannot read the part index for {package.name}.")
    data = json.loads(index.read_text(encoding="utf-8"))
    return checked_parts(package, data.get(package.name) if isinstance(data, dict) else None)


def checked_parts(package: Package, record) -> list[Package]:
    if (not isinstance(record, dict) or record.get("sha256") != package.sha256
            or record.get("size") != package.size or not isinstance(record.get("parts"), list)
            or not 1 <= len(record["parts"]) <= 64):
        raise ValueError(f"Incorrect part index for {package.name}.")
    parts = []
    for number, item in enumerate(record["parts"], 1):
        name = f"{Path(package.name).stem}.pak.{number:03}"
        if (not isinstance(item, dict) or item.get("file") != name
                or type(item.get("size")) is not int or not 0 < item["size"] < 48 * 1024 * 1024
                or not isinstance(item.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", item["sha256"])):
            raise ValueError(f"Invalid part entry for {name}.")
        parts.append(Package(package.key, name, item["size"], item["sha256"]))
    return parts


class PartStream:
    """Expose gzip members as a single bounded stream to stage_package."""

    def __init__(self, sources):
        self.sources = iter(sources)
        self.current = None

    def close(self):
        if self.current is not None:
            self.current.close()
            self.current = None

    def read(self, size):
        while True:
            if self.current is None:
                source = next(self.sources, None)
                if source is None:
                    return b""
                self.current = gzip.open(source, "rb")
            try:
                data = self.current.read(size)
            except (EOFError, zlib.error) as error:
                raise InvalidApk("Invalid compressed game data.") from error
            if data:
                return data
            self.close()


@contextmanager
def verified_parts(package, parts, destination, base, opener, progress, stop_file, *,
                   folder="v1", partials=None):
    local = PROJECT / "resources" / folder
    if partials is None:
        partials = destination.parent / "parts-v1"
    downloaded = []
    total = sum(part.size for part in parts)

    def sources():
        previous = 0
        for part in parts:
            check_stop(stop_file)
            path = local / part.name
            if not matches(path, part):
                path = directory(partials) / part.name
                if not matches(path, part):
                    if not base:
                        raise ValueError(f"Missing or damaged {part.name}. Choose a download source in Game files.")
                    url = base._replace(path=base.path + part.name).geturl()
                    request = Request(url, headers={"User-Agent": "GravureLocal/1.0", "Accept-Encoding": "identity"})

                    def report(received):
                        if progress:
                            progress((previous + received) * package.size // total)

                    with ResourceStream(opener, request, timeout=30, stop_file=stop_file) as response:
                        stage_package(response, path, part, progress=report, stop_file=stop_file,
                                      reuse_verified_destination=True)
                downloaded.append(path)
            yield path
            previous += part.size
            if progress and previous < total:
                progress(previous * package.size // total)

    with closing(PartStream(sources())) as stream:
        result = stage_package(stream, destination, package, stop_file=stop_file, reuse_verified_destination=True)
    yield result
    # Keep verified parts on failure/cancellation, discard only after atomic installation.
    for path in downloaded:
        with suppress(OSError):
            path.unlink(missing_ok=True)


def download_source(url):
    if not url:
        return None, None
    base = require_mirror_url(url)
    base = base._replace(path=base.path.rstrip("/") + "/")
    is_github_release = mirror_origin(base) == ("https", "github.com", 443) and bool(
        GITHUB_RELEASE_PATH.fullmatch(base.path)
    )
    redirect = GitHubAssetRedirect() if is_github_release else MirrorRedirect(base)
    opener = build_opener(ProxyHandler({}), redirect) if base.scheme == "http" else build_opener(redirect)
    return base, opener


def acquire(package: Package, cache: Path, *, source: Path | None, mirror_url: str | None,
            report_progress: bool = False, stop_file: Path | None = None) -> Path:
    check_stop(stop_file)
    if source is not None:
        source = source.absolute()
        if not matches(source, package):
            raise ValueError(f"The selected APK does not match {package.name}: {source}.")
        return source

    destination = cache / package.name
    if matches(destination, package):
        return destination
    candidates = [PROJECT / package.name]
    if package == STOCK:
        candidates.extend(PROJECT.glob("*1.11.2*.apk"))
    for candidate in dict.fromkeys(candidates):
        if matches(candidate, package):
            return candidate

    url = resource_base_url(mirror_url)
    bundled = PROJECT / "resources" / "v1"
    # GitHub Release assets sit directly under the tag, without subdirectories.
    split = url.rstrip("/").endswith(("/resources/v1", "/releases/download/resources-v1"))
    if not url and not bundled.is_dir():
        raise ValueError("No download URL is configured. Choose a download source in Game files.")
    base, opener = download_source(url)

    parts = package_parts(package) if split or bundled.is_dir() else []
    use_parts = parts and (split or all(matches(bundled / part.name, part) for part in parts))
    if not use_parts and not base:
        raise ValueError("No download URL is configured. Choose a download source in Game files.")

    def report(received: int) -> None:
        print(f"GRAVURE_RESOURCE_PROGRESS={package.key}|{received}|{package.size}", file=sys.stderr, flush=True)

    check_stop(stop_file)
    if report_progress:
        report(0)
    try:
        if use_parts:
            with verified_parts(package, parts, destination, base, opener,
                                report if report_progress else None, stop_file) as installed:
                check_stop(stop_file)
        else:
            url = base._replace(path=base.path + package.name).geturl()
            print(f"Downloading {package.name} from {base.hostname}…", file=sys.stderr)
            request = Request(url, headers={"User-Agent": "GravureLocal/1.0", "Accept-Encoding": "identity"})
            with ResourceStream(opener, request, timeout=30, stop_file=stop_file) as response:
                installed = stage_package(response, destination, package,
                                          progress=report if report_progress else None, stop_file=stop_file)
        if report_progress:
            report(package.size)
        return installed
    finally:
        if report_progress:
            print(f"GRAVURE_RESOURCE_DONE={package.key}", file=sys.stderr, flush=True)


def import_folder(folder: Path, cache: Path, state: Path, *, revival_only: bool = False):
    folder = folder.absolute()
    if folder.resolve() != folder or not folder.is_dir():
        if revival_only:
            raise ValueError("Choose a local folder that contains the Revival v014 APK.")
        raise ValueError("Choose a local folder with the APKs or the extracted game files.")
    packages = (REVIVAL,) if revival_only else PACKAGES
    names = {package.name for package in packages}
    sizes = {package.size: package for package in packages}
    found = {}
    invalid_apk = None
    for location in (folder, folder / "apks", folder / "data" / "apks"):
        for file in sorted(location.glob("*.apk")):
            candidate = sizes.get(file.stat().st_size) if regular_file(file) else None
            if candidate is None and file.name.casefold() not in names:
                continue
            if candidate is not None and candidate.key in found:
                continue
            try:
                package, installed = import_package(file, cache, revival_only=revival_only)
            except InvalidApk as error:
                if invalid_apk is None:
                    invalid_apk = error
                print(f"Skipped {file.name}. {error}", file=sys.stderr)
                continue
            found[package.key] = installed
            if revival_only:
                return found, None
    if revival_only:
        if invalid_apk is not None:
            raise invalid_apk
        raise ValueError("The folder does not contain the verified Revival v014 APK.")

    from recover_revival_assets import prepare_resources

    revival = found.get(REVIVAL.key)
    if revival is not None:
        return found, prepare_resources(state, apk_path=revival)

    candidates = (folder / "dl" / "res" / "assets", folder / "assets" / "offline" / "dl" / "res" / "assets",
                  folder / "data" / "recovered-assets", folder / "recovered-assets", folder)
    source = next((path for path in candidates
                   if any((path / name).is_dir() for name in RESOURCE_DIRECTORIES)), None)
    if source is None and not found:
        if invalid_apk is not None:
            raise invalid_apk
        raise ValueError("The folder does not contain a recognized APK or an extracted game files folder.")
    recovery = prepare_resources(state, source=source) if source is not None else None
    return found, recovery


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--resource-base-url")
    parser.add_argument("--need-stock", action="store_true")
    parser.add_argument("--need-revival", action="store_true")
    parser.add_argument("--prefer-recovered-assets", action="store_true")
    parser.add_argument("--startup-english", action="store_true")
    parser.add_argument("--startup-online", action="store_true")
    parser.add_argument("--report-progress", action="store_true")
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--stock-apk", type=Path)
    parser.add_argument("--revival-apk", type=Path)
    parser.add_argument("--import-revival-only", action="store_true")
    imports = parser.add_mutually_exclusive_group()
    imports.add_argument("--import-apk", type=Path)
    imports.add_argument("--import-folder", type=Path)
    args = parser.parse_args()
    if args.import_revival_only and args.import_apk is None and args.import_folder is None:
        parser.error("--import-revival-only requires --import-apk or --import-folder")
    state = args.state_root.resolve()
    if state.is_relative_to(PROJECT):
        parser.exit(1, "Selecciona un directorio de datos fuera del proyecto.\n")

    required_package = None
    try:
        cache = directory(state / "data" / "apks")
        recovery = None
        if args.import_folder is not None:
            found, recovery = import_folder(args.import_folder, cache, state, revival_only=args.import_revival_only)
        elif args.import_apk is not None:
            package, path = import_package(args.import_apk, cache, revival_only=args.import_revival_only)
            found = {package.key: path}
            if package == REVIVAL and not args.import_revival_only:
                from recover_revival_assets import prepare_resources

                recovery = prepare_resources(state, apk_path=path)
        else:
            found = {}
            prefer_assets = args.prefer_recovered_assets
            if args.startup_english or args.startup_online:
                from startup_packs import try_install, use_direct_assets

                options = dict(mirror_url=args.resource_base_url, report_progress=args.report_progress,
                               stop_file=args.stop_file)
                if args.startup_english:
                    installed = try_install(state, "english", **options)
                    prefer_assets = prefer_assets or (installed and args.startup_online)
            if args.need_revival and prefer_assets and not args.revival_apk:
                from recover_revival_assets import verify_complete_resources

                recovery = verify_complete_resources(state)
                if (recovery is None and args.startup_online and use_direct_assets(state)
                        and try_install(state, "assets", **options)):
                    recovery = verify_complete_resources(state)
            for package in PACKAGES:
                if package == REVIVAL and recovery is not None:
                    continue
                if getattr(args, f"need_{package.key}"):
                    required_package = package
                    found[package.key] = acquire(package, cache, source=getattr(args, f"{package.key}_apk"),
                                                 mirror_url=args.resource_base_url,
                                                 report_progress=args.report_progress, stop_file=args.stop_file)
                    required_package = None
    except TransferCancelled:
        print('{"cancelled":true}')
        return
    except (OSError, ValueError, http.client.HTTPException, zipfile.BadZipFile) as error:
        if args.stop_file is not None and args.stop_file.is_file():
            print('{"cancelled":true}')
            return
        if args.report_progress and required_package is not None:
            print(f"GRAVURE_RESOURCE_REQUIRED={required_package.key}", file=sys.stderr)
        parser.exit(1, f"Could not prepare the game files. {error}\n")
    result = {key: str(path) for key, path in found.items()}
    if recovery is not None:
        result.update(
            resourceRoot=str(recovery.root),
            resourcesAdded=recovery.added,
            resourcesPresent=recovery.present,
            resourceTotal=recovery.total,
        )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
