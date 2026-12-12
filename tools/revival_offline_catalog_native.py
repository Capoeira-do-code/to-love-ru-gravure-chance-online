"""Stage the verified English-only catalog overlay for the local Revival v014 client."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from connected_registration_date import localize_energy_notice
from prepare_local_data import PROJECT, directory, preserve_matching_archive, write_file
from revival_catalog import verified_revival_apk
from revival_offline_catalog import MAX_REPLY_BYTES, embedded_master_replies, offline_help_binary
from revival_offline_sha256 import SHA256_ASM, TABLES
from revival_offline_startup_cache import patch_offline_startup_cache, patch_offline_startup_draw

STOCK_LIBRARY_SHA256 = "a4c71716750cd02a30514fc6f4b26e62b46f9d6f2607d2130c622652924e6144"
_BUILDS_BY_SIDECAR_HEADERS = {
    "a5efe5eb0f032b3f8b48b27b1527d99d34e58482691dc6d88572c4c4ffdaafe4": (
        "v2", "english-master", "8ce1b970bc0cdace07734286cbf50ada33a75632c2d764c0008e7f4b7bd25302",
    ),
    "5fd6787453e213acd97dec6ba168a954a7bdd85ae3b9f185f9fa64f75d70e8a6": (
        "v3", "english-master-v3", "53189532400e379e09c7478051fa71066bc3392deb43cba930acebbd06ce5e35",
    ),
    "60ee6a62e96077b7334a28feac4407328ad1afe463672fb1226a775d44f9a48a": (
        "v4", "english-master-v4", "83cad7281b054d03fe2fb1e70fbad24ce4541221718e30dca5fbe974763ed9e3",
    ),
    "d8befb42ef9284649166341dd38417b7165185f23cc4fb9403af08bf2a57552b": (
        "v5", "english-master-v5", "39d7aad68854581dbb56f2f12144b7ef3284830c607c244233174a603601a9ec",
    ),
    "dcb6a0936ab1ae8e7be0e61e630e95a3f4f0fcf13aec7d70b0082db3298b9ebe": (
        "v6", "english-master-v6", "6e8ea6611947c8e57c523fdbdf02df23d4ccf4bd8ea5283779dad7b5a8f04ea3",
    ),
    "a9ad6cc61f1d59e8df0c0919641a5c7fa0845fafb9dc7db81a345f11cd60050c": (
        "v7", "english-master-v7", "e54bad50e724378928f3653e1cf537609fcd4fb4cba9607a65a25c7dd7920a50",
    ),
    "d2c852591bece06b451eebe7e04188fb65ab9ac7b8770d1b73976e9654bcd61d": (
        "v12-base", "english-master-v8", "b5774fda384eb7e0b5135d3e585c44ad33bdb983565e4848df8e1e6085cd3469",
    ),
    "9b04a2d55a9c2412be2759cdbf26dcaad6d95fe5bac315f1edb50cffd0bc218b": (
        "v13-base", "english-master-v9", "50ea8dedef8de7d5d7f1c2d29e855d7bb8f9f36ebdc888bed5beb3b0eac2507b",
    ),
    "88e0dd99191b52d33da6f3db0d31bb8b0ca6c1b48394e8138901ec87dff419be": (
        "v14-base", "english-master-v10", "4238925c4508fa5ef54fb1f29b8688edc9c41327e0a7bcbccf903d5963f37c00",
    ),
    "f03fc902c3e1b5152b1a4b0265f8f70f685d80af608cb31a3a37091f57332d73": (
        "v15-base", "english-master-v11", "0ab32625e94a0c0a00f8b04d265a66548b64aaab8b0e7f952e7eeab3b14a8039",
    ),
    "d211752d872f99c2a38e723432f2bb872db3e19a3acc5499916624d7452c7aa6": (
        "v16-base", "english-master-v12", "9a22eaae8e012e132b22a73053ae4c2a346a0d17343047c26fe2aea4b1e7f03e",
    ),
    "b52b2815afe6d9659cbcc0d767dc8aa0c6308aee5b08aa0fa00af802a671ea57": (
        "v17-base", "english-master-v13", "4df3db62563253834f35cfb992048c55fc1ddc22110903128fb20e98f07d6dfb",
    ),
    "368fbb68bd57629e01f785959f2ce46566d5553d457e6c3a3dec5bfe540e791b": (
        "v18-base", "english-master-v14", "02173bebe72dc08d2486d627812c7aa47343f308d409963fda8cbfddd3e38261",
    ),
    "5faa74da21c006142c76564693ed9e933277c533fd5da1f2bab2619618bfa271": (
        "v19-base", "english-master-v15", "f02929de164a9366b01d8a1f21ce0ffa6342d7a056f79fae6c935eba890926c3",
    ),
    "d0f4b6ce24922ab28c56bfd570e99df16cc4b4a486dea834116939a3a3c472a8": (
        "v21-base", "english-master-v16", "3da61fe97543bdb7d247261cc7f61413f6f1106b1c0782d32aae86c201bb4fb7",
    ),
    "bfdbaf22dc2f8a0f56dc65866cec41a5929b827959e303fa910392f0e5651252": (
        "v22-base", "english-master-v17", "a403bc954a23e5e7e018645da782d5bf44bea9aa608571242c0f8d3929280c37",
    ),
    "48ed7fb2fd3af73c4a93e589a75648c58b6781f0044e3b2bbcd988391f232a05": (
        "v23-base", "english-master-v18", "62990b8265b99df5aa584b786d3cc1a9206806e184ff96b3d020eaefd61d6842",
    ),
    "0e3c4ba5942f26e587884a6b5b1631caae1aa8a36743186176edd931962e5dd0": (
        "v24-base", "english-master-v19", "b4dcfaa53f4344f2c81ff73dbbad2b6f825c5e963a47ca294b8479627985edbc",
    ),
}
_HELP_BUILDS = {
    "v3": ("v7", "8b3cf4320e45f40c0807a06578e7ff7d67ce99214f03e098dd348fc971738a81"),
    "v4": ("v8", "69e7fe0750960be3bbb87b9970cb766301a9a888fd3bb4c1acf3572f91271d25"),
    "v5": ("v9", "8a67e5611f868be2e5134a2333bbe0faf8b3e879f53624a3d6580d88300809a0"),
    "v6": ("v10", "510b3580ce9d6e30ae89850f2f2ce2ef6ea63e8001df68d24076e73fee6f8fdd"),
    "v7": ("v11", "3e40ecbd73875fbe54f9a74f1d9e11a5e1e8a02773cc0443fec4c69f8beabfb3"),
    "v12-base": ("v12", "1f7e4ebf744b723d5e3c2bf811e3e83a748aeb435c4cf9b76be11960ff213d1c"),
    "v13-base": ("v13", "bb2630243ad30fea2413c2c3fb37d4f270d12f05a8f08ce6d8d435f3919e1f35"),
    "v14-base": ("v14", "de8093b732121bc77b02854621689ce1bf5e5e5491c2a78b6063ce5e7cff36d5"),
    "v15-base": ("v15", "c30ae255829a305dbc67a7596a7dfc822228000e8efe535a5c9b12f0fd26d9a7"),
    "v16-base": ("v16", "b33dc5d608889208392743aab5eafefc5762eb3b3691cf229feffc6a96f08c5e"),
    "v17-base": ("v17", "1bd9cfdb0018c23622a468315a27da6e5c10d97dae47cccd02ffac993369b7af"),
    "v18-base": ("v18", "0bdf82049d032a41f7d96cb524af87fb61bf44b27420a5c836ebbc1d52012cec"),
    "v19-base": ("v19", "e1d9dc5151c171f5572ceea208e1637b3cbfeac642784c6cbd3bdc7028d7c86c"),
    "v21-base": ("v21", "d95e1587c1515da9a1d93b531cead05bc213b47b9947a1f8481c548c3213ce69"),
    "v22-base": ("v22", "116e2019ac5196784b5da78f3b6ec5a645d105487b2d08902e64c1bcc7f06453"),
    "v23-base": ("v23", "2b7967b2ca85fe81af895f605d557583ef2ac9c7c0973ac588848c6e94f119e9"),
    "v24-base": ("v24", "e367c1dfbb2021dc599c9e730b8a9d8ac2aaf86003af0f5787d0d85d323a0329"),
}
_LIBRARY_MEMBER = "lib/x86/libktsys.so"
_KEYSTONE_VERSION = "0.9.2"
CAVE = 0x1D1CD0
END = 0x1D1E80
SITE = 0x97151
LINK_GOT = 0x1DA714
IDS = frozenset((1, 2, 4, 6, 7, 8, 9, 10, 12, 14, 18, 24, 28, 29, 30, 34))
ENTRY = 0x268000
PAGE = 0x1000
_HELP_SITE = 0xAC619
_HELP_LIST_CALLER_DELTA = 0x1AFC9F - 0x42F75C
_HELP_IMPORT_BINARY = 0x66850
_HELP_ARRAY = 0x5D8
_MASTER_ROW_COUNT = 0x20

FORM = b"/data/data/jp.furyu.tologra/dl/res/assets/english-master/%02d.bin\0"
MODE = b"rb\0"

FOPEN = 0x6B330
FCLOSE = 0x6B3B0
FREAD = 0x6B390
FERROR = 0x6CD20
MALLOC = 0x66790
FREE = 0x667A0
SPRINTF = 0x66C00
MEMCMP = 0x63510
DECODE = 0x66CA0
DESTRUCT = 0x99740
CONSTRUCT = 0x9A410

# This call site is inside the pinned offline master-download response path.
# Every other response and any missing or invalid sidecar use the original decoder.
SOURCE = f"""
    push ebp
    mov ebp, esp
    push ebx
    push edi
    sub esp, 0xe0

    mov eax, dword ptr [ebx-0x910]
    cmp dword ptr [esi+0x98], eax
    jne fallback
    mov eax, dword ptr [ebx-0x238]
    cmp dword ptr [esi+0x9c], eax
    jne fallback
    mov eax, dword ptr [esi+0xa8]
    test eax, eax
    jz fallback
    movzx ecx, word ptr [eax+0x52]
    cmp cx, word ptr [eax+0x50]
    jae fallback
    mov eax, dword ptr [eax+0x4c]
    test eax, eax
    jz fallback
    movzx ecx, word ptr [eax+ecx*2]
    cmp ecx, 34
    ja fallback
    mov dword ptr [esp+0x18], ecx
    mov eax, ecx
    shl eax, 6
    lea eax, [ebx+eax+HASH_DISP]
    cmp byte ptr [eax], 0
    je fallback
    mov dword ptr [esp+0x14], eax

    lea edi, [esp+0x28]
    mov dword ptr [esp], edi
    lea eax, [ebx+FORM_DISP]
    mov dword ptr [esp+4], eax
    mov dword ptr [esp+8], ecx
    call {SPRINTF:#x}
    mov dword ptr [esp], edi
    lea eax, [ebx+MODE_DISP]
    mov dword ptr [esp+4], eax
    call {FOPEN:#x}
    test eax, eax
    jz fallback
    mov edi, eax

    lea eax, [esp+0x28]
    mov dword ptr [esp], eax
    mov dword ptr [esp+4], 1
    mov dword ptr [esp+8], 72
    mov dword ptr [esp+0xc], edi
    call {FREAD:#x}
    cmp eax, 72
    jne close_fallback
    mov eax, dword ptr [esp+0x18]
    cmp dword ptr [esp+0x28], eax
    jne close_fallback
    lea eax, [esp+0x30]
    mov dword ptr [esp], eax
    mov eax, dword ptr [esp+0x14]
    mov dword ptr [esp+4], eax
    mov dword ptr [esp+8], 64
    call {MEMCMP:#x}
    test eax, eax
    jne close_fallback
    mov ecx, dword ptr [esp+0x2c]
    lea eax, [ecx-1]
    cmp eax, {MAX_REPLY_BYTES - 1:#x}
    ja close_fallback
    inc ecx
    mov dword ptr [esp], ecx
    call {MALLOC:#x}
    test eax, eax
    jz close_fallback
    mov dword ptr [esp+0x1c], eax
    mov dword ptr [esp], eax
    mov dword ptr [esp+4], 1
    mov ecx, dword ptr [esp+0x2c]
    inc ecx
    mov dword ptr [esp+8], ecx
    mov dword ptr [esp+0xc], edi
    call {FREAD:#x}
    mov dword ptr [esp+0x20], eax
    mov dword ptr [esp], edi
    call {FERROR:#x}
    mov dword ptr [esp+0x24], eax
    mov dword ptr [esp], edi
    call {FCLOSE:#x}
    or eax, dword ptr [esp+0x24]
    jnz free_fallback
    mov ecx, dword ptr [esp+0x2c]
    cmp ecx, dword ptr [esp+0x20]
    jne free_fallback
    mov edi, dword ptr [esp+0x1c]
    mov byte ptr [edi+ecx], 0

    lea eax, [esp+0x70]
    mov dword ptr [esp], edi
    mov dword ptr [esp+4], ecx
    mov dword ptr [esp+8], eax
    call sha256_hex
    lea eax, [esp+0x70]
    mov dword ptr [esp], eax
    lea eax, [esp+0x30]
    mov dword ptr [esp+4], eax
    mov dword ptr [esp+8], 64
    call {MEMCMP:#x}
    test eax, eax
    jne free_fallback

    mov ecx, dword ptr [ebp+8]
    mov eax, dword ptr [ecx+0x110]
    mov dword ptr [esp+0x24], eax
    mov dword ptr [ecx+0x110], edi
    mov dword ptr [esp], ecx
    mov eax, dword ptr [ebp+0xc]
    mov dword ptr [esp+4], eax
    call {DECODE:#x}
    movzx edi, al
    mov ecx, dword ptr [ebp+8]
    mov eax, dword ptr [esp+0x24]
    mov dword ptr [ecx+0x110], eax
    mov eax, dword ptr [esp+0x1c]
    mov dword ptr [esp], eax
    call {FREE:#x}
    test edi, edi
    jnz success

    mov eax, dword ptr [ebp+8]
    mov dword ptr [esp], eax
    call {DESTRUCT:#x}
    mov eax, dword ptr [ebp+8]
    mov dword ptr [esp], eax
    mov eax, dword ptr [esp+0x24]
    mov dword ptr [esp+4], eax
    call {CONSTRUCT:#x}
    jmp fallback

free_fallback:
    mov eax, dword ptr [esp+0x1c]
    mov dword ptr [esp], eax
    call {FREE:#x}
    jmp fallback

close_fallback:
    mov dword ptr [esp], edi
    call {FCLOSE:#x}

fallback:
    lea esp, [ebp-8]
    pop edi
    pop ebx
    pop ebp
    jmp {DECODE:#x}

success:
    mov eax, edi
    lea esp, [ebp-8]
    pop edi
    pop ebx
    pop ebp
    ret
"""


def _assemble_help(state: Path, address: int, blob_address: int, blob_size: int) -> bytes:
    # CYHelpList::CreateHelpList allocates its item array using the master
    # count immediately after its first call to the singleton. Detect that
    # exact caller using its return address minus its saved PIC GOT base.
    # Both addresses relocate together in libspsys.so.
    source = f"""
        mov eax, dword ptr [ebp+4]
        sub eax, dword ptr [ebp-4]
        cmp eax, {_HELP_LIST_CALLER_DELTA:#x}
        jne resume
        test esi, esi
        jz resume
        lea ecx, [esi+{_HELP_ARRAY:#x}]
        cmp dword ptr [ecx+{_MASTER_ROW_COUNT:#x}], 0
        jne resume
        mov dword ptr [esp], ecx
        lea eax, [ebx+{blob_address - LINK_GOT:#x}]
        mov dword ptr [esp+4], eax
        mov dword ptr [esp+8], {blob_size}
        call {_HELP_IMPORT_BINARY:#x}
    resume:
        mov eax, esi
        lea esp, [ebp-0xc]
        jmp {_HELP_SITE+5:#x}
    """
    assembler = _load_assembler(state)
    code, _ = assembler.asm(source, addr=address, as_bytes=True)
    return code


def _pack(table_id: int, raw_body: bytes) -> bytes:
    if table_id not in IDS:
        raise ValueError(f"Unexpected pinned offline master ID {table_id}.")
    if not 1 <= len(raw_body) <= MAX_REPLY_BYTES:
        raise ValueError(f"Master {table_id} has an invalid sidecar size.")
    if raw_body.translate(None, b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"):
        raise ValueError(f"Master {table_id} contains invalid Base64url characters.")
    header = struct.pack("<II", table_id, len(raw_body))
    digest = hashlib.sha256(raw_body).hexdigest().encode("ascii")
    return header + digest + raw_body


def _load_assembler(state: Path):
    engine = sys.modules.get("keystone")
    if engine is None:
        if (PROJECT / "runtime" / "portable.txt").is_file():
            engine = importlib.import_module("keystone")
        else:
            engine = _install_assembler(state)
    if getattr(engine, "__version__", None) != _KEYSTONE_VERSION:
        raise ValueError("The localization assembler does not match the pinned Keystone engine.")
    return engine.Ks(engine.KS_ARCH_X86, engine.KS_MODE_32)


def _install_assembler(state: Path):
    packages = directory(state / "localization" / "python")
    target = packages / "keystone"
    if not target.is_dir():
        with tempfile.TemporaryDirectory(dir=packages, prefix=".keystone-") as scratch:
            subprocess.run(
                [
                    sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                    "--only-binary=:all:", "--no-deps", "--target", scratch,
                    f"keystone-engine=={_KEYSTONE_VERSION}",
                ],
                check=True,
            )
            try:
                (Path(scratch) / "keystone").rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    directory(target)
    sys.path.insert(0, str(packages))
    try:
        engine = importlib.import_module("keystone")
    finally:
        sys.path.pop(0)
    if not engine.__file__ or Path(engine.__file__).resolve().parent != target:
        raise ValueError("The localization assembler did not load from the prepared dependency directory.")
    return engine


def _assemble(sidecars: dict[int, bytes], state: Path, form: bytes) -> bytes:
    hashes = bytearray(35 * 64)
    for table_id, sidecar in sidecars.items():
        hashes[table_id * 64:(table_id + 1) * 64] = sidecar[8:72]

    assembler = _load_assembler(state)
    code_size = 0
    for _ in range(4):
        form_dist = ENTRY + code_size - LINK_GOT
        mode_dist = form_dist + len(form)
        hash_dist = mode_dist + len(MODE)
        sha_const_dist = hash_dist + len(hashes)
        text = (
            (SOURCE + SHA256_ASM).replace("FORM_DISP", f"{form_dist:#x}")
            .replace("MODE_DISP", f"{mode_dist:#x}")
            .replace("HASH_DISP", f"{hash_dist:#x}")
            .replace("SHA_CONST_DISP", f"{sha_const_dist:#x}")
            .replace("+-", "-")
        )
        code, _ = assembler.asm(text, addr=ENTRY, as_bytes=True)
        if len(code) == code_size:
            break
        code_size = len(code)
    else:
        raise ValueError("Offline catalog assembler did not converge.")
    return code + form + MODE + hashes + TABLES


def _read_original(apk: Path) -> bytes:
    with verified_revival_apk(apk) as archive:
        members = [member for member in archive.infolist() if member.filename == _LIBRARY_MEMBER]
        if len(members) != 1:
            raise ValueError("Expected one x86 library in the pinned Revival APK.")
        body = archive.read(members[0])
    if hashlib.sha256(body).hexdigest() != STOCK_LIBRARY_SHA256:
        raise ValueError("Input native library differs from the pinned Revival v014 x86 library.")
    return body


def _up_page(value: int) -> int:
    return (value + PAGE - 1) & -PAGE


def _patch(
    original: bytes, sidecars: dict[int, bytes], state: Path, *, form: bytes = FORM, with_help: bool = False
) -> bytes:
    if (
        original[SITE:SITE + 5] != bytes.fromhex("e84afbfcff")
        or original[CAVE:END] != bytes(END - CAVE)
        or struct.unpack_from("<I", original, 0x1c)[0] != 0x34
        or struct.unpack_from("<HH", original, 0x2a) != (32, 8)
    ):
        raise ValueError("The master-download call site or ELF header differs from the pinned x86 library.")
    phdrs = [struct.unpack_from("<8I", original, 0x34 + i * 32) for i in range(8)]
    if (
        phdrs[:3] != [
            (6, 0x34, 0x34, 0x34, 0x100, 0x100, 4, 4),
            (1, 0, 0, 0, CAVE, CAVE, 5, PAGE),
            (1, END, 0x1d2e80, 0x1d2e80, 0xa558, 0x94a0c, 6, PAGE),
        ]
        or _up_page(phdrs[2][2] + phdrs[2][5]) != ENTRY
    ):
        raise ValueError("The program headers differ from the pinned Revival v014 x86 library.")
    body = _assemble(sidecars, state, form)
    if with_help:
        if original[_HELP_SITE:_HELP_SITE + 5] != bytes.fromhex("89f08d65f4"):
            raise ValueError("The master manager return site differs from the pinned x86 library.")
        help_rows = offline_help_binary()
        help_rows_address = ENTRY + len(body)
        help_entry = help_rows_address + len(help_rows)
        body += help_rows + _assemble_help(state, help_entry, help_rows_address, len(help_rows))
    if len(body) > (2 if with_help else 1) * PAGE:
        raise ValueError("The English master decoder exceeds its allotted ELF segment.")
    full_size = 9 * 32
    if CAVE + full_size > END:
        raise ValueError("The ELF program header table exceeds its allotted range.")
    second_rx_offset = _up_page(len(original))
    phdrs[0] = (6, CAVE, CAVE, CAVE, full_size, full_size, 4, 4)
    phdrs[1] = (1, 0, 0, 0, CAVE + full_size, CAVE + full_size, 5, PAGE)
    phdrs.append((1, second_rx_offset, ENTRY, ENTRY, len(body), len(body), 5, PAGE))
    candidate = bytearray(original)
    candidate[SITE + 1:SITE + 5] = struct.pack("<i", ENTRY - (SITE + 5))
    if with_help:
        candidate[_HELP_SITE:_HELP_SITE + 5] = b"\xe9" + struct.pack("<i", help_entry - (_HELP_SITE + 5))
    struct.pack_into("<I", candidate, 0x1c, CAVE)
    struct.pack_into("<H", candidate, 0x2c, len(phdrs))
    candidate[CAVE:CAVE + full_size] = b"".join(struct.pack("<8I", *header) for header in phdrs)
    candidate.extend(bytes(second_rx_offset - len(candidate)))
    candidate.extend(body)
    return bytes(candidate)


def prepare_offline_catalog_native(
    state_root: Path, revival_apk: Path, english_catalog: Path, *,
    with_help: bool = False, with_quest_text: bool = False,
) -> Path:
    """Build or verify the stock/English library pair and the matching pinned sidecars."""
    state = state_root.resolve()
    replies = embedded_master_replies(revival_apk, english_catalog, with_quest_text=with_quest_text)
    if replies.keys() != IDS:
        raise ValueError("The English offline catalog does not contain the pinned text tables.")
    sidecars = {table_id: _pack(table_id, reply) for table_id, reply in sorted(replies.items())}
    headers = b"".join(sidecar[:72] for sidecar in sidecars.values())
    build = _BUILDS_BY_SIDECAR_HEADERS.get(hashlib.sha256(headers).hexdigest())
    if build is None:
        raise ValueError("The English catalog replies differ from the verified Revival v014 sidecars.")
    version, asset_directory, english_sha256 = build
    if with_help:
        help_build = _HELP_BUILDS.get(version)
        if help_build is None:
            raise ValueError("Offline Help requires a verified English catalog with Help support.")
        version, english_sha256 = help_build
    root = state / "localization" / "offline-catalog" / version
    stock_path = root / "stock" / "libktsys.so"
    english_path = root / "english" / "libktsys.so"
    stock = _read_original(revival_apk)
    if english_path.resolve() != english_path:
        raise ValueError(f"Cannot stage the English library through a redirected path: {english_path}")
    form = FORM.replace(b"/english-master/", f"/{asset_directory}/".encode("ascii"))
    if english_path.is_file():
        english = english_path.read_bytes()
    else:
        english = _patch(stock, sidecars, state, form=form, with_help=with_help)
        if version in ("v21-base", "v21", "v22-base", "v22", "v23-base", "v23", "v24-base", "v24"):
            english = localize_energy_notice(english)
    if hashlib.sha256(english).hexdigest() != english_sha256:
        raise ValueError("The English library differs from the verified Revival v014 build.")

    members = {
        stock_path: stock,
        **{
            root / "english" / asset_directory / f"{table_id:02d}.bin": sidecar
            for table_id, sidecar in sidecars.items()
        },
        english_path: english,
    }
    # Verify existing files before publishing.
    for path, content in members.items():
        if path.resolve() != path:
            raise ValueError(f"Cannot stage localization through a redirected path: {path}")
        if path.exists():
            preserve_matching_archive(path, content)
    for path, content in members.items():
        directory(path.parent)
        write_file(path, content, preserve=True)
    if version == "v24":
        _prepare_startup_cache(root, "stock", stock)
        _prepare_startup_cache(root, "english", english)
    return root


def _prepare_startup_cache(root: Path, edition: str, library: bytes) -> Path:
    target = root / "cache-v2" / edition / "libktsys.so"
    if target.resolve() != target:
        raise ValueError(f"Cannot stage the Offline startup cache through a redirected path: {target}")
    directory(target.parent)
    write_file(target, patch_offline_startup_draw(patch_offline_startup_cache(library)), preserve=True)
    return target.parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--revival-apk", type=Path, required=True)
    catalog = parser.add_mutually_exclusive_group(required=True)
    catalog.add_argument("--english-catalog", type=Path)
    catalog.add_argument("--stock-cache", action="store_true")
    parser.add_argument("--with-help", action="store_true")
    parser.add_argument("--with-quest-text", action="store_true")
    args = parser.parse_args()
    if args.stock_cache and (args.with_help or args.with_quest_text):
        parser.error("The English catalog is required for English Help or quest text.")
    try:
        if args.stock_cache:
            root = _prepare_startup_cache(
                args.state_root.resolve() / "localization" / "offline-catalog" / "v24", "stock",
                _read_original(args.revival_apk),
            )
        else:
            root = prepare_offline_catalog_native(
                args.state_root, args.revival_apk, args.english_catalog,
                with_help=args.with_help, with_quest_text=args.with_quest_text,
            )
    except (ImportError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Offline catalog setup failed: {error}\n")
    print(root)


if __name__ == "__main__":
    main()
