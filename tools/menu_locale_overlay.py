"""Refresh native English menu textures and pages without changing the v80 pack."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from english_menu_pages import localize_menu_pages
from prepare_local_data import PROJECT, directory, write_file
from revival_english import _message_archive, _message_members
from revival_menu_english import _PILL, _replace_captions


INDEX = Path(__file__).with_name("english-menu-patches.json")
COMMON = "menu/cycmn_data.lzs"
GACHA = "menu/cygacha_data.lzs"
MESSAGES = "message/msg_System.lzs"
TICKET_BUTTONS = {"btn_once": ("Again", _PILL), "btn_redraw": ("Redraw", (130, 35, 382, 94))}


def _sprites(path: Path, digest: str) -> dict[str, bytes]:
    if path.resolve() != path:
        raise ValueError("Expected an unlinked native menu archive.")
    return {name: data for name, kind, data in _message_archive(path, digest) if kind == 4}


def shared_buttons(state: Path) -> dict[str, tuple[bytes, bytes]]:
    """Some scenes load their own identical copies of the common menu controls."""
    original = _sprites(state / "data/recovered-assets" / COMMON,
                        "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b")
    english = _sprites(state / "localization/en/v80" / COMMON,
                       "f3f501987efc0ae010f2b8ff416a3da1fc03abca65fb319df9ca8ed2ec420202")
    return {name: (original[name], png) for name, png in english.items()
            if name.startswith(("btn_", "title_")) and original[name] != png}


def enter_code(state: Path) -> bytes:
    english = state / "localization/en/v80"
    title = english / "built_in/title.lzs"
    if title.exists():
        return _sprites(title, "8a1939251ba7838d935e23d5f5989db6422ff1b56985f3cd3a4f567d30d3eeac")["btn_cord.png"]
    return _sprites(english / "offline/built_in/title.lzs",
                    "fc9041f5f88e6ad1a655e646f56704229a85e732e582b72f1833f61c45147ed3")["btn_cord.png"]


def localize(state: Path, relative: str, data: bytes, shared: dict) -> bytes:
    """Compose after Shop, Base suit, Ticket Exchange banner and rate changes."""
    if relative == MESSAGES:
        return localize_menu_pages(data)
    if relative == COMMON:
        replacements = {"btn_cord.png": enter_code(state)}
    elif relative == GACHA:
        replacements = {}
    else:
        # Match both the name and the exact Japanese art. Preserve scene-specific
        # labels and controls that have already received a different translation.
        replacements = {name: shared[name][1] for name, kind, png in _message_members(data)
                        if kind == 4 and name in shared and png == shared[name][0]}
    return _replace_captions(
        Path(relative).name, data, None, caption_labels={},
        button_labels=TICKET_BUTTONS if relative == GACHA else {},
        atlas_renderers={name: lambda _old, _font, new=png: new for name, png in replacements.items()},
    )


def prepare(state: Path, sources: list[Path]) -> None:
    if state.resolve() != state or state.is_relative_to(PROJECT):
        raise ValueError("Use the external state directory for the English menu.")
    root = state / "localization"
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    shared = None
    for source in sources:
        relative = Path(*source.parts[-2:]).as_posix()
        if (relative not in index or not source.is_relative_to(root) or source.resolve() != source
                or not source.is_file() or source.stat().st_size > 16 * 1024 * 1024):
            raise ValueError("Expected a verified local English menu source.")
        data = source.read_bytes()
        expected = index[relative].get(sha256(data).hexdigest())
        if not expected:
            raise ValueError(f"Unknown English menu version for {relative}.")
        if shared is None and relative not in (MESSAGES, COMMON, GACHA):
            shared = shared_buttons(state)
        result = localize(state, relative, data, shared or {})
        if sha256(result).hexdigest() != expected:
            raise ValueError(f"English menu verification failed for {relative}.")
        target = root / "english-menu/v1" / expected[:16] / relative
        directory(target.parent)
        write_file(target, result, preserve=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("sources", type=Path, nargs="+")
    args = parser.parse_args()
    prepare(args.state_root, args.sources)
