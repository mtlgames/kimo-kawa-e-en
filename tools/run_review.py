"""run_review.py: run independent read-only translation/story reviews via $SKILL/scripts/review_agent.py.

Usage:
    python -X utf8 tools/run_review.py --mode batch --input work/review/b001_003.txt --out work/review/b001_003.report.md
    python -X utf8 tools/run_review.py --mode story --input work/qa/story/chapters/01_chapter.txt --out work/qa/story/reports/01_chapter.report.md
    python -X utf8 tools/run_review.py --mode batch --jobs 4 --spec antigravity:gemini-4-neon-high --pairs-dir work/review ...
"""
import argparse
import concurrent.futures
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

DEFAULT_SPEC = "antigravity:gemini-4-neon-high"


def build_prompt(mode: str, input_path: Path) -> str:
    brief_path = ROOT / ("docs/reviewer-brief.md" if mode == "batch" else "docs/story-reviewer-brief.md")
    parts = [
        brief_path.read_text(encoding="utf-8").strip(),
        "\n\n---\n# Reference Files\n",
        f"You may also read these files directly if needed (all paths under `{ROOT.as_posix()}`):\n"
        f"- `glossary.md`\n- `docs/style-reference.md`\n- `docs/synopsis.md`\n"
        f"- Input to review: `{input_path.resolve().as_posix()}`\n",
        "\n---\n## glossary.md\n\n" + (ROOT / "glossary.md").read_text(encoding="utf-8").strip(),
        "\n\n---\n## docs/style-reference.md\n\n" + (ROOT / "docs/style-reference.md").read_text(encoding="utf-8").strip(),
    ]
    if mode == "story":
        parts.append("\n\n---\n## docs/synopsis.md\n\n" + (ROOT / "docs/synopsis.md").read_text(encoding="utf-8").strip())
    inp_text = input_path.read_text(encoding="utf-8")
    # If the input is <= 180 KB, inline it so the reviewer definitely reads every entry in passes from prompt.md;
    # otherwise instruct it to read the input file in parts from disk.
    if len(inp_text.encode("utf-8")) <= 180_000:
        parts.append(f"\n\n---\n## Input to review ({input_path.name})\n\n" + inp_text.strip() + "\n")
    else:
        parts.append(
            f"\n\n---\n## Input to review\n\n"
            f"The file `{input_path.resolve().as_posix()}` is large; read ALL of it in parts using your file-reading tool "
            f"until you reach its final `## END - N entries` line.\n"
        )
    return "".join(parts)


def run_one(mode: str, input_path: Path, out_path: Path, spec: str) -> tuple[str, int, str]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(mode, input_path)
    review_script = Path(SKILL) / "scripts" / "review_agent.py"
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(review_script), spec, "--out", str(out_path)],
        input=prompt.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=ROOT,
    )
    msg = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()
    return out_path.name, proc.returncode, msg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("batch", "story"), required=True)
    ap.add_argument("--spec", default=DEFAULT_SPEC, help=f"Review agent spec (default: {DEFAULT_SPEC})")
    ap.add_argument("--input", type=Path, action="append", required=True, help="Input pairs/chapter file (repeatable).")
    ap.add_argument("--out", type=Path, action="append", required=True, help="Output report file (matches --input).")
    ap.add_argument("--jobs", type=int, default=3, help="Parallel review processes (default: 3).")
    args = ap.parse_args(argv)

    if len(args.input) != len(args.out):
        ap.error("--input and --out must be given the same number of times")

    failed = 0
    jobs = max(1, min(args.jobs, len(args.input)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = [ex.submit(run_one, args.mode, inp, out, args.spec) for inp, out in zip(args.input, args.out)]
        for fut in concurrent.futures.as_completed(futs):
            name, rc, msg = fut.result()
            status = "OK" if rc == 0 else f"FAIL({rc})"
            print(f"{status}  {name}" + (f"  -- {msg}" if msg and rc != 0 else ""))
            if rc != 0:
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
