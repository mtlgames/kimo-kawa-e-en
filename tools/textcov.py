"""Map the BOX events tools/debug/textlog.lua logs to build/strings.tsv keys (humanqa.py --text-convert).

    humanqa.py play build/kimokawae_en.nds --strings build/strings.tsv \
        --hook tools/debug/textlog.lua --text-convert tools/textcov.py:convert

A line is matched on its offset in the built script file plus its bytes; if the build changed since the event was
logged, on its bytes alone. Identical lines at the same offset in several scripts all get logged.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402

import export_boxes  # noqa: E402
import scriptbin  # noqa: E402

ROM = ROOT / "build" / "kimokawae_en.nds"


def build_index(rom_path: Path = ROM) -> tuple[dict, dict]:
    """({(offset, hex): [key]}, {hex: [key]}) over every script line in the built ROM."""
    rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))
    keys = export_boxes.string_hex_map()
    exact, by_text = defaultdict(list), defaultdict(list)
    for p in sorted((ROOT / "script" / "adv").glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        sf = scriptbin.unpack(rom.files[rom.filenames.idOf(doc["source"])])
        for e in doc["entries"]:
            cmd = sf.commands[e["cmd_idx"]]
            text = cmd.get_text_bytes().hex()
            off = cmd.orig_pos + 6 + scriptbin.str_prefix_len(cmd.opcode) + 1
            exact[off, text].append(keys[e["id"]])
            by_text[text].append(keys[e["id"]])
    return exact, by_text


def convert(in_dir, out_dir) -> None:
    exact, by_text = build_index()
    in_dir, out_dir = Path(in_dir), Path(out_dir)
    for log in sorted(in_dir.rglob("log.txt")):
        found: dict[str, None] = {}
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) < 3 or parts[0] != "BOX":
                continue
            for key in exact.get((int(parts[1], 16), parts[2])) or by_text.get(parts[2], []):
                found[key] = None
        out = out_dir / log.parent.relative_to(in_dir) / "log.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(f"TEXT {k}\n" for k in found), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2])
