"""build.py: rom/ dump -> build/kimokawae_<lang>.nds. Checks the dump against rom.sha1 first.

Modes:
  - `--identity`: unpack and repack NitroFS, all 352 script/*.bin files, LC12.NFTR, and ARM9
    speaker table with zero edits and verify byte-identical output against the original dump.
  - Default build (`--lang en`): apply proportional ASCII font (fonts/vwf_11px.png -> LC12.NFTR),
    verified ARM9 engine patches (tools/arm9_patch.py), insert translated strings from
    script/speakers.json and script/adv/*.json, and re-import all 124 BG + 34 SPR redrawn
    graphics from gfx/out/ (pass `--no-gfx` to skip graphics re-import).
  - `--marker`: replace every translatable string with a box-id marker string (Phase 5 engine spike
    and leftover-Japanese detection; skips graphics unless `--gfx` is passed).
  - `--qa ID=TEXT` (repeatable): override specific string IDs with literal text (use \\n for line
    breaks) for width-gate pixel rulers and the glyph torture test.
"""
import argparse
import json
from pathlib import Path
import sys

import ndspy.rom

import arm9_patch
import arm9_text
import check_rom
import export_boxes
import font_en
import gfx
import ndsrom
import nftr
import scriptbin
import tbl

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
BUILD_DIR = ROOT / "build"
SCRIPT_DIR = ROOT / "script"
TBL_DIR = ROOT / "tbl"

PANGRAM = "The quick brown fox jumps over the lazy dog! 0123456789 "


def _fill_px(prefix: str, target_px: int, widths: dict[str, int]) -> str:
    """Extend `prefix` with pangram text without exceeding `target_px`."""
    out = prefix
    w = font_en.pixel_width(out, widths)
    src = PANGRAM * 4
    for ch in src:
        cw = widths.get(ch, 12)
        if w + cw > target_px:
            break
        out += ch
        w += cw
    return out.rstrip()


def make_marker(entry: dict, widths: dict[str, int]) -> str:
    """Build a deterministic marker string for Phase 5 width/clipping/leftover-JP testing."""
    eid = entry["id"]
    box = entry["box"]
    if box == "speaker":
        idx = entry["index"]
        # Test a range of widths across the 44 active speaker slots (30..98 px)
        suffix = ["A", "Kim", "Kaimu", "Sango", "Announcer", "French Doll", "Kindergartner A"][idx % 7]
        return f"[s{idx:02d}] {suffix}"
    if box == "choice":
        cnt = int(entry["choice_count"])
        lines = [_fill_px(f"[{eid}] ", 210, widths)]
        for i in range(1, cnt + 1):
            lines.append(_fill_px(f"[{eid}#{i}] ", 210, widths))
        return "\\n".join(lines)
    # Dialogue: match original line count (or up to 3 lines for multi-line stress)
    orig_lines = min(3, max(1, entry["jp"].count("\\n") + 1))
    line0 = _fill_px(f"[{eid}] ", 218, widths)
    if orig_lines == 1:
        return line0
    lines = [line0]
    for li in range(1, orig_lines):
        lines.append(_fill_px(f"L{li + 1}: ", 218, widths))
    res = "\\n".join(lines)
    # Respect script opcode u8 length limit (255 bytes)
    while len(res.replace("\\n", "\n").encode("ascii")) > 240 and len(lines[-1]) > 8:
        lines[-1] = lines[-1][:-4].rstrip()
        res = "\\n".join(lines)
    return res


def _load_script_jsons(script_dir: Path) -> tuple[dict, dict[str, dict]]:
    speakers_doc = json.loads((script_dir / "speakers.json").read_text(encoding="utf-8"))
    adv_docs: dict[str, dict] = {}
    adv_dir = script_dir / "adv"
    if adv_dir.is_dir():
        for p in sorted(adv_dir.glob("*.json")):
            adv_docs[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return speakers_doc, adv_docs


def _encode_text(table: tbl.Table, text: str, entry_id: str) -> bytes:
    raw = table.encode(text)
    if b"\x00" in raw:
        raise ValueError(f"{entry_id}: encoded bytes contain NUL")
    return raw


def build_rom_with_meta(
    orig: bytes,
    *,
    identity: bool = False,
    lang: str = "en",
    marker: bool = False,
    with_gfx: bool | None = None,
    qa_overrides: dict[str, str] | None = None,
    script_dir: Path = SCRIPT_DIR,
    tbl_dir: Path = TBL_DIR,
    font_sheet: Path = font_en.FONT_PNG,
) -> tuple[bytes, dict]:
    """Unpack, optionally patch/translate, and repack the NDS ROM image, returning (bytes, build_meta)."""
    rom = ndspy.rom.NintendoDSRom(orig)

    if identity:
        for _path, fid in scriptbin.iter_script_files(rom):
            sf = scriptbin.unpack(rom.files[fid])
            rom.files[fid] = scriptbin.pack(sf)
        font_fid = rom.filenames.idOf("LC12.NFTR")
        font = nftr.unpack(rom.files[font_fid])
        rom.files[font_fid] = nftr.pack(font)
        speakers = arm9_text.unpack_speakers(rom.arm9, base=rom.arm9RamAddress)
        rom.arm9 = arm9_text.pack_speakers_inplace(rom.arm9, speakers, base=rom.arm9RamAddress)
        return ndsrom.save(rom, orig), {"arm9_writes": [], "changed_nitro_files": set(), "counts": {}}

    do_gfx = (not marker) if with_gfx is None else bool(with_gfx)
    overrides = dict(qa_overrides or {})
    target_tbl_path = tbl_dir / f"{lang}.tbl"
    en_table = tbl.Table.load(target_tbl_path)
    changed_nitro_files: set[str] = set()

    # 1. Patch LC12.NFTR with proportional ASCII glyphs
    font_fid = rom.filenames.idOf("LC12.NFTR")
    font = nftr.unpack(rom.files[font_fid])
    font = font_en.patch_nftr(font, sheet_path=font_sheet)
    widths = font_en.char_widths(font)
    rom.files[font_fid] = nftr.pack(font)
    changed_nitro_files.add("LC12.NFTR")

    # 2. Load script JSONs
    speakers_doc, adv_docs = _load_script_jsons(script_dir)

    # 3. Apply ARM9 engine patches + speaker names (recording exact writes for romdiff.py)
    orig_arm9 = bytes(rom.arm9)
    patched_arm9, patch_writes = arm9_patch.apply_patches(orig_arm9, base=rom.arm9RamAddress)
    spk_table = arm9_text.unpack_speakers(patched_arm9, base=rom.arm9RamAddress)
    spk_entries = speakers_doc["entries"]
    if len(spk_entries) != arm9_text.SPEAKER_COUNT:
        raise ValueError(f"speakers.json has {len(spk_entries)} entries, expected {arm9_text.SPEAKER_COUNT}")

    new_spk_raws = list(spk_table.entries)
    spk_written = 0
    spk_expected = 0
    for e in spk_entries:
        idx = e["index"]
        eid = e["id"]
        if eid in overrides:
            new_spk_raws[idx] = _encode_text(en_table, overrides[eid], eid)
            spk_written += 1
            spk_expected += 1
        elif e.get("status") == "keep":
            continue
        elif marker:
            new_spk_raws[idx] = _encode_text(en_table, make_marker(e, widths), eid)
            spk_written += 1
            spk_expected += 1
        else:
            tr = e.get(lang, "")
            if tr:
                spk_expected += 1
                new_spk_raws[idx] = _encode_text(en_table, tr, eid)
                spk_written += 1

    if spk_written != spk_expected:
        raise ValueError(f"speaker write count mismatch: {spk_written} != {spk_expected}")

    spk_table.entries = new_spk_raws
    rom.arm9, spk_writes = arm9_text.pack_speakers_auto_with_writes(
        patched_arm9, spk_table, base=rom.arm9RamAddress, orig_arm9=orig_arm9
    )
    arm9_writes = patch_writes + spk_writes

    # 4. Insert script/*.bin dialogue and choices (recomputing all relative jumps)
    written_docs = 0
    script_entries_written = 0
    script_entries_expected = 0
    for nitro_path, fid in scriptbin.iter_script_files(rom):
        stem = nitro_path[len("script/") : -4]
        sf = scriptbin.unpack(rom.files[fid])
        doc = adv_docs.get(stem)
        if doc is not None:
            written_docs += 1
            changed_nitro_files.add(nitro_path)
            for e in doc["entries"]:
                eid = e["id"]
                cmd = sf.commands[e["cmd_idx"]]
                expected_op = int(e["opcode"], 16)
                if cmd.opcode != expected_op:
                    raise ValueError(
                        f"{eid}: cmd[{e['cmd_idx']}] opcode 0x{cmd.opcode:04X} != expected 0x{expected_op:04X}"
                    )
                if eid in overrides:
                    raw = _encode_text(en_table, overrides[eid], eid)
                    cmd.set_text_bytes(raw)
                    script_entries_written += 1
                    script_entries_expected += 1
                elif e.get("status") == "keep":
                    continue
                elif marker:
                    raw = _encode_text(en_table, make_marker(e, widths), eid)
                    cmd.set_text_bytes(raw)
                    script_entries_written += 1
                    script_entries_expected += 1
                else:
                    tr = e.get(lang, "")
                    if tr:
                        script_entries_expected += 1
                        raw = _encode_text(en_table, tr, eid)
                        cmd.set_text_bytes(raw)
                        script_entries_written += 1
        rom.files[fid] = scriptbin.pack(sf)

    if written_docs != len(adv_docs):
        raise ValueError(f"wrote {written_docs} script JSONs, expected {len(adv_docs)}")
    if script_entries_written != script_entries_expected:
        raise ValueError(
            f"script entry write count mismatch: {script_entries_written} != {script_entries_expected}"
        )

    # Verify all --qa override IDs actually matched an entry
    all_ids = {e["id"] for e in spk_entries}
    for doc in adv_docs.values():
        all_ids.update(e["id"] for e in doc["entries"])
    unknown_qa = sorted(set(overrides) - all_ids)
    if unknown_qa:
        raise ValueError(f"unknown --qa override id(s): {', '.join(unknown_qa)}")

    # 5. Re-import redrawn graphics (default on for non-marker builds)
    gfx_files: set[str] = set()
    if do_gfx:
        gfx_files = gfx.apply_to_rom(rom, strict=True)
        changed_nitro_files |= gfx_files

    rebuilt = ndsrom.save(rom, orig)
    meta = {
        "arm9_writes": arm9_writes,
        "changed_nitro_files": changed_nitro_files,
        "counts": {
            "speakers_written": spk_written,
            "speakers_expected": spk_expected,
            "scripts_written": written_docs,
            "script_entries_written": script_entries_written,
            "script_entries_expected": script_entries_expected,
            "gfx_files_written": len(gfx_files),
        },
    }
    return rebuilt, meta


def build_rom(
    orig: bytes,
    *,
    identity: bool = False,
    lang: str = "en",
    marker: bool = False,
    with_gfx: bool | None = None,
    qa_overrides: dict[str, str] | None = None,
    script_dir: Path = SCRIPT_DIR,
    tbl_dir: Path = TBL_DIR,
    font_sheet: Path = font_en.FONT_PNG,
) -> bytes:
    """Unpack, optionally patch/translate, and repack the NDS ROM image."""
    rebuilt, _meta = build_rom_with_meta(
        orig,
        identity=identity,
        lang=lang,
        marker=marker,
        with_gfx=with_gfx,
        qa_overrides=qa_overrides,
        script_dir=script_dir,
        tbl_dir=tbl_dir,
        font_sheet=font_sheet,
    )
    return rebuilt


def parse_qa_args(items: list[str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"--qa expects ID=TEXT, got {item!r}")
        k, v = item.split("=", 1)
        out[k.strip()] = v
    return out


def default_out_path(lang: str = "en", marker: bool = False) -> Path:
    suffix = f"{lang}_marker" if marker else lang
    return BUILD_DIR / f"kimokawae_{suffix}.nds"


def build(
    out: Path | None = None,
    *,
    identity: bool = False,
    lang: str = "en",
    marker: bool = False,
    with_gfx: bool | None = None,
    qa_overrides: dict[str, str] | None = None,
) -> Path:
    check_rom.check()
    orig = DUMP.read_bytes()
    rebuilt = build_rom(
        orig, identity=identity, lang=lang, marker=marker, with_gfx=with_gfx, qa_overrides=qa_overrides
    )
    target = out or default_out_path(lang=lang, marker=marker)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(rebuilt)
    if not identity and not marker and not qa_overrides:
        export_boxes.export_build_tables(build_dir=target.parent, lang=lang)
    return target


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Kimo Kawa E! NDS ROM.")
    ap.add_argument("--identity", action="store_true", help="Unpack and repack with no edits and verify byte-identical output.")
    ap.add_argument("--lang", default="en", help="Target language code (default: en).")
    ap.add_argument("--marker", action="store_true", help="Build a Phase 5 marker ROM with [id] placeholders.")
    g_gfx = ap.add_mutually_exclusive_group()
    g_gfx.add_argument("--gfx", action="store_true", help="Explicitly enable graphics re-import (default for non-marker builds).")
    g_gfx.add_argument("--no-gfx", action="store_true", help="Skip graphics re-import (text/font/code only).")
    ap.add_argument("--qa", action="append", metavar="ID=TEXT", help="Override a specific string ID (repeatable).")
    ap.add_argument("-o", "--out", type=Path, default=None, help="Output ROM path.")
    args = ap.parse_args(argv)

    if args.identity:
        check_rom.check()
        orig = DUMP.read_bytes()
        rebuilt = build_rom(orig, identity=True)
        if rebuilt != orig:
            diffs = [c for c in range(0, max(len(rebuilt), len(orig)), 0x1000) if rebuilt[c : c + 0x1000] != orig[c : c + 0x1000]]
            print(
                f"NOT identical: sizes {len(orig):#x} vs {len(rebuilt):#x}; "
                f"{len(diffs)} differing 4 KiB blocks, first at {', '.join(hex(c) for c in diffs[:8])}",
                file=sys.stderr,
            )
            return 1
        print("identical")
        return 0

    with_gfx: bool | None = True if args.gfx else (False if args.no_gfx else None)
    qa_map = parse_qa_args(args.qa)
    path = build(out=args.out, identity=False, lang=args.lang, marker=args.marker, with_gfx=with_gfx, qa_overrides=qa_map)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
