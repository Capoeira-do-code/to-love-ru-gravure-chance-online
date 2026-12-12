"""Install verified game resources from a Revival APK or an extracted folder."""

import argparse
import hashlib
import os
import re
import sys
import zipfile
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from prepare_game_resources import REVIVAL, package_matches
from prepare_local_data import PROJECT, directory, write_file


PREFIX = "dl/res/assets/"
ZIP_PREFIX = "assets/offline/"
MANIFEST = ZIP_PREFIX + "manifest.tsv"
PINNED_MANIFEST = Path(__file__).with_name("revival-resource-manifest.txt")
MANIFEST_SHA256 = "d1e4da23e51f03159a1193151dbaa60268895a18417164ccb204c0c5f7ac5153"
ASSET_PATH = re.compile(r"(?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_-]+\.(?:lzs|ogg)", re.ASCII)


@dataclass(frozen=True)
class Recovery:
    root: Path
    added: int
    present: int
    total: int


def resource_records(apk: zipfile.ZipFile | None) -> dict[str, tuple[int, str]]:
    manifest = apk.read(MANIFEST).decode("ascii") if apk is not None else PINNED_MANIFEST.read_text(encoding="ascii")
    lines = manifest.splitlines()
    canonical = ("\n".join(lines) + "\n").encode("ascii")
    if len(lines) != 742 or hashlib.sha256(canonical).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Invalid pinned Revival resource manifest.")
    records = {}
    for line in lines:
        digest, size, name = line.split("\t")
        relative = name.removeprefix(PREFIX)
        if not name.startswith(PREFIX) or not ASSET_PATH.fullmatch(relative) or relative in records:
            raise ValueError("Invalid or duplicate packaged game resource.")
        records[relative] = (int(size), digest)
    if apk is not None:
        paths = [entry.filename for entry in apk.infolist() if entry.filename.startswith(ZIP_PREFIX + PREFIX)]
        if len(paths) != len(records) or set(paths) != {ZIP_PREFIX + PREFIX + relative for relative in records}:
            raise ValueError("Unexpected Revival resource archive members.")
    return records


def checked_resource(root: Path, relative: str) -> Path:
    path = root / relative
    if path.is_symlink() or path.resolve() != path:
        raise ValueError(f"No se puede importar un recurso enlazado: {path}.")
    if path.exists() and not path.is_file():
        raise ValueError(f"No es un archivo de recursos: {path}.")
    return path


def check_content(content: bytes, relative: str, size: int, digest: str) -> bytes:
    if len(content) != size or hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"El recurso no coincide con la versión verificada: {relative}.")
    return content


def read_resource(path: Path, relative: str, size: int, digest: str) -> bytes:
    with path.open("rb") as file:
        return check_content(file.read(size + 1), relative, size, digest)


def _file_identity(file) -> tuple[int, ...] | None:
    info = os.fstat(file.fileno())
    changed = info.st_ctime_ns
    if os.name == "nt":
        # Python's Windows ctime can be creation time. Read NTFS ChangeTime
        # too so a same-size edit with a restored write date invalidates reuse.
        import ctypes
        import msvcrt

        basic = (ctypes.c_int64 * 5)()
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(file.fileno()))
        if not ctypes.windll.kernel32.GetFileInformationByHandleEx(handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)):
            return None
        changed = basic[3]
    if not info.st_ino or not changed:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, changed


def verify_complete_resources(state: Path) -> Recovery | None:
    root = state / "data" / "recovered-assets"
    receipt = root.parent / ".verified-resources-v1"
    try:
        if not root.is_dir() or root.resolve() != root:
            return None
        records = resource_records(None)
        # This receipt is local to the already recovered assets. APK, import
        # and download validation always verify their complete pinned bytes.
        previous = set()
        if (receipt.is_file() and not receipt.is_symlink() and receipt.stat().st_size <= 65 * len(records)):
            previous = set(receipt.read_bytes().splitlines())
        verified = set()
        for relative, (size, digest) in records.items():
            path = checked_resource(root, relative)
            with path.open("rb") as file:
                identity = _file_identity(file)
                if os.fstat(file.fileno()).st_size != size:
                    return None
                stamp = hashlib.sha256(f"{path}|{digest}|{identity}".encode()).hexdigest().encode("ascii")
                if identity is not None and stamp in previous:
                    verified.add(stamp)
                    continue
                if hashlib.file_digest(file, "sha256").hexdigest() != digest:
                    return None
                if identity is not None:
                    if _file_identity(file) != identity:
                        return None
                    verified.add(stamp)
    except (OSError, ValueError, RuntimeError):
        return None
    if verified != previous:
        # An unwritable cache must not invalidate successfully verified data.
        try:
            write_file(receipt, b"\n".join(sorted(verified)), preserve=False)
        except (OSError, ValueError):
            pass
    return Recovery(root, 0, len(records), len(records))


def prepare_resources(state: Path, *, apk_path: Path | None = None, source: Path | None = None) -> Recovery:
    if apk_path is None and source is None:
        raise ValueError("Selecciona un APK o una carpeta de recursos.")
    state = state.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Use a state directory outside the repository")
    root = directory(state / "data" / "recovered-assets")
    added = 0
    present = 0
    overrides = 0
    with ExitStack() as stack:
        apk = None
        if apk_path is not None:
            archive_file = stack.enter_context(apk_path.open("rb"))
            if not package_matches(archive_file, REVIVAL):
                raise ValueError("The file does not match the pinned tologra-revival-v014.apk.")
            archive_file.seek(0)
            apk = stack.enter_context(zipfile.ZipFile(archive_file))
        records = resource_records(apk)
        selected = set()
        if source is not None:
            if source.resolve() != source or not source.is_dir():
                raise ValueError(f"No se puede importar una carpeta de recursos enlazada: {source}.")
            for relative, (size, digest) in records.items():
                path = checked_resource(source, relative)
                if path.exists():
                    # Check all selected files before publishing any of them.
                    read_resource(path, relative, size, digest)
                    selected.add(relative)
            if not selected:
                raise ValueError("La carpeta no contiene archivos de recursos reconocidos.")

        destinations = {relative: checked_resource(root, relative) for relative in records}
        for relative, (size, digest) in records.items():
            destination = destinations[relative]
            if destination.exists():
                present += 1
                if destination.stat().st_size != size:
                    overrides += 1
                continue

            if relative in selected:
                # Verify again so changes while copying cannot publish bad bytes.
                content = read_resource(checked_resource(source, relative), relative, size, digest)
            elif apk is not None:
                content = check_content(apk.read(ZIP_PREFIX + PREFIX + relative), relative, size, digest)
            else:
                continue
            directory(destination.parent)
            write_file(destination, content, preserve=True)
            added += 1
            present += 1
    print(f"Game resources prepared: {present}/{len(records)} present, {added} added, "
          f"{overrides} with local size differences.", file=sys.stderr)
    return Recovery(root, added, present, len(records))


def restore(apk_path: Path, state: Path, *, source: Path | None = None) -> Path:
    return prepare_resources(state, apk_path=Path(apk_path), source=source).root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", required=True, type=Path)
    parser.add_argument("--revival-apk", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(restore(args.revival_apk, args.state_root))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
