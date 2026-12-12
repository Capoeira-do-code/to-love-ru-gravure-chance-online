"""Hide weekly and training quests from the Offline Events tab and its notice."""

from __future__ import annotations

from hashlib import sha256


_VERIFIED_LIBRARIES = {
    # Offline gameplay v13, stock and English.
    "27f8ac008f56da74b1b554392180bc8a7fc277005c8de518824bb6cbc56bccd4":
        "9c058423dc76de28ed48cf83285ed829d5cf2c551e90c6bfd9893fabe0236b0b",
    "83183e0aaecd606b248dab42890b4eefd3d3ecfcd47b5dd481f3eee4baa919b2":
        "387520a8d1d19a3f094e2f6896170819c0786f0b6a44bc6bd77851a4c7616219",
    # Live Home v3, stock and English.
    "cd943b4fdec24720a379acbfbf5c6c103d9809bbce28d835fd8baa6f37d7b385":
        "78b5e2c71d588a93b1908af9f7cefa9d00f81115e3230112ddc8392331d2db0b",
    "6f428424dfd0f5c2b2215a68a3f28d1eea3a1c894dff904d5bcd242d207183a2":
        "501f07fb3553a69fd7a818cf4055a00c2a1820e72a7c36c0ef8ee5d20de7cfac",
    # Live Home v4, stock and English.
    "80b92bc772855eaa51435d41827f45ee837d1947965b465bebd5819ccb0cdbd2":
        "c0c5fe57ce90ef79306dfdcaee78c55b61f6c777b97c01b6910154355c98d8ce",
    "d38cc5db4f9142cdf1509640b0cf43921745a471f22462d75b545845fa95e891":
        "80dac2a071313e721630ce7f2288b2df4fba9ff51225894dce1b41a68f3f6548",
}

_DISPLAY_EDITS = (
    (
        0x1C2372,
        bytes.fromhex("83f904741983f9057524"),
        # CreateEventAreaList keeps the category 5 panel path at 0x1C237C.
        # Any other category advances to the next saved quest area at 0x1C23D8.
        bytes.fromhex("83f90575619090909090"),
    ),
    (
        0x1F1266,
        bytes.fromhex(
            "31f631ff895c24089090e84b82eaff39b824040000b90000000076098b802c040000"
            "8b0cb88b412489fb85c0741b8b492c31d2909090909090908b3c91837f100183d600"
            "4239c272f189df478b5c2408e80582eaff3bb82404000072adeb02"
        ),
        # GetQuestNewCount supplies the footer notice. Keep the manager at
        # [esp+8], the current area at [esp+4], and the stock PIC base in EBX.
        bytes.fromhex(
            "8944240831ff31f68b4424088b802c0400008b0cb885c97436894c2404"
            # CMasterData::FindArea(area_id): skip category 6 when found.
            "8b4108890424e83220ebff85c0740683781406741d"
            # Count a stage only if its unsigned state is zero, as before.
            "8b4c24048b51248b492c85d2740f8b018378100183d60083c1044a75f1"
            # Continue to the next area or return through the stock epilogue.
            "478b4424083bb82404000072aceb0390"
        ),
    ),
)


def patch_offline_events(data: bytes) -> bytes:
    """Keep the original quest records and hide training in the display paths."""
    expected = _VERIFIED_LIBRARIES.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("The Offline Events library does not match a verified x86 version.")
    filtered = bytearray(data)
    for offset, original, replacement in _DISPLAY_EDITS:
        end = offset + len(original)
        if len(replacement) != len(original) or data[offset:end] != original:
            raise ValueError(f"The Offline Events instructions differ at {offset:#x}.")
        filtered[offset:end] = replacement
    if sha256(filtered).hexdigest() != expected:
        raise ValueError("The Offline Events library failed SHA-256 verification.")
    return bytes(filtered)
