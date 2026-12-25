"""check_debug_off.py: Verify the built ROM has no debug code or Phase 5 marker text compiled in.

Used as STEPS["debug_off"] in tools/release.py.
"""
import argparse
import re
import struct
import sys
from pathlib import Path

import ndspy.rom

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import arm9_patch  # noqa: E402
import arm9_text  # noqa: E402
import romdiff  # noqa: E402
import scriptbin  # noqa: E402

DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
MARKER_RE = re.compile(rb"^\[(?:s\d{2}|[a-z0-9_]+:\d{4})\] ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rom", nargs="?", default=str(ROOT / "build" / "kimokawae_en.nds"))
    args = ap.parse_args(argv)

    built_path = Path(args.rom)
    if not built_path.is_file():
        print(f"missing built ROM: {built_path}", file=sys.stderr)
        return 1

    orig_rom = ndspy.rom.NintendoDSRom.fromFile(str(DUMP))
    built_rom = ndspy.rom.NintendoDSRom.fromFile(str(built_path))

    # 1. Verify ARM9 contains only the verified release patches + speaker relocation (no debug hooks)
    orig_arm9 = bytes(orig_rom.arm9)
    patched_arm9, patch_writes = arm9_patch.apply_patches(orig_arm9, base=orig_rom.arm9RamAddress)
    # Build expected speaker table from built_rom's own relocated speakers and confirm every ARM9 diff is accounted for
    spk_table = arm9_text.unpack_speakers(patched_arm9, base=orig_rom.arm9RamAddress)
    tbl_off = arm9_text.SPEAKER_TABLE_VA - built_rom.arm9RamAddress
    ptrs = struct.unpack_from(f"<{arm9_text.SPEAKER_COUNT}I", built_rom.arm9, tbl_off)
    pool_base_off = arm9_text.ORIG_AUTOLOAD_LIST_VA - built_rom.arm9RamAddress
    built_entries: list[bytes] = []
    for i, ptr in enumerate(ptrs):
        off = pool_base_off + (ptr - arm9_text.ORIG_ARENA_LO_VA)
        end = built_rom.arm9.index(0, off)
        raw = built_rom.arm9[off:end]
        if MARKER_RE.match(raw):
            print(f"FAIL debug_off: marker string in speaker {i}: {raw!r}", file=sys.stderr)
            return 1
        built_entries.append(raw)
    spk_table.entries = built_entries
    expected_arm9, spk_writes = arm9_text.pack_speakers_auto_with_writes(
        patched_arm9, spk_table, base=orig_rom.arm9RamAddress, orig_arm9=orig_arm9
    )
    if built_rom.arm9 != expected_arm9:
        errs, _ = romdiff.check(expected_arm9, built_rom.arm9, allowed=[], writes=[])
        print("FAIL debug_off: unexpected ARM9 bytes:\n" + "\n".join(errs[:20]), file=sys.stderr)
        return 1
    errs, _ = romdiff.check(orig_arm9, built_rom.arm9, allowed=[], writes=patch_writes + spk_writes)
    if errs:
        print("FAIL debug_off: ARM9 write-log mismatch:\n" + "\n".join(errs[:20]), file=sys.stderr)
        return 1

    # 2. Verify no Phase 5 marker strings remain in any script/*.bin
    for path, fid in scriptbin.iter_script_files(built_rom):
        sf = scriptbin.unpack(built_rom.files[fid])
        for cmd in sf.commands:
            if cmd.opcode in (0x0034, 0x0036):
                raw = cmd.get_text_bytes()
                if MARKER_RE.match(raw):
                    print(f"FAIL debug_off: marker string in {path}: {raw[:40]!r}", file=sys.stderr)
                    return 1

    print(f"debug_off: ok (verified release-only ARM9 and 352 scripts in {built_path.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
