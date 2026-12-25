"""Full 100% text-coverage runner for Kimo Kawa E! (NDS).

Runs tools/debug/run_viewer.py --no-shots across ALL 45 speakers and ALL 9,818 script entries
(in parallel blocks via $SKILL/scripts/pool.py) into work/qa/cover/, copies build/strings.tsv
into work/qa/cover/, and checks coverage with $SKILL/scripts/textcover.py.

Usage:
    python -X utf8 tools/cover_all.py [--rom build/kimokawae_en.nds] [--out work/qa/cover] [--blocks 10] [--jobs 6]
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export_boxes  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402


def _code_hash() -> str:
    h = hashlib.sha1()
    for rel in (
        "tools/build.py",
        "tools/arm9_patch.py",
        "tools/arm9_text.py",
        "tools/font_en.py",
        "tools/nftr.py",
        "tools/scriptbin.py",
        "tools/debug/viewer.lua",
        "tools/debug/run_viewer.py",
        "fonts/vwf_11px.png",
        "tbl/en.tbl",
    ):
        p = ROOT / rel
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=ROOT / "build" / "kimokawae_en.nds")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "qa" / "cover")
    ap.add_argument("--strings", type=Path, default=ROOT / "build" / "strings.tsv")
    ap.add_argument("--blocks", type=int, default=10, help="number of parallel script blocks (default: 10)")
    ap.add_argument("--jobs", type=int, default=6, help="max parallel emulators (default: 6)")
    ap.add_argument("--timeout", type=int, default=600, help="per-block timeout seconds (default: 600)")
    a = ap.parse_args(argv)

    if not a.rom.exists():
        sys.exit(f"ROM not found: {a.rom}")
    if not a.strings.exists():
        export_boxes.export_build_tables(build_dir=a.strings.parent)

    a.out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(a.strings, a.out / "strings.tsv")

    entries = export_boxes.iter_all_entries()
    spk_entries = [e for e in entries if e["box"] == "speaker"]
    script_entries = [e for e in entries if e["box"] != "speaker"]
    total_scripts = len(script_entries)
    code_h = _code_hash()

    jobs_spec: dict[str, tuple[list[str], str]] = {}

    # 1. All 45 speakers
    spk_h = hashlib.sha1((code_h + "\n" + "\n".join(e.get("en", "") for e in spk_entries)).encode("utf-8")).hexdigest()[:16]
    jobs_spec["speakers"] = (
        [
            sys.executable, "-X", "utf8", str(ROOT / "tools" / "debug" / "run_viewer.py"),
            "--rom", str(a.rom),
            "--out", str(a.out / "speakers"),
            "--speakers",
            "--no-shots",
        ],
        spk_h,
    )

    # 2. All 9,818 script entries in N blocks
    n_blocks = max(1, a.blocks)
    step = (total_scripts + n_blocks - 1) // n_blocks
    for b in range(n_blocks):
        lo = b * step
        hi = min(total_scripts, (b + 1) * step)
        if lo >= hi:
            break
        name = f"scripts_{b:02d}"
        bh = hashlib.sha1(
            (code_h + f"\n{lo}:{hi}\n" + "\n".join(e.get("en", "") for e in script_entries[lo:hi])).encode("utf-8")
        ).hexdigest()[:16]
        jobs_spec[name] = (
            [
                sys.executable, "-X", "utf8", str(ROOT / "tools" / "debug" / "run_viewer.py"),
                "--rom", str(a.rom),
                "--out", str(a.out / name),
                "--ids", f"{lo}:{hi}",
                "--no-shots",
                "--frames", str(500 + 25 * (hi - lo)),
            ],
            bh,
        )

    names = list(jobs_spec.keys())

    def run_one(name: str) -> int:
        cmd, _ = jobs_spec[name]
        run_dir = a.out / name
        run_dir.mkdir(parents=True, exist_ok=True)
        return pool.run_cmd(cmd, run_dir / "runner.log", a.timeout)

    res = pool.run_pool(
        names,
        run_one,
        workers=a.jobs,
        key=lambda n: jobs_spec[n][1],
        marker=lambda n: a.out / n / "done.key",
    )
    bad = [n for n, st in res.items() if st not in ("ok", "skipped")]
    for n in names:
        print(f"  {n:14s} {res[n]}")
    if bad:
        print(f"cover_all: {len(bad)} failed blocks: {', '.join(bad)}", file=sys.stderr)
        return 1

    textcover_py = Path(SKILL) / "scripts" / "textcover.py"
    rc = subprocess.run(
        [sys.executable, "-X", "utf8", str(textcover_py), str(a.out), str(a.strings)],
        cwd=ROOT,
    ).returncode
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
