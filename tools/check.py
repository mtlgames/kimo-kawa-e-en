"""check.py: the repo's one-command check (the pre-commit hook runs it). Exit 1 on any failure.

Runs every test in tests/ plus tools/batches.py check on all shipped English."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    rc = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"], cwd=ROOT).returncode
    if rc != 0:
        sys.exit(rc)
    rc = subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "check"], cwd=ROOT).returncode
    sys.exit(rc)
