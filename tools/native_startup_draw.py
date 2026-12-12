"""Keep automatic startup dialogs off the native CY draw tree."""

from struct import pack


CHECK_DIALOG_CONSTRUCTOR = 0x683E0
CHECK_DIALOG_SITES = (0xDB1A4, 0xDC053)
PROGRESS_DIALOG_CONSTRUCTOR = 0x6A4B0
PROGRESS_DIALOG_SITES = (0xDB481, 0xDC2A7)
WARM_CACHE_FLAG = 2


def call_instruction(address: int, target: int) -> bytes:
    return b"\xe8" + pack("<i", target - address - 5)


def quiet_startup_dialog_instructions(address: int, *, bundled_progress: bool = False) -> bytes:
    # Forward the original constructor's stack arguments with 16-byte alignment.
    prefix = bytes.fromhex("5589e583ec180f1045080f110424")
    constructor = PROGRESS_DIALOG_CONSTRUCTOR if bundled_progress else CHECK_DIALOG_CONSTRUCTOR
    code = prefix + call_instruction(address + len(prefix), constructor)

    # KtDialog registers the CYWindow at +0xA4 on the native scene's draw tree.
    # SQM_Open normally enables drawing every frame, then clears the animation
    # flag and writes sequence 0x79 with zero substate. Complete that visual
    # opening here with drawing disabled. Normal execution and closure still run.
    scene = bytes.fromhex("8b45088b80a400000085c0")
    flags = bytes.fromhex("80a0fb010000be")
    open_state = bytes.fromhex("b979000000660f6ec1f30f7f8024020000c7804c02000000000000")
    hide = scene + bytes((0x74, len(flags + open_state))) + flags + open_state
    if bundled_progress:
        # The enclosing Main_API/Main_CDN frame supplies TaskServerDataDownload.
        # A cache match and exactly one unit of work mean only bundled Master 27.
        warm = bytes.fromhex("8b45008b400880b88e000000") + bytes((WARM_CACHE_FLAG,))
        single_master = bytes.fromhex("83787801")
        code += warm + bytes((0x75, len(single_master) + 2 + len(hide)))
        code += single_master + bytes((0x75, len(hide)))
    return code + hide + b"\xc9\xc3"
