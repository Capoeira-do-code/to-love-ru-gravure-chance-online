"""Stage the managed menus and photo readback in a shared x86 extension."""

from hashlib import sha256
from struct import pack, pack_into, unpack_from

from native_startup_draw import call_instruction


_GOT = 0x42F75C
_RX_HEADER = 0x54
_LIMIT = 0x418AC0
_HUD_SITE = 0x19A9AB
_GACHA_SITE = 0x17DFF5
_SHOP_ROW_SITE = 0x1D58B6
_DIALOG_SITE = 0x1D3925
_HUD = bytes.fromhex("05b0010000804e2c088b8ec40000008b1189442404890c24c744240800000000"
                     "ff524c8b83f8f7ffff894618c7461c00000000")
_GACHA = bytes.fromhex("8b8e6c1000008b8974020000bab001000003510483ec085250e8dd35f2ff83c410")
_DIALOG = bytes.fromhex("c744240454010000e88e05edff8b45088b8078020000890424c744240455010000e825c3ecff")
_DIGESTS = {
    "a066ca8138083d3cbf5f049e93f881d59591247a9fd82750ef536f768a0fc025":
        "bd5eb383747a7e16459eb3f77a6a4ecad4f7a7e6877aeba7666e4f8a3c86b373",
    "bc05dbe1437abe5b53b7fb543842854ae41e3c07dde21258d74ad8ff28eeadaf":
        "c1e43c2a0f52f94decdfcac4af55d833d78b89ebe537987d95d9cfd317dd4e8d",
    "9e853178d976c688312571e31d196dd2794823054203e9dfcab56aa218b44a84":
        "f650726773d319b2845708e8505a8c84a086a6c762db0a33ec7cf9118735a9f9",
    "c105019d00f4e836cafc40b231856b0ddc7aee51b286db0740bf22f2e78da035":
        "94047d58e428e696eaaa5c3eca5bf349fef7efb87d40665c027d40c04ef537f6",
    "9b24d28db1f2ea7072ad5e40fe115d22865f97ad0c57cc8b9409b24e166013a6":
        "fa62d5c33b1dea88cc75781f7bf1ae66f4be5634369f186e66cdcbe50609eac3",
    "fc06cfbbba76e42a288f3cdae1fdc6042b3ac66bcb4abe207f12a2944c9a0d71":
        "c8a7d5e4781edffb5b49dd1b5c542f5ff07167c5f2f56d850d13214e9816bdab",
    "2d236d988c9db5af48e58914cdd6bb98a0c5c28712cbdfe6ddc646e5ff8ddc3c":
        "f0c336d4a1b1461113e5f5c93279df7a3a31f510b4a41c617624f4b66cb2cb5f",
    "d494b38c2ceeb668e75a0892f5760b6d503a71f5ed811875fddb4d7f451f6d16":
        "80ac482f0ad6dd1a2b32eada00fb402e4b7d897feea225480a880619146914a4",
    "f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981":
        "74b4571953957e4f10a08b3201b0c943b881217d96f7d3d6893972a142f7bf7f",
    "78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99":
        "0e42a29475e631e38751af5c6a6c8a42f7ace7c368c65dcfcd744f9f0038c991",
    "9d72a653ffcf067609f1740bc9f60a0c74509410fb95a7a2929bf0c254681750":
        "f427d86b1a3ff02ac13cb29cb03d7f69134470fa0061eadada2151bd7886cf9e",
    "d353c859089e6994a570c923e4fc1658268c01350b30f3a20ee91b8753622eb8":
        "6710cd2003bf9e11cef7ba2f760570ae6bfe4fbd3ae68781b526f51f577fdb16",
}


# Generated once from native_shop_entry.s with Keystone x86 32-bit.
# No runtime assembler or network dependency for either language.
_BASE = 0x449000
_PROGRAM = 0x34
_SIGNALS = "/data/data/jp.furyu.tologra/files/workshop-shop.bin"
_CODE = (
    ("common", 0x449000, bytes.fromhex(
        "8d83b4a00100eb08"
    )),
    ("common", 0x449010, bytes.fromhex(
        "5589e583e4f083ec10e8e2040000c7839467010080970600e853000000c9c3"
    )),
    ("common", 0x449040, bytes.fromhex(
        "8d83c4a00100eb38"
    )),
    ("common", 0x449060, bytes.fromhex(
        "8d836ca10100eba8"
    )),
    ("common", 0x449080, bytes.fromhex(
        "5589e583e4f083ec10c70424040000008d8ba4a00100894c2404894424088964240ce82910c5ffc9c3"
    )),
    ("common", 0x449100, bytes.fromhex(
        "83bb9467010000747dff8b94670100f6839467010007756e6083ec2c8dbbe4a001008d8b64a10100893c24894c2404e8"
        "3c10c5ff85c0744a89c68d442410890424c744240401000000c74424080d0000008974240ce85610c5ff89342489c6e8"
        "2c10c5ff83fe0c75118b4424108b4c24148b542418e886010000893c24e84e10c5ff83c42c61e93503c5ff"
    )),
    ("common", 0x449200, bytes.fromhex(
        "837c2404000f85a0000000837c2408000f8595000000817c2418011400000f8587000000817c240c00040000757d817c"
        "24101c0700007573817c24140819000075695589e5575683e4f083ec208b7d2031f6b81c07000029f0b90800000039c8"
        "0f4fc1c704240000000089742404c7442408000400008944240cc744241008190000c744241401140000897c2418e8dd"
        "07c5ff83c60881c70080000081fe1c0700007cae8d65f85e5f5dc3e9c007c5ff"
    )),
    ("connected", 0x449300, bytes.fromhex(
        "5589e583e4f083ec1083f8017507e83d94c5ffeb2683f8027521e8b15ac5ff85c07418890424c7442404d8ef0000c744"
        "240853565247e84568c5ffc9c3"
    )),
    ("common", 0x449400, bytes.fromhex(
        "83bb94670100000f8ff3fcffffff8b94670100f683946701000f750fc7839467010001000000e9d5fcffffe99000c5ff"
    )),
    ("connected", 0x449440, bytes.fromhex(
        "85c00f849b89d6fff68394670100070f858e89d6ffe86650c5ff8b8e300200008b4908894c2404890424e89160c5ff3b"
        "863c0200000f846889d6ffe98888d6ff"
    )),
    ("connected", 0x449500, bytes.fromhex(
        "c3"
    )),
    ("offline", 0x449300, bytes.fromhex(
        "83f8ff750909d10f84f3010000c385c00f848200000083f802770b85c9750783faff757431d283f803746d83f8047468"
        "81f9ffc99a3b776039ca775c6083ec0c89c689cf891424e87401c5ff81b8ac0300008f000000753c8b88b403000085c9"
        "743231d28b049185c07429397008750589780ceb1183fe05750c8378080475068b2c2489680c4281fa8f00000072d5e8"
        "6c01000083c40c61c3"
    )),
    ("offline", 0x449500, bytes.fromhex(
        "6081ec9c040000e8b4ffc4ff81b8ac0300008f00000075708bb0b403000085f6746631ff8b04be85c0745d8b48088b50"
        "0c894cfc108954fc144781ff8f00000072e28d8324a101008d8b68a10100890424894c2404e8160cc5ff85c0742a89c7"
        "8d442410890424c744240401000000c744240878040000897c240ce8400cc5ff893c24e8080cc5ff81c49c04000061c3"
    )),
    ("common", 0x449600, bytes.fromhex(
        "5589e583e4f083ec108d83a4a101008d8b64a10100890424894c2404e84f0bc5ff85c0740d890424e8630bc5ffb80100"
        "0000c9c3"
    )),
    ("common", 0x449640, bytes.fromhex(
        "89c6e8b9ffffff85c07431f30f108614020000f30f5c8600020000f30f58c00f2e8608020000720ae893f9ffffe973c2"
        "d8ffe8e9f9ffffe969c2d8ff8b8308faffffe94dc2d8ff"
    )),
    ("connected", 0x4496A0, bytes.fromhex(
        "e85bffffff85c00f8553f9ffff837e3c04742d83ec0c893424c7442404d8ef0000c744240853565247e8b264c5ff83c4"
        "0cc3"
    )),
    ("offline", 0x4496A0, bytes.fromhex(
        "e85bffffff85c00f8553f9ffffeb31"
    )),
    ("common", 0x4496E0, bytes.fromhex(
        "89f0eb3c"
    )),
    ("common", 0x449700, bytes.fromhex(
        "50e8fafeffff85c0580f85f1f8ffffeb0f"
    )),
    ("common", 0x449720, bytes.fromhex(
        "83ec0c890424c74424043cf00000c744240800000000e84564c5ff83c40cc3"
    )),
    ("offline", 0x449760, bytes.fromhex(
        "e89bfeffff85c0740ae8d2f8ffffe92bf8d4ffc7042458000000e9f1f7d4ff"
    )),
    ("connected", 0x449760, bytes.fromhex(
        "8b7508e9499be1ff"
    )),
)


def _extend(image, connected, english):
    """Add the menu code after Home if present. No writable code pages."""
    block = bytearray(0x800)
    for edition, address, payload in _CODE:
        if edition in ("common", "connected" if connected else "offline"):
            position = address - _BASE
            block[position:position + len(payload)] = payload
    from offline_inventory import SNAPSHOT
    block.extend(pack("<16s16s32s64s64s4s4s", b"GrvMenu", b"online-shop" if connected else b"offline-shop",
                      b"offline-transfer", _SIGNALS.encode(), SNAPSHOT.encode(), b"rb", b"wb"))
    block.extend(b"online-items\0" if connected else b"offline-items\0")
    block = block.ljust(0x900, b"\0")
    block.extend(pack("<64s", b"/data/data/jp.furyu.tologra/files/workshop-window"))
    if not connected:
        message = ("Transfer Data requires a server.\nYour offline save stays on this device." if english else
                   "データ引き継ぎはオンライン専用です。\nこの端末にオフラインのデータが残ります。")
        block.extend(message.encode() + b"\0")

    def header(index):
        return unpack_from("<8I", image, _PROGRAM + index * 32)

    def store(index, fields):
        pack_into("<8I", image, _PROGRAM + index * 32, *fields)

    count = unpack_from("<H", image, 0x2C)[0]
    rw = list(header(2))
    if (count not in (8, 9) or rw[:3] != [1, 0x418AC0, 0x419AC0] or rw[2] + rw[5] > 0x445EF0
            or len(image) > 0x437000):
        raise ValueError("The menu data segment differs from this release.")
    rw[5] = 0x445EF4 - rw[2]  # 4-byte reply timer, zero-initialized
    store(2, rw)
    if count == 8:
        # Relocate the two Android ELF notes intact to make room for a third
        # load header. Home editions already moved the notes and added RX.
        note = header(4)
        if note[:6] != (4, 0x134, 0x134, 0x134, 0xBC, 0xBC):
            raise ValueError("Unexpected Android build notes.")
        put = (len(block) + 15) & -16
        block = block.ljust(put, b"\0") + image[note[1]:note[1] + note[4]]
        for index in (1, 2):
            section = unpack_from("<I", image, 0x20)[0] + index * 0x28
            relative = unpack_from("<I", image, section + 16)[0] - note[1]
            if not 0 <= relative < note[4]:
                raise ValueError("Unexpected menu note section.")
            pack_into("<II", image, section + 12, _BASE + put + relative, 0x437000 + put + relative)
        for index in range(7, 2, -1):
            store(index + 1, header(index))
        store(5, (4, 0x437000 + put, _BASE + put, _BASE + put, *note[4:]))
        store(0, (6, _PROGRAM, _PROGRAM, _PROGRAM, 288, 288, 4, 4))
        pack_into("<H", image, 0x2C, 9)
        offset, address = 0x437000, _BASE
    else:
        if header(3)[:4] != (1, 0x435000, 0x447000, 0x447000):
            raise ValueError("Unexpected Home extension.")
        offset, address = 0x435000, 0x447000
    size = 0x437000 + len(block) - offset
    store(3, (1, offset, address, address, size, size, 5, 4096))
    # Android 6 requires a trailing byte after the mapped segment.
    return bytes(image).ljust(0x437000, b"\0") + block + b"\0"


def _catalog(connected, english):
    # The puzzle has no MenuHUD. Keep its one-button close/resume callback.
    body = ("Open the shop after the quest." if english else "クエスト後にショップを開いてください。")
    if not connected:
        body = ("Eggs     120 Coins each\nSmall gear     300 Coins each\n"
                "Charge 10/20/30     250/430/600\nMemory/Premium Film   500/850\n"
                "Open the desktop launcher for free items."
                if english else
                "エッグ各色　120コイン\n小型機材　各300コイン\n回復10/20/30　250/430/600\n"
                "フィルム2種　500/850\n無料アイテムはPC版ランチャーから。")
    title = "Item Shop" if english else "アイテムショップ"
    return (title + "\0").encode(), (body + "\0").encode()


def _emit(data, connected, english):
    image = bytearray(data)

    def replace(site, original, code):
        if len(code) > len(original) or image[site:site + len(original)] != original:
            raise ValueError(f"Unexpected native instructions at {site:#x}.")
        image[site:site + len(original)] = code.ljust(len(original), b"\x90")

    # CFrameBufferRender::RenderToBuffer_End normally reads 7.1 MiB at once
    # on shutter release, slowing subsequent 3D draws in the emulator. Keep
    # the original worker and glFinish, but read back the same RGBA rows in
    # 32 KiB bands. Other dimensions and formats use the original GL call.
    replace(0xB2D18, call_instruction(0xB2D18, 0x99A70), call_instruction(0xB2D18, _BASE + 0x200))

    # The HUD + and Gacha shortcut must not queue a Gacha task or leave the
    # native billing overlay running. Keep the current menu and return normally.
    for site, original, target in ((_HUD_SITE, _HUD, 0x6A0), (_GACHA_SITE, _GACHA, 0x700)):
        replace(site, original, call_instruction(site, _BASE + target))
    replace(0x19A100, call_instruction(0x19A100, 0x994C0), call_instruction(0x19A100, _BASE + 0x400))

    # Split the first Shop row only when the desktop bridge is present.
    # Do not change any other row, including the native Check Gems action.
    replace(_SHOP_ROW_SITE, bytes.fromhex("8b8308faffffeb16"),
            b"\xe9" + pack("<i", _BASE + 0x640 - _SHOP_ROW_SITE - 5))

    if connected:
        # CYItemPanel::SetupItem receives the same master while the Items
        # list is open. Refresh just the row if its server count changes.
        replace(0x1B1CC4, bytes.fromhex("0f8419010000"), b"\x0f\x84" + pack("<i", _BASE + 0x440 - 0x1B1CCA))
        # CTTaskTitle already checks the merged SysInfoGetList row count.
        # Only zero goes directly to Close. The separate path for a nonempty
        # list with no unread entries must still open the native Notice list.
        replace(0x264188, bytes.fromhex("0f84b9010000"), b"\x0f\x84" + pack("<i", _BASE + 0x760 - 0x26418E))
        # The transfer dialog retry case was resubmitting TakeoverEntry after
        # every network-error OK. Return via the existing close/delete state.
        retry = _GOT - 0x151938 + 2 * 4
        replace(retry, pack("<i", 0x197619 - _GOT), pack("<i", 0x19759A - _GOT))
    else:
        # Offline has no transfer service. Notify the launcher, leave the
        # Other menu usable, and route title redemption through its cancel path.
        replace(0x198F69, bytes.fromhex("c7042458000000"), b"\xe9" + pack("<i", _BASE + 0x760 - 0x198F6E))
        # Without a Windows bridge the original confirmation is now an OK-only
        # message. Never index a second button or start a network operation.
        replace(0x197392, bytes.fromhex("8d8308eee9ff"), bytes.fromhex("8d834ebbe9ff"))
        replace(0x1973B9, bytes.fromhex("c744240c02000000"), bytes.fromhex("c744240c01000000"))
        label = bytes.fromhex("8d83e4a1010089442404")
        label += call_instruction(0x1973D7 + len(label), 0x99400) + bytes.fromhex("89f0")
        replace(0x1973D7, bytes.fromhex("c74424043d000000e88c88f0ff8b45088b404c"), label)
        replace(0x197422, bytes.fromhex("0f8487010000"), b"\x0f\x84" + pack("<i", 0x19766F - 0x197428))
        cancel = call_instruction(0x261D51, _BASE + 0x40) + bytes.fromhex("31c0")
        cancel += b"\xe9" + pack("<i", 0x26382A - (0x261D51 + len(cancel) + 5))
        replace(0x261D51, bytes.fromhex("83ec0c68a0020000e82275e3"), cancel)

    # Legacy modal entry points during battle have a one-button
    # native dialog lifecycle. Point Open at that view directly, before any
    # billing calls. Replace both message lookups with local display text.
    replace(0x1D2FD1, bytes.fromhex("8b83b4f9ffff"), bytes.fromhex("8b83ccf9ffff"))
    title, body = _catalog(connected, english)
    rx = unpack_from("<8I", data, _RX_HEADER)
    start = rx[4]
    end = start + len(title) + len(body)
    if (rx != (1, 0, 0, 0, start, start, 5, 4096) or end > _LIMIT
            or unpack_from("<II", data, _RX_HEADER + 32) != (1, _LIMIT) or any(data[start:end])):
        raise ValueError("The native shop caption storage is unavailable.")
    image[start:end] = title + body
    pack_into("<II", image, _RX_HEADER + 16, end, end)
    text = b""
    for location, function in ((start, 0x9E900), (start + len(title), 0x99400)):
        text += b"\x8d\x83" + pack("<i", location - _GOT) + bytes.fromhex("89442404 893424")
        text += call_instruction(_DIALOG_SITE + len(text), function)
    replace(_DIALOG_SITE, _DIALOG, text)
    return _extend(image, connected, english)


def patch_shop_entry(data: bytes, *, connected: bool, english: bool) -> bytes:
    expected = _DIGESTS.get(sha256(data).hexdigest())
    if expected is None:
        raise ValueError("Buy requires a verified native menu library.")
    output = _emit(data, connected, english)
    if sha256(output).hexdigest() != expected:
        raise ValueError("The Buy menu does not match the selected edition and language.")
    return output
