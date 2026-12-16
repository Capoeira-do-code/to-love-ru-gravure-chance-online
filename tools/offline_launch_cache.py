"""Verify the installed offline releases without reopening the 507 MiB donor APK."""

import argparse
import hashlib
from pathlib import Path


# Same shop-entry-v8 releases as Set-PauseTextLanguage. Keyed by
# (animate_home, include_training_events), with Japanese then English digests.
GAMEPLAY = {
    (False, False): ("offline-seasonal/v1/normal",
                     "94047d58e428e696eaaa5c3eca5bf349fef7efb87d40665c027d40c04ef537f6",
                     "f650726773d319b2845708e8505a8c84a086a6c762db0a33ec7cf9118735a9f9"),
    (True, False): ("offline-seasonal/v7/animated",
                    "c1e43c2a0f52f94decdfcac4af55d833d78b89ebe537987d95d9cfd317dd4e8d",
                    "bd5eb383747a7e16459eb3f77a6a4ecad4f7a7e6877aeba7666e4f8a3c86b373"),
    (False, True): ("offline-gameplay/v13",
                    "80ac482f0ad6dd1a2b32eada00fb402e4b7d897feea225480a880619146914a4",
                    "f0c336d4a1b1461113e5f5c93279df7a3a31f510b4a41c617624f4b66cb2cb5f"),
    (True, True): ("offline-home-live/v9",
                   "c8a7d5e4781edffb5b49dd1b5c542f5ff07167c5f2f56d850d13214e9816bdab",
                   "fa62d5c33b1dea88cc75781f7bf1ae66f4be5634369f186e66cdcbe50609eac3"),
}
STOCK_CATALOG = "a08771fd33e05691d68ad5a2f3c49734b65a7b045d06010685a14ce31f87811d"
ENGLISH_RELEASE = "ea19998d0ea7a79614da207b3d8f39006254964258d17adc40ba33f455de6426"


def digest(path: Path) -> str:
    if path.resolve(strict=True) != path or not path.is_file() or path.is_symlink():
        raise ValueError(f"Redirected or missing release file: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def english_fingerprint(root: Path) -> str:
    """Hash names and contents of the v80 archives, v24 sidecars and v2 previews."""
    english = root / "en/v80"
    catalog = root / "offline-catalog/v24"
    previews = root / "offline-quest-previews/v2/quest-previews-v1"
    files = [
        english / "catalog.json", english / "native/offline/libspsys.so",
        english / "offline/built_in/title.lzs", root / "stock/offline/built_in/title.lzs",
        root / "stock/built_in/built_in.lzs", root / "stock/native/offline/libspsys.so",
        catalog / "english/libktsys.so", catalog / "stock/libktsys.so",
        catalog / "cache-v2/english/libktsys.so", catalog / "cache-v2/stock/libktsys.so",
        *(catalog / "english/english-master-v19").glob("*.bin"), *previews.glob("quest_*.png"),
        *(p for p in english.glob("*/*.lzs") if p != english / "built_in/title.lzs"),
    ]
    result = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.as_posix()):
        result.update(path.relative_to(root).as_posix().encode() + b"\0")
        result.update(bytes.fromhex(digest(path)))
    return result.hexdigest()


def cache_status(state: Path, *, english: bool, animate_home: bool, include_training_events: bool,
                 check_resources: bool = False) -> str:
    """Keep verified textures and catalogs when only the native Shop release changed."""
    root = state.resolve() / "localization"
    release, stock_hash, english_hash = GAMEPLAY[animate_home, include_training_events]
    library = root / release / "retake-stats-v1" / "shop-entry-v8"
    try:
        if check_resources:
            # Resolve-GamePackages has already checked the APK. The ordinary
            # recovery pass also preserves existing local overrides.
            from recover_revival_assets import checked_resource, resource_records

            resources = root.parent / "data/recovered-assets"
            for name, (size, _) in resource_records(None).items():
                if checked_resource(resources, name).stat().st_size != size:
                    return "prepare"
        if english and english_fingerprint(root) != ENGLISH_RELEASE:
            return "prepare"
        if not english and digest(root / "offline-catalog/v24/cache-v2/stock/libktsys.so") != STOCK_CATALOG:
            return "prepare"
    except (OSError, RuntimeError, ValueError):
        return "prepare"
    try:
        if (digest(library / "stock/libspsys.so") == stock_hash
                and (not english or digest(library / "english/libspsys.so") == english_hash)):
            return "ready"
    except (OSError, RuntimeError, ValueError):
        pass
    return "gameplay"


def prepared(state: Path, *, english: bool, animate_home: bool, include_training_events: bool,
             check_resources: bool = False) -> bool:
    return cache_status(state, english=english, animate_home=animate_home,
                        include_training_events=include_training_events, check_resources=check_resources) == "ready"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True, dest="state")
    parser.add_argument("--english", action="store_true")
    parser.add_argument("--animate-home", action="store_true")
    parser.add_argument("--include-training-events", action="store_true")
    parser.add_argument("--check-resources", action="store_true")
    print(cache_status(**vars(parser.parse_args())))
