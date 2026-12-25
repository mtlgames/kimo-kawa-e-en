"""export_boxes.py: export all script text to TEXT.tsv + widths.tsv and run the Phase 5 boxes.py width gate.

Usage:
    python -X utf8 tools/export_boxes.py --check [--lang en]
    python -X utf8 tools/export_boxes.py --out work/boxes/text.tsv --widths work/boxes/widths.tsv
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import ndspy.rom

import font_en
import nftr
from skill import SKILL
import tbl

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
SCRIPT_DIR = ROOT / "script"
BOXES_TSV = ROOT / "docs" / "boxes.tsv"
DEFAULT_TEXT_TSV = ROOT / "work" / "boxes" / "text.tsv"
DEFAULT_WIDTHS_TSV = ROOT / "work" / "boxes" / "widths.tsv"

# Per-group hard structural limits verified in Phase 5 (docs/boxes.tsv)
MAX_LINES = {
    "speaker": 1,
    "dialogue": 3,
}
MAX_BYTES = {
    "speaker": 60,     # generous cap (longest possible <=104px ASCII is ~52 bytes)
    "dialogue": 255,   # opcode 0x0034 u8 length field (and <=288B backlog slot)
    "choice": 255,     # opcode 0x0036 u8 length field
}


def load_box_limits(boxes_path: Path = BOXES_TSV) -> dict[str, tuple[str, int, str]]:
    """Parse docs/boxes.tsv -> {group: (wrap, line_max_px, shot_rel_path)}."""
    limits: dict[str, tuple[str, int, str]] = {}
    for lineno, raw in enumerate(boxes_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.startswith("#"):
            continue
        cols = raw.split("\t")
        if len(cols) < 4:
            raise ValueError(f"{boxes_path}:{lineno}: expected >=4 columns, got {len(cols)}")
        group, wrap, line_max, shot = cols[:4]
        limits[group] = (wrap, int(line_max), shot)
    return limits


def load_patched_widths(rom_path: Path = DUMP, font_sheet: Path = font_en.FONT_PNG) -> dict[str, int]:
    """Compute exact per-character pixel advance widths from the patched LC12.NFTR."""
    rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))
    font = nftr.unpack(rom.files[rom.filenames.idOf("LC12.NFTR")])
    font = font_en.patch_nftr(font, sheet_path=font_sheet)
    return font_en.char_widths(font)


def iter_all_entries(script_dir: Path = SCRIPT_DIR) -> list[dict]:
    entries: list[dict] = []
    spk_doc = json.loads((script_dir / "speakers.json").read_text(encoding="utf-8"))
    entries.extend(spk_doc["entries"])
    for p in sorted((script_dir / "adv").glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        entries.extend(doc["entries"])
    return entries


def string_hex_map(script_dir: Path = SCRIPT_DIR) -> dict[str, str]:
    """Deterministic id -> hex coverage key matching build/strings.tsv (000000..00002C speakers, 010000.. scripts)."""
    out: dict[str, str] = {}
    spk_doc = json.loads((script_dir / "speakers.json").read_text(encoding="utf-8"))
    for e in spk_doc["entries"]:
        out[e["id"]] = f"{int(e['index']):06X}"
    seq = 0
    for p in sorted((script_dir / "adv").glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc["entries"]:
            out[e["id"]] = f"{0x010000 + seq:06X}"
            seq += 1
    return out


def export_build_tables(
    build_dir: Path = ROOT / "build",
    *,
    script_dir: Path = SCRIPT_DIR,
    lang: str = "en",
) -> tuple[Path, Path]:
    """Write build/text.tsv (with header for qa_gate.py --export) and build/strings.tsv (for textcover.py)."""
    entries = iter_all_entries(script_dir)
    hmap = string_hex_map(script_dir)
    build_dir.mkdir(parents=True, exist_ok=True)
    text_p = build_dir / "text.tsv"
    strings_p = build_dir / "strings.tsv"

    t_lines = ["id\tgroup\tjp\ten"]
    s_lines = ["# id\thex_id"]
    for e in entries:
        jp = e["jp"].replace("\t", " ")
        tr = e.get(lang, "").replace("\t", " ")
        t_lines.append(f"{e['id']}\t{e['box']}\t{jp}\t{tr}")
        s_lines.append(f"{e['id']}\t{hmap[e['id']]}")

    text_p.write_text("\n".join(t_lines) + "\n", encoding="utf-8", newline="\n")
    strings_p.write_text("\n".join(s_lines) + "\n", encoding="utf-8", newline="\n")
    return text_p, strings_p


def export_tsv(
    text_out: Path = DEFAULT_TEXT_TSV,
    widths_out: Path = DEFAULT_WIDTHS_TSV,
    *,
    script_dir: Path = SCRIPT_DIR,
    lang: str = "en",
    rom_path: Path = DUMP,
) -> tuple[int, dict[str, int]]:
    """Write work/boxes/text.tsv and work/boxes/widths.tsv."""
    entries = iter_all_entries(script_dir)
    text_out.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for e in entries:
        jp = e["jp"].replace("\t", " ")
        tr = e.get(lang, "").replace("\t", " ")
        lines.append(f"{e['id']}\t{e['box']}\t{jp}\t{tr}")
    text_out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    widths = load_patched_widths(rom_path=rom_path)
    widths_out.parent.mkdir(parents=True, exist_ok=True)
    w_lines = [f"{ch}\t{px}" for ch, px in sorted(widths.items(), key=lambda kv: ord(kv[0]))]
    widths_out.write_text("\n".join(w_lines) + "\n", encoding="utf-8", newline="\n")
    return len(entries), widths


def check_pixel_budgets(
    entries: list[dict],
    limits: dict[str, tuple[str, int, str]],
    widths: dict[str, int],
    en_table: tbl.Table,
    *,
    lang: str = "en",
) -> list[str]:
    """Check every translated (non-empty, non-keep) entry against px width, line count, and byte limits."""
    problems: list[str] = []
    for e in entries:
        if e.get("status") == "keep":
            continue
        tr = e.get(lang, "")
        if not tr:
            continue
        eid = e["id"]
        group = e["box"]
        if group not in limits:
            problems.append(f"{eid}: unknown box group {group!r}")
            continue
        _wrap, max_px, _shot = limits[group]
        rows = tr.split("\\n")
        if group == "choice":
            want_lines = int(e["choice_count"]) + 1
            if len(rows) != want_lines:
                problems.append(f"{eid}: choice has {len(rows)} lines, expected {want_lines}")
        elif len(rows) > MAX_LINES[group]:
            problems.append(f"{eid}: {group} has {len(rows)} lines, max {MAX_LINES[group]}")
        for li, row in enumerate(rows):
            px = font_en.pixel_width(row, widths)
            if px > max_px:
                problems.append(f"{eid} L{li}: {px} px > {max_px} px ({group})")
        try:
            raw = en_table.encode(tr)
            if len(raw) > MAX_BYTES[group]:
                problems.append(f"{eid}: {len(raw)} bytes > {MAX_BYTES[group]} bytes ({group})")
        except Exception as exc:
            problems.append(f"{eid}: encode error: {exc}")
    return problems


def run_check(
    *,
    lang: str = "en",
    text_out: Path = DEFAULT_TEXT_TSV,
    widths_out: Path = DEFAULT_WIDTHS_TSV,
    boxes_path: Path = BOXES_TSV,
    script_dir: Path = SCRIPT_DIR,
) -> int:
    count, widths = export_tsv(text_out=text_out, widths_out=widths_out, script_dir=script_dir, lang=lang)
    boxes_py = Path(SKILL) / "scripts" / "boxes.py"
    rc = subprocess.run(
        [sys.executable, "-X", "utf8", str(boxes_py), str(text_out), str(boxes_path), "--root", str(ROOT)],
        cwd=ROOT,
    ).returncode
    if rc != 0:
        return rc

    entries = iter_all_entries(script_dir)
    limits = load_box_limits(boxes_path)
    en_table = tbl.Table.load(ROOT / "tbl" / f"{lang}.tbl")
    px_problems = check_pixel_budgets(entries, limits, widths, en_table, lang=lang)
    for p in px_problems[:30]:
        print(p)
    if len(px_problems) > 30:
        print(f"... +{len(px_problems) - 30} more pixel/layout problems")
    print(f"export_boxes: {count} entries, {len(limits)} box groups, {len(px_problems)} px/layout problems")
    return 1 if px_problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", default="en", help="Target language field (default: en).")
    ap.add_argument("--out", type=Path, default=DEFAULT_TEXT_TSV, help="Output TEXT.tsv path.")
    ap.add_argument("--widths", type=Path, default=DEFAULT_WIDTHS_TSV, help="Output widths.tsv path.")
    ap.add_argument("--boxes", type=Path, default=BOXES_TSV, help="BOXES.tsv path.")
    ap.add_argument("--check", action="store_true", help="Run boxes.py and exact pixel/layout checks.")
    args = ap.parse_args(argv)

    if args.check:
        return run_check(lang=args.lang, text_out=args.out, widths_out=args.widths, boxes_path=args.boxes)
    count, widths = export_tsv(text_out=args.out, widths_out=args.widths, lang=args.lang)
    print(f"exported {count} entries -> {args.out} and {len(widths)} glyph widths -> {args.widths}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
