"""Prepare the optional live leader model for a supported x86 build."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from struct import Struct, pack_into, unpack_from


_SUPPORTED = frozenset({
    # Connected v13 English and original Japanese text.
    "71f2e26c4246778357707ece89c8891d1624738fb8a499c6c5110609431d9ad4",
    "a16b274f8bf2fa88e4b6dfbf605e8ba2ae8297fb32c5cc1a1e974ac9f4394087",
    # Offline Revival v13 English and original Japanese text.
    "83183e0aaecd606b248dab42890b4eefd3d3ecfcd47b5dd481f3eee4baa919b2",
    "27f8ac008f56da74b1b554392180bc8a7fc277005c8de518824bb6cbc56bccd4",
    # Fully prepared Connected v13 (Retake and Item Shop UI v3).
    "f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981",
    "78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99",
    # Fully prepared Offline v13 (Retake, with and without training events).
    "2d236d988c9db5af48e58914cdd6bb98a0c5c28712cbdfe6ddc646e5ff8ddc3c",
    "d494b38c2ceeb668e75a0892f5760b6d503a71f5ed811875fddb4d7f451f6d16",
    "9e853178d976c688312571e31d196dd2794823054203e9dfcab56aa218b44a84",
    "c105019d00f4e836cafc40b231856b0ddc7aee51b286db0740bf22f2e78da035",
})
_PROGRAM_HEADER = Struct("<8I")
_PROGRAM_OFFSET = 0x34
_NEW_LOAD_OFFSET = 0x435000
_NEW_LOAD_ADDRESS = 0x447000
_LITERAL_OFFSET = 0xC00
_CALL_SITES = (
    (0x1A322D, 0x418740),  # Home update calls the photo animation.
    (0x19F7AF, 0x9E4B0),   # Home adds a page with or without a full-size photo.
    (0x19F341, 0x9E320),   # Home destruction releases archive motions.
    (0x1A344C, 0x9E430),   # The menu slide finishes before deleting the cards.
)

# Assembled from revival_home_live_model.s at _NEW_LOAD_ADDRESS.
_CODE = bytes.fromhex(
    "475246305589e5565783e4f083ec608dbb346601003b77040f850f0900008b462c83f801741d"
    "83f803741883f804741383f8020f85f4080000837f54000f84ea0800008b868800000085c00f"
    "84dc08000083b850020000000f85cf0800008b0785c00f84c50800003b868c0000000f85b908"
    "0000f680fb010000100f84ac080000837f18020f8422070000837f18010f8424020000837f18"
    "000f858e0800008b4f0883f9010f828208000083f9080f8779080000c7471803000000e80074"
    "c5ff8904248b4740894424048b474489442408e8aa43daff85c00f844f08000089442450e8d9"
    "73c5ff8904248d7770897424048b44245089442408e8e273c5ff837e44170f8225080000817e"
    "44e90b00000f8718080000837e50040f870e080000817e5400401c460f8701080000b9580000"
    "008b040e25ffffff7f3d00401c460f87e907000083c10481f9800000007505b98800000081f9"
    "a000000072d50f1086880000000f108e940000000f5cc10f59c00f12c8f30f58c1b8bd378635"
    "660f6ec80f2ec10f86a4070000f30f114764e85d73c5ff8904248b462c89442404c744240800"
    "000000e85673c5ff85c00f847b0700008b482883f9010f826f07000081f90f2700000f876307"
    "0000894f488b482c894f4c8b4e4883f9010f824e07000083f9070f8745070000894f608d4424"
    "20890424c7442404200000008d830185010089442408894c240ce8636ac5ff8d442420890424"
    "e89f08000085d20f840c0700008947588b4f088d442420c70063682f63c740046830302ec740"
    "086c7a730080c130884806890424e86b08000085d20f84d80600008947308d442420890424c7"
    "442404200000008d83a4840100894424088b47488944240ce8f369c5ff8d442420890424e82f"
    "08000085d20f849c0600008947348d83b2840100890424e81608000085d20f84830600008947"
    "38c7471801000000e974060000e88258c5ff84c00f8467060000c7471803000000c7473c0100"
    "00008d442420c70063683030c740042e62756dc64008008b4f0880c130884803890424e89b07"
    "000085c00f842b060000ff473c8b47488904248b475089442404e8c968c5ff84c0750e8b4748"
    "890424e8ca68c5ff8947508b47508d8bc384010083f80472178d8bd2840100740f83f8050f85"
    "e50500008d8be18401008d442420890424c744240420000000894c24088b47488944240ce803"
    "69c5ff8d442420890424e81c07000085c00f84ac050000ff473ce84770c5ff8d83ef84010089"
    "0424c744240400000000e8716bcaff85c00f8486050000ff473c8b8fbc00000085c9743b83f9"
    "1477368d442420890424c7442404200000008d831f85010089442408894c240ce89568c5ff8d"
    "442420890424e8ae06000085c00f843e0500008d442420890424c7442404200000008d830f85"
    "0100894424088b47608944240ce85c68c5ff8d442420890424e87506000085c00f8405050000"
    "c7042470010000e84c1ec5ff89475c89c6893424e86f4ec5ff8b835cf6ffff83c0088906c786"
    "5801000000000000c7865c01000000000000c68660010000008934248d44242089442404c744"
    "240800000000e8414ec5ff80bed2000000000f84a1040000893424e8cc92c5ff8b467c85c074"
    "1489342489442404c744240801000000e8c188c5ffc7042480040000e8c51dc5ff89471089c6"
    "890424c744240400000000c744240880040000e8a82bc5ff8b8308f2ffffff008b08894e108b"
    "8394f3ffff83c0088906893424c74424041c020000c7442408c0030000e8088bc5ff0f1087f8"
    "0000000f108f04010000f30f105764b80000f243660f6ed80f2ed373780f5cc1f30f51d2b800"
    "000042660f6ed8f30f5eda0fc6db000f59c30f108fc80000000f58c10f11461c0f114e2cf30f"
    "109708010000f30f5c97cc000000b800000041660f6ed8f30f5fd3b800001041660f6ed8f30f"
    "5dd3f30f5897cc000000f30f115630b800008040660f6ed8f30f58d3f30f115620eb080f1146"
    "1c0f114e2cc7462800000000c7463800000000c7860c04000000001442c78610040000000000"
    "3fc7861404000000007a44893424e8233dc5ffc7042410130000e8971cc5ff89470c89c68934"
    "248b4708894424048b4748894424088b47508944240c8b87bc00000089442410e87b8ac5ff89"
    "3424c7442404000080bfe87b8ac5fff30f1087d4000000f30f598358b7e9fff30f1144240489"
    "3424e86d8ac5fff30f7e87c8000000660fd646508b87d00000008946588934248b87b4000000"
    "89442404c744240801000000c744240c0000803fc744241001000000e80d68c5ff84c00f84a2"
    "0200008934248b87c400000089442404e8638ac5ff8934248b87c000000089442404e8618ac5"
    "ff893424c744240404000000e8618ac5ffc686c402000001893424c744240400000000e80a8d"
    "cdff0f1087d80000000f108fe40000000f1186e40100000f118ef4010000c786f00100000000"
    "0000c78600020000000000008934248b474c89442404e8ab89c5ff8d442420c70424a20b0000"
    "89442404e8d727c5ff817c2428d00200007228c70424d0020000c744240400050000c7442408"
    "07190000c744240c00000000e839a0c5ff85c0752cc704241c020000c7442404c0030000c744"
    "240807190000c744240c00000000e811a0c5ff85c00f84a6010000894714c74004295c0f3ec7"
    "40083d0ad73dc7400c1f856b3ec740100000803fc74718020000008b078b88240200003b4f54"
    "750485c9750e894f1c0f1080400200000f1147208b8398f3ffff8b08894c24508b77108930e8"
    "ce1ac5fff30f104068b88fc2f53c660f6ec8f30f59c10f57c9f30f5fc1f30f5d83f4b6e9fff3"
    "0f114424588b475c890424f30f11442404e8b687c5ff8b770c8934248b44245889442404e8b3"
    "8bcdff8d442420c70424a20b000089442404e8bf26c5ffc70424110c0000e80321c5ff884424"
    "54c70424110c0000e83321c5ffc70424440b0000e8e720c5ff88442455e8fedbc6ff8b471489"
    "0424e8a3abc6ff8b475c890424e8e899cfff893424e8f0b1cdff8b4714890424e8c5acc6ffe8"
    "20dcc6ff8b8398f3ffff8b4c24508908807c245500740cc70424440b0000e8a120c5ff807c24"
    "5400740cc70424110c0000e88e20c5ff0f104424200f110424e8c020c5ff8b4714890424e815"
    "aec6ff85c0743e8b0f898124020000894754c781400200000000803fc78144020000000080bf"
    "c7814802000000000000c7814c0200000000803f8d65f85f5e5de98319c5ff8b4dfce80f0100"
    "008d65f85f5e5de9000efdff47524631837c2418ff754a8b450883bb3866010000753e898338"
    "6601008b4424088983346601008b8424b800000089833c6601008b4424448983746601008b44"
    "24488983786601008b8424bc000000898384660100e9166bc5ff475246323bb3386601007570"
    "5589e5575683e4f083ec208dbb3466010089f1e8860000008b470ce8bc0000008b4710e8b400"
    "00008b475ce8ac0000008b4714890424e8ef35c6ffe83a69c5ff8b4738e8940000008b4734e8"
    "8c0000008b4730e8840000008b4758e87c00000031c0b948000000f3ab8d65f85e5f5dc3e905"
    "69c5ff4752463383ec08ff74240ce8056ac5ff83c40c84c0741157508dbb3466010089f1e803"
    "000000585fc38b575485d274363b4f0475318b818c00000085c074203b07751c3b9024020000"
    "75148b4f1c8988240200000f1047200f118040020000c7475400000000c385c0740e83ec0c8b"
    "08890424ff510483c40cc38b4c24048b83ecf2ffff8b0085c0741283ec0c890424894c2404e8"
    "6c36c5ff83c40cc35589e55683e4f083ec308b45088d4c24288d54242489142489442404894c"
    "2408e8d30fe7ff8d442424890424e87750c5ff31f684c0755e8d4424208d4c242483ec108904"
    "24894c2404e89a2cc5ff83ec0483c4108d442420890424e8982cc5ff884424188d4424208904"
    "24e8e813e7ff807c2418007425c70424e4380000e84517c5ff89c68d44242489342489442404"
    "e84350c5ffc644241801eb05c6442418008d442424890424e8ab13e7ff0fb654241889f08d65"
    "fc5e5dc3"
)

_LITERALS = (
    b"co/co%02d.lzs\0"
    b"co/co_motion.lzs\0"
    b"co%02d_nsr.bum\0"
    b"co%02d_ssr.bum\0"
    b"co%02d_ur.bum\0"
    b"co_com_wait00.bum\0"
    b"bg/bg%02d.lzs\0"
    b"bg%02d_gs00.bum\0"
    b"ac%02d.bum\0"
)


def patch_home_live_model(data: bytes) -> bytes:
    """Preserve the stock library and produce a separately staged edition."""
    if sha256(data).hexdigest() not in _SUPPORTED:
        raise ValueError("The x86 library is outside the supported v13 editions.")
    for location, target in _CALL_SITES:
        if unpack_from("<Bi", data, location) != (0xE8, target - location - 5):
            raise ValueError(f"The Home call at {location:#x} is different.")
    if len(_CODE) > _LITERAL_OFFSET:
        raise ValueError("The Home instructions overlap the archive names.")

    library = bytearray(data.ljust(_NEW_LOAD_OFFSET, b"\0"))
    headers = [
        _PROGRAM_HEADER.unpack_from(data, _PROGRAM_OFFSET + index * _PROGRAM_HEADER.size)
        for index in range(8)
    ]
    writable = list(headers[2])
    note = headers[4]
    if (
        unpack_from("<H", data, 0x2C)[0] != len(headers)
        or writable[0] != 1
        or writable[2] + writable[5] != 0x445D8C
        or note[:6] != (4, 0x134, 0x134, 0x134, 0xBC, 0xBC)
    ):
        raise ValueError("The x86 program headers are different.")

    # Keep mutable native handles in zero-initialized memory and map the update
    # code separately as read/execute. Keep both original ELF notes intact.
    writable[5] += 4 + 0x70 + 0xB0  # align to 0x445d90, handles, native SPictureData
    headers[2] = tuple(writable)
    segment = _CODE.ljust(_LITERAL_OFFSET, b"\x90") + _LITERALS
    note_padding = (len(segment) + 15) & -16
    note_offset, note_size = note[1], note[4]
    note_file = _NEW_LOAD_OFFSET + note_padding
    note_address = _NEW_LOAD_ADDRESS + note_padding
    segment = segment.ljust(note_padding, b"\0") + data[note_offset:note_offset + note_size]
    headers[4] = (4, note_file, note_address, note_address, note_size, note_size, note[6], note[7])
    headers.insert(3, (
        1, _NEW_LOAD_OFFSET, _NEW_LOAD_ADDRESS, _NEW_LOAD_ADDRESS, len(segment), len(segment), 5, 0x1000,
    ))
    header_bytes = len(headers) * _PROGRAM_HEADER.size
    headers[0] = (6, _PROGRAM_OFFSET, _PROGRAM_OFFSET, _PROGRAM_OFFSET, header_bytes, header_bytes, 4, 4)
    pack_into("<H", library, 0x2C, len(headers))
    for index, header in enumerate(headers):
        _PROGRAM_HEADER.pack_into(library, _PROGRAM_OFFSET + index * _PROGRAM_HEADER.size, *header)

    sections = unpack_from("<I", data, 0x20)[0]
    for index in (1, 2):
        note_section = sections + index * 0x28
        section_file = unpack_from("<I", data, note_section + 0x10)[0]
        delta = section_file - note_offset
        if not 0 <= delta < note_size:
            raise ValueError("The x86 note section is different.")
        pack_into("<II", library, note_section + 0x0C, note_address + delta, note_file + delta)

    for index, (location, _) in enumerate(_CALL_SITES):
        marker = f"GRF{index}".encode("ascii")
        target = _NEW_LOAD_ADDRESS + _CODE.index(marker) + len(marker)
        pack_into("<Bi", library, location, 0xE8, target - location - 5)

    # Android 6 requires the last mapped byte to precede the end of the file.
    return bytes(library) + segment + b"\0"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Connected or Offline v13 libspsys.so")
    parser.add_argument("output", type=Path, help="New output path for the live model edition")
    args = parser.parse_args()
    try:
        library = patch_home_live_model(args.source.read_bytes())
        with args.output.open("xb") as output:
            output.write(library)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Unable to prepare the live Home model: {error}\n")
    print(sha256(library).hexdigest())


if __name__ == "__main__":
    main()
