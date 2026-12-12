"""Generate English typography sprites for the verified stock menu archives."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import os
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
import struct
import subprocess
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL.Image import Image as PillowImage

from prepare_local_data import ARCHIVE_RECORD, PROJECT, directory, write_file
from revival_battle_labels_english import (
    BATTLE_LABEL_RENDERERS, BUY_SMALL_RENDERERS, PURCHASE_BUTTON_RENDERERS,
)
from revival_battle_ui_english import (
    BATTLE_ANIMATION_ARCHIVE, BATTLE_ANIMATION_SOURCE_SHA256, localize_battle_animation,
)
from revival_camera_english import CAMERA_RENDERERS
from revival_card_ui_english import CARD_UI_RENDERERS
from revival_contest_ui_english import CONTEST_ARCHIVE, CONTEST_SOURCE_SHA256, CONTEST_UI_RENDERERS
from revival_energy_ui_english import ENERGY_UI_RENDERERS
from revival_footer_english import FOOTER_RENDERERS
from revival_friend_actions_english import FRIEND_ACTION_RENDERERS
from revival_gacha_ui_english import GACHA_ARCHIVE, GACHA_SOURCE_SHA256, GACHA_UI_RENDERERS
from revival_gravure_menu_english import GRAVURE_MENU_RENDERERS
from revival_login_ui_english import LOGIN_ARCHIVE, LOGIN_SOURCE_SHA256, LOGIN_UI_RENDERERS
from revival_hangout_english import HANGOUT_ARCHIVE, HANGOUT_RENDERERS, HANGOUT_SOURCE_SHA256, decode_hangout_archive
from revival_home_backdrop_english import (
    HOME_BACKDROP_ARCHIVE, HOME_BACKDROP_MEMBER, HOME_BACKDROP_SOURCE_SHA256,
    localize_dango_signs, localize_home_backdrop,
)
from revival_home_ui_english import HOME_UI_RENDERERS
from revival_mission_ui_english import MISSION_UI_RENDERERS
from revival_outcome_english import UPGRADE_OUTCOME_MEMBER, localize_upgrade_outcome
from revival_pause_english import PAUSE_UI_RENDERERS
from revival_photo_polish_english import PHOTO_POLISH_RENDERERS
from revival_pose_ui_english import POSE_UI_RENDERERS
from revival_precious_logo_english import PRECIOUS_LOGO_RENDERERS
from revival_one_chance_english import ONE_CHANCE_RENDERERS
from revival_pro_shot_guide_english import PRO_SHOT_GUIDE_ARCHIVE, PRO_SHOT_GUIDE_RENDERERS, PRO_SHOT_GUIDE_SOURCE_SHA256
from revival_quest_ui_english import QUEST_UI_RENDERERS
from revival_result_friend_english import RESULT_FRIEND_RENDERERS
from revival_reward_heading_english import REWARD_HEADING_RENDERERS
from revival_shop_ui_english import SHOP_UI_RENDERERS
from revival_sort_filter_english import SORT_FILTER_RENDERERS
from revival_team_controls_english import TEAM_CONTROL_RENDERERS
from revival_timer_english import TIMER_MEMBER, localize_timer_png
from revival_upgrade_animation_english import UPGRADE_ANIMATION_RENDERERS


_BATTLE_ANIMATION_FILENAME = Path(BATTLE_ANIMATION_ARCHIVE).name
_PRO_SHOT_GUIDE_FILENAME = Path(PRO_SHOT_GUIDE_ARCHIVE).name
_DANGO_BACKDROPS = {
    "adv/adv_1205001.lzs": "eea2b4f823807c696376acd707e7ad606f64c008eda86d989ea9da7abc4cc1aa",
    "adv/adv_1205002.lzs": "5085be413ccd1dde682add28fea31bc1ccdda7a1c5dfcb076eec2f973c5e50f6",
    "adv/adv_1305001.lzs": "fbfa14c085fb04f1d880e61beef6fe6149e588b3d7fa7e198a574c190a6d8452",
    "adv/adv_1305002.lzs": "4f8c9979add42ac943d6ba1ffda455fd56e2e82b66171cee902f93ee518a3bfa",
    "bg_img/bg_img_043.lzs": "54fdd54662d6445984c7080287c2b1c430497d6c00f60f7e87353750611bd7f2",
}
MENU_SOURCE_HASHES = {
    **{Path(relative).name: digest for relative, digest in _DANGO_BACKDROPS.items()},
    "cyquest_data.lzs": "c45247d9339855f9434d7d58b8a4c33a0b642bd3020791de3e842e0a558aa00d",
    "cycmn_data.lzs": "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b",
    "cychara_data.lzs": "2ef42e695d8c15aec889abffe923e59a687d7d4737e4bc5aebbe6cbee4f91fc4",
    "cynew_character_data.lzs": "f9341132bbf3aa3e29520a649b662e6db0a82ce62f4dfc7aeee6708d577e9f5f",
    "onechance_data.lzs": "3efa629834c3910fe094a16c713a3670001718f3c6abf53791a189beaeea7a43",
    "cyhome_data.lzs": "96fd1745c2634b08cfaf09b5ae13395643fa4d975087c0a64214fa88afca20b0",
    "cyresult_data.lzs": "12b60458524e4ad25de260ef3e4ef0d314bfa3350a8e6ff62dd4de3d054d442d",
    "cnpuzzle_data.lzs": "48d2bf2e4a3783437124176c3fe2d0ad36c11e1ab3af0a164c26295adc8b585f",
    "cnpuzzle_shop_data.lzs": "edf863eb3a7a1e35e5055c5c5f6c3ad6880044752fb303ebc8294a335f613f0b",
    HOME_BACKDROP_ARCHIVE: HOME_BACKDROP_SOURCE_SHA256,
    CONTEST_ARCHIVE: CONTEST_SOURCE_SHA256,
    GACHA_ARCHIVE: GACHA_SOURCE_SHA256,
    HANGOUT_ARCHIVE: HANGOUT_SOURCE_SHA256,
    LOGIN_ARCHIVE: LOGIN_SOURCE_SHA256,
    _BATTLE_ANIMATION_FILENAME: BATTLE_ANIMATION_SOURCE_SHA256,
    _PRO_SHOT_GUIDE_FILENAME: PRO_SHOT_GUIDE_SOURCE_SHA256,
}
_ARCHIVE_SUBDIRECTORIES = {
    **{Path(relative).name: Path(relative).parent.name for relative in _DANGO_BACKDROPS},
    "cnpuzzle_data.lzs": "puzzle", "cnpuzzle_shop_data.lzs": "puzzle",
    _BATTLE_ANIMATION_FILENAME: "puzzle", "adv_common.lzs": "adv", "title.lzs": "built_in",
    HOME_BACKDROP_ARCHIVE: "bg",
    LOGIN_ARCHIVE: "login",
    _PRO_SHOT_GUIDE_FILENAME: "tutorial",
}


def _photo_bonus_tab(png: bytes, font: Path) -> bytes:
    # The stock caption crosses the left edge in its upper half and the right
    # edge in its lower half. Sample two exposed fill pixels on the other side.
    return _button_png(
        png, "Photo Bonus", (20, 44, 236, 86), font,
        gradient_columns=lambda y: (233, 234) if y < 69 else (20, 21),
    )


def _skill_material_title(png: bytes, font: Path) -> bytes:
    # Layout 0x4f displays the full 1024-pixel title texture.
    return _caption_png(png, "Select Materials", font, centered=False, right_edge=384)


# All three stock card detail archives carry the same expanded-skill sprites.
# The original red tier markers start at x=119, outside the lettering rectangle.
_SKILL_SLOT_INK = (8, 47, 118, 121)
_SKILL_SLOT_BACKGROUND = (215, 212, 230, 255)
_SKILL_SLOT_FAMILIES = (
    (3001004, ("ATK",), (255, 145, 37), (57, 32, 0), (
        "abf9de1addfc2add0443405548a107f187fe92f3380485e24fb42c75e3a3b154",
        "a3b448812266f0d190d9a0141934ee0f88754acbd75d6aba7f8aff97340103c7",
        "e99253bc555ea395ebb4cd4813e14f1a61e9a28c47539210af9023b761fdcc9f",
    )),
    (3001007, ("REC",), (248, 137, 255), (87, 0, 74), (
        "9541948273b58ccc60546b08cb4eff7f3be347d97535f29467b527fb6b4e92cf",
        "d5ce09e3f6ea551acc42f02e59057fdbc9d12fc492e8699726cc3d769c505a82",
        "561dc823063aa5be1daaa47e964bfdf01e0bb72b247d2c98f4659461c6cd66dd",
    )),
    (3004001, ("RED", "DEF"), (255, 116, 142), (57, 0, 0), (
        "1bcecbba81495b044cff2ee9d6cc6de177f106020654ed629dcc2ef85779192d",
        "3926df41f8a83188ad020c72c9abe1d5b86ae7cfd89d0767f8ae302513dd8e4d",
        "8ff8eb6bd37e37b6fc29b91038c90236f317148475b7a0dafd25143397552869",
    )),
    (3004004, ("BLUE", "DEF"), (116, 224, 255), (0, 15, 57), (
        "6ee72022f38b573cf3276b665cb15c964000c4c7fc06ffc2c8bffc0a4aeb17ce",
        "6efd123e553f30c26096c87c55b5da1b73d79bed05bc8fce99a5bfda9d55ed3d",
        "43e6f9eb173f3a616f4d57c0c6ee6f4191accbfa1e512073c4c7efff6ce68a08",
    )),
    (3004007, ("GRN", "DEF"), (149, 255, 116), (23, 57, 0), (
        "00210f294b3f6523544c4ef4601475bbc89cd418a2c5797c19c50f0db5265848",
        "f6e84780253dc1495dfb23190a134395f24f212417a75144dda15690e599dffd",
        "1a68b4e7ac72bda86674e173e1822c4ee5a3d64666727afb08763c2d26ba8c15",
    )),
    (3004010, ("YEL", "DEF"), (255, 249, 81), (94, 53, 0), (
        "e360ebe71a94959676932a96dba1c34f57ff6d374baa5437dd0714f7e3934dfe",
        "0d2ed2986bf7f5fd9024090016e2070fb0170af45ec2c56d8f54fe7c9c9dc628",
        "76d0b70b7b7ab4bd2811f443b7b1b39ef03a0d962db625150f77c8c2f1bcd4a8",
    )),
    (3004013, ("PUR", "DEF"), (198, 148, 255), (38, 0, 57), (
        "60b19c2910a70ba32cef436c6f54a65baf361c42fa953a6936c1ff882c99f7df",
        "aa35b1f012d9bf03e0fba02a8a49755c1166cbef8cc6b09a323f1f2041f99941",
        "f0f576940f2cf59ba3ce88702c6a8528d195e1c98429ac833f159ac77b4455c4",
    )),
    (3006001, ("POISON",), (233, 233, 233), (34, 30, 54), (
        "0d74b02b5df7176530056cbe84e2d24d0783dc239cd727e029c0bd43e6a35dab",
        "576041406dec3406a54cb2f220043dffe8ba6756475ccd8d983f97bcc134a57b",
        "f2db5751b5b7aa091c3251a271204bd9d9943388b98cf8fc663fe48d4fb3cfae",
    )),
    (3007001, ("BIND",), (233, 233, 233), (34, 30, 54), (
        "c19c0c276cf5a686248ee2ea20b0ff581ec97ddfee1128bd26c24e8ea9ba1c3d",
        "38430e0fde8ca8e6b91b391f39fe3a44c2373932da2641c72084bf66cc1b203a",
        "29bedbb9a82515b80851ecef8d52cd60f0a743bc3e30b4c244770da8bf2ab248",
    )),
    (3008001, ("DARK",), (233, 233, 233), (34, 30, 54), (
        "867d73bb086e1cd1dcbe440ea988f643cd0386f7e9ec7e63b66612ebd1fa14ef",
        "08eabc29f0541152becaa2ebab714a0efb4dc6be8ada120b2947291e7fafe12b",
        "bc7ad2d6a560cc4aceb07d1816d2caf41b6176618d7eeb0714a12c62cb006858",
    )),
    (3013001, ("SLEEP",), (233, 233, 233), (34, 30, 54), (
        "b3afdf49c121e4a154828a88c9d5af4ed6ee69f2821cb3c5162820dd31c7304b",
        "af40790f550fe3ef73034c606047aa2caa26327b888c9c7d2639cb8927301909",
        "b6cbe787bb7dc125e134cb0d1e3f5cd640124d6fb5caabe4fcfdccb77ac6f3ed",
    )),
    (3014001, ("LOCK",), (233, 233, 233), (34, 30, 54), (
        "e3c55aae55c328df0c642eaa0a665ea1aa5d019467aea7a9df658f923b549885",
        "73212b4add9f04b9f6c3c7d7a41a823587cda2f3ac4b7d928fb65bdb676bf1f6",
        "c3a9af0d17ef0b25b2aae81d9fe774edc47f430545d678ed1a35c720b9ad902b",
    )),
    (3015001, ("JAM",), (233, 233, 233), (34, 30, 54), (
        "f216ef032a13c7fbd2bc0ed6a0f9bcd98e67054c0cbe38be1b7c33ce6980ddca",
        "1c7dd4888e46cc491e5be3c25a5a77941f6789d939a469dc7f82627857261aab",
        "9affe26de65d69f883c1ede1ca2358d3419691362691e11d6dff06eef660ad25",
    )),
)
_SKILL_SLOT_CAPTIONS = {
    f"ex_slot_{first_id + tier:07d}.png": (lines, fill, outline, digest)
    for first_id, lines, fill, outline, digests in _SKILL_SLOT_FAMILIES
    for tier, digest in enumerate(digests)
}


def _skill_slot_text(
    lines: tuple[str, ...],
    font_path: Path,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    size: tuple[int, int],
) -> PillowImage:
    from PIL import Image, ImageDraw, ImageFont

    width, height = size
    text = Image.new("RGBA", size)
    metrics = ImageDraw.Draw(text)
    row_height = height if len(lines) == 1 else (height - 2) // 2
    stroke = 3 if len(lines) == 1 else 2
    for row, line in enumerate(lines):
        for point in range(row_height, 13, -1):
            face = ImageFont.truetype(str(font_path), point)
            x0, y0, x1, y1 = metrics.textbbox((0, 0), line, font=face, stroke_width=stroke)
            natural_width, glyph_height = x1 - x0, y1 - y0
            if natural_width * 3 <= (width - 6) * 4 and glyph_height <= row_height - 3:
                break
        else:
            raise ValueError(f"Expanded-skill lettering does not fit: {line!r}.")
        glyph = Image.new("RGBA", (natural_width, glyph_height))
        ImageDraw.Draw(glyph).text(
            (-x0, -y0), line, font=face, fill=fill, stroke_width=stroke, stroke_fill=outline,
        )
        if natural_width > width - 6:
            glyph = glyph.resize((width - 6, glyph_height), Image.Resampling.LANCZOS)
        text.paste(glyph, ((width - glyph.width) // 2, row * (row_height + 2) + (row_height - glyph_height) // 2))
    return text


def _skill_slot_png(name: str, png: bytes, font_path: Path) -> bytes:
    from PIL import Image

    lines, fill, outline, stock_digest = _SKILL_SLOT_CAPTIONS[name]
    if hashlib.sha256(png).hexdigest() != stock_digest:
        raise ValueError(f"The stock expanded-skill sprite does not match for {name!r}.")
    with Image.open(io.BytesIO(png)) as sprite:
        rgb = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != (164, 164)
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError(f"Unexpected expanded-skill PNG geometry for {name!r}.")
        palette = [(*rgb[index * 3:index * 3 + 3], opacity) for index, opacity in enumerate(alpha)]
        background = palette.index(_SKILL_SLOT_BACKGROUND)
        left, top, right, bottom = _SKILL_SLOT_INK
        size = right - left, bottom - top
        text = _skill_slot_text(lines, font_path, fill, outline, size)
        pixels = bytearray([background]) * (size[0] * size[1])
        # Limit the glyph's edge swatches inside the smallest fixed PNG slots.
        # All frame colors and the original alpha table remain available.
        ink = [index for index, rgba in enumerate(palette) if rgba[3] == 255]
        swatches = {background, palette.index((*fill, 255)), palette.index((*outline, 255))}
        for edge in (_SKILL_SLOT_BACKGROUND[:3], fill):
            half = tuple((outer + inner) // 2 for outer, inner in zip(edge, outline, strict=True))
            swatches.add(min(ink, key=lambda index: sum(
                (channel - candidate) ** 2 for channel, candidate in zip(half, palette[index][:3], strict=True)
            )))
        _blend_opaque_indexed_text(text, palette, pixels, swatches=swatches)
        sprite.paste(Image.frombytes("P", size, bytes(pixels)), (left, top))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
    return output.getvalue()


_SKILL_SLOT_RENDERERS = {name: partial(_skill_slot_png, name) for name in _SKILL_SLOT_CAPTIONS}


def _contest_entry_badge(png: bytes, font: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    expected = "d74abd300959da9f018f5d15015ef7c4f246b979899532a1563a231079c5fdb9"
    if hashlib.sha256(png).hexdigest() != expected:
        raise ValueError("The original contest entry badge does not match the verified asset.")
    with Image.open(io.BytesIO(png)) as sprite:
        rgb = sprite.getpalette()
        alpha = sprite.info.get("transparency")
        if (
            sprite.format != "PNG" or sprite.mode != "P" or sprite.size != (128, 128)
            or rgb is None or len(rgb) != 768 or not isinstance(alpha, bytes) or len(alpha) != 256
        ):
            raise ValueError("Unexpected contest entry badge geometry or palette.")

        palette = [(*rgb[index * 3:index * 3 + 3], opacity) for index, opacity in enumerate(alpha)]
        blue = palette.index((52, 108, 214, 255))
        white = palette.index((255, 255, 255, 255))
        # The Japanese glyphs obscure the heart underneath. Restrict the
        # new opaque badge to that text band and keep the visible heart edges.
        bounds = (4, 48, 124, 88)
        left, top, right, bottom = bounds
        ImageDraw.Draw(sprite).rounded_rectangle(
            (left, top, right - 1, bottom - 1), radius=4, fill=blue,
        )
        text = "Entered"
        face = ImageFont.truetype(str(font), 26)
        mask = Image.new("L", (right - left, bottom - top))
        draw = ImageDraw.Draw(mask)
        x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=face)
        if x1 - x0 > mask.width - 10 or y1 - y0 > mask.height - 10:
            raise ValueError("The English contest entry badge exceeds the native text band.")
        draw.text(((mask.width - x0 - x1) // 2, (mask.height - y0 - y1) // 2),
                  text, fill=255, font=face)
        sprite.paste(white, bounds, mask=mask.point(lambda coverage: 255 if coverage >= 112 else 0))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True, transparency=alpha)
    if len(output.getbuffer()) > 6_656:
        raise ValueError("The English contest entry badge exceeds the original archive slot.")
    return output.getvalue()


ATLAS_RENDERERS = {
    **CONTEST_UI_RENDERERS,
    **GACHA_UI_RENDERERS,
    HANGOUT_ARCHIVE: {**HANGOUT_RENDERERS, **PRECIOUS_LOGO_RENDERERS},
    LOGIN_ARCHIVE: LOGIN_UI_RENDERERS,
    _PRO_SHOT_GUIDE_FILENAME: PRO_SHOT_GUIDE_RENDERERS,
    "cycmn_data.lzs": {
        **PURCHASE_BUTTON_RENDERERS, **FOOTER_RENDERERS, **HOME_UI_RENDERERS["cycmn_data.lzs"], UPGRADE_OUTCOME_MEMBER: localize_upgrade_outcome,
        **GRAVURE_MENU_RENDERERS["cycmn_data.lzs"], **CAMERA_RENDERERS["cycmn_data.lzs"], **POSE_UI_RENDERERS,
        **CARD_UI_RENDERERS["cycmn_data.lzs"], **PHOTO_POLISH_RENDERERS["cycmn_data.lzs"],
        **SHOP_UI_RENDERERS["cycmn_data.lzs"], **ENERGY_UI_RENDERERS["cycmn_data.lzs"],
        **SORT_FILTER_RENDERERS, **FRIEND_ACTION_RENDERERS, **_SKILL_SLOT_RENDERERS,
        "entrychu_icon.png": _contest_entry_badge,
        "btn_bonus_00.png": _photo_bonus_tab, "btn_bonus_01.png": _photo_bonus_tab,
        "title_costsele.png": _skill_material_title,
    },
    "cyhome_data.lzs": {**HOME_UI_RENDERERS["cyhome_data.lzs"], **MISSION_UI_RENDERERS},
    HOME_BACKDROP_ARCHIVE: {HOME_BACKDROP_MEMBER: localize_home_backdrop},
    **{Path(relative).name: {"bg026_a.jpg": localize_dango_signs} for relative in _DANGO_BACKDROPS},
    **TEAM_CONTROL_RENDERERS,
    "cychara_data.lzs": {
        **TEAM_CONTROL_RENDERERS["cychara_data.lzs"], **GRAVURE_MENU_RENDERERS["cychara_data.lzs"],
        **CAMERA_RENDERERS["cychara_data.lzs"], **CARD_UI_RENDERERS["cychara_data.lzs"],
        **PHOTO_POLISH_RENDERERS["cychara_data.lzs"], **UPGRADE_ANIMATION_RENDERERS,
    },
    "onechance_data.lzs": {
        **BUY_SMALL_RENDERERS, **GRAVURE_MENU_RENDERERS["onechance_data.lzs"], **CAMERA_RENDERERS["onechance_data.lzs"], **POSE_UI_RENDERERS,
        **CARD_UI_RENDERERS["onechance_data.lzs"], **PHOTO_POLISH_RENDERERS["onechance_data.lzs"],
        **ENERGY_UI_RENDERERS["onechance_data.lzs"], **_SKILL_SLOT_RENDERERS,
        **FOOTER_RENDERERS, **HOME_UI_RENDERERS["cycmn_data.lzs"], **ONE_CHANCE_RENDERERS,
        "cost_ita.png": GRAVURE_MENU_RENDERERS["cycmn_data.lzs"]["cost_ita.png"],
    },
    **QUEST_UI_RENDERERS,
    "cyquest_data.lzs": {
        **QUEST_UI_RENDERERS["cyquest_data.lzs"], **PAUSE_UI_RENDERERS["cyquest_data.lzs"],
        **REWARD_HEADING_RENDERERS["cyquest_data.lzs"],
    },
    "cyresult_data.lzs": {
        **BUY_SMALL_RENDERERS, **FOOTER_RENDERERS, **HOME_UI_RENDERERS["cycmn_data.lzs"],
        **QUEST_UI_RENDERERS["cyresult_data.lzs"], **RESULT_FRIEND_RENDERERS["cyresult_data.lzs"], **POSE_UI_RENDERERS,
        **CARD_UI_RENDERERS["cyresult_data.lzs"], **ENERGY_UI_RENDERERS["cyresult_data.lzs"], **_SKILL_SLOT_RENDERERS,
    },
    "cnpuzzle_data.lzs": {
        **PAUSE_UI_RENDERERS["cnpuzzle_data.lzs"], **BATTLE_LABEL_RENDERERS["cnpuzzle_data.lzs"],
        "home_icon_01.png": FOOTER_RENDERERS["home_icon_01.png"], TIMER_MEMBER: localize_timer_png,
    },
    "cnpuzzle_shop_data.lzs": {
        **PURCHASE_BUTTON_RENDERERS, **SHOP_UI_RENDERERS["cnpuzzle_shop_data.lzs"],
        "shop_jemkakunin.png": SHOP_UI_RENDERERS["cycmn_data.lzs"]["shop_jemkakunin.png"],
    },
}

# These captions use isolated transparent glyph layers.
_SALE_CAPTIONS = {
    "title_buysele": "Select Items to Sell",
    "title_sale": "Sell",
}
CAPTIONS = {
    "cyquest_data.lzs": {
        "quest_get": "Collected",
        "cardname_moji": "Card",
        "title_stagesentaku": "Select Stage",
        "title_unitsentaku": "Select Team",
        "first_clear": "First Clear!",
    },
    "cycmn_data.lzs": {
        **_SALE_CAPTIONS,
        "skill": "Skill",
        "skill_leader": "Leader Skill",
        "title_sinkasozai": "Evolution Materials",
        "title_slothenkou": "Select Slot",
        "status_kougeki_02": "ATK",
        "status_kaifuku_03": "REC",
        "title_kyoukaresult": "Upgrade Result",
        "title_kyoukasozai": "Upgrade Materials",
        "title_jem_kakunin": "Check Gems",
        "t_jem_goukei": "Total Gems",
        "t_jem_yousiyo": "Paid Gems",
        "t_jem_musiyo": "Free Gems",
        "title_accesyousai": "Accessory Details",
        "title_areaname": "Area Name",
        "title_box_kaihou": "Expand Storage",
        "title_buyjem": "Buy Darkness Gems",
        "title_carddata": "Card Data",
        "title_cardsele": "Select Card",
        "title_charamenu": "Character Menu",
        "title_charasele": "Select Character",
        "title_cos": "Costume Details",
        "title_cossyousai": "Costume Details",
        "title_ene_kaifuku": "Restore Energy",
        "title_friend": "Friends",
        "title_friend_kaihou": "Expand Friend List",
        "title_friend_list": "Friend List",
        "title_friend_siyounin": "Friend Requests",
        "title_gacha": "Gacha",
        "title_gachakakunin": "Confirm Gacha",
        "title_giftbox": "Gift Box",
        "title_gravureshot": "Gravure Photo",
        "title_ID_search": "Search by ID",
        "title_item_list": "Items",
        "title_item_siyou_kakunin": "Confirm Item Use",
        "title_menu": "Menu",
        "title_missionlist": "Missions",
        "title_moji": "Screen Title",
        "title_name_change": "Change Name",
        "title_news": "News",
        "title_option": "Options",
        "title_pausesyousai": "Pose Details",
        "title_retakeresult": "Retake Result",
        "title_shopmenu": "Shop Menu",
        "title_shotresult": "Photo Result",
        "title_sinkisatuei": "New Photo",
        "title_sinsei_list": "Sent Requests",
        "title_sort": "Sort",
        "title_sound_set": "Sound Settings",
        "title_stagename": "Stage Name",
        "title_supporter": "Select Helper",
        "title_unithensei": "Edit Team",
        "t_jem_siyoji": "Gems Owned",
        "player_jyouhou": "Player Info",
        "t_card_name": "Leader Card",
        "t_player_id": "Player ID",
        "t_last_play": "Last Played",
        "t_siyoji_jiyou": "Storage Limit",
        "t_friend_jiyou": "Friend Limit",
        "t_bgm_set": "Music",
        "t_se_set": "Sound Effects",
        "t_voice_set": "Voices",
        "title_charaname_01": "Lala Satalin Deviluke",
    },
    "cychara_data.lzs": {
        "chara_name01": "Lala",
        "chara_name02": "Momo",
        "chara_name03": "Nana",
        "chara_name04": "Golden Darkness",
        "chara_name05": "Mea",
        "chara_name06": "Haruna",
        "chara_name07": "Yui Kotegawa",
        "chara_name08": "Mikan",
        "name_chr_01": "Lala",
        "name_chr_02": "Momo",
        "name_chr_03": "Nana",
        "name_chr_04": "Golden Darkness",
        "name_chr_05": "Mea",
        "name_chr_06": "Haruna",
        "name_chr_07": "Yui",
        "name_chr_08": "Mikan",
        "sinaido": "Affinity",
        "situation_moji_cos": "Costume",
        "situation_moji_pose": "Pose",
        "situation_moji_acce": "Accessory",
    },
    "cyresult_data.lzs": {
        **_SALE_CAPTIONS,
        "title_cardsele": "Select Card",
        "title_charasele": "Select Character",
        "title_costsele": "Select Cost",
        "title_unithensei": "Edit Team",
        "title_missionlist": "Missions",
        "result_get_exp": "EXP Earned",
        "result_next_rank": "Until Next Rank",
        "first_clear": "First Clear!",
        "levelup": "Rank Up!",
    },
    "cnpuzzle_shop_data.lzs": {
        "title_shopmenu": "Shop",
        "title_buyjem": "Buy Gems",
        "title_jem_kakunin": "Check Gems",
        "t_jem_goukei": "Total Gems",
        "t_jem_yousiyo": "Paid Gems",
        "t_jem_musiyo": "Free Gems",
    },
    "onechance_data.lzs": {
        **_SALE_CAPTIONS,
        "status_kougeki_02": "ATK",
        "status_kaifuku_03": "REC",
        "title_shotresult": "Photo Result",
        "situation_moji_cos": "Costume",
        "situation_moji_pose": "Pose",
        "situation_moji_acce": "Accessory",
    },
    "cnpuzzle_data.lzs": {
        "title_menu": "Menu",
        "title_option": "Options",
    },
}

CAPTIONS["cynew_character_data.lzs"] = {
    name: label for name, label in CAPTIONS["cychara_data.lzs"].items()
    if name.startswith(("chara_name", "name_chr_"))
}


# Each selected button has a verified, opaque horizontal gradient behind its
# lettering. The rectangles end inside the button and leave its edges intact.
_PILL = (30, 42, 226, 89)
_MATERIAL_TAB = (41, 46, 215, 84)
_QUEST_BUTTON = (118, 38, 394, 90)
_CHARACTER_MENU = (46, 88, 978, 166)
_HELPER_SORT = (68, 46, 188, 85)
_FRIEND_ACTION = (102, 37, 410, 91)
_HOME_MENU_BUTTON = (107, 33, 405, 97)
_CARD_DETAIL_TAB = (21, 44, 235, 86)
_DIALOG_BUTTONS = {
    "btn_yes": ("Yes", _PILL),
    "btn_no": ("No", _PILL),
    "btn_close": ("Close", _PILL),
    "btn_cancell": ("Cancel", _PILL),
    "btn_modoru": ("Back", _PILL),
}
_SALE_BUTTONS = {"btn_baikyaku": ("Sell", _PILL)}
BUTTON_CAPTIONS = {
    "cyquest_data.lzs": {
        "btn_syuppatsu": ("Start", _QUEST_BUTTON),
        "btn_unit": ("Edit Team", _QUEST_BUTTON),
        "btn_housyukakunin": ("First Rewards", (20, 44, 236, 86)),
    },
    "cycmn_data.lzs": {
        **_DIALOG_BUTTONS,
        **_SALE_BUTTONS,
        "menu_friend": ("Friends", _HOME_MENU_BUTTON),
        "menu_item": ("Items", _HOME_MENU_BUTTON),
        "menu_option": ("Options", _HOME_MENU_BUTTON),
        "btn_sound": ("Sound Settings", _HOME_MENU_BUTTON),
        "btn_rename": ("Change Name", _HOME_MENU_BUTTON),
        "btn_henkakaisi": ("Change Skill", _QUEST_BUTTON),
        "menu_help": ("Help", _HOME_MENU_BUTTON),
        "menu_takeover": ("Transfer Data", _HOME_MENU_BUTTON),
        "menu_contact": ("Contact", _HOME_MENU_BUTTON),
        "menu_riyoukiyaku": ("Terms of Use", _HOME_MENU_BUTTON),
        "menu_copyright": ("Copyright", (113, 37, 399, 93)),
        "menu_privacy_policy": ("Privacy Policy", _HOME_MENU_BUTTON),
        "menu_app_privacy_policy": ("App Privacy Policy", (96, 26, 416, 106)),
        "btn_skill_00": ("Skill", _CARD_DETAIL_TAB),
        "btn_skill_01": ("Skill", _CARD_DETAIL_TAB),
        "btn_slot_00": ("Skill Slots", _CARD_DETAIL_TAB),
        "btn_slot_01": ("Skill Slots", _CARD_DETAIL_TAB),
        "btn_situ_00": ("Setup", _CARD_DETAIL_TAB),
        "btn_situ_01": ("Setup", _CARD_DETAIL_TAB),
        "btn_setumei_00": ("Info", _CARD_DETAIL_TAB),
        "btn_setumei_01": ("Info", _CARD_DETAIL_TAB),
        "btn_share": ("Share", _MATERIAL_TAB),
        "btn_clear": ("Clear", _PILL),
        "btn_sort": ("Sort", _PILL),
        "btn_help_sort_00": ("Sort", _HELPER_SORT),
        "btn_help_sort_01": ("Sort", _HELPER_SORT),
        "btn_friendok": ("Friend Requests", _FRIEND_ACTION),
        "btn_sinseichuu": ("Sent Requests", _FRIEND_ACTION),
        "btn_id": ("Search by ID", (104, 38, 408, 90)),
        "btn_friendlist": ("Friend List", _FRIEND_ACTION),
        "btn_kettei": ("Confirm", _PILL),
        "btn_kyouka": ("Upgrade", _PILL),
        "btn_reset": ("Reset", _PILL),
        "btn_kyoukaitem_00": ("Items", _MATERIAL_TAB),
        "btn_kyoukaitem_01": ("Items", _MATERIAL_TAB),
        "btn_cos_00": ("Costumes", _MATERIAL_TAB),
        "btn_cos_01": ("Costumes", _MATERIAL_TAB),
        "btn_card_00": ("Cards", _MATERIAL_TAB),
        "btn_card_01": ("Cards", _MATERIAL_TAB),
    },
    "cychara_data.lzs": {
        "btn_henkou": ("Change", _PILL),
        "btn_kakutei": ("Confirm", _PILL),
        "btn_cardsele_01": ("Select Card", _PILL),
        "btn_saikakunin": ("Review", _PILL),
        "menu_unit": ("Edit Team", _CHARACTER_MENU),
        "menu_kyouka": ("Upgrade / Skill Slots / Pro Shot", _CHARACTER_MENU),
        "menu_cardlist": ("Cards / Costumes", _CHARACTER_MENU),
        "menu_baikyaku": ("Sell", _CHARACTER_MENU),
        "menu_commu": ("Character Hangout", _CHARACTER_MENU),
    },
    "cyhome_data.lzs": {
        "btn_uketoru": ("Claim", _PILL),
        "btn_allget": ("Claim All", (114, 40, 398, 87)),
        "btn_gift": ("Gifts", _PILL),
    },
    "cyresult_data.lzs": {**_DIALOG_BUTTONS, **_SALE_BUTTONS},
    "cnpuzzle_shop_data.lzs": {**_DIALOG_BUTTONS},
    "onechance_data.lzs": {
        **_SALE_BUTTONS,
        "btn_yes": _DIALOG_BUTTONS["btn_yes"],
        "btn_no": _DIALOG_BUTTONS["btn_no"],
        "btn_kakutei": ("Confirm", _PILL),
    },
    "cnpuzzle_data.lzs": {
        "btn_yes": ("Yes", _PILL),
        "btn_no": ("No", _PILL),
        "btn_cancell": ("Cancel", _PILL),
    },
}


def _caption_png(
    png: bytes, caption: str, font_path: Path, *, centered: bool, right_edge: int | None = None,
) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(io.BytesIO(png)) as original:
        if original.format != "PNG" or original.mode != "P" or "transparency" not in original.info:
            raise ValueError(f"Unexpected PNG geometry or format for {caption!r}.")
        size = original.size
        # The rectangle is a layout constraint. No source pixels are composited
        # into the new texture.
        bounds = original.convert("RGBA").getbbox()
    if bounds is None:
        raise ValueError(f"Missing layout rectangle for {caption!r}.")

    left, top, right, bottom = bounds
    if right_edge is not None:
        if not right <= right_edge <= size[0]:
            raise ValueError(f"Unexpected right edge for {caption!r}.")
        right = right_edge
    sprite = Image.new("RGBA", size)
    draw = ImageDraw.Draw(sprite)
    for guess in range(bottom - top + 6, 8, -1):
        font = ImageFont.truetype(str(font_path), guess)
        stroke = max(1, round(guess / 31))
        x0, y0, x1, y1 = draw.textbbox((0, 0), caption, font=font, stroke_width=stroke)
        label_width, label_height = x1 - x0, y1 - y0
        if label_width <= right - left and label_height <= bottom - top:
            x = (left + right - label_width) // 2 if centered else left
            y = (top + bottom - label_height) // 2
            draw.text((x - x0, y - y0), caption, font=font, fill="#fbf8ff", stroke_width=stroke, stroke_fill="#292439")
            break
    else:
        raise ValueError(f"English text does not fit the native layout for {caption!r}.")

    output = io.BytesIO()
    # The confirmed input textures are indexed 8-bit PNGs with palette alpha.
    sprite.quantize(colors=48, method=Image.Quantize.FASTOCTREE).save(output, format="PNG", bits=8, optimize=True)
    return output.getvalue()


def _blend_opaque_indexed_text(
    text: PillowImage, colors: list[tuple[int, int, int, int]], pixels: bytearray,
    *, swatches: set[int] | None = None,
) -> None:
    # Match the blended text to opaque palette entries. Uncovered pixels
    # keep their actual original pixels index, without re-quantization.
    closest = {}
    opaque = [
        (index, color) for index, color in enumerate(colors)
        if color[3] == 255 and (swatches is None or index in swatches)
    ]
    for position, (red, green, blue, alpha) in enumerate(text.get_flattened_data()):
        alpha = min(255, ((alpha + 16) // 32) * 32)
        if alpha == 0:
            continue
        back = colors[pixels[position]]
        rgb = tuple((fore * alpha + under * (255 - alpha) + 127) // 255
                    for fore, under in zip((red, green, blue), back))
        if rgb not in closest:
            closest[rgb] = min(opaque, key=lambda entry: sum(
                (desired - candidate) ** 2 for desired, candidate in zip(rgb, entry[1])
            ))[0]
        pixels[position] = closest[rgb]


def _button_png(
    png: bytes,
    caption: str,
    bounds: tuple[int, int, int, int],
    font_path: Path | None,
    *,
    gradient_columns: Callable[[int], tuple[int, int]] | None = None,
    stroke_fill: str = "#372c52",
) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    left, top, right, bottom = bounds
    size = (right - left, bottom - top)
    with Image.open(io.BytesIO(png)) as sprite:
        if (
            sprite.format != "PNG"
            or sprite.mode != "P"
            or "transparency" not in sprite.info
            or not 0 < left < right < sprite.width
            or not 0 <= top < bottom <= sprite.height
        ):
            raise ValueError(f"Unexpected button PNG geometry or format for {caption!r}.")
        # Use the source palette for both the restored gradient and the new
        # lettering. The PNG's original palette indices survive outside bounds.
        palette = Image.new("P", (256, 1))
        palette.putpalette(sprite.getpalette())
        palette.putdata(range(256))
        palette.info["transparency"] = sprite.info["transparency"]
        colors = list(palette.convert("RGBA").getdata())
        gradient = bytearray()
        for y in range(top, bottom):
            first_column, second_column = (gradient_columns(y) if gradient_columns else (left - 1, right))
            sample = sprite.getpixel((first_column, y))
            color = colors[sample]
            opposite = colors[sprite.getpixel((second_column, y))]
            if color[3] != 255 or opposite[3] != 255 or sum(abs(a - b) for a, b in zip(color, opposite)) > 2:
                raise ValueError(f"Unexpected gradient behind the button caption {caption!r}.")
            gradient.extend(bytes((sample,)) * size[0])

        text = Image.new("RGBA", size)
        draw = ImageDraw.Draw(text)
        font_padding = 12 if bounds == _PILL else 8
        for guess in range(size[1] - font_padding, 9, -1):
            font = ImageFont.truetype(str(font_path), guess) if font_path else ImageFont.load_default(size=guess)
            stroke = max(1, round(guess / 26))
            x0, y0, x1, y1 = draw.textbbox((0, 0), caption, font=font, stroke_width=stroke)
            width, height = x1 - x0, y1 - y0
            if width <= size[0] - 10 and height <= size[1] - 7:
                x = (size[0] - width) // 2 - x0
                y = (size[1] - height) // 2 - y0
                draw.text((x, y), caption, font=font, fill="#fffaff", stroke_width=stroke, stroke_fill=stroke_fill)
                break
        else:
            raise ValueError(f"English text does not fit the native button for {caption!r}.")

        _blend_opaque_indexed_text(text, colors, gradient)
        sprite.paste(Image.frombytes("P", size, bytes(gradient)), (left, top))
        output = io.BytesIO()
        sprite.save(output, format="PNG", bits=8, optimize=True)
    return output.getvalue()


def _replace_captions(
    filename: str,
    archive: bytes,
    font: Path,
    *,
    caption_labels: Mapping[str, str] | None = None,
    button_labels: Mapping[str, tuple[str, tuple[int, int, int, int]]] | None = None,
    atlas_renderers: Mapping[str, Callable[[bytes, Path], bytes]] | None = None,
) -> bytes:
    """Replace named PNG members in a raw archive already verified by its caller."""
    if caption_labels is None:
        caption_labels = CAPTIONS.get(filename, {})
    if button_labels is None:
        button_labels = BUTTON_CAPTIONS.get(filename, {})
    captions = {name + ".png": text for name, text in caption_labels.items()}
    buttons = {name + ".png": label for name, label in button_labels.items()}
    atlases = dict(atlas_renderers or {})
    selected = captions.keys() | buttons.keys() | atlases.keys()
    if len(selected) != len(captions) + len(buttons) + len(atlases):
        raise ValueError(f"Conflicting PNG member specifications for {filename}.")
    if len(archive) < 4 + ARCHIVE_RECORD.size:
        raise ValueError(f"Invalid raw menu archive {filename}.")
    if struct.unpack_from("<I", archive)[0] != (0x80000000 | (len(archive) - 4)):
        raise ValueError(f"Expected the verified raw menu archive {filename}.")

    body = memoryview(archive)[4:]
    count = struct.unpack_from("<H", body)[0]
    if not 0 < count * ARCHIVE_RECORD.size <= len(body):
        raise ValueError(f"Invalid menu index in {filename}.")
    entries = []
    for index in range(count):
        header_count, kind, offset, length, member_id, tag = ARCHIVE_RECORD.unpack_from(body, index * ARCHIVE_RECORD.size)
        if (
            header_count != (count if index == 0 else 0)
            or index != member_id
            or offset < count * ARCHIVE_RECORD.size
            or offset + length > len(body)
        ):
            raise ValueError(f"Invalid menu member metadata in {filename}.")
        name = tag.split(b"\0", 1)[0].decode("ascii")
        entries.append((offset, length, index, kind, name))

    output = bytearray(archive)
    entries.sort()
    offsets = [entry[0] for entry in entries] + [len(body)]
    for (offset, length, index, kind, name), next_offset in zip(entries, offsets[1:], strict=True):
        if offset + length > next_offset:
            raise ValueError(f"Overlapping menu members in {filename}.")
        if name not in selected:
            continue
        expected_kind = 3 if name.endswith('.jpg') else 4
        if kind != expected_kind:
            raise ValueError(f"Unexpected menu sprite kind for {name}.")
        png = bytes(body[offset:offset + length])
        if name in atlases:
            replacement = atlases.pop(name)(png, font)
        elif name in buttons:
            label, bounds = buttons.pop(name)
            replacement = _button_png(png, label, bounds, font)
        else:
            replacement = _caption_png(
                png,
                captions.pop(name),
                font,
                centered=name.startswith("name_chr_") or name in {"first_clear.png", "quest_get.png"},
            )
        if len(replacement) > next_offset - offset:
            raise ValueError(f"English sprite exceeds the native archive space for {name}.")
        # Update only this member's payload and its recorded byte length. The
        # engine's original index, offsets, and all other members stay intact.
        struct.pack_into("<I", output, 4 + index * ARCHIVE_RECORD.size + 8, len(replacement))
        end = max(offset + length, offset + len(replacement))
        output[4 + offset:4 + end] = replacement.ljust(end - offset, b"\0")
    if missing := captions.keys() | buttons.keys() | atlases.keys():
        raise ValueError(f"Missing caption sprites in {filename}: {', '.join(sorted(missing))}.")
    return bytes(output)


def prepare_menu_image_tools(state: Path, *, install: bool = True) -> None:
    packages = directory(state / "localization" / "python")
    if str(packages) not in sys.path:
        sys.path.insert(0, str(packages))
    if importlib.util.find_spec("PIL") is None:
        if not install:
            raise ValueError("Install Pillow before rendering with an explicit menu font.")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:",
             "--target", str(packages), "Pillow==12.1.1"],
            check=True,
        )


def prepare_english_menu(
    state: Path, release: Path, *, stock_apk: Path | None = None, revival_apk: Path | None = None,
    refresh: bool = False, font: Path | None = None,
) -> tuple[Path, ...]:
    """Prepare UI overlays from the verified downloaded and built-in assets."""
    from revival_entry_english import (
        STOCK_TITLE_ARCHIVE, STOCK_TITLE_SHA256, STORY_ARCHIVE, STORY_BUTTONS, STORY_SOURCE_SHA256,
        TITLE_ART_RENDERERS, TITLE_BUTTONS, TITLE_CAPTIONS, localize_entry_title, localize_story_dialog, read_stock_title,
    )
    from revival_launch_warning_english import prepare_launch_warning_english

    state = state.resolve()
    if state.is_relative_to(PROJECT) or not release.is_relative_to(state / "localization"):
        raise ValueError("Select an English menu output under the separate localization directory.")
    source = state / "data" / "recovered-assets"
    inputs = {}
    story_filename = Path(STORY_ARCHIVE).name
    sources = {**MENU_SOURCE_HASHES, story_filename: STORY_SOURCE_SHA256}
    for filename, digest in sources.items():
        path = source / _ARCHIVE_SUBDIRECTORIES.get(filename, "menu") / filename
        if not path.is_file():
            print(f"Skipped English menu captions for {filename}. The stock archive is missing.", flush=True)
            continue
        archive = path.read_bytes()
        if hashlib.sha256(archive).hexdigest() != digest:
            print(f"Skipped English menu captions for {filename}. The archive differs from the verified stock version.", flush=True)
            continue
        inputs[filename] = archive
    stock_title = state / "localization" / "stock" / STOCK_TITLE_ARCHIVE
    if stock_title.is_file():
        archive = stock_title.read_bytes()
        if hashlib.sha256(archive).hexdigest() != STOCK_TITLE_SHA256:
            raise ValueError("The cached stock title archive differs from the verified APK.")
        inputs[stock_title.name] = archive
    elif stock_apk is not None:
        archive = read_stock_title(stock_apk)
        directory(stock_title.parent)
        write_file(stock_title, archive, preserve=True)
        inputs[stock_title.name] = archive
    if not inputs:
        return ()

    prepare_menu_image_tools(state, install=font is None)
    if font is None:
        font = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "segoeuib.ttf"
    if not font.is_file():
        raise ValueError(f"Missing the English menu font: {font}")

    special_archives = {
        story_filename: localize_story_dialog,
        stock_title.name: localize_entry_title,
        _BATTLE_ANIMATION_FILENAME: localize_battle_animation,
    }
    prepared = []
    for filename, archive in inputs.items():
        destination = directory(release / _ARCHIVE_SUBDIRECTORIES.get(filename, "menu")) / filename
        if refresh or not destination.is_file():
            if filename in special_archives:
                localized = special_archives[filename](archive, font)
            else:
                if filename == HANGOUT_ARCHIVE:
                    archive = decode_hangout_archive(archive)
                localized = _replace_captions(filename, archive, font, atlas_renderers=ATLAS_RENDERERS.get(filename))
            write_file(destination, localized, preserve=not refresh)
        prepared.append(destination)
    count = sum(
        len(CAPTIONS.get(name, {})) + len(BUTTON_CAPTIONS.get(name, {})) + len(ATLAS_RENDERERS.get(name, {}))
        for name in inputs
    )
    if story_filename in inputs:
        count += len(STORY_BUTTONS) + len(BUY_SMALL_RENDERERS)
    if stock_title.name in inputs:
        count += len(TITLE_CAPTIONS) + len(TITLE_BUTTONS) + len(TITLE_ART_RENDERERS)
    if _BATTLE_ANIMATION_FILENAME in inputs:
        count += 1
    warning_apk = stock_apk or revival_apk
    if warning_apk is not None:
        prepared.append(prepare_launch_warning_english(state, release, apk=warning_apk, font=font, refresh=refresh))
        count += 1
    print(f"Prepared {count} localized textures in {len(prepared)} stock archives.", flush=True)
    return tuple(prepared)
