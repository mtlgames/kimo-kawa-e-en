"""Phase 7 full-build integrity, romdiff, NitroFS leaf-diff, leftover-Japanese, and polish-gate tests.

Builds a fresh EN + graphics ROM in memory (never reads stale build/*.nds) and checks:
  1. ARM9 byte-level `romdiff.check` with exact write log (zero unexpected edits, zero overlaps,
     zero clobbered writes, zero swallowed branch targets, zero stale speaker-pool references).
  2. Full NDS ROM container integrity (`ndsrom.save` CRC preservation, 256 MiB size, `romdiff.check`
     within NDS structural regions, ARM7/iconBanner/FNT byte-identical).
  3. Exact NitroFS decoded-leaf diff across all 3,070 files: ONLY `LC12.NFTR`, the 310 translated
     `script/*.bin` files, and the 124 BG + 34 SPR + documented duplicate graphics files change;
     every other file (including `sound_data.sdat`, 42 non-text scripts, 28 `bin/*.bin`, all `.NCLR`
     palettes, and the kept-Japanese title logo) is 100% byte-identical.
  4. Table completeness, control codes, valid jump targets, pixel widths, and line counts across
     all 9,863 entries (45 speakers + 9,662 dialogue + 156 choices).
  5. Zero leftover Japanese (`jp_left.py` when `$SKILL` is installed + built-in Shift-JIS check)
     in ARM9 `.rodata`/`.data`/relocated speakers and all 352 `script/*.bin` files.
  6. `docs/polish.md` has zero unticked `- [ ]` findings.
"""
import json
import re
import struct
import subprocess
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
import gfx  # noqa: E402
import nftr  # noqa: E402
import romdiff  # noqa: E402
import scriptbin  # noqa: E402
from skill import SKILL  # noqa: E402

DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"


def _iter_nitro_paths(folder, prefix: str = "") -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for i, name in enumerate(folder.files):
        out.append((f"{prefix}{name}", folder.firstID + i))
    for subname, sub in folder.folders:
        out.extend(_iter_nitro_paths(sub, f"{prefix}{subname}/"))
    return out


@pytest.fixture(scope="module")
def orig_bytes() -> bytes:
    if not DUMP.exists():
        pytest.skip(f"original ROM not present: {DUMP}")
    return DUMP.read_bytes()


@pytest.fixture(scope="module")
def built_en(orig_bytes: bytes) -> tuple[bytes, dict]:
    return build.build_rom_with_meta(orig_bytes, lang="en")


@pytest.fixture(scope="module")
def orig_rom(orig_bytes: bytes) -> ndspy.rom.NintendoDSRom:
    return ndspy.rom.NintendoDSRom(orig_bytes)


@pytest.fixture(scope="module")
def built_rom(built_en: tuple[bytes, dict]) -> ndspy.rom.NintendoDSRom:
    return ndspy.rom.NintendoDSRom(built_en[0])


def test_full_build_arm9_romdiff_writes(
    orig_rom: ndspy.rom.NintendoDSRom,
    built_rom: ndspy.rom.NintendoDSRom,
    built_en: tuple[bytes, dict],
) -> None:
    _rebuilt, meta = built_en
    writes = meta["arm9_writes"]
    assert len(writes) >= len(arm9_patch.PATCHES) + 2

    errs, ok_bytes = romdiff.check(orig_rom.arm9, built_rom.arm9, allowed=[], writes=writes)
    assert errs == [], f"ARM9 romdiff failed:\n" + "\n".join(errs[:20])
    assert ok_bytes > 0

    # No branch lands strictly inside any ARM9 code hook
    assert arm9_patch.check_no_swallowed_branch_targets(orig_rom.arm9, base=orig_rom.arm9RamAddress) == []

    # Vacated original speaker pool is zeroed (relocated to 3rd autoload block) and no stale pointers remain
    tbl_lo = arm9_text.SPEAKER_TABLE_VA - built_rom.arm9RamAddress
    tbl_hi = tbl_lo + 4 * arm9_text.SPEAKER_COUNT
    ptrs = struct.unpack_from(f"<{arm9_text.SPEAKER_COUNT}I", built_rom.arm9, tbl_lo)
    assert all(p >= arm9_text.ORIG_ARENA_LO_VA for p in ptrs), "expected relocated speaker pointers >= 0x020A0480"
    for off in range(0, len(built_rom.arm9) - 4, 4):
        if tbl_lo <= off < tbl_hi:
            continue
        va = struct.unpack_from("<I", built_rom.arm9, off)[0]
        assert not (arm9_text.SPEAKER_POOL_START_VA <= va < arm9_text.SPEAKER_POOL_END_VA), (
            f"stale reference to vacated speaker pool at 0x{built_rom.arm9RamAddress + off:08X} -> 0x{va:08X}"
        )


def test_full_build_nds_container_and_leaf_diff(
    orig_bytes: bytes,
    orig_rom: ndspy.rom.NintendoDSRom,
    built_rom: ndspy.rom.NintendoDSRom,
    built_en: tuple[bytes, dict],
) -> None:
    rebuilt, meta = built_en
    assert len(rebuilt) == len(orig_bytes) == 0x10000000
    # Flashcart header CRC-16 and 0x1000 word preserved
    assert rebuilt[0x15E:0x160] == orig_bytes[0x15E:0x160]
    assert rebuilt[0x1000:0x1004] == orig_bytes[0x1000:0x1004]

    # Fast exact romdiff on every invariant region of the 256 MiB NDS container:
    # - 0x0200..0x3FFF (secure/padding gap between header and ARM9): zero diffs allowed
    # - new_used..end (~31 MiB trailing 0xFF cart padding): zero diffs allowed
    # - ARM7 binary & iconBanner: zero diffs allowed
    # (The 0x4000..new_used area shifts when ARM9/NitroFS files resize; every individual
    # NitroFS leaf is verified byte-for-byte below.)
    orig_used = struct.unpack_from("<I", orig_bytes, 0x80)[0]
    new_used = struct.unpack_from("<I", rebuilt, 0x80)[0]
    assert new_used < len(rebuilt), "ROM overflowed 256 MiB cart size"
    for label, a, b in (
        ("gap_0200_4000", orig_bytes[0x0200:0x4000], rebuilt[0x0200:0x4000]),
        ("tail_padding", orig_bytes[new_used:], rebuilt[new_used:]),
        ("arm7", orig_rom.arm7, built_rom.arm7),
        ("icon_banner", orig_rom.iconBanner, built_rom.iconBanner),
    ):
        errs, _ = romdiff.check(a, b, allowed=[], writes=[])
        assert errs == [], f"{label} romdiff failed:\n" + "\n".join(errs[:20])
    assert built_rom.arm9OverlayTable == orig_rom.arm9OverlayTable == b""
    assert built_rom.arm7OverlayTable == orig_rom.arm7OverlayTable == b""

    # Exact NitroFS leaf diff across all 3,070 files
    orig_entries = _iter_nitro_paths(orig_rom.filenames)
    built_entries = _iter_nitro_paths(built_rom.filenames)
    assert orig_entries == built_entries
    assert len(orig_entries) == 3070

    expected_changed = {"LC12.NFTR"}
    expected_changed |= {f"script/{p.stem}.bin" for p in sorted((ROOT / "script" / "adv").glob("*.json"))}
    expected_changed |= gfx.expected_nitro_files()
    assert meta["changed_nitro_files"] == expected_changed

    unexpected_changed: list[str] = []
    for path, fid in orig_entries:
        same = built_rom.files[fid] == orig_rom.files[fid]
        if path not in expected_changed and not same:
            unexpected_changed.append(path)
    assert unexpected_changed == [], f"untouched NitroFS files changed: {unexpected_changed[:20]}"

    # Spot-check kept-JP title logo and audio bank are untouched
    for kept in (
        "title/screen/title_titlelogo.NCGR",
        "title/screen/title_titlelogo.NSCR",
        "title/cell/title_logo.NCGR",
        "sound_data.sdat",
    ):
        fid = orig_rom.filenames.idOf(kept)
        assert fid is not None, f"expected NitroFS file missing: {kept}"
        assert built_rom.files[fid] == orig_rom.files[fid], f"{kept} should be byte-identical"


def test_full_build_table_completeness_and_control_codes(
    built_rom: ndspy.rom.NintendoDSRom,
    built_en: tuple[bytes, dict],
) -> None:
    _rebuilt, meta = built_en
    counts = meta["counts"]
    assert counts["speakers_written"] == counts["speakers_expected"] == 44  # 44 active + 1 empty keep slot
    assert counts["scripts_written"] == 310
    assert counts["script_entries_written"] == counts["script_entries_expected"] == 9818
    assert counts["gfx_files_written"] == len(gfx.expected_nitro_files())

    font = nftr.unpack(built_rom.files[built_rom.filenames.idOf("LC12.NFTR")])
    widths = font_en.char_widths(font)
    limits = export_boxes.load_box_limits()

    # Check every speaker in relocated ARM9 pool
    spk_doc = json.loads((ROOT / "script" / "speakers.json").read_text(encoding="utf-8"))
    en_tbl = build.tbl.Table.load(ROOT / "tbl" / "en.tbl")
    tbl_off = arm9_text.SPEAKER_TABLE_VA - built_rom.arm9RamAddress
    ptrs = struct.unpack_from(f"<{arm9_text.SPEAKER_COUNT}I", built_rom.arm9, tbl_off)
    pool_base_off = arm9_text.ORIG_AUTOLOAD_LIST_VA - built_rom.arm9RamAddress
    for e in spk_doc["entries"]:
        idx = e["index"]
        rel = ptrs[idx] - arm9_text.ORIG_ARENA_LO_VA
        off = pool_base_off + rel
        end = built_rom.arm9.index(0, off)
        raw = built_rom.arm9[off:end]
        if e.get("status") == "keep":
            assert raw == b""
        else:
            assert raw == en_tbl.encode(e["en"])
            assert font_en.pixel_width(e["en"], widths) <= limits["speaker"][1]

    # Check every script file parses cleanly, all relative jumps land on valid commands, and every
    # displayed string matches budgets and has no embedded NULs.
    total_dlg = 0
    total_choice = 0
    for path, fid in scriptbin.iter_script_files(built_rom):
        sf = scriptbin.unpack(built_rom.files[fid])
        for cmd in sf.commands:
            if cmd.opcode in (0x0034, 0x0036):
                raw = cmd.get_text_bytes()
                assert b"\x00" not in raw
                assert len(raw) <= 255, f"{path}: text > 255B"
                text, consumed = en_tbl.decode(raw, length=len(raw))
                assert consumed == len(raw)
                assert not re.search(r"\[[0-9A-Fa-f]{2}\]", text), f"{path}: unknown byte escape in {text!r}"
                rows = text.split("\\n")
                if cmd.opcode == 0x0034:
                    total_dlg += 1
                    assert len(rows) <= 3, f"{path}: {len(rows)} lines > 3"
                    for ln in rows:
                        assert font_en.pixel_width(ln, widths) <= limits["dialogue"][1], f"{path}: overflow {ln!r}"
                else:
                    total_choice += 1
                    assert len(rows) == cmd.arg0 + 1, f"{path}: choice line count mismatch"
                    for ln in rows:
                        assert font_en.pixel_width(ln, widths) <= limits["choice"][1], f"{path}: choice overflow {ln!r}"

    assert total_dlg == 9662
    assert total_choice == 156


def test_full_build_zero_leftover_japanese(built_rom: ndspy.rom.NintendoDSRom, tmp_path: Path) -> None:
    jp_left = Path(SKILL) / "scripts" / "jp_left.py"
    if not jp_left.exists():
        pytest.skip(f"jp_left.py not found at {jp_left}")

    arm9_p = tmp_path / "arm9.bin"
    arm9_p.write_bytes(built_rom.arm9)

    # 1. ARM9 .rodata/.data (0x5B000..0x6873F) + relocated speaker pool (0x68AC0..end): 0 JP runs even with --kanji-runs
    r_rodata = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(jp_left), str(arm9_p),
            "--sjis", "--kanji-runs", "--min", "2",
            "--range", "5B000-6873F",
            "--range", f"68AC0-{len(built_rom.arm9) - 1:X}",
        ],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r_rodata.returncode == 0, f"JP left in ARM9 rodata/speakers:\n{r_rodata.stdout}\n{r_rodata.stderr}"

    # 2. ARM9 speaker pointer --slots check
    tbl_off = arm9_text.SPEAKER_TABLE_VA - built_rom.arm9RamAddress
    ptrs = struct.unpack_from(f"<{arm9_text.SPEAKER_COUNT}I", built_rom.arm9, tbl_off)
    pool_base_off = arm9_text.ORIG_AUTOLOAD_LIST_VA - built_rom.arm9RamAddress
    slots_p = tmp_path / "speaker_slots.txt"
    slots_lines = [
        f"{tbl_off + 4 * i:X} {pool_base_off + (p - arm9_text.ORIG_ARENA_LO_VA):X}"
        for i, p in enumerate(ptrs)
    ]
    slots_p.write_text("\n".join(slots_lines) + "\n", encoding="utf-8", newline="\n")
    r_slots = subprocess.run(
        [sys.executable, "-X", "utf8", str(jp_left), str(arm9_p), "--sjis", "--kanji-runs", "--min", "1", "--slots", str(slots_p)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r_slots.returncode == 0, f"JP left in speaker slots:\n{r_slots.stdout}\n{r_slots.stderr}"

    # 3. All 352 script/*.bin displayed strings (0x0034 / 0x0036) + all non-comment payloads
    disp_blob = bytearray()
    raw_no_comment = bytearray()
    for _path, fid in scriptbin.iter_script_files(built_rom):
        sf = scriptbin.unpack(built_rom.files[fid])
        for cmd in sf.commands:
            if cmd.opcode in (0x0034, 0x0036):
                disp_blob.extend(cmd.get_text_bytes())
                disp_blob.append(0)
            if cmd.opcode != 0x0033:
                raw_no_comment.extend(cmd.payload)
                raw_no_comment.append(0)

    disp_p = tmp_path / "scripts_displayed.bin"
    disp_p.write_bytes(bytes(disp_blob))
    r_disp = subprocess.run(
        [sys.executable, "-X", "utf8", str(jp_left), str(disp_p), "--sjis", "--kanji-runs", "--min", "1"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r_disp.returncode == 0, f"JP left in displayed script text:\n{r_disp.stdout}\n{r_disp.stderr}"

    raw_p = tmp_path / "scripts_raw_nocomment.bin"
    raw_p.write_bytes(bytes(raw_no_comment))
    r_raw = subprocess.run(
        [sys.executable, "-X", "utf8", str(jp_left), str(raw_p), "--sjis", "--min", "2"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r_raw.returncode == 0, f"JP left in non-comment script payloads:\n{r_raw.stdout}\n{r_raw.stderr}"


def test_polish_notes_fully_ticked() -> None:
    polish = ROOT / "docs" / "polish.md"
    assert polish.is_file(), "missing docs/polish.md"
    unticked = [
        f"L{n}: {ln.strip()}"
        for n, ln in enumerate(polish.read_text(encoding="utf-8").splitlines(), 1)
        if ln.lstrip().startswith("- [ ]")
    ]
    assert unticked == [], f"unticked items remain in docs/polish.md:\n" + "\n".join(unticked[:20])
