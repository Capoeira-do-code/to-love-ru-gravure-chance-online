"""Verify the installed offline releases without reopening the 507 MiB donor APK."""

import argparse
import hashlib
from pathlib import Path


# Same shop-entry-v7 releases as Set-PauseTextLanguage. Keyed by
# (animate_home, include_training_events), with Japanese then English digests.
GAMEPLAY = {
    (False, False): ("offline-seasonal/v1/normal",
                     "a8ae38c6826349c097239f137a3fc1fe439bc5adbd9c6ee0ba000a11614aca4c",
                     "b4d0c9476806a2d2ee6bdb9d221c70215e50b9251142c297b5b70af4910e1987"),
    (True, False): ("offline-seasonal/v7/animated",
                    "b1a876091663dfa5d50c2968444517ed7c61db2e776279e8c63105abc43b07e2",
                    "11e4024c5d60ce4e6d505c98d077c335b601fca419e96d4dccae365c59f7ef6c"),
    (False, True): ("offline-gameplay/v13",
                    "3b6f386fb34d14e93f38cefca2a2b2248e7389a2fb57f356cb6f159c503925cf",
                    "bd01aae1ca51efc9368a09cb660f1358d1805be7928351c8503aefeddd183e16"),
    (True, True): ("offline-home-live/v9",
                   "d0df1619a5c409b65d18c168664c288325ca16b90b9c2ccb95383a5324b8371f",
                   "084e8562ddb21508ef57e739eee945d8a44a04bf320fbecf713dec8c42a7ddf3"),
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
    library = root / release / "retake-stats-v1" / "shop-entry-v7"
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
