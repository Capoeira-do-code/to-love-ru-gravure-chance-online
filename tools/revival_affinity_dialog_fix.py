"""Skip empty Hangout reward notices in the pinned x86 game libraries."""

from hashlib import sha256
import struct


_LIBRARY_SIZE = 4_408_564
_RX_HEADER = 0x54
_RX_SIZES = 0x64
_RW_HEADER = 0x74
_RW_OFFSET = 0x418AC0
_RW_ADDRESS = 0x419AC0
_PAGE_SIZE = 0x1000
_ENTRY = 0x418650
_SITE = 0x161308
_ORIGINAL_MOVS = bytes.fromhex("8b7d088b4f48")

# Inputs are the prepared Connected and Offline libraries selected by the launcher.
# Each value pins the original executable segment end and the resulting library.
_BUILDS = {
    # Connected English v2
    "500d2516ed70f99f386a5fce7ab77a620128b4b7815c6ab7b5ca1c40d5e91f0f": (
        0x4182B4, "be6e58b496c13420f4e6124c3b87298a1725590ce52e00aa92253d8612c15fb9",
    ),
    # Connected Japanese v1
    "704482054e60e726123af7828d9f0762281e97de4283667077412b6ef3fd553e": (
        0x4182B4, "41827a44292c7298b751cf1770a7e5a30581a512310cd5e72d7fb7a879507d4d",
    ),
    # Offline English v10
    "8554591d323732f62f7b933ec900d4141966a84dd1bb5ee19d08d563f481d210": (
        0x418645, "169554ffbb21189737d7cbbadd275ed1be24745c40ff47d17501bf26a158ae72",
    ),
    # Offline Japanese v8
    "a7c148bfdb10bd7fa9b0898fe7fbb77433c2213e8ea647897b52ce1134349c24": (
        0x4182B4, "80624cfe392e4efcd66670cb4a48a3d8adb5e9c3645406c3eea46ac6f56ee851",
    ),
}

_SHIM = bytes.fromhex(
    # Compare the reward vector's end and begin. Save EAX and flags before testing.
    "9c508b4424343b442430740d"
    # Nonempty. Restore EAX and flags, replay the displaced MOVs, and resume.
    "589d8b7d088b4f48e9a58cd4ff"
    # Empty. Delete backing vector storage if allocated, following 0x161448.
    "589d8b44242885c0740c83ec0c50e8740cc8ff83c410"
    # Release the constructed document string using the original COW rules.
    # Compare the shared empty representation and choose atomic or local decrement.
    "8b4c24388d41f43b83ecf1ffff743383bbe8f1ffff00740c"
    "bafffffffff00fc151fceb098b51fc8d7aff8979fc85d27f11"
    # Destroy the last allocated reference with the original allocator argument.
    "83ec088d4c24485150e8f248eaff83c410"
    # Restore the dialog pointer and owner's register for the stock close path.
    "8b7d088b8f885b0000e9748ad4ff"
)


def patch_affinity_reward_dialog(data: bytes) -> bytes:
    """Keep genuine rewards and omit only the post-gift notice with no reward rows."""
    build = _BUILDS.get(sha256(data).hexdigest())
    if len(data) != _LIBRARY_SIZE or build is None:
        raise ValueError("Expected a verified x86 Connected or Offline gameplay library.")
    rx_end, expected_sha256 = build
    end = _ENTRY + len(_SHIM)
    if (
        struct.unpack_from("<8I", data, _RX_HEADER) != (1, 0, 0, 0, rx_end, rx_end, 5, _PAGE_SIZE)
        or struct.unpack_from("<III", data, _RW_HEADER) != (1, _RW_OFFSET, _RW_ADDRESS)
        or not rx_end <= _ENTRY < end <= _RW_OFFSET
        or (rx_end - 1) // _PAGE_SIZE != (end - 1) // _PAGE_SIZE
        or any(data[rx_end:end])
        or data[_SITE:_SITE + len(_ORIGINAL_MOVS)] != _ORIGINAL_MOVS
    ):
        raise ValueError("Unexpected x86 affinity reward dialog patch placement.")

    result = bytearray(data)
    jump = b"\xe9" + struct.pack("<i", _ENTRY - (_SITE + 5)) + b"\x90"
    result[_SITE:_SITE + len(_ORIGINAL_MOVS)] = jump
    result[_ENTRY:end] = _SHIM
    struct.pack_into("<II", result, _RX_SIZES, end, end)
    if sha256(result).hexdigest() != expected_sha256:
        raise ValueError("The affinity reward dialog library did not match its verified build.")
    return bytes(result)
