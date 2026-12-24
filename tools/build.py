"""build.py: rom/ dump -> build/kimokawae_en.nds. Checks the dump against rom.sha1 first.

No edits are applied yet (phase 0): the output is the dump re-saved through ndsrom.save."""
from pathlib import Path

import ndspy.rom

import check_rom
import ndsrom

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
OUT = ROOT / "build" / "kimokawae_en.nds"


def build():
    check_rom.check()
    orig = DUMP.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(ndsrom.save(rom, orig))
    return OUT


if __name__ == "__main__":
    print(build())
