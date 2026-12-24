"""String viewer runner for Kimo Kawa E! (NDS).

Extracts any range or subset of dialogue (0x0034), choice (0x0036), and/or speaker strings directly
from an NDS ROM (original or built) and displays every selected string through the game's own ADV
dialogue/choice box in a single cold boot via tools/debug/viewer.lua.

Logs "TEXT <id>" lines for textcover.py and captures one screenshot per string (plus optional contact sheet).

Usage:
    python -X utf8 tools/debug/run_viewer.py --rom "rom/Kimo Kawa E (Japan).nds" --out work/qa/viewer_sample --ids 0:10 --sheet
    python -X utf8 tools/debug/run_viewer.py --rom build/kimokawae_en.nds --out work/qa/viewer_ch --script gul_st0_00 --sheet
    python -X utf8 tools/debug/run_viewer.py --rom build/kimokawae_en.nds --out work/qa/viewer_choices --choices --ids 0:10 --sheet
    python -X utf8 tools/debug/run_viewer.py --rom build/kimokawae_en.nds --out work/qa/viewer_spk --speakers --sheet
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

import ndspy.rom

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402


def walk_folder(folder, prefix=""):
    res = []
    for name in folder.files:
        res.append(prefix + name)
    for subname, sub in folder.folders:
        res.extend(walk_folder(sub, prefix + subname + "/"))
    return res


def extract_all_entries(rom_path: Path):
    rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))
    script_files = sorted(f for f in walk_folder(rom.filenames) if f.startswith("script/") and f.endswith(".bin"))
    entries = []
    seq = 0
    for sf in script_files:
        stem = sf[len("script/"):-4]
        data = rom.getFileByName(sf)
        pos = 4
        local_idx = 0
        while pos + 6 <= len(data):
            op, sz = struct.unpack_from("<HI", data, pos)
            if op == 0x0034:
                spk = struct.unpack_from("<I", data, pos + 6)[0]
                slen = data[pos + 10]
                raw = data[pos + 11:pos + 11 + slen]
                entries.append({
                    "seq": seq,
                    "id": f"{stem}:{local_idx:04d}",
                    "script": stem,
                    "kind": "dlg",
                    "arg": spk,
                    "raw": raw,
                })
                seq += 1
                local_idx += 1
            elif op == 0x0036:
                cnt = struct.unpack_from("<I", data, pos + 6)[0]
                slen = data[pos + 10]
                raw = data[pos + 11:pos + 11 + slen]
                entries.append({
                    "seq": seq,
                    "id": f"{stem}:{local_idx:04d}",
                    "script": stem,
                    "kind": "choice",
                    "arg": cnt,
                    "raw": raw,
                })
                seq += 1
                local_idx += 1
            pos += sz
    return entries


def extract_speaker_entries():
    """45 speaker IDs (0..44) paired with a short placeholder line to preview every speaker name plate."""
    out = []
    for spk in range(45):
        out.append({
            "seq": spk,
            "id": f"speaker:{spk:02d}",
            "script": "speakers",
            "kind": "dlg",
            "arg": spk,
            "raw": f"Speaker #{spk:02d}".encode("ascii") if False else b"\x83\x65\x83\x58\x83\x67",  # テスト
        })
    return out


def parse_ids(spec: str, total: int) -> list[int]:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            lo, hi = part.split(":", 1)
            a = int(lo) if lo else 0
            b = int(hi) if hi else total
            out.extend(range(max(0, a), min(total, b)))
        else:
            idx = int(part)
            if 0 <= idx < total:
                out.append(idx)
    return out


def write_lua_feed(path: Path, selected: list[dict]) -> None:
    lines = ["return {"]
    for i, e in enumerate(selected):
        shot = f"v{i:04d}_{e['id'].replace(':', '_')}"
        hx = e["raw"].hex()
        lines.append(
            f"  {{ id = {e['id']!r}, shot = {shot!r}, kind = {e['kind']!r}, arg = {e['arg']}, hex = {hx!r} }},"
        )
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ids", help="slice or comma-list of indices (e.g. '0:20' or '0,5,10')")
    ap.add_argument("--script", help="filter to a specific script stem (e.g. 'gul_st0_00')")
    ap.add_argument("--choices", action="store_true", help="only choice (0x0036) entries")
    ap.add_argument("--speakers", action="store_true", help="preview all 45 speaker name plates (0..44)")
    ap.add_argument("--sheet", action="store_true", help="build a contact sheet after running")
    ap.add_argument("--frames", type=int, help="override frame budget (default: 300 + 35 * count)")
    a = ap.parse_args(argv)

    if a.speakers:
        pool = extract_speaker_entries()
    else:
        pool = extract_all_entries(a.rom)
        if a.script:
            pool = [e for e in pool if e["script"] == a.script]
        if a.choices:
            pool = [e for e in pool if e["kind"] == "choice"]

    if a.ids:
        idxs = parse_ids(a.ids, len(pool))
        selected = [pool[i] for i in idxs]
    else:
        selected = pool

    if not selected:
        sys.exit("run_viewer.py: no matching entries")

    a.out.mkdir(parents=True, exist_ok=True)
    feed = a.out / "_feed.lua"
    write_lua_feed(feed, selected)
    frames = a.frames or (300 + 35 * len(selected))

    emu_py = os.path.join(SKILL, "scripts", "emu.py")
    feed_lua = str(feed.resolve()).replace("\\", "/")
    cmd = [
        sys.executable, "-X", "utf8", emu_py, str(a.rom),
        "--out", str(a.out),
        "--script", str(HERE / "viewer.lua"),
        "--var", f"FEED={feed_lua!r}",
        "--frames", str(frames),
        "--smoke",
    ]
    if a.sheet:
        cmd.append("--sheet")
    print(f"viewer: {len(selected)} entries -> {a.out} (budget {frames} frames)", flush=True)
    rc = subprocess.run(cmd).returncode
    return rc


if __name__ == "__main__":
    sys.exit(main())
