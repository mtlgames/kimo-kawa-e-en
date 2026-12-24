"""setup_check.py: phase 0's check. Runs the skill's doctor.py with the guard canary and this repo's smoke command.

A Python wrapper, so the harness can run it from any shell. Builds first when there is no build yet."""
import subprocess
import sys

import build
from skill import SKILL

SMOKE = ('python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/kimokawae_en.nds '
         '--out work/qa/smoke --route tools/routes/boot.txt --smoke')

if __name__ == "__main__":
    if not build.OUT.exists():
        build.build()
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", str(SKILL) + "/scripts/doctor.py", ".", "--guard",
                             "--smoke", SMOKE], cwd=build.ROOT).returncode)
