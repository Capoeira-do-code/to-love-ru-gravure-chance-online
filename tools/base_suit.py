"""A reversible, client-side athletic suit for the second model 33 colour.

Both releases validate photo equipment against the original item and instance
IDs. Keep those IDs, the full-length garment mesh and its motion. Supply a
matte blue material, a shared high-neck panel and a matching picker tile.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile

from prepare_local_data import PROJECT, directory, raw_archive, write_file
from recover_revival_assets import PREFIX, ZIP_PREFIX
from revival_english import _message_archive
from revival_menu_english import _replace_captions


COSTUME = "co/co33.lzs"
STOCK_SHA = "37b28bef72815e8eb622706a7a507b1da56b6745bf9feb565e17aea3ee5856dc"
ACTIVE_SHA = "e23d90ebea35bb74f5f509190e6f4ab617c60f43a0ac818c8daffb211c4618c6"
BADGE_SHA = "7b4c56203c343b4d1b45b00f97d48223122da955cdb61cf10585d206d678d811"
MENU = "menu/cycmn_data.lzs"
ICON = "situ_co_033_01.png"
ICON_SHA = "772d4096d61f9845841086493d74430e1811be884765a78c512ef76116927689"
MATERIAL = "tex_co33_cos_11.png"
COLLAR = "tex_co33_skin_01.png"
TEMPLATES = tuple(40_003_301 + 100_000 * i for i in range(1, 9))


def _art(name: str) -> bytes:
    return (Path(__file__).parent / "fixtures" / "base-suit" / (name + ".png")).read_bytes()


def garment(stock: Path) -> bytes:
    members = _message_archive(stock, STOCK_SHA)
    required = {MATERIAL, COLLAR}
    if not required.issubset(name for name, kind, _ in members if kind == 4):
        raise ValueError("Missing material in the supported sports uniform.")
    materials = {MATERIAL: _art("fabric"), COLLAR: _art("collar")}
    result = raw_archive([(name, kind, materials.get(name, data)) for name, kind, data in members])
    if sha256(result).hexdigest() != ACTIVE_SHA:
        raise ValueError("The sports uniform is incomplete. Check the installed game files.")
    return result


def picker(menu: bytes) -> bytes:
    def badge(stock, _font):
        if sha256(stock).hexdigest() != ICON_SHA:
            raise ValueError("Unexpected original costume thumbnail.")
        icon = _art("badge")
        if sha256(icon).hexdigest() != BADGE_SHA:
            raise ValueError("The Base suit tile is incomplete. Check the installed game files.")
        return icon

    return _replace_captions("cycmn_data.lzs", menu, Path(), caption_labels={}, button_labels={},
                             atlas_renderers={ICON: badge})


def prepare(state: Path, edition: str, *, desktop: bool, revival_apk: Path | None = None):
    state = state.resolve()
    if state.is_relative_to(PROJECT) or not re.fullmatch(r"stock|english-v[0-9]+", edition):
        raise ValueError("Use the external state and a prepared game edition.")
    root = state / "localization"
    output = root / "base-suit" / "v2"
    if output.resolve() != output:
        raise ValueError("The costume cache must not be a link.")
    menu_root = root / "connected-item-shop"
    release = "v3" if desktop else "v2"
    source = state / "data/recovered-assets" / COSTUME
    if not source.exists() and revival_apk is not None:
        # A first Japanese offline start can use only the APK.
        with ZipFile(revival_apk) as apk, apk.open(ZIP_PREFIX + PREFIX + COSTUME) as entry:
            original = entry.read(1_594_542 + 1)
    else:
        original = source.read_bytes()
    if sha256(original).hexdigest() != STOCK_SHA:
        raise ValueError("The original costume was changed. Its files have been preserved.")
    stock = output / "original" / COSTUME
    custom = output / "active" / COSTUME
    menu = menu_root / (release + "-suit-v2") / edition / MENU
    for target in stock, custom, menu:
        if target.resolve() != target:
            raise ValueError("Expected an unlinked costume file.")
        directory(target.parent)
    write_file(stock, original, preserve=True)
    write_file(custom, garment(stock), preserve=True)
    write_file(menu, picker((menu_root / release / edition / MENU).read_bytes()), preserve=True)
    return custom, menu


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--revival-apk", type=Path)
    parser.add_argument("--edition", required=True)
    parser.add_argument("--desktop-shop", action="store_true")
    args = parser.parse_args()
    prepare(args.state_root, args.edition, desktop=args.desktop_shop, revival_apk=args.revival_apk)
