"""Clear the stock Now Printing layer behind connected Gacha banners."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re

from local_quest_banners import _chunk
from prepare_local_data import PROJECT, directory, write_file
from revival_gacha_ui_english import GACHA_ARCHIVE, GACHA_SOURCE_SHA256


_ARCHIVE = Path("menu") / GACHA_ARCHIVE
_STOCK_OVERLAY_SHA256 = "79f1ed1203ff458d08b8557089c17d203ec74615074de97f6a45292ffac03dda"
_ENGLISH_ARCHIVE_DIGESTS = {
    # Windows Segoe UI Bold, plus Selawik Bold with the pinned Linux and Windows encoders.
    "1cb0a54a1c377a0b066026bb8a8a6c5ddc37dcccae8483cbdd97b1b0faf17e2d":
        "9fefb7793e655098c4b2c2a398f25530ede13fb9085b34a11eaf24f58c4fb80c",
    "5bf56c904b8d5c158025c5d57bc5f310eaf610325d95c23a0caef8f0488fa906":
        "c022c32d6db1cfb6bdace8747ae57a767eaf2280dcf28de7245a34601aa4ae86",
    "83fe217002849b1b79c0623df7b5d410eed7e002f84091322c999fcbf6645d26":
        "58cc0ba8365e3dd941faa86d0f73712f9cfd746b4d0a20d459e1ee294a1a1593",
}
_PLACEHOLDER_SHA256 = "28bd19f9332c0944e7738993b92bd057ba74f9542d77a667c907d06911565f43"
RATE_SOURCE_SHA256 = "de93c3a6aef50bc7135dfb4e7f580ce6875508c7feed90761812d4afa959d56a"
RATE_SHA256 = "685e044e75a7b0b5c393a0fddc60635dd16444a60a2c195af79a74fce11e0e7f"
_TRANSPARENCY_OFFSET = 813  # Indexed gacha_bnr_loading.png, after IHDR and PLTE.


def _transparent_placeholder(png: bytes, _: Path) -> bytes:
    if sha256(png).hexdigest() != _PLACEHOLDER_SHA256:
        raise ValueError("The Gacha banner placeholder differs from the verified sprite.")
    start = _TRANSPARENCY_OFFSET
    chunk = _chunk(b"tRNS", bytes(256))
    if png[start:start + 8] != chunk[:8]:
        raise ValueError("The Gacha banner placeholder has no expected indexed alpha table.")
    return png[:start] + chunk + png[start + len(chunk):]


def prepare_rate_labels(state: Path, source: Path) -> Path:
    from prepare_local_data import raw_archive
    from revival_english import _message_archive, _message_strings, _pack_strings

    target = directory(state / "localization" / "offer-details" / "v1" / "message") / "msg_System.lzs"
    records = []
    for name, kind, payload in _message_archive(source, RATE_SOURCE_SHA256):
        if name == "msg_System.bin":
            labels = _message_strings(payload)
            labels[151:158] = ["Drop rates", "Rarity", "Costume", "Pose", "Background", "Accessory", "Chance"]
            payload = _pack_strings(labels)
        records.append((name, kind, payload))
    result = raw_archive(records)
    if sha256(result).hexdigest() != RATE_SHA256:
        raise ValueError("The English drop-rate labels failed verification.")
    write_file(target, result, preserve=True)
    return target


def banner_digest(source_digest: str, *, english: bool) -> str | None:
    if english:
        return _ENGLISH_ARCHIVE_DIGESTS.get(source_digest)
    return _STOCK_OVERLAY_SHA256 if source_digest == GACHA_SOURCE_SHA256 else None


def prepare_gacha_banner(state: Path, *, english_archive: Path | None = None) -> Path:
    """Keep the verified archive intact apart from the placeholder's alpha table."""
    from revival_menu_english import _replace_captions

    state = state.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Use the external state directory for the Gacha banner.")
    source = state / "data" / "recovered-assets" / _ARCHIVE
    edition = "stock"
    if english_archive is not None:
        source = english_archive.resolve()
        english_root = state / "localization" / "en"
        if not source.is_relative_to(english_root):
            raise ValueError("Use the prepared English Gacha archive for this state directory.")
        parts = source.relative_to(english_root).parts
        if len(parts) != 3 or not re.fullmatch(r"v[0-9]+", parts[0]) or Path(*parts[1:]) != _ARCHIVE:
            raise ValueError("Use the prepared English Gacha archive for this state directory.")
        edition = f"english-{parts[0]}"
        if edition == "english-v80":
            prepare_rate_labels(state, source.parents[1] / "message/msg_System.lzs")

    data = source.read_bytes()
    expected_digest = banner_digest(sha256(data).hexdigest(), english=english_archive is not None)
    if expected_digest is None:
        raise ValueError("The Gacha banner fix expects a verified stock or English archive for this locale.")
    result = _replace_captions(
        GACHA_ARCHIVE, data, Path(), caption_labels={}, button_labels={},
        atlas_renderers={"gacha_bnr_loading.png": _transparent_placeholder},
    )
    if sha256(result).hexdigest() != expected_digest:
        raise ValueError("The connected Gacha banner archive failed verification.")
    output = state / "localization" / "connected-gacha-banner" / "v1" / edition / _ARCHIVE
    directory(output.parent)
    write_file(output, result, preserve=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--english-archive", type=Path)
    args = parser.parse_args()
    print(prepare_gacha_banner(args.state_root, english_archive=args.english_archive))


if __name__ == "__main__":
    main()
