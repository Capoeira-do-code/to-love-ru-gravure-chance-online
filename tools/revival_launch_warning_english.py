"""Translate the verified pre-title purchase notice in the two Android clients."""

import hashlib
import io
from pathlib import Path
import zipfile

from prepare_local_data import PROJECT, directory, write_file
from revival_catalog import REVIVAL_APK_SHA256


LAUNCH_WARNING_ARCHIVE = "built_in/built_in.lzs"
LAUNCH_WARNING_SOURCE_SHA256 = "c36a4995ede4fb5ba56d3c90b09bad2b752b71de51e2ff63517708624922312a"
_WARNING_MEMBER = "title_bg_01.png"
_WARNING_PNG_SHA256 = "2b59fd3a028b7647648bf4598f6ffebf3e4f8ee0911c1a5d207c124f9b1c8b09"

# The two heading rectangles end before the stock ornaments. Body rectangles
# cover all original lettering in their respective bands.
_WARNING_SECTIONS = (
    ((413, 123, 612, 189), 56, ("Notice",)),
    ((45, 249, 979, 486), 49, (
        "You can play this app for free",
        "from start to finish. Some items",
        "are available for purchase.",
    )),
    ((129, 609, 896, 670), 56, ("For players under 20",)),
    ((45, 719, 979, 899), 48, (
        "Before buying Gems, get permission",
        "from a parent or guardian, or",
        "make the purchase together.",
    )),
)


def _warning_png(png: bytes, font_path: Path) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    if hashlib.sha256(png).hexdigest() != _WARNING_PNG_SHA256:
        raise ValueError("The launch notice sprite differs from the verified original.")

    with Image.open(io.BytesIO(png)) as image:
        if image.format != "PNG" or image.mode != "L" or image.size != (1024, 1024):
            raise ValueError("Unexpected dimensions or color mode in the launch notice sprite.")
        draw = ImageDraw.Draw(image)
        for (left, top, right, bottom), font_size, lines in _WARNING_SECTIONS:
            font = ImageFont.truetype(str(font_path), font_size)
            draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
            line_height = (bottom - top) // len(lines)
            for index, line in enumerate(lines):
                x0, y0, x1, y1 = draw.textbbox((0, 0), line, font=font)
                width, height = x1 - x0, y1 - y0
                if width > right - left or height > line_height:
                    raise ValueError(f"English launch notice text exceeds the original space: {line}")
                x = left + (right - left - width) // 2 - x0
                y = top + line_height * index + (line_height - height) // 2 - y0
                draw.text((x, y), line, font=font, fill=0)

        result = io.BytesIO()
        image.save(result, format="PNG", optimize=True, dpi=image.info["dpi"])
        return result.getvalue()


def localize_launch_warning(archive: bytes, font: Path) -> bytes:
    """Replace the startup notice within its original native archive slot."""
    from revival_entry_english import TITLE_ART_RENDERERS
    from revival_menu_english import _replace_captions

    if hashlib.sha256(archive).hexdigest() != LAUNCH_WARNING_SOURCE_SHA256:
        raise ValueError("The launch notice archive differs from the verified original.")
    return _replace_captions(
        Path(LAUNCH_WARNING_ARCHIVE).name, archive, font,
        caption_labels={}, button_labels={},
        atlas_renderers={_WARNING_MEMBER: _warning_png, "tittle_titlelogo.png": TITLE_ART_RENDERERS["tittle_titlelogo.png"]},
    )


def prepare_launch_warning_english(
    state: Path, release: Path, *, apk: Path, font: Path, refresh: bool = False,
) -> Path:
    """Stage the shared stock archive and the English edition in external state."""
    from revival_entry_english import STOCK_APK_SHA256

    state = state.resolve()
    release = release.absolute()
    localization = state / "localization"
    if state.is_relative_to(PROJECT) or not release.is_relative_to(localization / "en"):
        raise ValueError("Select a release inside the external state's English localization directory.")

    with apk.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() not in (STOCK_APK_SHA256, REVIVAL_APK_SHA256):
            raise ValueError("The launch notice requires the verified original or Revival APK.")
        source.seek(0)
        with zipfile.ZipFile(source) as donor:
            archive = donor.read(f"assets/{LAUNCH_WARNING_ARCHIVE}")
    english = localize_launch_warning(archive, font)

    original = localization / "stock" / LAUNCH_WARNING_ARCHIVE
    target = release / LAUNCH_WARNING_ARCHIVE
    directory(original.parent)
    write_file(original, archive, preserve=True)
    directory(target.parent)
    write_file(target, english, preserve=not refresh)
    return target
