"""English button and caption overlays for the story and stock title screens."""

import hashlib
from io import BytesIO
import zipfile
from pathlib import Path

from revival_battle_labels_english import BUY_SMALL_RENDERERS
from revival_menu_english import _PILL, _replace_captions
from revival_loading_names_english import LOADING_NAME_RENDERERS


STORY_ARCHIVE = "adv/adv_common.lzs"
STORY_SOURCE_SHA256 = "808fbef5f4b165b735846e701e5b04d7a2f65fd48d2f9e013b7ac7ea3b842fcf"
STOCK_APK_SHA256 = "8b499ebece74b5224eddc4a2ab28a298e414e1418e105cc29d313fa91cfe9c42"
STOCK_TITLE_ARCHIVE = "built_in/title.lzs"
STOCK_TITLE_MEMBER = "assets/" + STOCK_TITLE_ARCHIVE
STOCK_TITLE_SHA256 = "50f5a170a1b354384f5d3ef156b0d72c4487fa6f2377e63ad5deaf1b450e0b68"

STORY_BUTTONS = {
    "btn_yes": ("Yes", _PILL),
    "btn_no": ("No", _PILL),
    "btn_close": ("Close", _PILL),
    "btn_cancell": ("Cancel", _PILL),
    "btn_modoru": ("Back", _PILL),
}

TITLE_CAPTIONS = {
    "title_news": "Notice",
    "title_name_touroku": "Register Username",
    "title_cord": "Enter Transfer Code",
    "title_setumeibun": "Before You Begin",
}

TITLE_BUTTONS = {
    **STORY_BUTTONS,
    "btn_data_repair": ("Repair Data", _PILL),
    "btn_contact": ("Contact", _PILL),
    # The original caption is wider than the shared pill caption rectangle.
    "btn_kiyaku": ("Read Terms", (20, 42, 236, 89)),
    "btn_agree": ("Agree", _PILL),
    "btn_cord": ("Enter Code", _PILL),
}


def read_stock_title(apk_path: Path) -> bytes:
    """Read the title member from the verified 1.11.2 client used with the server."""
    with apk_path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != STOCK_APK_SHA256:
            raise ValueError("This title overlay requires the original Gravure Chance 1.11.2 APK.")
        source.seek(0)
        with zipfile.ZipFile(source) as apk:
            archive = apk.read(STOCK_TITLE_MEMBER)
    if hashlib.sha256(archive).hexdigest() != STOCK_TITLE_SHA256:
        raise ValueError("The original title archive does not match the verified stock version.")
    return archive


def localize_story_dialog(archive: bytes, font: Path) -> bytes:
    if hashlib.sha256(archive).hexdigest() != STORY_SOURCE_SHA256:
        raise ValueError("The original story dialog archive does not match the verified donor version.")
    return _replace_captions(
        "adv_common.lzs", archive, font, caption_labels={}, button_labels=STORY_BUTTONS,
        atlas_renderers=BUY_SMALL_RENDERERS,
    )


def _english_title_subtitle(png: bytes, font_path: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    if hashlib.sha256(png).hexdigest() != "02f55595d77dcfe405cc151c2c793f83c97dc3cf27853250719fe7626a266cf9":
        raise ValueError("Unverified title logo.")
    with Image.open(BytesIO(png)) as image:
        if image.mode != "RGBA" or image.size != (1024, 488):
            raise ValueError("Unexpected title logo format.")
        draw = ImageDraw.Draw(image)
        label, position = "Darkness \u00b7 Gravure Chance", (314, 449)
        font = ImageFont.truetype(str(font_path), 32)
        bounds = draw.textbbox(position, label, font=font, anchor="mm", stroke_width=3)
        if image.crop(bounds).getchannel("A").getbbox():
            raise ValueError("The English subtitle would cover the original logo.")
        draw.text(position, label, font=font, anchor="mm", fill="#fff7f9",
                  stroke_width=3, stroke_fill="#4b2144")
        output = BytesIO()
        image.save(output, "PNG", optimize=True)
    return output.getvalue()


TITLE_ART_RENDERERS = LOADING_NAME_RENDERERS | {"tittle_titlelogo.png": _english_title_subtitle}


def localize_entry_title(archive: bytes, font: Path) -> bytes:
    if hashlib.sha256(archive).hexdigest() != STOCK_TITLE_SHA256:
        raise ValueError("The original title archive does not match the verified stock version.")
    return _replace_captions(
        "title.lzs", archive, font, caption_labels=TITLE_CAPTIONS, button_labels=TITLE_BUTTONS,
        atlas_renderers=TITLE_ART_RENDERERS,
    )
