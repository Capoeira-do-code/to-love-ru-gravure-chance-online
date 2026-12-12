"""Stage only the connected components that are missing or out of date."""

import argparse
from pathlib import Path

import connected_registration_date as registration
import revival_connected_gacha_banner as gacha
import revival_connected_item_shop as shop
from offline_launch_cache import digest
from prepare_local_data import PROJECT


# These are the current shop-entry-v8 outputs in Set-PauseTextLanguage.
GAMEPLAY = {
    False: ("connected-results/v13",
            "0e42a29475e631e38751af5c6a6c8a42f7ace7c368c65dcfcd744f9f0038c991",
            "74b4571953957e4f10a08b3201b0c943b881217d96f7d3d6893972a142f7bf7f"),
    True: ("connected-home-live/v9",
           "6710cd2003bf9e11cef7ba2f760570ae6bfe4fbd3ae68781b526f51f577fdb16",
           "f427d86b1a3ff02ac13cb29cb03d7f69134470fa0061eadada2151bd7886cf9e"),
}


def matches(path: Path, expected: str) -> bool:
    try:
        return digest(path) == expected
    except (OSError, RuntimeError, ValueError):
        return False


def prepare(state: Path, stock_apk: Path, *, english_root: Path | None, animate_home: bool,
            desktop_shop: bool = False) -> list[str]:
    """Resolve-GamePackages already verified the stock APK; don't unpack it on warm starts."""
    state = state.resolve()
    root = state / "localization"
    if state.is_relative_to(PROJECT) or (english_root and english_root.resolve() != root / "en/v80"):
        raise ValueError("Expected the external game directory and its English v80 release.")
    english = english_root is not None
    edition = "english-v80" if english else "stock"
    recovered = state / "data/recovered-assets"
    base = root / "en/v80" if english else recovered
    changed = []

    # The menu caption depends on the system font. Use the usual Windows releases
    # as a shortcut, falling back to the original renderer on other machines.
    menu = Path("menu/cycmn_data.lzs")
    if desktop_shop:
        shop_release = "v3"
        caption = ("34923c471c7fa83abd5d7e3682e42abaabb4c5aacdc503d892a6b41a0230e23c" if english else
                   "cdcd3254a6643439a8c3636ccb7bdf3c4057689bf865789502ae6b6587b5ccab")
    else:
        shop_release = "v2"
        caption = ("1439fe22ebf2411c1461c36a455d1dd895ffb4be283383596a1d395458522c21" if english else
                   "682c506cab97b62b5a29f6cc71f2f7e6bab3bc3d0cc18f303283612c4b8e718c")
    if not (matches(recovered / menu, shop._ORIGINAL_ARCHIVE_SHA)
            and (not english or matches(base / menu, "f3f501987efc0ae010f2b8ff416a3da1fc03abca65fb319df9ca8ed2ec420202"))
            and matches(root / "connected-item-shop" / shop_release / edition / menu, caption)):
        shop.prepare_item_shop_caption(state, english_archive=base / menu if english else None,
                                       desktop_shop=desktop_shop)
        changed.append("Item Shop")

    release, stock_hash, english_hash = GAMEPLAY[animate_home]
    library = root / release / "retake-stats-v1/item-shop-ui-v3/shop-entry-v8"
    source = base / "native/stock/libspsys.so"
    if not (matches(library / "stock/libspsys.so", stock_hash)
            and (not english or (matches(source, "c8d4f09142cb0ddff7e8a5e27d5732147cc2fff05a35be40333d75a2d77068b1")
                                 and matches(library / "english/libspsys.so", english_hash)))):
        from revival_offline_gameplay_fix import prepare_connected_result_fix
        prepare_connected_result_fix(state, stock_apk, english_library=source if english else None,
                                     animate_home=animate_home)
        changed.append("gameplay")

    banner = Path("menu/cygacha_data.lzs")
    rates = Path("message/msg_System.lzs")
    try:
        banner_hash = gacha.banner_digest(digest(base / banner), english=english)
    except (OSError, RuntimeError, ValueError):
        banner_hash = None
    if (not banner_hash or not matches(root / "connected-gacha-banner/v1" / edition / banner, banner_hash)
            or (english and not (matches(base / rates, gacha.RATE_SOURCE_SHA256)
                                 and matches(root / "offer-details/v1" / rates, gacha.RATE_SHA256)))):
        gacha.prepare_gacha_banner(state, english_archive=base / banner if english else None)
        changed.append("Gacha")

    version = "v14" if english else "v13"
    expected = registration.ENGLISH_CATALOG_CACHE_SHA256 if english else registration.CATALOG_CACHE_SHA256
    if not matches(root / "connected-registration-date" / version / registration.LIBRARY_NAME, expected):
        registration.prepare_connected_registration_date(state, stock_apk, english=english)
        changed.append("catalog")
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, dest="state", required=True)
    parser.add_argument("--stock-apk", type=Path, required=True)
    parser.add_argument("--english-root", type=Path)
    parser.add_argument("--animate-home", action="store_true")
    parser.add_argument("--desktop-shop", action="store_true")
    try:
        updates = prepare(**vars(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Connected game preparation failed. {error}\n")
    print("Prepared " + ", ".join(updates) + "." if updates else "Reused the connected game files.")
