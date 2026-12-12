"""Translate the mission reward confirmation in the Connected English client."""

from hashlib import sha256
import struct

from revival_pause_text_english import PAUSE_LIBRARY_SIZE, _GOT_BASE, _verify_rodata


_INPUT_SHA256 = "44ac6435b8168b9b76e9df5b661a5ac8ccca137c7247fce80bccb18d93f77c7f"
_OUTPUT_SHA256 = "0b21dd571375915bf6a2cc73794197f223a66e7b1c771f7339872bc7a4bc86ff"

# All five private literals have exactly one text reference in the pinned binary.
_PREFIX, _AFTER_TITLE, _SEPARATOR, _AFTER_ITEMS, _SUFFIX = (
    0x2CFBB1, 0x2CFBC4, 0x2CFBE2, 0x2CFBEA, 0x2CFBF2,
)
_SHARED_BRACKET = 0x2CE081
_LITERALS = (
    (_PREFIX, "e3839fe38383e382b7e383a7e383b3e3808c", b"Completed "),
    (_AFTER_TITLE, "e3808d0ae382afe383aae382a2e5a0b1e985ace381a8e38197e381a60a", b".\n"),
    (_SEPARATOR, "e380910ae38090", b"]\n["),
    (_AFTER_ITEMS, "e38091e382920a", b"]\n"),
    (_SUFFIX, "e382aee38395e38388e381abe98081e3828ae381bee38197e3819f", b"Sent to Gifts."),
)

# Each append uses an 8-bit immediate byte count. Item names and quantities
# are still formatted by CGameData::GetGiftName and appended with their actual length.
# Point the mission's opening bracket to its own separator. The shared glyph
# remains available to the four other original callers.
_APPENDS = (
    (0x19DAD5, _PREFIX, 0x19DADB, 18, _PREFIX, 10),
    (0x19DB15, _AFTER_TITLE, 0x19DB1B, 29, _AFTER_TITLE, 2),
    (0x19DB2A, _SHARED_BRACKET, 0x19DB30, 3, _SEPARATOR + 2, 1),
    (0x19DBC9, _SEPARATOR, 0x19DBE7, 7, _SEPARATOR, 3),
    (0x19DB4D, _AFTER_ITEMS, 0x19DB53, 7, _AFTER_ITEMS, 2),
    (0x19DB66, _SUFFIX, 0x19DB6C, 27, _SUFFIX, 14),
)


def patch_mission_claim_english(data: bytes) -> bytes:
    """Keep the original reward renderer and replace its English confirmation text."""
    if len(data) != PAUSE_LIBRARY_SIZE or sha256(data).hexdigest() != _INPUT_SHA256:
        raise ValueError("Expected the verified Connected English v4 result library.")
    _verify_rodata(data)
    output = bytearray(data)
    for address, old_hex, new in _LITERALS:
        original = bytes.fromhex(old_hex)
        end = address + len(original)
        if len(new) > len(original) or data[address:end + 1] != original + b"\0":
            raise ValueError(f"The mission reward text differs at {address:#x}.")
        output[address:end] = new.ljust(len(original), b"\0")
    for reference, source, count, old_length, destination, new_length in _APPENDS:
        expected = (0x8D, 0x83, source - _GOT_BASE)
        if (
            struct.unpack_from("<BBi", data, reference) != expected
            or data[count:count + 2] != bytes((0x6A, old_length))
            or b"\0" in output[destination:destination + new_length]
        ):
            raise ValueError(f"The mission reward append differs at {reference:#x}.")
        struct.pack_into("<i", output, reference + 2, destination - _GOT_BASE)
        output[count + 1] = new_length
    if sha256(output).hexdigest() != _OUTPUT_SHA256:
        raise ValueError("The translated mission reward library failed verification.")
    return bytes(output)

