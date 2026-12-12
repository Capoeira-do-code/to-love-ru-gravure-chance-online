"""Add a slow camera drift to the leader photo in the existing Home screen."""

from __future__ import annotations

from hashlib import sha256
from struct import pack_into, unpack_from


_HOME_EXEC = 0x1A3200
_HOME_EXEC_SIZE = 0xECB
_HOME_EXEC_SHA256 = "091479edf592913e12f3c546550880ae672bd3233c8350d42e726d8407794d45"
_HOME_GL_CALL = 0x1A322D
_CREATE_CARD = 0x19F5B0
_CREATE_CARD_SIZE = 0x299
_CREATE_CARD_SHA256 = "a2121c54c35b7573ec094f3a052fd3ed4ca5e8c4309d265745e08a06925d49c9"
_PHOTO_ALLOCATION = 0x19F6DE
_PHOTO_OVERRIDE_CALL = 0x19F715
_PHOTO_INIT = 0x418851
_RX_HEADER = 0x54
_INSERT_AT = 0x418740
_DRIFT_END = 0x418870
_OLD_RX_END = (0x4186CF, 0x418701)
_RX_GAP_END = 0x418AC0

# Home passes its task in ESI and the shared ELF GOT in EBX. Preserve both and
# the three photo sprite slots at Home+0x8c..0x94. On return the original
# OpenGL getter still runs with its original return address and stack.
_DRIFT = bytes.fromhex(
    # clock_gettime(CLOCK_MONOTONIC, &time); bypass motion if it fails.
    "83ec2cc70424010000008d44240889442404e8a92bc9ff85c00f85ea000000"
    # Wrap elapsed seconds every twelve seconds and convert to radians.
    "8b44240831d2b90c000000f7f189542408c704245f708930c7442404920a063f"
    "db44240cd80c24da442408d84c2404"
    # A centered 96% crop with horizontal drift of 1.4% and vertical drift
    # of 1.2%. The four-float vector on the stack is [scale, scale, x, y].
    "c704240ad7a33cc74424044260653cc7442408a69b443cd9c0d9ffd84c2404"
    "d80424d95c2418d9fed84c2408d80424d95c241cc74424108fc2753fc744"
    "24148fc2753f"
    # Check that the actual photo sprite is set up for the simple draw path.
    # The fallback sprite uses the stock allocation and skips the snapshot.
    "b98c0000008b040e85c0746180b85402000001755883b85002000000754f"
    "83b824020000007446f680fb01000010743d"
    # Snapshot the stock UV rectangle [width, height, x, y] after setup
    # and keep the original atlas origin and extent as the motion baseline.
    "83b88003000000750e0f1080400200000f1180800300000f108080030000"
    "0f28c80f16c9"
    "0f594c2410660f73d808660f73f8080f58c10f118040020000"
    # Iterate the three Home slots and tail-call the original getter.
    "83c10481f998000000728d83c42ce95f0ac8ff"
    # Clear the UV snapshot width before the original OverrideTex runs.
    "8b442404c7808003000000000000e9fc5ec8ff"
)


def patch_home_motion(data: bytes) -> bytes:
    """Apply the original photo motion to a supported managed x86 library."""
    if len(data) != 4_408_564:
        raise ValueError("The Android gameplay library has an unexpected length.")
    header = unpack_from("<8I", data, _RX_HEADER)
    home_exec = data[_HOME_EXEC:_HOME_EXEC + _HOME_EXEC_SIZE]
    create_card = data[_CREATE_CARD:_CREATE_CARD + _CREATE_CARD_SIZE]
    if (
        header[:4] != (1, 0, 0, 0)
        or header[4] != header[5]
        or header[4] not in _OLD_RX_END
        or header[6:] != (5, 0x1000)
        or sha256(home_exec).hexdigest() != _HOME_EXEC_SHA256
        or sha256(create_card).hexdigest() != _CREATE_CARD_SHA256
    ):
        raise ValueError("The Home task does not match the verified Android gameplay libraries.")

    end = _INSERT_AT + len(_DRIFT)
    next_segment = unpack_from("<2I", data, _RX_HEADER + 0x20)
    if next_segment != (1, _RX_GAP_END) or end > _DRIFT_END or any(data[header[4]:_DRIFT_END]):
        raise ValueError("The verified Home animation range is already in use.")

    library = bytearray(data)
    library[_INSERT_AT:end] = _DRIFT
    pack_into("<II", library, _RX_HEADER + 0x10, _DRIFT_END, _DRIFT_END)
    pack_into("<I", library, _PHOTO_ALLOCATION, 0x390)
    pack_into("<i", library, _PHOTO_OVERRIDE_CALL + 1, _PHOTO_INIT - (_PHOTO_OVERRIDE_CALL + 5))
    displacement = _INSERT_AT - (_HOME_GL_CALL + 5)
    pack_into("<Bi", library, _HOME_GL_CALL, 0xE8, displacement)
    return bytes(library)
