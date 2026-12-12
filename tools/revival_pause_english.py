"""Translate the quest skill ribbons and clean the battle pause buttons."""

from __future__ import annotations

import hashlib
from functools import partial
from pathlib import Path


# These pause button rectangles cover the full stock lettering and the
# antialiasing just above and below the older crop.
_PAUSE_BOUNDS = (90, 32, 422, 96)
_MEMBERS = {
    "cyquest_data.lzs": {
        "leader_skill_ita.png": (
            "9570318a6e98c6e9baef4096f1108b0b9c0a68f2eb994e0d2a92c8a328556df9",
            5_504, "Leader Skill", (108, 101, 287, 136),
        ),
        "friend_skill_ita.png": (
            "424531e842d14b95f844260b36b27e6f3bfb49579293a3a3e2d640c2a9ab96d1",
            5_888, "Friend Skill", (108, 326, 288, 359),
        ),
    },
    "cnpuzzle_data.lzs": {
        "btn_option.png": (
            "71aa69511710fe2ff6047a8511ea5e85c4ed5c3653e26fdb253f9cdd00cb84a9",
            6_784, "Options", _PAUSE_BOUNDS,
        ),
        "btn_akirameru.png": (
            "23888b372b83039a19643b6b3d8c8a871aa96f76bb345fd6a9caae6c183390d3",
            6_144, "Give Up", _PAUSE_BOUNDS,
        ),
        "btn_back_battle.png": (
            "19d84d49d8a2b308a34342eb365ac676893cfadf7b82db1cfce51ccd0824eb64",
            7_680, "Back to Battle", _PAUSE_BOUNDS,
        ),
    },
}


def _localize(
    name: str,
    expected_digest: str,
    capacity: int,
    caption: str,
    bounds: tuple[int, int, int, int],
    png: bytes,
    font_path: Path,
) -> bytes:
    from revival_menu_english import _button_png

    if hashlib.sha256(png).hexdigest() != expected_digest:
        raise ValueError(f"The stock pause or team member does not match for {name!r}.")
    result = _button_png(png, caption, bounds, font_path)
    if len(result) > capacity:
        raise ValueError(f"The English caption exceeds the stock archive slot for {name!r}.")
    return result


PAUSE_UI_RENDERERS = {
    archive: {name: partial(_localize, name, *spec) for name, spec in members.items()}
    for archive, members in _MEMBERS.items()
}
