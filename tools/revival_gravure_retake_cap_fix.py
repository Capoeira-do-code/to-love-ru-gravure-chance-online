"""Preserve owned card growth in the native Gravure Retake preview."""

from __future__ import annotations

from struct import pack_into, unpack_from


_ELF_X86_SHARED = bytes.fromhex("7f454c460101010000000000000000000300030001000000")
_EXECUTABLE_LOADS = frozenset(
    (1, 0, 0, 0, size, size, 5, 0x1000)
    for size in (0x4182B4, 0x418870, 0x418970)
)
_CALC_CARD_FROM_USER = 0x9FAA0
_CALL_SITES = (
    (0x18B39D, bytes.fromhex("6a01ff75105750e8fe46f1ff")),  # Photo Result
    (0x1905A9, bytes.fromhex("6a015789cf5750e8f2f4f0ff")),  # Scene Setup after changing an item
)
_PREVIEW_SHIM_OFFSET = 0x2CA510  # Padding between .text and .rodata in the executable load.
_PREVIEW_SHIM = bytes.fromhex(
    "8b4d08"          # mov ecx, [ebp+8]           CYTaskGravure from the caller frame
    "80b98409000000"  # cmp byte [ecx+0x984], 0   New Photo is zero, Retake is one
    "0f94442410"      # sete byte [esp+0x10]      reinitialize from costume only for New Photo
    "e900000000"      # jmp CalcCardDataFromUser   shared photo, bonus, and cap calculation
)


def patch_gravure_retake_cap(data: bytes) -> bytes:
    """Use the selected card snapshots for Retake while recalculating the photo."""
    shim_end = _PREVIEW_SHIM_OFFSET + len(_PREVIEW_SHIM)
    if (
        len(data) < shim_end or not data.startswith(_ELF_X86_SHARED)
        or unpack_from("<8I", data, 0x54) not in _EXECUTABLE_LOADS
        or data[_PREVIEW_SHIM_OFFSET:shim_end] != bytes(len(_PREVIEW_SHIM))
    ):
        raise ValueError("The x86 Gravure Retake executable layout differs.")
    for location, expected in _CALL_SITES:
        end = location + 5
        if data[end - len(expected):end] != expected:
            raise ValueError(f"The x86 Gravure Retake calculation differs at {location:#x}.")

    library = bytearray(data)
    library[_PREVIEW_SHIM_OFFSET:shim_end] = _PREVIEW_SHIM
    pack_into("<i", library, shim_end - 4, _CALC_CARD_FROM_USER - shim_end)
    for location, _ in _CALL_SITES:
        pack_into("<i", library, location + 1, _PREVIEW_SHIM_OFFSET - location - 5)
    return bytes(library)
