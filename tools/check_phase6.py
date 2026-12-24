"""check_phase6.py: one-command Phase 6 done-when gate for docs/status.json.

Verifies every Phase 6 done-when criterion from SKILL.md:
  1. tools/batches.py lint (all 9,863 entries translated, 0 width/encoding/glossary/honorific/stub errors)
  2. tools/export_boxes.py --check (boxes.py width gate + exact VWF pixel/line/byte budgets)
  3. $SKILL/scripts/qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts (11/11 chapters ok)
  4. tools/gfx.py --check (all 124 BG screens + 34 Sprite sheets across 83 in-scope rows present & lossless importable)
  5. tools/check.py (full pytest suite + batches.py check)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402


def run(cmd: list[str], label: str) -> int:
    print(f"=== {label} ===")
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if rc != 0:
        print(f"FAILED: {label} (exit {rc})", file=sys.stderr)
    return rc


def main() -> int:
    py = [sys.executable, "-X", "utf8"]
    qa_gate = str(Path(SKILL) / "scripts" / "qa_gate.py")
    checks = [
        ("batches.py lint", py + ["tools/batches.py", "lint"]),
        ("export_boxes.py --check", py + ["tools/export_boxes.py", "--check"]),
        (
            "story-pass qa_gate.py check",
            py + [qa_gate, "check", "work/qa/story/manifest.tsv", "work/qa/story/verdicts"],
        ),
        ("gfx.py --check", py + ["tools/gfx.py", "--check"]),
        ("tools/check.py", py + ["tools/check.py"]),
    ]
    for label, cmd in checks:
        rc = run(cmd, label)
        if rc != 0:
            return rc
    print("Phase 6 gate: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
