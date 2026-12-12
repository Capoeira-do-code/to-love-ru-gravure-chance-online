"""Use the unmodified inventory thumbnails from the installed v014 menu."""

from hashlib import sha256
from pathlib import Path
from struct import pack
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

import msgpack

from prepare_local_data import ARCHIVE_RECORD


_MENU = "assets/offline/dl/res/assets/menu/cycmn_data.lzs"
_MENU_SHA = "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b"
_CACHE_SHA = "4105894894bd2626a6ac781c35a820c26093687b7ed73090baae6c2260684611"


def _names(catalog):
    def rows(table):
        return msgpack.unpackb(catalog.tables[table].payload, raw=False)["data"]["data"]

    for row in rows(18):
        yield (0, row["id"]), f'item_{row["id"]:05d}.png'
    for row in rows(1):
        yield (1, row["id"]), f'situ_co_{row["cos_type"]:03d}_{row["cos_color"]:02d}.png'
    # Pose sprites are keyed by master ID, not motion (many share an animation).
    for kind, table, prefix in ((3, 4, "po"), (5, 6, "bg"), (6, 7, "ac"), (-1, 2, "chara_icon")):
        for row in rows(table):
            yield (kind, row["id"]), f'situ_{prefix}_{row["id"]:03d}.png'


def stock_icons(apk: Path, catalog) -> dict[tuple[int, int], bytes]:
    """Return exact PNG bytes keyed by inventory category and master ID."""
    try:
        with ZipFile(apk) as package:
            entry = package.getinfo(_MENU)
            if entry.file_size != 6_643_716:
                return {}
            data = package.read(entry)
        if sha256(data).hexdigest() != _MENU_SHA:
            return {}
        names = dict(_names(catalog))
        wanted = set(names.values())
        png = {}
        for i in range(int.from_bytes(data[4:6], "little")):
            _, _, offset, length, _, tag = ARCHIVE_RECORD.unpack_from(data, 4 + i * ARCHIVE_RECORD.size)
            key = tag.split(b"\0", 1)[0].decode("ascii")
            if key in wanted:
                png[key] = data[4 + offset:4 + offset + length]
        return {key: png[name] for key, name in names.items() if name in png}
    except (OSError, KeyError, ValueError, BadZipFile):
        return {}


def _encode(icons: dict) -> bytes:
    # Little endian groups read by ItemIcons.cs: key count, (kind, id) pairs,
    # byte length and PNG. Variants can reuse a sprite across many characters.
    groups = {}
    for key, png in sorted(icons.items()):
        groups.setdefault(png, []).append(key)
    return b"".join(pack("<I", len(keys)) + b"".join(pack("<ii", *key) for key in keys)
                    + pack("<I", len(png)) + png for png, keys in groups.items())


def prepare_icons(root: Path, apk: Path, catalog) -> None:
    """Optional WPF cache. Unavailable icons must never block profile edits."""
    path = root / "localization" / "item-icons-v1.bin"
    try:
        if path.is_file() and path.stat().st_size <= 8_000_000 and sha256(path.read_bytes()).hexdigest() == _CACHE_SHA:
            return
        data = _encode(stock_icons(apk, catalog))
        if sha256(data).hexdigest() != _CACHE_SHA:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        stream = NamedTemporaryFile(dir=path.parent, delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    except OSError:
        pass
