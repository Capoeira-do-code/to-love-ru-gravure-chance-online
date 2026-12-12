"""Avoid the Android OpenSL stall in the optional Connected combo shout."""

from hashlib import sha256


_STOCK_V5 = "76062157847377c14feba63081f90101e0b99c8370768cd243586b935299956a"
_ENGLISH_V5 = "0b21dd571375915bf6a2cc73794197f223a66e7b1c771f7339872bc7a4bc86ff"
_CALL_OFFSET = 0x215186
_EXPECTED_CALL = bytes.fromhex("e8 55 15 e9 ff")
_EXPECTED_CLEANUP = bytes.fromhex("83 c4 10 8d b7 2c 02 00 00")


def patch_connected_combo_voice(data: bytes) -> bytes:
    """Bypass only the failing combo voice call on a verified Connected v5 library."""
    if sha256(data).hexdigest() not in (_STOCK_V5, _ENGLISH_V5):
        raise ValueError("The combo voice fix requires a verified Connected v5 x86 library.")
    end = _CALL_OFFSET + len(_EXPECTED_CALL)
    if data[_CALL_OFFSET:end] != _EXPECTED_CALL or data[end:end + len(_EXPECTED_CLEANUP)] != _EXPECTED_CLEANUP:
        raise ValueError("The expected call and caller stack cleanup are missing.")
    # The call returns void. Its arguments still get removed by the original caller.
    return data[:_CALL_OFFSET] + b"\x90" * len(_EXPECTED_CALL) + data[end:]
