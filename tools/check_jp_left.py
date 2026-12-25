"""check_jp_left.py: Run $SKILL/scripts/jp_left.py against the built NDS ROM's ARM9 and scripts.

Used as STEPS["jp_left"] in tools/release.py so the release gate checks the exact built image.
"""
import argparse
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import ndspy.rom

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import arm9_text  # noqa: E402
import scriptbin  # noqa: E402
from skill import SKILL  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rom", nargs="?", default=str(ROOT / "build" / "kimokawae_en.nds"))
    args = ap.parse_args(argv)

    jp_left = Path(SKILL) / "scripts" / "jp_left.py"
    if not jp_left.is_file():
        print(f"missing jp_left.py at {jp_left}", file=sys.stderr)
        return 1

    rom_path = Path(args.rom)
    if not rom_path.is_file():
        print(f"missing built ROM: {rom_path}", file=sys.stderr)
        return 1

    built_rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))
    py = [sys.executable, "-X", "utf8", str(jp_left)]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        arm9_p = tmp / "arm9.bin"
        arm9_p.write_bytes(built_rom.arm9)

        # 1. ARM9 .rodata/.data + relocated speaker pool
        checks: list[tuple[str, list[str]]] = [
            (
                "ARM9 rodata/data/speakers",
                py + [
                    str(arm9_p),
                    "--sjis", "--kanji-runs", "--min", "2",
                    "--range", "5B000-6873F",
                    "--range", f"68AC0-{len(built_rom.arm9) - 1:X}",
                ],
            )
        ]

        # 2. ARM9 speaker pointer slots
        tbl_off = arm9_text.SPEAKER_TABLE_VA - built_rom.arm9RamAddress
        ptrs = struct.unpack_from(f"<{arm9_text.SPEAKER_COUNT}I", built_rom.arm9, tbl_off)
        pool_base_off = arm9_text.ORIG_AUTOLOAD_LIST_VA - built_rom.arm9RamAddress
        slots_p = tmp / "speaker_slots.txt"
        slots_lines = [
            f"{tbl_off + 4 * i:X} {pool_base_off + (p - arm9_text.ORIG_ARENA_LO_VA):X}"
            for i, p in enumerate(ptrs)
        ]
        slots_p.write_text("\n".join(slots_lines) + "\n", encoding="utf-8", newline="\n")
        checks.append(
            (
                "ARM9 speaker slots",
                py + [str(arm9_p), "--sjis", "--kanji-runs", "--min", "1", "--slots", str(slots_p)],
            )
        )

        # 3 & 4. All 352 script/*.bin displayed strings and non-comment payloads
        disp_blob = bytearray()
        raw_no_comment = bytearray()
        for _path, fid in scriptbin.iter_script_files(built_rom):
            sf = scriptbin.unpack(built_rom.files[fid])
            for cmd in sf.commands:
                if cmd.opcode in (0x0034, 0x0036):
                    disp_blob.extend(cmd.get_text_bytes())
                    disp_blob.append(0)
                if cmd.opcode != 0x0033:
                    raw_no_comment.extend(cmd.payload)
                    raw_no_comment.append(0)

        disp_p = tmp / "scripts_displayed.bin"
        disp_p.write_bytes(bytes(disp_blob))
        checks.append(
            (
                "script displayed text (352 files)",
                py + [str(disp_p), "--sjis", "--kanji-runs", "--min", "1"],
            )
        )

        raw_p = tmp / "scripts_raw_nocomment.bin"
        raw_p.write_bytes(bytes(raw_no_comment))
        checks.append(
            (
                "script non-comment payloads (352 files)",
                py + [str(raw_p), "--sjis", "--min", "2"],
            )
        )

        for label, cmd in checks:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0:
                print(f"FAIL jp_left ({label}):\n{r.stdout}\n{r.stderr}", file=sys.stderr)
                return r.returncode
            print(f"jp_left ok: {label}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
