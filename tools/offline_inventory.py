"""Apply local common-item overrides before the Offline inventory callback."""

from hashlib import sha256
from pathlib import Path
import struct


# Only the managed v014 stock / English cache-v2 variants have this exact layout.
INPUTS = {
    "a08771fd33e05691d68ad5a2f3c49734b65a7b045d06010685a14ce31f87811d": "stock",
    "fe8f63cf87de34590cf75b59e911faffaa735b70e67b55e5797491c4b85fb6b7": "english",
}
SITE = 0x9F64C
ENTRY = 0x26A000
SEGMENT = 0x1D1CD0 + 8 * 32
# Preassembled offline_inventory.s, Keystone x86 32-bit, origin ENTRY.
# The static bytes also work in Japanese-only installations without an assembler.
CODE = bytes.fromhex(
    "608d742464817e048f0000000f850a0100008b760c85f60f84ff00000081ec9c0400008d83ecfa08008904248d836cfb"
    "080089442404e8f512e0ff85c0747189c78d442410890424c744240401000000c744240879040000897c240ce82f13e0"
    "ff89c2893c2489d7e84313e0ff81ff78040000753b31ff8b04be85c00f84940000008b500831c93954cc10740b4181f9"
    "8f00000072f1eb0f8b54cc1481faffc99a3b770389500c4781ff8f00000072c731ff8b04be85c0745d8b48088b500c89"
    "4cfc108954fc144781ff8f00000072e28d832cfb08008904248d8370fb080089442404e84812e0ff85c0742a89c78d44"
    "2410890424c744240401000000c744240878040000897c240ce8c213e0ff893c24e89a12e0ff81c49c040000618b450c"
    "85c0c3"
)
INPUT_FILE = "/data/data/jp.furyu.tologra/files/workshop-items.bin"
SNAPSHOT = "/data/data/jp.furyu.tologra/files/workshop-items-live.bin"


def patch(source: bytes) -> bytes:
    if sha256(source).hexdigest() not in INPUTS or source[SITE:SITE+5].hex() != "8b450c85c0":
        raise ValueError("The Offline inventory requires the verified v014 startup cache.")
    kind, offset, virtual, physical, size, memory, flags, alignment = struct.unpack_from("<8I", source, SEGMENT)
    if ((kind, virtual, physical, flags, alignment) != (1, 0x268000, 0x268000, 5, 4096)
            or size != memory or virtual + size > ENTRY or len(source) != offset + size + 1):
        raise ValueError("Invalid Offline asset extension.")
    candidate = bytearray(source[:-1])
    candidate.extend(bytes(ENTRY - virtual - size))
    candidate.extend(CODE.ljust(512, b"\0"))
    candidate.extend(struct.pack("<64s64s4s4s", INPUT_FILE.encode(), SNAPSHOT.encode(), b"rb", b"wb"))
    length = len(candidate) - offset
    struct.pack_into("<II", candidate, SEGMENT + 16, length, length)
    struct.pack_into("<Bi", candidate, SITE, 0xE8, ENTRY - SITE - 5)
    candidate.append(0)
    return bytes(candidate)


def prepare(root: Path, edition: str) -> None:
    from prepare_local_data import write_file
    source = (root / "cache-v2" / edition / "libktsys.so").read_bytes()
    target = root / "inventory-v1" / edition / "libktsys.so"
    if INPUTS.get(sha256(source).hexdigest()) != edition or target.resolve() != target:
        raise ValueError("Invalid Offline inventory asset path or edition.")
    target.parent.mkdir(parents=True, exist_ok=True)
    write_file(target, patch(source), preserve=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("edition", choices=tuple(INPUTS.values()))
    args = parser.parse_args()
    prepare(args.root, args.edition)
