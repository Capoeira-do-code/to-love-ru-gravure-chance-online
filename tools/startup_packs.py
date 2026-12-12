"""Install optional, pinned first-launch data. The download contains bytes, never paths."""

import http.client
import json
import re
import sys
import tempfile
from pathlib import Path

from prepare_game_resources import (
    GITHUB_PACKS, REVIVAL, Package, checked_parts, download_source, verified_parts,
    matches, regular_file, resource_base_url,
)
from prepare_local_data import PROJECT, directory, write_file
from recover_revival_assets import check_content, checked_resource, resource_records
from resource_download import check_stop

INDEX = Path(__file__).with_name("startup-packs.json")
FOLDER = "startup-104"
RELEASE = GITHUB_PACKS.rstrip("/").rsplit("/", 1)[0] + "/v1.0.4/"
ROOTS = {"english": "localization", "assets": "data/recovered-assets"}
LOCALIZED = re.compile(
    r"(?:base-suit|connected-gacha-banner|connected-home-live|connected-item-shop|"
    r"connected-registration-date|en|offer-details|offline-catalog|offline-quest-previews|"
    r"offline-seasonal|stock)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(?:bin|json|lzs|png|so)"
)


def read_index():
    if not regular_file(INDEX) or INDEX.stat().st_size > 65536:
        raise ValueError("Invalid startup index.")
    return json.loads(INDEX.read_text(encoding="utf-8"))


def records(key, index):
    if key == "assets":
        return resource_records(None)
    files = index["localization"]
    if not isinstance(files, dict) or not 1 <= len(files) <= 256:
        raise ValueError("Invalid localization index.")
    seen = set()
    for name, (size, digest) in files.items():
        if (not LOCALIZED.fullmatch(name) or name.lower() in seen or type(size) is not int
                or not 0 < size <= 16 * 1024 * 1024 or not re.fullmatch("[a-f0-9]{64}", digest)):
            raise ValueError("Invalid localization entry.")
        seen.add(name.lower())
    return files


def filename(key):
    return f"tlr-104-{key}.bin"


def source_url(mirror_url):
    url = resource_base_url(mirror_url)
    if url.rstrip("/") == GITHUB_PACKS.rstrip("/"):
        return RELEASE
    # Custom mirrors can put the optional parts next to their regular v1 parts.
    # A blank, disabled source must never fall back to a public host.
    return url if url.rstrip("/").endswith(("/resources/v1", "/releases/download/resources-v1")) else ""


def unpack(stream, files, stage, stop_file):
    for name in sorted(files):
        check_stop(stop_file)
        size, digest = files[name]
        data = check_content(stream.read(size), name, size, digest)
        target = stage / name
        directory(target.parent)
        target.write_bytes(data)
    if stream.read(1):
        raise ValueError("Unexpected trailing startup data.")


def install(state, key, *, mirror_url=None, report_progress=False, stop_file=None):
    """Only add missing files. Keep the existing render/import path on a cache miss."""
    check_stop(stop_file)
    root = state / ROOTS[key]
    index = read_index()
    files = records(key, index)
    entry = index[filename(key)]
    package = Package(key, filename(key), sum(size for size, _ in files.values()), entry["sha256"])
    if not re.fullmatch("[a-f0-9]{64}", package.sha256):
        raise ValueError("Invalid startup digest.")
    parts = checked_parts(package, entry)
    missing = []
    for name, (size, digest) in files.items():
        check_stop(stop_file)
        target = checked_resource(root, name)
        if not target.exists():
            missing.append(name)
        elif not matches(target, Package(key, name, size, digest)):
            return False  # Local overrides take precedence.
    if not missing:
        return True

    base, opener = download_source(source_url(mirror_url))
    partials = state / "data" / ("parts-" + FOLDER)

    def report(received):
        print(f"GRAVURE_RESOURCE_PROGRESS={key}|{received}|{package.size}", file=sys.stderr, flush=True)

    try:
        if report_progress:
            report(0)
        with (tempfile.TemporaryDirectory(dir=state, prefix=".startup-") as work,
              verified_parts(package, parts, Path(work) / package.name, base, opener,
                             report if report_progress else None, stop_file,
                             folder=FOLDER, partials=partials) as payload):
            stage = Path(work) / "ready"
            with payload.open("rb") as stream:
                unpack(stream, files, stage, stop_file)
            check_stop(stop_file)
            directory(root.parent)
            if not root.exists():
                stage.rename(root)
            else:
                # The full set was verified before publication. Publish individual
                # files without replacement if another game mode already exists.
                for name in missing:
                    target = checked_resource(root, name)
                    directory(target.parent)
                    write_file(target, (stage / name).read_bytes(), preserve=True)
        if report_progress:
            report(package.size)
        return True
    finally:
        if report_progress:
            print(f"GRAVURE_RESOURCE_DONE={key}", file=sys.stderr, flush=True)


def try_install(state, key, **options):
    try:
        return install(state, key, **options)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, http.client.HTTPException) as error:
        print(f"Startup pack {key} unavailable. Using local preparation. {error}", file=sys.stderr)
        return False


def use_direct_assets(state):
    # A local Revival copy already contains these same 742 files.
    return not any(path.exists() for path in (
        state / "data" / "apks" / REVIVAL.name, PROJECT / REVIVAL.name,
        PROJECT / "resources/v1/tologra-revival-v014.pak.001",
    ))
