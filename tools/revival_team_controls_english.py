"""Localize the remaining captions on the Edit Team controls."""

from __future__ import annotations

import hashlib
from functools import partial
from pathlib import Path


_MEMBERS = {
    "btn_hazusu.png": (
        "7b9b5961e389bdabdc322df25abd618210754c3d125cfa704903638a5fffeba9",
        5_120, "Remove", (23, 18, 279, 61),
    ),
    "unit_leader_icon.png": (
        "7a875f2f5301aac9eba4f44e62a2d3862c6abdb1384d787dfdbf467c4d94d2a6",
        2_688, "Leader", (59, 11, 198, 49),
    ),
}


def _localize_team_control(name: str, png: bytes, font_path: Path) -> bytes:
    from revival_menu_english import _button_png

    digest, capacity, caption, bounds = _MEMBERS[name]
    if hashlib.sha256(png).hexdigest() != digest:
        raise ValueError(f"The stock Edit Team member does not match for {name!r}.")
    result = _button_png(png, caption, bounds, font_path)
    if len(result) > capacity:
        raise ValueError(f"The English Edit Team label exceeds the stock archive slot for {name!r}.")
    return result


TEAM_CONTROL_RENDERERS = {
    "cychara_data.lzs": {name: partial(_localize_team_control, name) for name in _MEMBERS},
}
