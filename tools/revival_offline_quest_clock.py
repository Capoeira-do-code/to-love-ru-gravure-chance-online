"""Hide the signed Offline fixture's dummy quest and helper countdowns."""

from hashlib import sha256
import struct


OFFLINE_QUEST_CLOCK_SHA256 = "e3445ff4deb5fb5db004a92ddec5976208413a366d9ae52c9c9b83653e09b1c5"
_INPUT_SHA256 = "816037a4ac89dd60c7fa0e169eefbbe3e6b6e8e3d429ed06161cd8c28f3045fa"
_LIBRARY_SIZE = 4_408_564
_RX_SIZE_FIELDS = 0x64
_RX_END = 0x4185D3
_RW_OFFSET = 0x418AC0

_TIMER_SITES = (
    # CYQuestPanel::UpdateValue only. The original decimal wire decoder has
    # reduced the fixed ISO expiry to 2099. Return false for this qword.
    # Otherwise tail-call the original GetDateTimeString with the same args.
    (
        0x1BEF36,
        bytes.fromhex("e8550beeff"),
        bytes.fromhex("e8a5962500"),
        0x4185E0,
        bytes.fromhex("817c240c33080000750a837c241000750331c0c3e99774c8ff"),
    ),
    # CYQuestSptPanel::UpdateValue only. An Offline Helper's ISO usable time
    # decodes to 2000. Branch to the existing hidden label path for this qword.
    # Restore the original flag comparison for all other usable times.
    (
        0x1C0175,
        bytes.fromhex("80be3401000000"),
        bytes.fromhex("e9a68425009090"),
        0x418620,
        bytes.fromhex("81be38010000d0070000750d83be3c010000000f84ae7bdaff"
                      "80be3401000000e9377bdaff"),
    ),
)


def patch_offline_quest_clock(data: bytes) -> bytes:
    """Patch the display-only timers of the pinned English Offline v9 client."""
    if len(data) != _LIBRARY_SIZE or sha256(data).hexdigest() != _INPUT_SHA256:
        raise ValueError("Expected the verified English Offline v9 gameplay library.")
    if (
        struct.unpack_from("<II", data, _RX_SIZE_FIELDS) != (_RX_END, _RX_END)
        or any(data[_RX_END:_RW_OFFSET])
    ):
        raise ValueError("Unexpected Offline quest timer patch placement.")

    end = max(entry + len(code) for _, _, _, entry, code in _TIMER_SITES)
    result = bytearray(data)
    for site, expected, replacement, entry, code in _TIMER_SITES:
        if data[site:site + len(expected)] != expected:
            raise ValueError("Unexpected Offline quest timer instruction.")
        result[site:site + len(expected)] = replacement
        result[entry:entry + len(code)] = code
    struct.pack_into("<II", result, _RX_SIZE_FIELDS, end, end)
    if sha256(result).hexdigest() != OFFLINE_QUEST_CLOCK_SHA256:
        raise ValueError("The Offline quest timer library did not match its expected result.")
    return bytes(result)
