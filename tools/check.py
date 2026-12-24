"""check.py: the repo's one-command check (the pre-commit hook runs it). Exit 1 on any failure.

Runs every test in tests/; add the text lint (tools/batches.py check) here once script/ exists."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"], cwd=ROOT).returncode)
