"""The dump in rom/ is the supported one (skipped on a clone without it)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))


def test_dump_matches_sha1():
    import build
    import check_rom
    if not build.DUMP.exists():
        pytest.skip("no dump in rom/")
    check_rom.check()
