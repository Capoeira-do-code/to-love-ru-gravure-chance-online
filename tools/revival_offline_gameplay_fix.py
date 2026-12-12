"""Stage the verified Android x86 gameplay repairs."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from prepare_local_data import PROJECT, directory, preserve_matching_archive, write_file
from revival_affinity_dialog_fix import patch_affinity_reward_dialog
from revival_catalog import verified_revival_apk
from revival_combo_voice_fix import patch_connected_combo_voice
from revival_gravure_retake_cap_fix import patch_gravure_retake_cap
from revival_home_motion import patch_home_motion
from revival_mission_claim_english import patch_mission_claim_english
from revival_offline_event_filter import patch_offline_events
from revival_quest_affinity_dialog_fix import patch_quest_affinity_reward_dialog
from revival_pause_text_english import (
    PAUSE_LIBRARY_MEMBER, PAUSE_LIBRARY_SIZE, PAUSE_OFFLINE, PAUSE_STOCK, _read_pinned_library,
)


STOCK_INPUT_SHA256 = PAUSE_OFFLINE.elf_sha256
STOCK_FIXED_SHA256 = "a7c148bfdb10bd7fa9b0898fe7fbb77433c2213e8ea647897b52ce1134349c24"
_LEGACY_STOCK_SHA256 = "d51a3cc2d8773a2b0de6efcd504df6c2103e0e521a541c9b5166ba2bb8bb09a4"
_GAMEPLAY_VERSION = "v8"
_CONNECTED_STOCK_SHA256 = "704482054e60e726123af7828d9f0762281e97de4283667077412b6ef3fd553e"
_CONNECTED_ENGLISH_INPUT_SHA256 = "c8d4f09142cb0ddff7e8a5e27d5732147cc2fff05a35be40333d75a2d77068b1"
_CONNECTED_ENGLISH_SHA256 = "d3b951183c0acd0f13d956fc584c86b0848a05c5ebce8f48eb8021a4b5870a40"
_RESULT_VERSIONS = frozenset(("v6", "v7", _GAMEPLAY_VERSION))
_ENGLISH_VARIANTS = {
    "96c5c3e8f144ad50c12c022ffda5812e0553795e0a85fc77fb04c7e13d488b24": (
        _GAMEPLAY_VERSION, "1c18a8cf3fa25198819e6b411c09fa15bee03ee93a34d63fb62274a1a2a8b5e2",
    ),
    "ee96839ca5567a8d9020bf7445177ef1e297a6d33df191e229b873685feac3bd": (
        "v7", "026d3611c85e4e09f9972a6d4d4161f00718096029da2b8f68dc6967bdc734e0",
    ),
    "be0a75ed62d5e85eab0c660092836ca381e2c6534afa3e4f3fe33b0d2896c3bc": (
        "v6", "50c30d29148adcd54b217ed7e245e06351f87f02881e93a6f072ea87863c9fb6",
    ),
    "7f023a0b0fecf78550d80a701a6bea4aeca33ed4445732eee9ee0a92285c5270": (
        "v4", "3c8878e950e11cdb848ffb03cee90ed9a1902e94194ad7e56ccd3af4645169aa",
    ),
    "d1a2a1cdb0f75fee143bc6d4ccab35b761569f55b390a403a51981bf87058ed6": (
        "v3", "e69e292de555ff29aa9dcf58bc431424dbd7c1fd74d8afb6bbc70f80496a989f",
    ),
    "6769055c9278b08fb61c4565d592c948ddf45b370bdee57c2741b651790336cf": (
        "v2", "a6025fddd2ca09eebe432b77322ac54f37df5a5e7ac8acc67744c9bd4f4e106b",
    ),
    "ee51def511a3872cdf5ea6d1228c2a39d8b9afafb45cbb42f195c2127ce56198": (
        "v1", "2abd91b69b6031617a29384dc278fc345b3ae66ce8bbbfcc94de5a831edf7c74",
    ),
}

_TUTORIAL_START = (0x1C99AF, bytes.fromhex("0f84ae040000"), bytes.fromhex("0f84d9020000"))
_RESULT_FIXES = (
    # The final affinity threshold (-1) means no next bonus in both Setup and UpdateValue.
    (
        0x1CB85C,
        bytes.fromhex("85c0b9010000000f4fc8890c24e8b23fedff8b8e24020000"
                      "8b962c0200002b42148b492c89442404890c24"),
        bytes.fromhex("31c94139c80f4fc8890c24e8b43fedff8b8e24020000"
                      "8b962c0200002b4214790231c08b492c83ec085051"),
    ),
    (
        0x1CB902,
        bytes.fromhex("85c0b9010000000f4fc8890c24e80c3fedff8b8e24020000"
                      "8b962c0200002b42148b492c89442404890c24"),
        bytes.fromhex("31c94139c80f4fc8890c24e80e3fedff8b8e24020000"
                      "8b962c0200002b4214790231c08b492c83ec085051"),
    ),
    # CYPuzzleResultExp uses the existing header values when no next rank exists.
    (
        0x1CC61B,
        bytes.fromhex("8b87740200008b8f7c0200008b400c83ec085051e84c1eedff83c410"
                      "8b87740200008b8f7c0200008b400c83ec085051e8401eedff83c410"),
        bytes.fromhex("8b0424f20f10808c030000f20f1187940200008b87740200008b8f7c020000"
                      "83ec08ff700c51e83a1eedffe8451eedff83c4109090909090"),
    ),
)


def patch_offline_gameplay(data: bytes, *, english: bool = False, legacy_stock: bool = False) -> bytes:
    """Apply the Start and result repairs for the corresponding native release."""
    source_sha = sha256(data).hexdigest()
    stock_version = "v4" if legacy_stock else _GAMEPLAY_VERSION
    stock_sha = _LEGACY_STOCK_SHA256 if legacy_stock else STOCK_FIXED_SHA256
    variants = _ENGLISH_VARIANTS if english else {STOCK_INPUT_SHA256: (stock_version, stock_sha)}
    version, result_sha = variants.get(source_sha, (None, None))
    if len(data) != PAUSE_LIBRARY_SIZE or result_sha is None:
        raise ValueError("The input does not match the pinned Revival v014 x86 gameplay library.")

    # A date change during the opening tutorial used to return to the frame
    # loop. Route that case through the normal team and quest-start checks.
    edits = (_TUTORIAL_START,)
    if version in _RESULT_VERSIONS:
        edits += _RESULT_FIXES
    return _apply_gameplay_edits(data, edits, result_sha)


def patch_connected_results(data: bytes, *, english: bool = False) -> bytes:
    """Only fix the shared rank and affinity result rendering in the original client."""
    expected = _CONNECTED_ENGLISH_INPUT_SHA256 if english else PAUSE_STOCK.elf_sha256
    result = _CONNECTED_ENGLISH_SHA256 if english else _CONNECTED_STOCK_SHA256
    if len(data) != PAUSE_LIBRARY_SIZE or sha256(data).hexdigest() != expected:
        raise ValueError("The input does not match the pinned original x86 result library.")
    return _apply_gameplay_edits(data, _RESULT_FIXES, result)


def _apply_gameplay_edits(data: bytes, edits: tuple, result_sha: str) -> bytes:
    fixed = bytearray(data)
    for start, original, replacement in edits:
        end = start + len(original)
        if len(replacement) != len(original) or data[start:end] != original:
            raise ValueError(f"The gameplay instructions differ at {start:#x}.")
        fixed[start:end] = replacement
    if sha256(fixed).hexdigest() != result_sha:
        raise ValueError("The repaired gameplay library failed SHA-256 verification.")
    return bytes(fixed)


def prepare_offline_gameplay_fix(
    state_root: Path, revival_apk: Path, *,
    english_library: Path | None = None, preview_catalog: Path | None = None,
    animate_home: bool = False, include_training_events: bool = False,
) -> Path:
    """Stage Offline gameplay with seasonal Events and optional previews and live Home."""
    state = state_root.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("The gameplay library requires the external localization state directory.")
    english = None
    version = _GAMEPLAY_VERSION
    if english_library is not None:
        source = english_library.read_bytes()
        english = patch_offline_gameplay(source, english=True)
        version = _ENGLISH_VARIANTS[sha256(source).hexdigest()][0]
    with verified_revival_apk(revival_apk) as archive:
        members = [member for member in archive.infolist() if member.filename == PAUSE_LIBRARY_MEMBER]
        if len(members) != 1 or members[0].file_size != PAUSE_LIBRARY_SIZE:
            raise ValueError("Expected one verified Revival v014 x86 gameplay library.")
        stock = patch_offline_gameplay(archive.read(members[0]), legacy_stock=version not in _RESULT_VERSIONS)
    if preview_catalog is not None:
        if english is None or version != "v8":
            raise ValueError("Offline quest previews require the current English gameplay library.")
        from local_quest_banners import prepare_offline_quest_previews
        from revival_offline_quest_clock import patch_offline_quest_clock
        from revival_offline_quest_preview import patch_offline_quest_preview
        from revival_pause_quest_english import patch_pause_quest_labels

        english = patch_offline_quest_preview(english)
        english = patch_pause_quest_labels(patch_offline_quest_clock(english))
        prepare_offline_quest_previews(state, revival_apk, preview_catalog)
        english = patch_affinity_reward_dialog(english)
    if english is None or preview_catalog is not None:
        stock = patch_home_motion(patch_affinity_reward_dialog(stock))
        if english is not None:
            english = patch_home_motion(english)
        version = "v13"
    root = state / "localization" / "offline-gameplay" / version
    if animate_home:
        if version != "v13":
            raise ValueError("The live Home model requires the current Offline gameplay library.")
        root = state / "localization" / "offline-home-live" / "v9"
    if version == "v13" and not include_training_events:
        stock = patch_offline_events(stock)
        if english is not None:
            english = patch_offline_events(english)
        mode = "animated" if animate_home else "normal"
        release = "v7" if animate_home else "v1"
        root = state / "localization" / "offline-seasonal" / release / mode
    return _stage_libraries(root, stock, english, preserve_retake_growth=version == "v13", animate_home=animate_home)


# CYTaskPuzzleResult::SQM_Friend uses the selected player code at SaveDataManager+0x590.
# Checking the same tap bit from its input byte leaves room at 0x1D0F77 for a shared
# check of the inclusive 100000000..999999999 range. The animation skip uses the
# original body at 0x1D117B after the tap check. Already-friended players and codes
# outside the range continue through 0x1D1144, preserving the Friend Points pane.
_CONNECTED_PLAYER_INVITE_EDITS = (
    (
        0x1D0F33,
        bytes.fromhex("8b87b00300008b8fc003000080b89c030000008b891c0400000f8421020000"
                      "f7c1000000100f84fd010000e85d85ecff80b888060000000f8415020000"
                      "8b83a0f9ffff894718c7471c0000000031c089472ce9d1010000"),
        bytes.fromhex("8b87b00300008b8fc0030000f6811f040000100f840f02000080b89c03000000"
                      "0f8422020000e86285ecff80b88806000000750be80b0000000f8613020000"
                      "e9cd0100008d90900500008b022d00e1f5053dffe8a435c3"),
    ),
    (
        0x1D101D,
        bytes.fromhex("e89e84ecff8b8090050000894424208d442420890424e868fbecff89475cff472ce918010000"),
        # State 6 repeats the range check before submitting. TaskFriendSend::Initialize
        # copies the single DWORD during task creation, so the checked field can be
        # passed directly instead of staging an equivalent copy on the caller's stack.
        bytes.fromhex("e89e84ecffe850ffffff0f8717010000891424e86bfbecff89475cff472ce91b010000909090"),
    ),
)
_CONNECTED_PLAYER_INVITE_DIGESTS = {
    "4bfdede5a905d41c0f69e7860f91cddf084dad8d68e012fb40b278e23e74e786":
        "c4a85c58129b84d38704132cb60c7d288616cce394f32ceff2ab3e4a869dc367",
    "28b207f37358f8cb195ea1049d5aeb546c62e4ef7b58f80ff5d95746dfe035d8":
        "c44574b43a0edc4bdbb31747cbf3f8356611f0c26f0dda245abb33fc530f397e",
}


def _guard_connected_player_invite(data: bytes) -> bytes:
    expected = _CONNECTED_PLAYER_INVITE_DIGESTS.get(sha256(data).hexdigest())
    if len(data) != PAUSE_LIBRARY_SIZE or expected is None:
        raise ValueError("The input does not match a verified connected v6 result library.")
    return _apply_gameplay_edits(data, _CONNECTED_PLAYER_INVITE_EDITS, expected)


def prepare_connected_result_fix(
    state_root: Path, stock_apk: Path, *, english_library: Path | None = None, animate_home: bool = False
) -> Path:
    from revival_connected_item_shop import patch_connected_item_shop
    from revival_connected_item_shop_copy import patch_connected_item_shop_copy

    state = state_root.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("The result library requires the external localization state directory.")
    english = None
    if english_library is not None:
        from revival_pause_quest_english import patch_pause_quest_labels

        english = patch_pause_quest_labels(patch_connected_results(english_library.read_bytes(), english=True))
        english = patch_quest_affinity_reward_dialog(patch_affinity_reward_dialog(english))
    stock = patch_connected_results(_read_pinned_library(stock_apk, PAUSE_STOCK))
    stock = patch_quest_affinity_reward_dialog(patch_affinity_reward_dialog(stock))
    stock = _guard_connected_player_invite(patch_connected_combo_voice(stock))
    stock = patch_home_motion(patch_connected_item_shop(stock))
    stock = patch_connected_item_shop_copy(stock)
    if english is not None:
        english = _guard_connected_player_invite(patch_connected_combo_voice(patch_mission_claim_english(english)))
        english = patch_home_motion(patch_connected_item_shop(english, english=True))
        english = patch_connected_item_shop_copy(english)
    root = state / "localization" / "connected-results" / "v13"
    if animate_home:
        root = state / "localization" / "connected-home-live" / "v9"
    return _stage_libraries(root, stock, english, preserve_retake_growth=True, item_shop_ui=True,
                            animate_home=animate_home)


def _stage_libraries(root: Path, stock: bytes, english: bytes | None, *, preserve_retake_growth: bool,
                     item_shop_ui: bool = False, animate_home: bool = False) -> Path:
    if preserve_retake_growth:
        root /= "retake-stats-v1"
        stock = patch_gravure_retake_cap(stock)
        if english is not None:
            english = patch_gravure_retake_cap(english)
    if item_shop_ui:
        from native_item_shop_balance import patch_item_shop_held_balance
        from revival_connected_item_shop_copy import patch_japanese_item_shop_copy, patch_local_item_shop_denial_titles

        root /= "item-shop-ui-v3"
        stock = patch_japanese_item_shop_copy(patch_item_shop_held_balance(patch_local_item_shop_denial_titles(stock)))
        if english is not None:
            english = patch_item_shop_held_balance(patch_local_item_shop_denial_titles(english))
    # Compose the live preview on verified releases so its lifecycle changes
    # leave the Events, Retake and Item Shop checks independent.
    if animate_home:
        from revival_home_live_model import patch_home_live_model

        stock = patch_home_live_model(stock)
        if english is not None:
            english = patch_home_live_model(english)
    if preserve_retake_growth:
        from native_shop_entry import patch_shop_entry

        root /= "shop-entry-v8" if item_shop_ui else "shop-entry-v7"
        stock = patch_shop_entry(stock, connected=item_shop_ui, english=False)
        if english is not None:
            english = patch_shop_entry(english, connected=item_shop_ui, english=True)
    outputs = {root / "stock" / "libspsys.so": stock}
    if english is not None:
        outputs[root / "english" / "libspsys.so"] = english
    for path, content in outputs.items():
        if path.resolve() != path:
            raise ValueError(f"Cannot stage gameplay through a redirected path: {path}")
        if path.exists():
            preserve_matching_archive(path, content)
    for path, content in outputs.items():
        directory(path.parent)
        write_file(path, content, preserve=True)
    return root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    package = parser.add_mutually_exclusive_group(required=True)
    package.add_argument("--revival-apk", type=Path)
    package.add_argument("--stock-apk", type=Path)
    parser.add_argument("--english-library", type=Path)
    parser.add_argument("--preview-catalog", type=Path)
    parser.add_argument("--animate-home", action="store_true")
    parser.add_argument("--include-training-events", action="store_true")
    args = parser.parse_args()
    if args.preview_catalog is not None and (args.stock_apk is not None or args.english_library is None):
        parser.error("--preview-catalog requires Offline and --english-library")
    if args.include_training_events and args.stock_apk is not None:
        parser.error("--include-training-events requires the Offline client")
    try:
        if args.stock_apk is not None:
            root = prepare_connected_result_fix(
                args.state_root, args.stock_apk, english_library=args.english_library, animate_home=args.animate_home,
            )
        else:
            root = prepare_offline_gameplay_fix(
                args.state_root, args.revival_apk, english_library=args.english_library,
                preview_catalog=args.preview_catalog, animate_home=args.animate_home,
                include_training_events=args.include_training_events,
            )
    except (OSError, ValueError) as error:
        parser.exit(1, f"Gameplay setup failed: {error}\n")
    print(root)


if __name__ == "__main__":
    main()
