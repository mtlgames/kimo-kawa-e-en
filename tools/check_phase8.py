"""check_phase8.py: Phase 8 (QA in the emulator) done-when verification gate.

Runs:
  1. `tools/check.py` (25 pytest tests incl. ARM9 romdiff & NitroFS leaf diff, batches lint,
     export_boxes width gate, gfx check, story-pass + polish gate)
  2. Cold-boot smoke test on `build/kimokawae_en.nds` (`emu.py --smoke`)
  3. `qa_gate.py check work/qa/manifest.tsv work/qa/verdicts --polish docs/polish.md`
  4. `qa_gate.py scope work/qa/manifest.tsv` (0 stale scenes for current build)
  5. `textcover.py work/qa/cover build/strings.tsv` (9,863 / 9,863 strings shown, 0 waived, 0 failing)
  6. `inkbox.py` speaker nameplate centering check across all 44 active speakers (tol=2 px)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCRIPTS = Path(SKILL) / "scripts"
BUILT = ROOT / "build" / "kimokawae_en.nds"


def _run(cmd: list[str], label: str) -> int:
    print(f"=== {label} ===", flush=True)
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if rc != 0:
        print(f"FAILED: {label} (exit {rc})", file=sys.stderr)
    return rc


def _check_scope() -> int:
    print("=== qa_gate.py scope ===", flush=True)
    r = subprocess.run(
        PY + [str(SCRIPTS / "qa_gate.py"), "scope", "work/qa/manifest.tsv"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if r.stdout.strip():
        print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip())
    if r.returncode != 0 or r.stdout.strip():
        print("FAILED: qa_gate.py scope reported stale scenes", file=sys.stderr)
        return 1
    return 0


def _check_inkbox_speakers() -> int:
    print("=== inkbox.py (44 active speaker nameplates) ===", flush=True)
    spk_dir = ROOT / "work" / "qa" / "tour" / "viewer_speakers" / "_frames" / "speakers"
    inkbox = str(SCRIPTS / "inkbox.py")
    bad = 0
    for i in range(44):
        shot = spk_dir / f"v{i:04d}_speaker_{i:02d}.png"
        if not shot.exists():
            print(f"MISSING speaker shot: {shot}", file=sys.stderr)
            return 1
        r = subprocess.run(
            PY + [inkbox, str(shot), "2,312,108,13", "--ink", "255,255,255", "--diff", "25", "--tol", "2"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if r.returncode != 0:
            print(f"FAIL speaker:{i:02d}: {r.stdout.strip()} {r.stderr.strip()}", file=sys.stderr)
            bad += 1
    print(f"inkbox speakers: {44 - bad}/44 passed, {bad} failed")
    return 1 if bad else 0


def main() -> int:
    if not BUILT.exists():
        print(f"missing built ROM: {BUILT}", file=sys.stderr)
        return 1

    checks = [
        ("tools/check.py", PY + ["tools/check.py"]),
        (
            "cold-boot smoke",
            PY + [str(SCRIPTS / "emu.py"), str(BUILT), "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"],
        ),
        (
            "visual-QA qa_gate.py check",
            PY + [str(SCRIPTS / "qa_gate.py"), "check", "work/qa/manifest.tsv", "work/qa/verdicts", "--polish", "docs/polish.md"],
        ),
        (
            "textcover.py (100% string coverage)",
            PY + [str(SCRIPTS / "textcover.py"), "work/qa/cover", "build/strings.tsv"],
        ),
    ]
    for label, cmd in checks:
        rc = _run(cmd, label)
        if rc != 0:
            return rc

    for fn in (_check_scope, _check_inkbox_speakers):
        rc = fn()
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
