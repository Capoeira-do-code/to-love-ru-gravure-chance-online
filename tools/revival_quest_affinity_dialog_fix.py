"""Suppress empty quest-result affinity reward notices in the pinned Connected x86 libraries."""

from hashlib import sha256
import struct


_LIBRARY_SIZE = 4_408_564
_RX_HEADER = 0x54
_RX_SIZES = 0x64
_V3_RX_END = 0x4186CF
_RW_HEADER = 0x74
_RW_OFFSET = 0x418AC0
_RW_ADDRESS = 0x419AC0
_PAGE_SIZE = 0x1000

_SITE = 0x1CBFE7
_ENTRY = 0x4186D0
_VECTOR_COMPARE = bytes.fromhex("8b54241c3b5424180f85c0010000")
_DIALOG_CLOSE = bytes.fromhex("85c974168b0183ec0c51ff500483c410c7878402000000000000ff874c020000")
_COMMON_CLEANUP = bytes.fromhex("8b44241885c0740c83ec0c50e8d3d1ecff83c410")
_NONEMPTY = 0x1CC1AD
_CLEANUP = 0x1CC10C

_BUILD_HASHES = {
    # Connected Japanese v3 to v4.
    "41827a44292c7298b751cf1770a7e5a30581a512310cd5e72d7fb7a879507d4d":
        "76062157847377c14feba63081f90101e0b99c8370768cd243586b935299956a",
    # Connected English v3 to v4.
    "be6e58b496c13420f4e6124c3b87298a1725590ce52e00aa92253d8612c15fb9":
        "44ac6435b8168b9b76e9df5b661a5ac8ccca137c7247fce80bccb18d93f77c7f",
}


def _branch(opcode: bytes, pc: int, destination: int) -> bytes:
    return opcode + struct.pack("<i", destination - pc - len(opcode) - 4)


def patch_quest_affinity_reward_dialog(data: bytes) -> bytes:
    """Retain real quest rewards and skip notices whose parsed reward vector is empty."""
    expected = _BUILD_HASHES.get(sha256(data).hexdigest())
    if len(data) != _LIBRARY_SIZE or expected is None:
        raise ValueError("Expected a verified Connected v3 x86 result library.")

    # Preserve the original compare and jump to the stock formatting path when
    # the reward vector is nonempty. A JMP to this shim leaves the flags intact.
    shim = _branch(b"\x0f\x85", _ENTRY, _NONEMPTY)
    # For an empty vector, delete the unshown dialog and advance the character as
    # the stock close path does at 0x1CBD71. Resume before vector/string cleanup.
    shim += bytes.fromhex("8b8f84020000") + _DIALOG_CLOSE
    shim += _branch(b"\xe9", _ENTRY + len(shim), _CLEANUP)
    end = _ENTRY + len(shim)
    if (
        struct.unpack_from("<8I", data, _RX_HEADER)
        != (1, 0, 0, 0, _V3_RX_END, _V3_RX_END, 5, _PAGE_SIZE)
        or struct.unpack_from("<III", data, _RW_HEADER) != (1, _RW_OFFSET, _RW_ADDRESS)
        or not _V3_RX_END <= _ENTRY < end <= _RW_OFFSET
        or (_V3_RX_END - 1) // _PAGE_SIZE != (end - 1) // _PAGE_SIZE
        or any(data[_V3_RX_END:end])
        or data[_SITE - 8:_SITE + 6] != _VECTOR_COMPARE
        or data[0x1CBD71:0x1CBD71 + len(_DIALOG_CLOSE)] != _DIALOG_CLOSE
        or data[_CLEANUP:_CLEANUP + len(_COMMON_CLEANUP)] != _COMMON_CLEANUP
    ):
        raise ValueError("Unexpected x86 quest affinity reward dialog patch placement.")

    result = bytearray(data)
    result[_SITE:_SITE + 6] = _branch(b"\xe9", _SITE, _ENTRY) + b"\x90"
    result[_ENTRY:end] = shim
    struct.pack_into("<II", result, _RX_SIZES, end, end)
    if sha256(result).hexdigest() != expected:
        raise ValueError("The quest affinity reward dialog library did not match its verified build.")
    return bytes(result)
