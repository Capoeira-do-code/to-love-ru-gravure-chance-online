"""Prepare the private local quest preview reader for the Offline x86 client."""

from hashlib import sha256
import struct


OFFLINE_QUEST_PREVIEW_SHA256 = "816037a4ac89dd60c7fa0e169eefbbe3e6b6e8e3d429ed06161cd8c28f3045fa"
_INPUT_SHA256 = "1c18a8cf3fa25198819e6b411c09fa15bee03ee93a34d63fb62274a1a2a8b5e2"
_LIBRARY_SIZE = 4_408_564

# CYQuestPanel passes a newly constructed CYWebImage and its banner URL.
# The replacement keeps the native decoder and destructor on the same ABI.
_SITE = 0x1BEA10
_STOCK_CALL = bytes.fromhex("e88b29eeff")
_ENTRY = 0x4182C0
_RX_SIZE_FIELDS = 0x64
_RX_END = 0x4182B4
_RW_OFFSET = 0x418AC0
_LITERALS = (
    (0x418580, b"/data/data/jp.furyu.tologra/dl/res/assets/quest-previews-v1/%s\0"),
    (0x4185C8, b".png\0"),
    (0x4185D0, b"rb\0"),
)

# Position-independent i386 cdecl: validate the exact quest basename, read
# one bounded 1024x256 RGBA PNG, and transfer ownership to CYWebImage.
# Missing files keep the original placeholder and make no HTTP request.
_READER = bytes.fromhex(
    "5589e553575683e4f081eca00000008b7d088b750c85ff0f843802000085f60f843002000083bf4405000000"
    "0f85230200008934248d83f307eaff89442404c744240815000000e8742ec8ff85c00f85010200000fb64615"
    "83e83183f8050f87f1010000807e165f0f85e70100008d4e178d561a0fb60183e83083f8090f87d201000041"
    "39d172ec8914248d836c8efeff89442404c744240805000000e81e2ec8ff85c00f85ab0100008d4424208904"
    "24c7442404800000008d83248efeff894424088d460f8944240ce8e158c8ff3d800000000f837b0100008d44"
    "24208904248d83748efeff89442404e8c01dc8ff85c00f845d01000089442410890424c744240400000000c7"
    "44240802000000e8ac1dc8ff85c00f852d0100008b442410890424e8b81dc8ff83f8210f82180100003d0000"
    "01000f870d010000894424148b442410890424c744240400000000c744240800000000e8641dc8ff85c00f85"
    "e50000008b442414890424e83013c8ff85c00f84d100000089442418890424c7442404010000008b44241489"
    "4424088b4424108944240ce8541dc8ff8944241c8b442410890424e8241dc8ff8b44241c3b4424140f858100"
    "00008b442418813889504e4775758178040d0a1a0a756c8178080000000d756381780c49484452755a817810"
    "00000400755181781400000100754881781808060000753f80781c0075398d874004000089042489742404c7"
    "4424081f000000e8f410c8ff8b4424188987440500008b44241489874805000066c7874c0500000101eb1a8b"
    "442418890424e8890fc8ffeb0c8b442410890424e87b1cc8ff8d65f45e5f5b5dc3"
)


def patch_offline_quest_preview(data: bytes) -> bytes:
    """Add the preview reader to the pinned English Offline gameplay library."""
    if len(data) != _LIBRARY_SIZE or sha256(data).hexdigest() != _INPUT_SHA256:
        raise ValueError("Expected the verified English Offline v8 gameplay library.")
    if (
        data[_SITE:_SITE + len(_STOCK_CALL)] != _STOCK_CALL
        or struct.unpack_from("<II", data, _RX_SIZE_FIELDS) != (_RX_END, _RX_END)
        or any(data[_RX_END:_RW_OFFSET])
    ):
        raise ValueError("Unexpected Offline preview reader placement.")
    end = max(offset + len(literal) for offset, literal in _LITERALS)
    if _ENTRY + len(_READER) > _LITERALS[0][0] or end > _RW_OFFSET:
        raise ValueError("The Offline preview reader exceeds its reserved space.")

    result = bytearray(data)
    struct.pack_into("<II", result, _RX_SIZE_FIELDS, end, end)
    struct.pack_into("<i", result, _SITE + 1, _ENTRY - (_SITE + len(_STOCK_CALL)))
    result[_ENTRY:_ENTRY + len(_READER)] = _READER
    for offset, literal in _LITERALS:
        result[offset:offset + len(literal)] = literal
    if sha256(result).hexdigest() != OFFLINE_QUEST_PREVIEW_SHA256:
        raise ValueError("The prepared Offline preview library did not match its expected result.")
    return bytes(result)
