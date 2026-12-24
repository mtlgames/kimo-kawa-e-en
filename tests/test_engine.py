"""Phase 5 engine spike, font, ARM9 patch, marker build, and boxes.py width-gate tests."""
import struct
import sys
from pathlib import Path

import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import arm9_patch  # noqa: E402
import arm9_text  # noqa: E402
import build  # noqa: E402
import export_boxes  # noqa: E402
import font_en  # noqa: E402
import nftr  # noqa: E402
import scriptbin  # noqa: E402

DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"


@pytest.fixture(scope="module")
def orig_bytes() -> bytes:
    if not DUMP.exists():
        pytest.skip(f"original ROM not present: {DUMP}")
    return DUMP.read_bytes()


@pytest.fixture(scope="module")
def orig_rom(orig_bytes: bytes) -> ndspy.rom.NintendoDSRom:
    return ndspy.rom.NintendoDSRom(orig_bytes)


def test_font_sheet_and_nftr_patch(orig_rom: ndspy.rom.NintendoDSRom) -> None:
    loaded = font_en.load_sheet(font_en.FONT_PNG)
    assert len(loaded) == 95
    for code in range(0x20, 0x7F):
        ch = chr(code)
        cell, (left, width, adv) = loaded[code]
        assert len(cell) == 16
        assert left == 0
        if code == 0x20:
            assert width == 0 and adv == 3
        else:
            assert 1 <= width < adv <= 11, f"{ch!r}: width={width}, adv={adv}"
            assert adv == font_en.GLYPH_SPECS[ch][0]

    orig_font = nftr.unpack(orig_rom.files[orig_rom.filenames.idOf("LC12.NFTR")])
    orig_glyph_count = len(orig_font.glyphs)
    patched = font_en.patch_nftr(orig_font, sheet_path=font_en.FONT_PNG)
    repacked = nftr.unpack(nftr.pack(patched))

    assert len(repacked.glyphs) == orig_glyph_count + 95
    cmap = repacked.char_map()
    for code in range(0x20, 0x7F):
        gid = cmap[code]
        assert orig_glyph_count <= gid < orig_glyph_count + 95
        assert repacked.glyph_width(gid) == loaded[code][1]
    # Save/Load fullwidth play-time digits and colon keep 14px advance with hSpace=0
    for code in font_en.SAVE_TIME_CODES:
        assert repacked.glyph_width(cmap[code])[2] == 14


def test_arm9_patches_and_branch_safety(orig_rom: ndspy.rom.NintendoDSRom) -> None:
    assert arm9_patch.check_no_swallowed_branch_targets(orig_rom.arm9, base=orig_rom.arm9RamAddress) == []

    patched, writes = arm9_patch.apply_patches(orig_rom.arm9, base=orig_rom.arm9RamAddress)
    assert len(writes) == len(arm9_patch.PATCHES)
    assert len(patched) == len(orig_rom.arm9)

    dis = arm9_patch.disassemble_patches(patched, base=orig_rom.arm9RamAddress)
    assert dis["textbox_init_hspace_0"] == ["0x02025C20: mov r0, #0"]
    assert dis["drawtext1_instant_hspace_0"] == ["0x02025D18: mov r0, #0"]
    assert dis["drawtext1_typewriter_hspace_0"] == ["0x02025EB8: add r0, r0, #0"]
    assert dis["dialogue_box_x_16"] == ["0x020483FC: mov ip, #0x10"]
    assert dis["backlog_stride_288"] == ["0x0202DAC0: mov r1, #0x120"]
    assert dis["speaker_pixel_center"][0] == "0x02048628: rsbs r0, r0, #0x71"
    assert dis["speaker_pixel_center"][-1] == "0x0204863C: pop {r3, pc}"


def test_speaker_relocation_and_no_stale_refs(orig_rom: ndspy.rom.NintendoDSRom) -> None:
    arm9 = orig_rom.arm9
    base = orig_rom.arm9RamAddress
    # Confirm no word outside the 45-entry speaker pointer table points into the 432B speaker pool
    tbl_lo = arm9_text.SPEAKER_TABLE_VA - base
    tbl_hi = tbl_lo + 4 * arm9_text.SPEAKER_COUNT
    stale = []
    for off in range(0, len(arm9) - 4, 4):
        if tbl_lo <= off < tbl_hi:
            continue
        va = struct.unpack_from("<I", arm9, off)[0]
        if arm9_text.SPEAKER_POOL_START_VA <= va < arm9_text.SPEAKER_POOL_END_VA:
            stale.append((hex(base + off), hex(va)))
    assert stale == [], f"unexpected references into speaker pool: {stale}"

    # Short entries stay in-place
    spk = arm9_text.unpack_speakers(arm9, base=base)
    spk.entries = [f"S{i:02d}".encode("ascii") if i != 44 else b"" for i in range(45)]
    inplace = arm9_text.pack_speakers_auto(arm9, spk, base=base)
    assert len(inplace) == len(arm9)

    # Long entries relocate via 3rd resident autoload block at 0x020A0480
    spk.entries = [f"[s{i:02d}] LongSpeakerName".encode("ascii") if i != 44 else b"" for i in range(45)]
    reloc = arm9_text.pack_speakers_auto(arm9, spk, base=base)
    assert len(reloc) > len(arm9)

    mp_off = arm9_text.MODULE_PARAMS_VA - base
    al_start, al_end, _al_data, _bss_start, bss_end = struct.unpack_from("<5I", reloc, mp_off)
    # crt0 clears [bss_start..bss_end) AFTER do_autoload, so bss_end MUST stay 0x020A0480
    assert bss_end == arm9_text.ORIG_ARENA_LO_VA
    assert al_end - al_start == 36  # 3 autoload entries
    dest, sz, bss = struct.unpack_from("<3I", reloc, (al_end - base) - 12)
    assert dest == arm9_text.ORIG_ARENA_LO_VA
    assert sz % 32 == 0 and sz >= 44 * 20
    assert bss == 0
    # OS_GetInitArenaLo raised above autoload[2]
    arena_lo = struct.unpack_from("<I", reloc, arm9_text.ARENA_LO_LITERAL_VA - base)[0]
    assert arena_lo == dest + sz
    # Vacated original pool zeroed cleanly
    pool_off = arm9_text.SPEAKER_POOL_START_VA - base
    pool_cap = arm9_text.SPEAKER_POOL_END_VA - arm9_text.SPEAKER_POOL_START_VA
    assert reloc[pool_off : pool_off + pool_cap] == b"\x00" * pool_cap
    # All 45 pointers land inside [dest, dest + sz)
    ptrs = struct.unpack_from("<45I", reloc, tbl_lo)
    assert all(dest <= p < dest + sz for p in ptrs)


def test_marker_build_integrity_and_zero_leftover_jp(orig_bytes: bytes) -> None:
    built = build.build_rom(orig_bytes, marker=True)
    assert len(built) == len(orig_bytes)
    assert built[0x1000:0x1004] == orig_bytes[0x1000:0x1004]

    rom = ndspy.rom.NintendoDSRom(built)
    font = nftr.unpack(rom.files[rom.filenames.idOf("LC12.NFTR")])
    widths = font_en.char_widths(font)
    limits = export_boxes.load_box_limits()

    # Check every script file parses cleanly, all jumps valid, zero non-ASCII bytes in 0x0034/0x0036
    total_dlg = 0
    total_choice = 0
    for path, fid in scriptbin.iter_script_files(rom):
        sf = scriptbin.unpack(rom.files[fid])
        for cmd in sf.commands:
            if cmd.opcode in (0x0034, 0x0036):
                raw = cmd.get_text_bytes()
                assert len(raw) <= 255, f"{path}: text > 255B"
                assert all(b == 0x0A or 0x20 <= b <= 0x7E for b in raw), f"{path}: non-ASCII left in marker: {raw!r}"
                text = raw.decode("ascii")
                lines = text.split("\n")
                if cmd.opcode == 0x0034:
                    total_dlg += 1
                    assert len(lines) <= 3
                    for ln in lines:
                        assert font_en.pixel_width(ln, widths) <= limits["dialogue"][1]
                else:
                    total_choice += 1
                    assert len(lines) == cmd.arg0 + 1
                    for ln in lines:
                        assert font_en.pixel_width(ln, widths) <= limits["choice"][1]

    assert total_dlg == 9662
    assert total_choice == 156


def test_boxes_width_gate(tmp_path: Path) -> None:
    rc = export_boxes.run_check(
        text_out=tmp_path / "text.tsv",
        widths_out=tmp_path / "widths.tsv",
    )
    assert rc == 0
    for shot in ("speaker.png", "dialogue.png", "choice.png", "torture_ascii.png", "torture_symbols.png", "backlog_stress.png"):
        assert (ROOT / "docs" / "boxes" / shot).is_file(), f"missing proof shot: {shot}"
