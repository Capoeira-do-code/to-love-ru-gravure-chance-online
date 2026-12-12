"""Stage the Connected client's registration clock, purchase notices and quiet startup."""

from __future__ import annotations

import argparse
from hashlib import file_digest, sha256
from pathlib import Path
import struct
from zipfile import ZipFile

from local_purchase_notices import COMMERCIAL_TRANSACTIONS_PATH, PAYMENT_SERVICES_PATH
from native_item_shop_error import patch_item_shop_errors
from native_startup_draw import (
    CHECK_DIALOG_CONSTRUCTOR, CHECK_DIALOG_SITES, call_instruction, quiet_startup_dialog_instructions,
)
from prepare_local_data import PROJECT, directory, write_file
from revival_pause_text_english import PAUSE_STOCK


LIBRARY_NAME = "libktsys.so"
STOCK_SHA256 = "ebcfbcec91b8c91d3b8e72554acf7506b5938cf088577cb43b83b1b620896132"
PATCHED_SHA256 = "84ab342832d4eb743f61f82a913726f736780f8cb248573cef290cd131929303"
ENGLISH_SHA256 = "594b1e3391e96e33e2db9cd989e9167d7334ee48b55659bcdd0704fdb270c361"
NOTICE_SHA256 = "7f1634fac30ecffe3b7c95f105307c926bacc8fa5cf34bdeeff2ef769dcc0850"
ENGLISH_NOTICE_SHA256 = "9a45d6930d0b9ade40bda6bab37d535457c4d5d083fc08c460d20a3325669a5e"
QUIET_SHA256 = "dfbc93ec50007bdf2656ed41afde1b93c9bb2306808b23f630593cddb2a1b353"
ENGLISH_QUIET_SHA256 = "ef57daf4c88d0c0020eae31b5a42b91632b035e6afd54ec28a8e400e47874a78"
SHOP_ERRORS_SHA256 = "1eae4487e15fdd0ff8ea1118b630cb20507c8cb96d04e09faf4f93a7f942f140"
ENGLISH_SHOP_ERRORS_SHA256 = "a0e78e479ce21007878bb51e8dc8f46978b353148f4b0f779b5248a8a560ffa8"
CATALOG_CACHE_SHA256 = "89851221c91429c2e67f7b5e8e716ed078a365e5baa5ad053063e1ecd989373f"
ENGLISH_CATALOG_CACHE_SHA256 = "73b0401fcef7eb4dad4b0ede137da85dcb8b12f9733e05a52d4c7468e2335d55"
_LIBRARY_SIZE = 1_952_284
_MEMBER = f"lib/x86/{LIBRARY_NAME}"

_RX_HEADER = 0x54
_RX_END = 0x1D1CD0
_RW_START = 0x1D1E80
_HELPER = 0x1D1CE0
_REGISTER_GET_MANAGER = 0xD676A
_GET_MANAGER_PLT = 0x63440
_TIME_SECOND_PLT = 0x66870
_QUIET_DRAW = 0x1D1D18

_NOTICE_ORIGIN = "https://toloveru-darkness-sg.com"
_PURCHASE_NOTICE_URLS = (
    (0x17A194, "http://www.cs.furyu.jp/toloveru-app/legal/", COMMERCIAL_TRANSACTIONS_PATH),
    (0x17A1BF, "http://www.cs.furyu.jp/toloveru-app/settlement/", PAYMENT_SERVICES_PATH),
)


_ENERGY_NOTICE = (
    (0x17D92D, "エネルギー回復完了", "Energy Restored"),
    (0x17D949, "エネルギーが完全に回復したよ", "Your energy is fully restored."),
)


def localize_energy_notice(data: bytes) -> bytes:
    """Replace the two energy notification strings shared by the x86 clients."""
    result = bytearray(data)
    for offset, original, label in _ENERGY_NOTICE:
        expected = original.encode("utf-8") + b"\0"
        replacement = label.encode("ascii") + b"\0"
        end = offset + len(expected)
        if data[offset:end] != expected or len(replacement) > len(expected):
            raise ValueError("The native energy notification strings did not match.")
        result[offset:end] = replacement.ljust(len(expected), b"\0")
    return bytes(result)


def _redirect_purchase_notices(data: bytes) -> bytes:
    """Use the managed TLS host for the existing external-browser buttons."""
    result = bytearray(data)
    for offset, old_url, path in _PURCHASE_NOTICE_URLS:
        expected = old_url.encode("ascii") + b"\0"
        replacement = (_NOTICE_ORIGIN + path).encode("ascii") + b"\0"
        end = offset + len(expected)
        if data[offset:end] != expected or len(replacement) > len(expected):
            raise ValueError("The stock purchase notice URL slots did not match.")
        result[offset:end] = replacement.ljust(len(expected), b"\0")
    return bytes(result)


def _quiet_startup_dialog(data: bytes) -> bytes:
    """Keep automatic catalog checks in the background."""
    helper = quiet_startup_dialog_instructions(_QUIET_DRAW)
    end = _QUIET_DRAW + len(helper)
    executable_size, memory_size = struct.unpack_from("<II", data, _RX_HEADER + 16)
    if not (_RX_END <= executable_size == memory_size <= _QUIET_DRAW < end <= _RW_START) or any(data[_QUIET_DRAW:end]):
        raise ValueError("No verified executable padding for the quiet startup draw.")
    result = bytearray(data)
    struct.pack_into("<II", result, _RX_HEADER + 16, end, end)
    for site in CHECK_DIALOG_SITES:
        if data[site:site + 5] != call_instruction(site, CHECK_DIALOG_CONSTRUCTOR):
            raise ValueError("The startup update dialog constructor site differs.")
        result[site:site + 5] = call_instruction(site, _QUIET_DRAW)
    result[_QUIET_DRAW:end] = helper
    return bytes(result)


def patch_connected_registration_date(data: bytes) -> bytes:
    """Seed the temporary login date on the successful native registration path."""
    if len(data) != _LIBRARY_SIZE or sha256(data).hexdigest() != STOCK_SHA256:
        raise ValueError("Expected the verified original 1.11.2 x86 libktsys.so.")
    if (
        struct.unpack_from("<8I", data, _RX_HEADER) != (1, 0, 0, 0, _RX_END, _RX_END, 5, 4096)
        or struct.unpack_from("<II", data, _RX_HEADER + 32) != (1, _RW_START)
        or any(data[_RX_END:_RW_START])
    ):
        raise ValueError("Unexpected executable segment or registration helper placement.")

    site = _REGISTER_GET_MANAGER
    # MemberCreate error jumps past the getter. Success still sets the original
    # registered flag and preserves the response code and completion callback.
    expected = (
        bytes.fromhex("7513") + call_instruction(site, _GET_MANAGER_PLT)
        + bytes.fromhex("c6801c010000010fb786b0000000")
    )
    if data[site - 2:site - 2 + len(expected)] != expected:
        raise ValueError("The native registration success branch did not match.")

    # Preserve the getter's return value. Entry ESP has the outer return address
    # on it, so reserve twelve bytes to align both nested calls to 16 bytes.
    # Populate the same TemporarySaveData qword and in the same order as Login,
    # only if no previous login or registration anchor is present.
    helper = (
        bytes.fromhex("83ec0c")
        + call_instruction(_HELPER + 3, _GET_MANAGER_PLT)
        + bytes.fromhex("8904248b88000d00000b88040d00007514")
        + call_instruction(_HELPER + 25, _TIME_SECOND_PLT)
        + bytes.fromhex("8b0c248991040d00008981000d00008b042483c40cc3")
    )
    end = _HELPER + len(helper)
    if not _RX_END <= _HELPER < end <= _RW_START:
        raise ValueError("The registration helper would overlap existing ELF data.")
    result = bytearray(data)
    struct.pack_into("<II", result, _RX_HEADER + 16, end, end)
    result[site:site + 5] = call_instruction(site, _HELPER)
    result[_HELPER:end] = helper
    if sha256(result).hexdigest() != PATCHED_SHA256:
        raise ValueError("The registration-date library did not match its expected result.")
    return bytes(result)


def _serialize_empty_masters(data: bytes) -> bytes:
    """Keep the native binary hash and count when the server closes the shop."""
    # MasterDataArrayBase::exportDataArrayToBinaryData normally returns no
    # bytes for zero rows. The next boot rejects that truncated record and
    # discards *every* table's revision. Masters 19 and 20 can both be empty.
    # Route zero rows to the existing writer, which emits its normal hash
    # and zero count, then skips the row loop. The null-array check for
    # nonempty input and all native read/repair checks remain unchanged.
    if data[0xAC019:0xAC02D] != bytes.fromhex("837f20000f84bb000000837f28000f84b1000000"):
        raise ValueError("The native catalog serialization guards did not match.")
    return data[:0xAC01F] + struct.pack("<i", 0xAC02D - 0xAC023) + data[0xAC023:]


def prepare_connected_registration_date(state_root: Path, stock_apk: Path, *, english: bool = False) -> Path:
    state = state_root.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("The registration-date library needs an external state directory.")
    with stock_apk.open("rb") as source:
        if source.seek(0, 2) != PAUSE_STOCK.apk_size:
            raise ValueError("Expected the verified original 1.11.2 APK.")
        source.seek(0)
        if file_digest(source, "sha256").hexdigest() != PAUSE_STOCK.apk_sha256:
            raise ValueError("Expected the verified original 1.11.2 APK.")
        with ZipFile(source) as archive:
            member = archive.getinfo(_MEMBER)
            if member.file_size != _LIBRARY_SIZE:
                raise ValueError("The original x86 registration library has an unexpected size.")
            result = patch_connected_registration_date(archive.read(member))

    if english:
        result = localize_energy_notice(result)
        if sha256(result).hexdigest() != ENGLISH_SHA256:
            raise ValueError("The English Connected library did not match its expected result.")
    result = _redirect_purchase_notices(result)
    if sha256(result).hexdigest() != (ENGLISH_NOTICE_SHA256 if english else NOTICE_SHA256):
        raise ValueError("The Connected purchase notice library did not match its expected result.")
    result = _quiet_startup_dialog(result)
    if sha256(result).hexdigest() != (ENGLISH_QUIET_SHA256 if english else QUIET_SHA256):
        raise ValueError("The Connected quiet startup library did not match its expected result.")
    result = patch_item_shop_errors(result, english=english)
    if sha256(result).hexdigest() != (ENGLISH_SHOP_ERRORS_SHA256 if english else SHOP_ERRORS_SHA256):
        raise ValueError("The Connected Item Shop notice library did not match its expected result.")
    result = _serialize_empty_masters(result)
    if sha256(result).hexdigest() != (ENGLISH_CATALOG_CACHE_SHA256 if english else CATALOG_CACHE_SHA256):
        raise ValueError("The Connected catalog cache library did not match its expected result.")
    version = "v14" if english else "v13"
    root = directory(state / "localization" / "connected-registration-date" / version)
    write_file(root / LIBRARY_NAME, result, preserve=True)
    return root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--stock-apk", type=Path, required=True)
    parser.add_argument("--english", action="store_true")
    options = parser.parse_args()
    print(prepare_connected_registration_date(options.state_root, options.stock_apk, english=options.english))


if __name__ == "__main__":
    main()
