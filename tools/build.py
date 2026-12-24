"""build.py: rom/ dump -> build/kimokawae_en.nds. Checks the dump against rom.sha1 first.

Unpacks and repacks NitroFS, all 352 script/*.bin files, LC12.NFTR, and the ARM9 speaker table,
then saves through ndsrom.save. With identity=True (or --identity), applies no edits and proves
a byte-identical rebuild against the original ROM.
"""
import argparse
from pathlib import Path
import sys

import ndspy.rom

import arm9_text
import check_rom
import ndsrom
import nftr
import scriptbin

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
OUT = ROOT / "build" / "kimokawae_en.nds"


def build_rom(orig: bytes, *, identity: bool = False) -> bytes:
    """Unpack and repack the ROM image; when identity=True, apply no edits."""
    rom = ndspy.rom.NintendoDSRom(orig)

    # 1. Script bytecode (all 352 script/*.bin files)
    for _path, fid in scriptbin.iter_script_files(rom):
        sf = scriptbin.unpack(rom.files[fid])
        rom.files[fid] = scriptbin.pack(sf)

    # 2. Font (LC12.NFTR)
    font_fid = rom.filenames.idOf("LC12.NFTR")
    font = nftr.unpack(rom.files[font_fid])
    rom.files[font_fid] = nftr.pack(font)

    # 3. ARM9 speaker name table & pool
    speakers = arm9_text.unpack_speakers(rom.arm9, base=rom.arm9RamAddress)
    rom.arm9 = arm9_text.pack_speakers_inplace(rom.arm9, speakers, base=rom.arm9RamAddress)

    # Future phases apply translations, font/ARM9 patches, and redrawn graphics when `not identity`.
    _ = identity

    return ndsrom.save(rom, orig)


def build(out: Path = OUT, *, identity: bool = False) -> Path:
    check_rom.check()
    orig = DUMP.read_bytes()
    rebuilt = build_rom(orig, identity=identity)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(rebuilt)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Kimo Kawa E! NDS ROM.")
    ap.add_argument("--identity", action="store_true", help="Unpack and repack with no edits and verify byte-identical output.")
    ap.add_argument("-o", "--out", type=Path, default=OUT, help="Output ROM path (ignored with --identity unless specified).")
    args = ap.parse_args(argv)

    if args.identity:
        check_rom.check()
        orig = DUMP.read_bytes()
        rebuilt = build_rom(orig, identity=True)
        if rebuilt != orig:
            diffs = [c for c in range(0, max(len(rebuilt), len(orig)), 0x1000) if rebuilt[c : c + 0x1000] != orig[c : c + 0x1000]]
            print(
                f"NOT identical: sizes {len(orig):#x} vs {len(rebuilt):#x}; "
                f"{len(diffs)} differing 4 KiB blocks, first at {', '.join(hex(c) for c in diffs[:8])}",
                file=sys.stderr,
            )
            return 1
        print("identical")
        return 0

    print(build(out=args.out, identity=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
