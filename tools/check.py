"""check.py: the repo's one-command check (the pre-commit hook and Phase 7 gate run it). Exit 1 on any failure.

Runs:
  1. Full pytest suite (`tests/`: ROM hash, save CRC, identity build, extract roundtrip + coverage,
     engine spike + marker build, full EN + graphics build with ARM9 romdiff write-log, 3,070-file
     NitroFS leaf diff, control codes + table completeness, jp_left.py leftover-JP scan, and polish gate)
  2. `tools/batches.py lint` (0 errors; every JP entry translated)
  3. `tools/export_boxes.py --check` (`boxes.py` width gate + exact pixel/line/byte budgets)
  4. `tools/gfx.py --check` (all 124 BG screens + 34 sprite sheets present & cleanly importable)
  5. `qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts --polish docs/polish.md`
     (when the local story-pass manifest and skill dir are present)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402


def _run(cmd: list[str], label: str) -> int:
    print(f"=== {label} ===")
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if rc != 0:
        print(f"FAILED: {label} (exit {rc})", file=sys.stderr)
    return rc


def main() -> int:
    py = [sys.executable, "-X", "utf8"]
    checks: list[tuple[str, list[str]]] = [
        ("pytest tests/", py + ["-m", "pytest", "-q", "tests"]),
        ("batches.py lint", py + ["tools/batches.py", "lint"]),
        ("export_boxes.py --check", py + ["tools/export_boxes.py", "--check"]),
        ("gfx.py --check", py + ["tools/gfx.py", "--check"]),
    ]
    story_manifest = ROOT / "work" / "qa" / "story" / "manifest.tsv"
    qa_gate = Path(SKILL) / "scripts" / "qa_gate.py"
    if story_manifest.is_file() and qa_gate.is_file():
        checks.append(
            (
                "story-pass & polish qa_gate.py check",
                py + [
                    str(qa_gate),
                    "check",
                    "work/qa/story/manifest.tsv",
                    "work/qa/story/verdicts",
                    "--polish",
                    "docs/polish.md",
                ],
            )
        )

    for label, cmd in checks:
        rc = _run(cmd, label)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
