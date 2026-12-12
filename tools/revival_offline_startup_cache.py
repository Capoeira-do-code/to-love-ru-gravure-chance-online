"""Reuse only the verified static tables in the managed Offline catalog."""

from __future__ import annotations

from hashlib import sha256
from struct import Struct, pack, pack_into, unpack_from

from native_startup_draw import (
    CHECK_DIALOG_CONSTRUCTOR, CHECK_DIALOG_SITES, PROGRESS_DIALOG_CONSTRUCTOR, PROGRESS_DIALOG_SITES,
    WARM_CACHE_FLAG, call_instruction, quiet_startup_dialog_instructions,
)
from revival_offline_sha256 import TABLES


_BUILDS = {
    # This gate targets two exact Revival v014 x86 installations.
    "a4c71716750cd02a30514fc6f4b26e62b46f9d6f2607d2130c622652924e6144": (
        "stock", "3c9fa10a7321631374c29fd73b06a0071b952730cb5d80767748be62ece6b93e",
    ),
    "e367c1dfbb2021dc599c9e730b8a9d8ac2aaf86003af0f5787d0d85d323a0329": (
        "english", "49d916aecd9dd477b00df949759e7af25fe7ee2f71110697b51bf7bbeb318f7f",
    ),
}
_QUIET_BUILDS = {
    "3c9fa10a7321631374c29fd73b06a0071b952730cb5d80767748be62ece6b93e":
        "a08771fd33e05691d68ad5a2f3c49734b65a7b045d06010685a14ce31f87811d",
    "49d916aecd9dd477b00df949759e7af25fe7ee2f71110697b51bf7bbeb318f7f":
        "fe8f63cf87de34590cf75b59e911faffaa735b70e67b55e5797491c4b85fb6b7",
}

# Sizes and digests cover the expanded native table data, without the dynamic
# Tutorial Contest Master 27. The two editions deliberately have separate pins.
_STATIC_TABLES = {
    "stock": (
        (1, 1902172, "1e793bdaafdfae3b76153bf2bb3cba3a65e9f358e3d24cefa8e520b481efefff"),
        (2, 831, "9e305c99a2cddb4f1d5199278192deff453013fa3a41ba3dc92656da07d2a20f"),
        (3, 2316, "111c95b05e25c0ee0591667bdeab11663668ff9b6de16a08c6106cc80ec0d908"),
        (4, 43618, "4599156e5a9e3f2351b67b57f027681989f64dbef01c4eae34d8e3eca860071c"),
        (5, 6276, "4948992145b9afb5afbaab204808c5d6041896ad4aa9a465bb72e83a881da037"),
        (6, 1361, "51b7100bb154b8f346a674de306747c152de1ed044c04f631630405cd9d35636"),
        (7, 2874, "4a4bf80f3883c398007600855e4ddd44de83091d7682bb50d3190682d8a90673"),
        (8, 1557, "2813cd7f88611f164718422fe910961e1046f57fb2873efd939161ef8de380fc"),
        (9, 8320, "520297523ac3c62cd6547f226c40a0b85fcd38b92605fbf240d35dae3db8d81d"),
        (10, 129059, "9fd7df31b65ae952b024b0a102e51fa6f14ce092e36fc1886b5cb0a7028c5d99"),
        (11, 1815552, "0573da92fd8adfceccc8ab6ac8a9b03912fac05d3efa26cea4fc19c40468cf2a"),
        (12, 8501304, "f892ce0bbea852dd5a95b9e2e2458052d4258d33b087f14473ac530744f16451"),
        (13, 61887, "90c8213a00089b4f9244f1a243cc99f18ba2bb184e80c6b07f0af6e5a58bebc6"),
        (14, 4414848, "11dfec34804472cc7a266459b02d4dc7547ced02c9aac7c21baaf47a1f408b52"),
        (15, 226755, "06ef2b646f0a56298e2e31945fd9d07d8120f10f715ac4e7c9d8290c3a5e3b8e"),
        (16, 27576, "af059a9032644cff451daefc4f97ead573a7d8088b8b48211ddd1a48fe90ea08"),
        (17, 197536, "243f64e47bbc2a9757222440a3334216b6bd027a2ee500634bdfe04efda9e89f"),
        (18, 62793, "ee31872d59a3dd86473df64dd2a034a56fdd95cb5ff44a1f22eecd99111e9487"),
        (24, 21736, "1f5bbda86baab990af8cd551e43ac7dcc96bdce20f8b9844731d8741d34b278d"),
        (28, 23711, "742a008bafae829dd5f9b050123a1a7965deb9673f729e2b75598685f3cc2fa8"),
        (30, 36795, "e440f237574c401d20b4e7d7f58243b6c9c89e13c3d3249ac96d2c11aaf5fdd8"),
        (34, 365, "8782ca49d0923e460448324999a53c577b2c23f2e78e3dbbb42f3238dad73a95"),
        (29, 31654, "bb8dcc7b112131750a07dae371cabe600c3e2866f1ee96b455a8669de517e87a"),
    ),
    "english": (
        (1, 1948930, "a60648e7b32bef7c11c5b3a652607a9d25c91e9a118da69bb5a775d33c1ce050"),
        (2, 824, "fd4fa474c8a6151f4a2d4beaa916aa2e46fce6cb63e191d028bd5b21e5b0d39a"),
        (3, 2316, "111c95b05e25c0ee0591667bdeab11663668ff9b6de16a08c6106cc80ec0d908"),
        (4, 41214, "2b245acf8c4db530d33fec9e4ac264868bc04886e4c169db3809a1b41c75f018"),
        (5, 6276, "4948992145b9afb5afbaab204808c5d6041896ad4aa9a465bb72e83a881da037"),
        (6, 1320, "67e1e65241452a85b4c735e13e827c0d8f5e92fd2a0c8f9cc54cf4fcf5fbbdb1"),
        (7, 2705, "120c0c72b97e3b933f99b4d09a05005d2a9975254976379d4a46deac1fb767c8"),
        (8, 1558, "87435e8bdc877e5ad7eb824a3c497ee5954458e46cdf47ab6afb056add3856bc"),
        (9, 8089, "83a752ab8e480d081c027ae094807c40f6688c0b8b63e9dddb4260a3790ff00b"),
        (10, 123392, "40df0d4c2e8c58149ebd97f64f201d269c4102b321a35d9d24d750abd67ef203"),
        (11, 1815552, "0573da92fd8adfceccc8ab6ac8a9b03912fac05d3efa26cea4fc19c40468cf2a"),
        (12, 8469105, "4042df824c86b0eeab20452561e6344e34d2c255211a7241d4dac225602fd437"),
        (13, 61887, "90c8213a00089b4f9244f1a243cc99f18ba2bb184e80c6b07f0af6e5a58bebc6"),
        (14, 4346760, "9b79b5c368e2579dedbc381284b620e34be77305e62dd4b9aa1ec90819ad3df2"),
        (15, 226755, "06ef2b646f0a56298e2e31945fd9d07d8120f10f715ac4e7c9d8290c3a5e3b8e"),
        (16, 27576, "af059a9032644cff451daefc4f97ead573a7d8088b8b48211ddd1a48fe90ea08"),
        (17, 197536, "243f64e47bbc2a9757222440a3334216b6bd027a2ee500634bdfe04efda9e89f"),
        (18, 57779, "02680e83a0d0ad22f9561886ead120e0470e80708bf7f7651e91bdaba9686dce"),
        (24, 19520, "3fd5544d6aeadf016c835dcf59eb329e6b0863f35776d21a03bf24204c58bcb4"),
        (28, 21895, "1f9ba3bf453ffe36a687c13bba13b6ceff89b63ad6f257626730f682587bdcd5"),
        (30, 34842, "0c6a11ae6099c604381f3a49a3ca5d206e6d4db14ebb45b6203d43d52bfc295d"),
        (34, 345, "24b899a47d32eccd284097b857a982769a3dea5f884e0c157c170737a1284791"),
        (29, 24570, "3c5270a62579554035ccee2a3d7554626ab03910dc3ff1e02e6e378a2104dec3"),
    ),
}
_MASTER_IDS = (*range(1, 19), 24, 28, 30, 34, 29, 27)
_PROGRAM_HEADER = Struct("<8I")
_PAGE = 0x1000
_SEGMENT_ADDRESS = 0x268000
_PROGRAM_HEADER_SPACE = 0x1D1CD0
_MASTER_COUNT_CALLBACK = 0xDCE50
_REFERENCE_GATE_ADDRESS = 0x269177

# Assembled from revival_offline_startup_cache.s and revival_offline_sha256.py.
# Ship verified bytes so preparing Japanese Offline never needs an assembler.
_GATE = bytes.fromhex(
    "5589e553565783e4f083ec60e8000000005b81c38c15f7ff66837d0c180f85cb0000008b4510"
    "85c00f84c00000006683b8b0000000000f85b20000008b451485c00f84a70000008b750885f6"
    "0f849c0000008dbbcaed0800b918000000fcf366a70f8587000000e85da2dfff80780800747c"
    "8dbbfaed0800be170000000fb707890424e8e112e0ff85c074628b570439502c755a8b402885"
    "c07453890424895424048d44241089442408e8500000008d4424108904248d470889442404c7"
    "44240840000000e8cfa2dfff85c0752083c7484e75a98d83f8ed0800894508c7450c01000000"
    "8b4514c6808e000000018d65f45f5e5b5d5589e55357e9df3be7ff5589e553565781ec4c0100"
    "008d9b72f408008db3000100008dbc2400010000b908000000fcf3a58b450889842440010000"
    "8b450c8984244401000083a424480100000083bc24440100004072198bb42440010000838424"
    "400100004083ac244401000040eb5789e731c0b910000000f3ab83bc24480100000174298bb4"
    "24400100008b8c244401000089ca89e7f3a4c6078083fa38720dc784244801000001000000eb"
    "178b450cc1e0030fc88944243cc78424480100000200000089e631c98b048e0fc889048c4183"
    "f91072f28b7c8cc489f889fac1c807c1ca12c1ef0331d031c7037c8cc0037c8ce48b748cf889"
    "f089f2c1c811c1ca13c1ee0a31d031f001f889048c4183f94072c38db424000100008dbc2420"
    "010000b908000000f3a531c98bbc243001000089f889fa89fec1c806c1ca0bc1ce1931c631d6"
    "8b9424380100008b84243401000031d021f831d001c603b4243c01000003348c03348b8bbc24"
    "2001000089f889fac1c802c1ca0d31d089fac1ca1631d08b94242401000089d7239424200100"
    "0033bc242001000023bc242801000031d701c701f78b8424380100008984243c0100008b8424"
    "34010000898424380100008b8424300100008984243401000003b4242c01000089b424300100"
    "008b8424280100008984242c0100008b842424010000898424280100008b8424200100008984"
    "242401000089bc24200100004183f9400f8212ffffff31c98b848c2001000001848c00010000"
    "4183f90872ec83bc2448010000020f8510feffff31c98b7d108bb48c00010000ba08000000c1"
    "c60489f083e00f8a840320010000aa4a75ed4183f90872db31c0aa8d65f45f5e5b5dc3"
)
_FIXED_TARGETS = (0x14, 0x68, 0x84, 0xC6, 0xFB)
_MOVING_LITERALS = (0x54, 0x74, 0xD6, 0x10D)


def patch_offline_startup_cache(source: bytes) -> bytes:
    """Keep the original download path whenever a static table differs."""
    build = _BUILDS.get(sha256(source).hexdigest())
    if build is None:
        raise ValueError("The Offline startup cache requires a verified Revival v014 x86 library.")
    edition, expected_sha256 = build
    callback = _MASTER_COUNT_CALLBACK
    if source[callback:callback + 6] != bytes.fromhex("5589e5535756"):
        raise ValueError("The native Offline master count callback differs.")

    library = bytearray(source)
    program_offset = unpack_from("<I", source, 0x1C)[0]
    header_size, count = unpack_from("<HH", source, 0x2A)
    if header_size != _PROGRAM_HEADER.size:
        raise ValueError("The Offline ELF program headers differ.")
    if edition == "stock":
        if (program_offset, count) != (0x34, 8):
            raise ValueError("The Japanese Offline ELF program headers differ.")
        headers = [_PROGRAM_HEADER.unpack_from(source, program_offset + index * header_size) for index in range(count)]
        program_offset = _PROGRAM_HEADER_SPACE
        table_size = (count + 1) * header_size
        segment_offset = (len(source) + _PAGE - 1) & -_PAGE
        if (
            headers[1] != (1, 0, 0, 0, program_offset, program_offset, 5, _PAGE)
            or any(source[program_offset:program_offset + table_size])
        ):
            raise ValueError("The Japanese Offline executable padding differs.")
        headers[0] = (6, program_offset, program_offset, program_offset, table_size, table_size, 4, 4)
        limit = program_offset + table_size
        headers[1] = (1, 0, 0, 0, limit, limit, 5, _PAGE)
        headers.append((1, segment_offset, _SEGMENT_ADDRESS, _SEGMENT_ADDRESS, 0, 0, 5, _PAGE))
        pack_into("<I", library, 0x1C, program_offset)
        pack_into("<H", library, 0x2C, len(headers))
        for index, header in enumerate(headers):
            _PROGRAM_HEADER.pack_into(library, program_offset + index * header_size, *header)
        library.extend(bytes(segment_offset - len(library)))
    elif (program_offset, count) != (_PROGRAM_HEADER_SPACE, 9):
        raise ValueError("The English Offline ELF program headers differ.")

    segment_header = program_offset + 8 * header_size
    kind, offset, virtual, physical, size, memory_size, flags, alignment = _PROGRAM_HEADER.unpack_from(library, segment_header)
    if (
        (kind, virtual, physical, flags, alignment) != (1, _SEGMENT_ADDRESS, _SEGMENT_ADDRESS, 5, _PAGE)
        or len(library) != offset + size or size != memory_size
    ):
        raise ValueError("The Offline executable extension differs.")

    address = virtual + size
    delta = address - _REFERENCE_GATE_ADDRESS
    gate = bytearray(_GATE)
    for position in _FIXED_TARGETS:
        pack_into("<i", gate, position, unpack_from("<i", gate, position)[0] - delta)
    for position in _MOVING_LITERALS:
        pack_into("<i", gate, position, unpack_from("<i", gate, position)[0] + delta)

    gate.extend(pack("<24H", *_MASTER_IDS))
    for table_id, length, digest in _STATIC_TABLES[edition]:
        gate.extend(pack("<II64s", table_id, length, digest.encode("ascii")))
    gate.extend(TABLES)
    pack_into("<Bi", library, callback, 0xE9, address - callback - 5)
    pack_into("<II", library, segment_header + 16, size + len(gate), size + len(gate))
    library.extend(gate)
    # Keep one byte after the last mapped byte for older Android loaders.
    library.append(0)
    if sha256(library).hexdigest() != expected_sha256:
        raise ValueError("The Offline startup cache library failed SHA-256 verification.")
    return bytes(library)


def patch_offline_startup_draw(source: bytes) -> bytes:
    """Keep the automatic check and verified bundled refresh in the background."""
    expected = _QUIET_BUILDS.get(sha256(source).hexdigest())
    if expected is None:
        raise ValueError("The quiet Offline startup requires a verified cache build.")

    segment_header = _PROGRAM_HEADER_SPACE + 8 * _PROGRAM_HEADER.size
    kind, offset, virtual, physical, size, memory_size, flags, alignment = _PROGRAM_HEADER.unpack_from(
        source, segment_header
    )
    if (
        (kind, virtual, physical, flags, alignment) != (1, _SEGMENT_ADDRESS, _SEGMENT_ADDRESS, 5, _PAGE)
        or size != memory_size
        or len(source) != offset + size + 1
        or source[-1] != 0
    ):
        raise ValueError("The quiet Offline startup has no verified executable segment.")

    address = virtual + size
    check = quiet_startup_dialog_instructions(address)
    progress_address = address + len(check)
    progress = quiet_startup_dialog_instructions(progress_address, bundled_progress=True)
    helper = check + progress
    library = bytearray(source)
    for sites, constructor, hook in (
        (CHECK_DIALOG_SITES, CHECK_DIALOG_CONSTRUCTOR, address),
        (PROGRESS_DIALOG_SITES, PROGRESS_DIALOG_CONSTRUCTOR, progress_address),
    ):
        for site in sites:
            if source[site:site + 5] != call_instruction(site, constructor):
                raise ValueError("An Offline startup dialog constructor site differs.")
            library[site:site + 5] = call_instruction(site, hook)
    # Native confirmation logic treats +0x8E as a nonzero flag. The value 2
    # identifies our verified cache match, distinct from a regular skip request.
    skip_flag = bytes.fromhex("c6808e00000001")
    marker = source.find(skip_flag, offset, offset + size)
    if marker < 0 or source.find(skip_flag, marker + len(skip_flag), offset + size) >= 0:
        raise ValueError("The Offline cache confirmation flag differs.")
    library[marker + len(skip_flag) - 1] = WARM_CACHE_FLAG
    pack_into("<II", library, segment_header + 16, size + len(helper), size + len(helper))
    library[-1:] = helper + b"\0"
    if sha256(library).hexdigest() != expected:
        raise ValueError("The quiet Offline startup library failed SHA-256 verification.")
    return bytes(library)
