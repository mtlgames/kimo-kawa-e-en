"""extract.py: extract all translatable text from Kimo Kawa E! (NDS) to script/*.json and tbl/*.tbl.

Sources extracted (100% verified in docs/re/text.md):
  1. ARM9 speaker name table (0x0205B510 -> 0x02064E64..0x02065013, 45 entries) -> script/speakers.json
  2. All 352 script/*.bin NitroFS bytecode files (310 with text: 9,662 dialogue 0x0034 +
     156 choice 0x0036 = 9,818 entries) -> script/adv/<stem>.json

Tables generated (when --tables is passed or tbl/*.tbl are missing):
  - tbl/jp.tbl: 0A=\\n, printable ASCII 0x20..0x7E (for 5 stray ASCII bytes in JP scripts),
    and all 6,953 Shift-JIS codes mapped in LC12.NFTR.
  - tbl/en.tbl: 0A=\\n, printable ASCII 0x20..0x7E (excluding 0x5C backslash), and native
    LC12.NFTR symbols usable in English (…, ―, ♪, ★, ☆, ×, →, ←, ↑, ↓).

Safety:
  - Never clobbers existing script/*.json files unless --force is passed.
  - Target language field is parameterized (--lang, default "en").
  - Uses LF line endings (newline="\\n"), indent=1, ensure_ascii=False.
"""
import argparse
import json
from pathlib import Path
import sys

import ndspy.rom

import arm9_text
import check_rom
import nftr
import scriptbin
import tbl

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
TBL_DIR = ROOT / "tbl"
JP_TBL = TBL_DIR / "jp.tbl"
EN_TBL = TBL_DIR / "en.tbl"
SCRIPT_DIR = ROOT / "script"

# Native LC12.NFTR Shift-JIS symbols kept available in tbl/en.tbl for English dialogue/choices.
EN_EXTRA_SYMBOLS = (
    (0x8163, "…"),
    (0x815C, "―"),
    (0x81F4, "♪"),
    (0x819A, "★"),
    (0x8199, "☆"),
    (0x817E, "×"),
    (0x81A8, "→"),
    (0x81A9, "←"),
    (0x81AA, "↑"),
    (0x81AB, "↓"),
)


def build_jp_tbl_lines(font: nftr.NFTR) -> list[str]:
    """Build deterministic tbl/jp.tbl lines from LC12.NFTR + newline + ASCII."""
    lines = [
        "# Kimo Kawa E! (NDS) Japanese text table (Shift-JIS / CP932 + LC12.NFTR CMAP)",
        "# Line break (0x0A) is encoded/decoded as the two-character escape \\n.",
        "0A=\\n",
        "20=\\s",
    ]
    for code in range(0x21, 0x7F):
        lines.append(f"{code:02X}={chr(code)}")

    cmap = font.char_map()
    for code in sorted(cmap):
        raw = code.to_bytes(2, "big") if code > 0xFF else bytes([code])
        ch = raw.decode("cp932")
        hex_key = f"{code:04X}" if code > 0xFF else f"{code:02X}"
        lines.append(f"{hex_key}={ch}")
    return lines


def build_en_tbl_lines(font: nftr.NFTR) -> list[str]:
    """Build deterministic tbl/en.tbl lines (newline + ASCII + selected LC12.NFTR symbols)."""
    cmap = font.char_map()
    lines = [
        "# Kimo Kawa E! (NDS) English text table (1-byte ASCII + native LC12.NFTR symbols)",
        "# Line break (0x0A) is encoded/decoded as the two-character escape \\n.",
        "0A=\\n",
        "20=\\s",
    ]
    for code in range(0x21, 0x7F):
        if code == 0x5C:  # omit bare backslash so \\n is unambiguously the line-break escape
            continue
        lines.append(f"{code:02X}={chr(code)}")

    for code, ch in EN_EXTRA_SYMBOLS:
        if code not in cmap:
            raise ValueError(f"expected symbol 0x{code:04X} ({ch}) missing from LC12.NFTR")
        actual = code.to_bytes(2, "big").decode("cp932")
        if actual != ch:
            raise ValueError(f"symbol mismatch at 0x{code:04X}: got {actual!r}, expected {ch!r}")
        lines.append(f"{code:04X}={ch}")
    return lines


def write_tables(rom: ndspy.rom.NintendoDSRom, tbl_dir: Path = TBL_DIR) -> tuple[Path, Path]:
    """Generate tbl/jp.tbl and tbl/en.tbl from LC12.NFTR inside `rom`."""
    font = nftr.unpack(rom.files[rom.filenames.idOf("LC12.NFTR")])
    tbl_dir.mkdir(parents=True, exist_ok=True)
    jp_path = tbl_dir / "jp.tbl"
    en_path = tbl_dir / "en.tbl"
    jp_path.write_text("\n".join(build_jp_tbl_lines(font)) + "\n", encoding="utf-8", newline="\n")
    en_path.write_text("\n".join(build_en_tbl_lines(font)) + "\n", encoding="utf-8", newline="\n")
    return jp_path, en_path


def decode_exact(table: tbl.Table, raw: bytes) -> str:
    """Decode `raw` via `table` and assert byte-exact roundtrip."""
    text, used = table.decode(raw, 0, length=len(raw))
    if used != len(raw):
        raise ValueError(f"consumed {used} of {len(raw)} bytes")
    if table.encode(text) != raw:
        raise ValueError(f"roundtrip mismatch for {raw.hex()} -> {text!r}")
    return text


def build_speakers_doc(
    rom: ndspy.rom.NintendoDSRom,
    jp_table: tbl.Table,
    used_speakers: set[int],
    lang: str = "en",
) -> dict:
    """Extract the 45 ARM9 speaker names to a JSON-serializable dict."""
    spk_table = arm9_text.unpack_speakers(rom.arm9, base=rom.arm9RamAddress)
    entries = []
    for idx, raw in enumerate(spk_table.entries):
        jp = decode_exact(jp_table, raw)
        notes = ""
        status = "todo"
        if raw == b"":
            status = "keep"
            notes = "empty narration speaker slot"
        elif idx not in used_speakers:
            notes = "unused in script/*.bin"
        entries.append(
            {
                "id": f"speaker:{idx:02d}",
                "index": idx,
                "box": "speaker",
                "orig_len": len(raw),
                "jp": jp,
                lang: "",
                "status": status,
                "notes": notes,
            }
        )
    return {
        "source": "arm9.bin",
        "table_va": f"0x{arm9_text.SPEAKER_TABLE_VA:08X}",
        "pool_start_va": f"0x{arm9_text.SPEAKER_POOL_START_VA:08X}",
        "pool_end_va": f"0x{arm9_text.SPEAKER_POOL_END_VA:08X}",
        "pool_order": list(spk_table.pool_order),
        "entries": entries,
    }


def build_script_docs(
    rom: ndspy.rom.NintendoDSRom,
    jp_table: tbl.Table,
    speaker_names: list[str],
    lang: str = "en",
) -> tuple[dict[str, dict], set[int]]:
    """Extract all dialogue (0x0034) and choice (0x0036) entries from script/*.bin."""
    docs: dict[str, dict] = {}
    used_speakers: set[int] = set()

    for nitro_path, fid in scriptbin.iter_script_files(rom):
        stem = nitro_path[len("script/") : -4]
        sf = scriptbin.unpack(rom.files[fid])
        comments: list[str] = []
        entries: list[dict] = []
        local_idx = 0
        is_debug_util = stem.startswith("utl_")

        for cmd_idx, cmd in enumerate(sf.commands):
            if cmd.opcode == 0x0033:
                comments.append(decode_exact(jp_table, cmd.get_text_bytes()))
            elif cmd.opcode == 0x0034:
                raw = cmd.get_text_bytes()
                jp = decode_exact(jp_table, raw)
                spk_id = cmd.arg0
                if not (0 <= spk_id < len(speaker_names)):
                    raise ValueError(f"{nitro_path} cmd {cmd_idx}: speaker_id {spk_id} out of range")
                used_speakers.add(spk_id)
                entries.append(
                    {
                        "id": f"{stem}:{local_idx:04d}",
                        "cmd_idx": cmd_idx,
                        "offset": f"0x{cmd.orig_pos:06X}",
                        "opcode": "0x0034",
                        "box": "dialogue",
                        "speaker_id": spk_id,
                        "speaker": speaker_names[spk_id],
                        "orig_len": len(raw),
                        "jp": jp,
                        lang: "",
                        "status": "todo",
                        "notes": "debug utility script (unreachable)" if is_debug_util else "",
                    }
                )
                local_idx += 1
            elif cmd.opcode == 0x0036:
                raw = cmd.get_text_bytes()
                jp = decode_exact(jp_table, raw)
                choice_cnt = cmd.arg0
                nlines = jp.count("\\n") + 1
                if nlines != choice_cnt + 1:
                    raise ValueError(
                        f"{nitro_path} cmd {cmd_idx}: choice_count={choice_cnt} but got {nlines} lines"
                    )
                entries.append(
                    {
                        "id": f"{stem}:{local_idx:04d}",
                        "cmd_idx": cmd_idx,
                        "offset": f"0x{cmd.orig_pos:06X}",
                        "opcode": "0x0036",
                        "box": "choice",
                        "choice_count": choice_cnt,
                        "orig_len": len(raw),
                        "jp": jp,
                        lang: "",
                        "status": "todo",
                        "notes": "debug utility script (unreachable)" if is_debug_util else "",
                    }
                )
                local_idx += 1
            elif cmd.opcode == 0x006C:
                raise ValueError(f"{nitro_path} cmd {cmd_idx}: unexpected opcode 0x006C")

        if entries:
            docs[stem] = {
                "source": nitro_path,
                "comments": comments,
                "entries": entries,
            }

    return docs, used_speakers


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def extract(
    rom_path: Path = DUMP,
    script_dir: Path = SCRIPT_DIR,
    tbl_dir: Path = TBL_DIR,
    *,
    lang: str = "en",
    force: bool = False,
    regen_tables: bool = False,
) -> dict[str, int]:
    """Extract all ROM text into `script_dir` (and tables into `tbl_dir` if missing/requested).

    Refuses to overwrite existing script JSON files unless `force=True`.
    """
    rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))

    jp_tbl_path = tbl_dir / "jp.tbl"
    en_tbl_path = tbl_dir / "en.tbl"
    if regen_tables or not jp_tbl_path.exists() or not en_tbl_path.exists():
        write_tables(rom, tbl_dir)
    jp_table = tbl.Table.load(jp_tbl_path)

    # Decode speaker names first so dialogue entries get human-readable speaker labels
    spk_raws = arm9_text.unpack_speakers(rom.arm9, base=rom.arm9RamAddress).entries
    speaker_names = [decode_exact(jp_table, raw) for raw in spk_raws]

    script_docs, used_speakers = build_script_docs(rom, jp_table, speaker_names, lang=lang)
    speakers_doc = build_speakers_doc(rom, jp_table, used_speakers, lang=lang)

    targets: list[tuple[Path, dict]] = [(script_dir / "speakers.json", speakers_doc)]
    for stem, doc in sorted(script_docs.items()):
        targets.append((script_dir / "adv" / f"{stem}.json", doc))

    existing = [p for p, _ in targets if p.exists()]
    if existing and not force:
        raise FileExistsError(
            f"refusing to clobber {len(existing)} existing script file(s) "
            f"(first: {existing[0]}); pass --force to overwrite"
        )

    for path, doc in targets:
        _write_json(path, doc)

    dlg_count = sum(
        1 for doc in script_docs.values() for e in doc["entries"] if e["opcode"] == "0x0034"
    )
    choice_count = sum(
        1 for doc in script_docs.values() for e in doc["entries"] if e["opcode"] == "0x0036"
    )
    return {
        "files": len(targets),
        "speakers": len(speakers_doc["entries"]),
        "dialogue": dlg_count,
        "choices": choice_count,
        "total": len(speakers_doc["entries"]) + dlg_count + choice_count,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Extract Kimo Kawa E! text into script/*.json and tbl/*.tbl.")
    ap.add_argument("--rom", type=Path, default=DUMP, help="Input Japanese NDS ROM path.")
    ap.add_argument("--script-dir", type=Path, default=SCRIPT_DIR, help="Output script directory.")
    ap.add_argument("--tbl-dir", type=Path, default=TBL_DIR, help="Table directory.")
    ap.add_argument("--lang", default="en", help="Target language field name (default: en).")
    ap.add_argument("--force", action="store_true", help="Overwrite existing script/*.json files.")
    ap.add_argument("--tables", action="store_true", help="Regenerate tbl/jp.tbl and tbl/en.tbl.")
    args = ap.parse_args(argv)

    if args.rom.resolve() == DUMP.resolve():
        check_rom.check()

    stats = extract(
        rom_path=args.rom,
        script_dir=args.script_dir,
        tbl_dir=args.tbl_dir,
        lang=args.lang,
        force=args.force,
        regen_tables=args.tables,
    )
    print(
        f"extracted {stats['total']} entries across {stats['files']} files "
        f"({stats['speakers']} speakers, {stats['dialogue']} dialogue, {stats['choices']} choices)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
