"""Stage English text for the two verified Android x86 libraries."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from prepare_local_data import PROJECT, directory, write_file
from revival_catalog import REVIVAL_APK_SHA256, REVIVAL_APK_SIZE


PAUSE_LIBRARY_MEMBER = "lib/x86/libspsys.so"
PAUSE_LIBRARY_SIZE = 4_408_564
PAUSE_RODATA_RANGE = (0x2CA540, 0x3A303C)
PAUSE_PATCHED_BYTE_COUNT = 65
_GOT_BASE = 0x42F75C
_ELF_HEADER = struct.Struct("<16sHHIIIIIHHHHHH")
_SECTION = struct.Struct("<10I")


@dataclass(frozen=True, slots=True)
class PauseLibrary:
    folder: str
    apk_size: int
    apk_sha256: str
    elf_sha256: str
    patched_sha256: str


PAUSE_STOCK = PauseLibrary(
    "stock",
    67_529_719,
    "8b499ebece74b5224eddc4a2ab28a298e414e1418e105cc29d313fa91cfe9c42",
    "590b086cf0ce7345554026a22c219f577688034bc6a2090d62e13cf97d4d4f2e",
    "80615b629ba1a0eed6cd34a1aba3324ee241afdb032c35ef8c9b3952689086a4",
)
PAUSE_OFFLINE = PauseLibrary(
    "offline",
    REVIVAL_APK_SIZE,
    REVIVAL_APK_SHA256,
    "05857521b341b02ed97eda74a602bfb967eb7611ae11ac343da211b18e2c4864",
    "5856859cec4180196200ecdf7ee5634c4a5311d783debd0c1542ba4ed81bf64e",
)


@dataclass(frozen=True, slots=True)
class PauseTextSlot:
    offset: int
    reference: int
    japanese: str
    english: str


PAUSE_TEXT_SLOTS = (
    PauseTextSlot(0x2D22B6, 0x24488C, "本当に諦めますか\uff1f", "Give up this quest?"),
    PauseTextSlot(0x2D27AA, 0x256F21, "エリア  %s", "Area %s"),
    PauseTextSlot(0x2D27B8, 0x256F4A, "ステージ  %s", "Stage %s"),
    PauseTextSlot(0x2D27C9, 0x256F64, "バトル", "Battle"),
)

_MENU_FORMATS = (
    PauseTextSlot(0x2CE600, 0x1456C3, "$CR「R」以上のアイテムが含まれています。", "$CRIncludes items rated R or higher."),
    PauseTextSlot(0x2CE806, 0x1590D7, "親密度%dで開放", "Requires %d Affinity"),
    PauseTextSlot(0x2CEA28, 0x16ECF7, "残り6日12時間", "6d 12h left"),
    PauseTextSlot(0x2CEA70, 0x168303, "あと %02d:%02d", "%02d:%02d"),
    PauseTextSlot(0x2CEAD9, 0x16C71B, "ランキング報酬", "Ranking Rewards"),
)
_MENU_CONTROLS = re.compile(rb"%[0-9]*d|\$CR")
_MENU_INPUT_HASHES = {
    "stock": "635e7b904e103c434896be92378b8404c82186edb20a070f25034341f862062c",
    "offline": "ee51def511a3872cdf5ea6d1228c2a39d8b9afafb45cbb42f195c2127ce56198",
}
_MENU_OUTPUT_HASHES = {
    "stock": "6e50250d48a20c89d22848817d9ebdafe194d7059ca7df25652dc279e508c77b",
    "offline": "7f023a0b0fecf78550d80a701a6bea4aeca33ed4445732eee9ee0a92285c5270",
}


def _read_pinned_library(apk: Path, variant: PauseLibrary) -> bytes:
    with apk.open("rb") as source:
        if source.seek(0, 2) != variant.apk_size:
            raise ValueError(f"Unexpected size for the {variant.folder} APK: {apk}")
        source.seek(0)
        if hashlib.file_digest(source, "sha256").hexdigest() != variant.apk_sha256:
            raise ValueError(f"Unexpected SHA-256 for the {variant.folder} APK: {apk}")
        source.seek(0)
        with ZipFile(source) as archive:
            entries = [entry for entry in archive.infolist() if entry.filename == PAUSE_LIBRARY_MEMBER]
            if len(entries) != 1 or entries[0].file_size != PAUSE_LIBRARY_SIZE:
                raise ValueError(f"Unexpected {PAUSE_LIBRARY_MEMBER} member in {apk}")
            return archive.read(entries[0])


def _verify_rodata(data: bytes) -> None:
    header = _ELF_HEADER.unpack_from(data)
    if header[0][:7] != b"\x7fELF\x01\x01\x01" or header[1:4] != (3, 3, 1):
        raise ValueError("Expected a little-endian x86 shared ELF library")
    section_offset = header[6]
    section_size, section_count, names_index = header[11:14]
    if (
        section_size != _SECTION.size
        or names_index >= section_count
        or section_offset + section_size * section_count > len(data)
    ):
        raise ValueError("Invalid ELF section table")
    sections = tuple(
        _SECTION.unpack_from(data, section_offset + index * section_size)
        for index in range(section_count)
    )
    names_offset, names_size = sections[names_index][4:6]
    if names_offset + names_size > len(data):
        raise ValueError("Invalid ELF section names")
    names = data[names_offset : names_offset + names_size]
    rodata = [section for section in sections if names.startswith(b".rodata\0", section[0])]
    start, end = PAUSE_RODATA_RANGE
    if len(rodata) != 1 or rodata[0][1:6] != (1, 0x2, start, start, end - start):
        raise ValueError("Unexpected read-only ELF data section")


def _patch_pause_text(data: bytes, variant: PauseLibrary) -> bytes:
    if len(data) != PAUSE_LIBRARY_SIZE or hashlib.sha256(data).hexdigest() != variant.elf_sha256:
        raise ValueError(f"Unexpected SHA-256 or size for the {variant.folder} x86 library")
    _verify_rodata(data)
    output = bytearray(data)
    previous_end, rodata_end = PAUSE_RODATA_RANGE
    changed_bytes = 0
    for slot in PAUSE_TEXT_SLOTS:
        old = slot.japanese.encode("utf-8") + b"\0"
        new = slot.english.encode("ascii") + b"\0"
        end = slot.offset + len(old)
        if not previous_end <= slot.offset < end <= rodata_end or len(new) > len(old):
            raise ValueError(f"Invalid pause text slot at {slot.offset:#x}")
        if data[slot.offset : end] != old or data.count(old) != 1:
            raise ValueError(f"Unexpected source text at {slot.offset:#x}")
        if old.count(b"%s") != new.count(b"%s") or new.count(b"%") != old.count(b"%"):
            raise ValueError(f"Unexpected format placeholder at {slot.offset:#x}")
        opcode, operand, displacement = struct.unpack_from("<BBi", data, slot.reference)
        if opcode != 0x8D or operand & 0xC7 != 0x83 or _GOT_BASE + displacement != slot.offset:
            raise ValueError(f"Unexpected pause text reference at {slot.reference:#x}")
        new = new.ljust(len(old), b"\0")
        output[slot.offset : end] = new
        changed_bytes += sum(before != after for before, after in zip(old, new, strict=True))
        previous_end = end

    if (
        changed_bytes != PAUSE_PATCHED_BYTE_COUNT
        or hashlib.sha256(output).hexdigest() != variant.patched_sha256
    ):
        raise ValueError(f"Unexpected result for the {variant.folder} English pause library")
    return bytes(output)


def _patch_menu_formats(data: bytes, variant: PauseLibrary) -> bytes:
    folder = variant.folder
    if hashlib.sha256(data).hexdigest() != _MENU_INPUT_HASHES[folder]:
        raise ValueError(f"Unexpected input for the {folder} menu formats.")
    output = bytearray(data)
    for slot in _MENU_FORMATS:
        old = slot.japanese.encode() + b"\0"
        new = slot.english.encode("ascii") + b"\0"
        end = slot.offset + len(old)
        opcode, operand, displacement = struct.unpack_from("<BBi", data, slot.reference)
        if (
            len(new) > len(old) or data[slot.offset:end] != old or data.count(old) != 1
            or _MENU_CONTROLS.findall(old) != _MENU_CONTROLS.findall(new)
            or old.count(b"%") != new.count(b"%")
            or opcode != 0x8D or operand & 0xC7 != 0x83 or _GOT_BASE + displacement != slot.offset
        ):
            raise ValueError(f"Unexpected native menu format at {slot.offset:#x}.")
        output[slot.offset:end] = new.ljust(len(old), b"\0")
    if hashlib.sha256(output).hexdigest() != _MENU_OUTPUT_HASHES[folder]:
        raise ValueError(f"Unexpected result for the {folder} menu formats.")
    return bytes(output)


def prepare_pause_text_english(
    state: Path, release: Path, *, apk: Path, offline: bool, include_team_selection: bool = False,
    include_card_actions: bool = False, include_gacha_held: bool = False,
    include_menu_formats: bool = False, include_battle_text: bool = False,
    include_menu_text: bool = False, include_battle_prompts: bool = False, refresh: bool = False,
) -> Path:
    """Cache the verified original library and return the staged English library."""
    state = Path(state).resolve()
    release = Path(release).absolute()
    if state.is_relative_to(PROJECT) or not release.is_relative_to(state / "localization"):
        raise ValueError("The release must be inside the external state's localization directory")
    if release.resolve() != release:
        raise ValueError(f"Refusing a redirected release directory: {release}")

    variant = PAUSE_OFFLINE if offline else PAUSE_STOCK
    source = _read_pinned_library(Path(apk), variant)
    output = _patch_pause_text(source, variant)
    include_menu_text = include_menu_text or include_battle_prompts
    include_battle_text = include_battle_text or include_menu_text
    include_gacha_held = include_gacha_held or include_battle_text
    if include_team_selection or include_card_actions or include_gacha_held:
        from revival_card_ui_english import patch_team_selection_english

        output = patch_team_selection_english(
            output, offline=offline, include_actions=include_card_actions or include_gacha_held,
        )
    if include_gacha_held:
        from revival_gacha_ui_english import patch_gacha_held_english

        output = patch_gacha_held_english(output, offline=offline)
    if include_menu_formats or include_battle_text:
        output = _patch_menu_formats(output, variant)
    if include_battle_text:
        from revival_battle_text_english import patch_battle_text_english

        output = patch_battle_text_english(output, offline=offline)
    if include_menu_text:
        from revival_item_detail_english import patch_item_detail_english
        from revival_menu_text_english import patch_menu_text_english

        output = patch_item_detail_english(output, offline=offline)
        output = patch_menu_text_english(output, offline=offline)
    if include_battle_prompts:
        from revival_battle_prompts_english import patch_battle_prompts_english

        output = patch_battle_prompts_english(output, offline=offline)
    pristine = directory(state / "localization" / "stock" / "native" / variant.folder)
    destination = directory(release / "native" / variant.folder) / "libspsys.so"
    write_file(pristine / "libspsys.so", source, preserve=True)
    write_file(destination, output, preserve=not refresh)
    return destination
