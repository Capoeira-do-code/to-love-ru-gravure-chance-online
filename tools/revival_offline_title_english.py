"""Prepare a title overlay from the pinned Revival v014 APK."""

import hashlib
import os
import sys
from pathlib import Path

from prepare_local_data import PROJECT, directory, write_file
from revival_catalog import verified_revival_apk
from revival_entry_english import STOCK_TITLE_ARCHIVE, STOCK_TITLE_MEMBER, TITLE_BUTTONS, TITLE_CAPTIONS, TITLE_ART_RENDERERS
from revival_menu_english import _replace_captions


REVIVAL_TITLE_SHA256 = "62c4a3fad434086ddf22ff378d99d001ed7d6540a9267f64eee8682e401316b5"


def prepare_offline_english_title(
    state: Path, release: Path, apk: Path, *, refresh: bool = False,
) -> Path:
    """Stage the original Revival title and render English on its own image assets."""
    state = state.resolve()
    release = release.absolute()
    localization = state / "localization"
    if state.is_relative_to(PROJECT) or not release.is_relative_to(localization / "en"):
        raise ValueError("Select a Revival title output under the separate English localization directory.")

    with verified_revival_apk(apk) as donor:
        archive = donor.read(STOCK_TITLE_MEMBER)
    if hashlib.sha256(archive).hexdigest() != REVIVAL_TITLE_SHA256:
        raise ValueError("The title archive does not match the verified Revival v014 version.")

    packages = str((localization / "python").resolve())
    if packages not in sys.path:
        sys.path.insert(0, packages)
    font = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "segoeuib.ttf"
    if not font.is_file():
        raise ValueError("The Windows Segoe UI Bold font is required to render English menu captions.")
    localized = _replace_captions(
        "title.lzs", archive, font, caption_labels=TITLE_CAPTIONS, button_labels=TITLE_BUTTONS,
        atlas_renderers=TITLE_ART_RENDERERS,
    )

    stock_title = localization / "stock" / "offline" / STOCK_TITLE_ARCHIVE
    target = release / "offline" / STOCK_TITLE_ARCHIVE
    directory(stock_title.parent)
    write_file(stock_title, archive, preserve=True)
    directory(target.parent)
    write_file(target, localized, preserve=not refresh)
    return target
