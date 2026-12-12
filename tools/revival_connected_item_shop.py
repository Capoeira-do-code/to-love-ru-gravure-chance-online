"""Prepare the original Item Shop entry for both Android clients."""

from __future__ import annotations

import argparse
from hashlib import sha256
import io
import os
from pathlib import Path
import re
from zipfile import ZipFile

from prepare_local_data import PROJECT, directory, write_file
from revival_shop_ui_english import _SHOP_CAPTION_BOUNDS


_LIBRARY_EDITS = (
    # Replace the legacy billing action with ChangeMenuTask(Gacha, Item Shop).
    # Restore the outgoing Shop's active TopMenu callback before the request.
    # It runs the native exit animation once MenuHUD queues EndTask at +0x20.
    # The normal Gacha footer already writes a zero menu parameter.
    (
        0x1D5904,
        bytes.fromhex("8b75088b462c83f801742385c07541e8b894ecffb9b0010000034e4c"
                      "83ec085150e8c6bcecff83c410ff462ceb"),
        bytes.fromhex("8b75088b8b00faffff894e18c6462c04e8b794ecff526853565247"
                      "68d8ef000050e856a2ecff8d65f85e5b5dc3"),
    ),
    # The handler's old body checks whether this is an Item Shop entry. Render
    # exactly group 8 there, or every other compatible offer in Gacha. This
    # leaf routine uses one verified alignment byte after the old return.
    (
        0x1D5931,
        bytes.fromhex("22e89994ecfff6402c0875178b8300faffff894618c7461c00000000"
                      "c7462c000000008d65f85e5b5dc390"),
        bytes.fromhex("8b8374f4ffff8b00817810535652470f94c0837a0c080f94c138c80f85"
                      "0e65faff8b423c85c0e93e60faff"),
    ),
    (0x17B995, bytes.fromhex("8b423c85c0"), bytes.fromhex("e9979f0500")),
)
_LIBRARY_DIGESTS = {
    False: (
        "c4a85c58129b84d38704132cb60c7d288616cce394f32ceff2ab3e4a869dc367",
        "9e3b8e8ae48c2478cc07f6cff08b49210c8f952eb68acd72dd839f1f60cf8947",
    ),
    True: (
        "c44574b43a0edc4bdbb31747cbf3f8356611f0c26f0dda245abb33fc530f397e",
        "f2ebe8c001b73400a0c5702bf041fd2b4f788b279920a857ce592c3c5cdc8a6e",
    ),
}
_MENU_ARCHIVE = Path("menu/cycmn_data.lzs")
_ORIGINAL_ARCHIVE_SHA = "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b"


def patch_connected_item_shop(data: bytes, *, english: bool = False) -> bytes:
    """Link the connected Shop and filter independently of its Gacha tab."""
    original_sha, expected_sha = _LIBRARY_DIGESTS[english]
    if sha256(data).hexdigest() != original_sha:
        raise ValueError("The Item Shop expects the verified connected results library.")
    image = bytearray(data)
    for offset, original, replacement in _LIBRARY_EDITS:
        end = offset + len(original)
        if len(replacement) != len(original) or image[offset:end] != original:
            raise ValueError(f"Unexpected Item Shop patch site at {offset:#x}.")
        image[offset:end] = replacement
    if sha256(image).hexdigest() != expected_sha:
        raise ValueError("The connected Item Shop library failed verification.")
    return bytes(image)


def _desktop_shop_row(png: bytes, font: Path | None, *, japanese: bool) -> bytes:
    """Two equal touch targets in layout 0x11's existing 1024 x 256 row."""
    from PIL import Image
    from revival_menu_english import _button_png

    with Image.open(io.BytesIO(png)) as source:
        if source.size != (1024, 256) or source.mode != "P" or "transparency" not in source.info:
            raise ValueError("Unexpected Shop menu button geometry.")
        # Preserve the palette, gradient and corner radii. The button occupies
        # x=26..997. Duplicating the end caps leaves a 24 px gap at x=512.
        row = source.copy()
        row.paste(source.crop((96, 0, 97, 256)).resize((832, 256)), (96, 0))
        row.paste(source.crop((928, 0, 1010, 256)), (430, 0))
        row.paste(source.crop((14, 0, 96, 256)), (512, 0))
        output = io.BytesIO()
        row.save(output, format="PNG", bits=8, optimize=True)
    labels = ("コインショップ", "ジェムショップ") if japanese else ("Coin Shop", "Gem Shop")
    result = output.getvalue()
    for center, label in zip((263, 761), labels):
        result = _button_png(result, label, (center - 212, 88, center + 212, 166), font)
    return result


def prepare_item_shop_caption(state: Path, *, english_archive: Path | None = None,
                              revival_apk: Path | None = None, desktop_shop: bool = False) -> Path:
    """Stage a separate button without changing the original menu archive."""
    from revival_menu_english import _button_png, _replace_captions, prepare_menu_image_tools

    state = state.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Use the external state directory for the Item Shop menu.")
    source = state / "data" / "recovered-assets" / _MENU_ARCHIVE
    if revival_apk is not None and not source.exists():
        # A fresh stock-language Offline launch reads the other 741 assets
        # directly from the verified APK. Only this menu needs a new caption.
        from recover_revival_assets import PREFIX, ZIP_PREFIX
        with ZipFile(revival_apk) as apk, apk.open(ZIP_PREFIX + PREFIX + _MENU_ARCHIVE.as_posix()) as menu:
            stock = menu.read(6_643_716 + 1)
    else:
        stock = source.read_bytes()
    if sha256(stock).hexdigest() != _ORIGINAL_ARCHIVE_SHA:
        raise ValueError("The Item Shop expects the verified stock menu archive.")
    prepare_menu_image_tools(state)
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    japanese_font = fonts / "YuGothB.ttc"
    label = "Item Shop"
    font = next((path for path in (fonts / "segoeuib.ttf", Path("/opt/gravure/translation/selawkb.ttf"))
                 if path.is_file()), None)
    mode = "stock"
    japanese = english_archive is None and japanese_font.is_file()
    if japanese:
        label = "アイテムショップ"
        font = japanese_font
    if english_archive is not None:
        source = english_archive.resolve()
        english_root = state / "localization" / "en"
        if not source.is_relative_to(english_root):
            raise ValueError("Use the English menu archive prepared for this state directory.")
        parts = source.relative_to(english_root).parts
        if len(parts) != 3 or not re.fullmatch(r"v[0-9]+", parts[0]) or Path(*parts[1:]) != _MENU_ARCHIVE:
            raise ValueError("Use the English menu archive prepared for this state directory.")
        mode = f"english-{parts[0]}"

    def render_caption(png: bytes, _: Path) -> bytes:
        if desktop_shop:
            return _desktop_shop_row(png, font, japanese=japanese)
        return _button_png(png, label, _SHOP_CAPTION_BOUNDS, font)

    localized = _replace_captions(
        _MENU_ARCHIVE.name, stock if english_archive is None else source.read_bytes(), Path(),
        caption_labels={}, button_labels={}, atlas_renderers={"shop_jembuy.png": render_caption},
    )
    release = "v3" if desktop_shop else "v2"
    output = state / "localization" / "connected-item-shop" / release / mode / _MENU_ARCHIVE
    directory(output.parent)
    write_file(output, localized, preserve=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--english-archive", type=Path)
    parser.add_argument("--revival-apk", type=Path)
    parser.add_argument("--desktop-shop", action="store_true")
    args = parser.parse_args()
    print(prepare_item_shop_caption(args.state_root, english_archive=args.english_archive,
                                    revival_apk=args.revival_apk, desktop_shop=args.desktop_shop))


if __name__ == "__main__":
    main()
