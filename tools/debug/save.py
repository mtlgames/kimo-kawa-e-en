"""Save editor for Kimo Kawa E! (NDS DeSmuME .dsv / raw 512-byte EEPROM).

Starts from a game-written base save (work/saves/base.dsv), modifies fields,
and recomputes the game's CRC-32 (0x04C11DB7, MSB-first chained over magic + 0xE8 payload).

Usage:
    python -X utf8 tools/debug/save.py --verify work/saves/base.dsv
    python -X utf8 tools/debug/save.py --in work/saves/base.dsv --out work/saves/custom.dsv --slot 0 --part 0 --day 3 --time afternoon --hours 12 --minutes 34 --unlock-all
    python -X utf8 tools/debug/save.py --make-fixtures work/saves
"""
import argparse
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DEFAULT_BASE = ROOT / "work" / "saves" / "base.dsv"

# Exact DeSmuME .dsv footer captured from game-written 512-byte EEPROM (0x0901)
DESMUME_FOOTER = (
    b"|<--Snip above here to create a raw sav by excluding this DeSmuME savedata footer:"
    b"\x01\x00\x00\x00\x00\x02\x00\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x02\x00\x00\x00\x00\x00\x00"
    b"|-DESMUME SAVE-|"
)

MAGIC = b"KmKwE" + b"\x00" * 11
PAYLOAD_OFF = 0x18
PAYLOAD_SIZE = 0xE8
SLOT_SIZE = 0x2C
NUM_SLOTS = 4
SYS_OFF = PAYLOAD_OFF + SLOT_SIZE * NUM_SLOTS  # 0x0C8
RAW_EEPROM_SIZE = 0x200

TIME_OF_DAY = {
    "morning": 0,    # ((0+3)%12)*2 = 6 (午前)
    "afternoon": 3,  # ((3+3)%12)*2 = 12 (午後)
    "night": 6,      # ((6+3)%12)*2 = 18 (夜)
    "latenight": 9,  # ((9+3)%12)*2 = 0 (深夜)
}


def _make_crc_table():
    poly = 0x04C11DB7
    tbl = []
    for i in range(256):
        c = (i << 24) & 0xFFFFFFFF
        for _ in range(8):
            c = (((c << 1) ^ poly) if (c & 0x80000000) else (c << 1)) & 0xFFFFFFFF
        tbl.append(c)
    return tbl


_CRC_TABLE = _make_crc_table()


def game_crc32(init: int, data: bytes) -> int:
    c = init & 0xFFFFFFFF
    for b in data:
        idx = (b ^ (c >> 24)) & 0xFF
        c = (_CRC_TABLE[idx] ^ ((c << 8) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return (~c) & 0xFFFFFFFF


def compute_header_crc(magic: bytes, payload: bytes) -> int:
    assert len(magic) == 16 and len(payload) == PAYLOAD_SIZE
    c1 = game_crc32(0xFFFFFFFF, magic)
    return game_crc32(c1, payload)


def verify_save(data: bytes) -> tuple[bool, str]:
    if len(data) < RAW_EEPROM_SIZE:
        return False, f"file too short ({len(data)} < {RAW_EEPROM_SIZE})"
    magic = data[0:16]
    if magic != MAGIC:
        return False, f"bad magic {magic!r}"
    stored_crc, stored_sz = struct.unpack_from("<II", data, 0x10)
    if stored_sz != PAYLOAD_SIZE:
        return False, f"bad payload size {stored_sz:#x} (want {PAYLOAD_SIZE:#x})"
    calc_crc = compute_header_crc(magic, data[PAYLOAD_OFF:PAYLOAD_OFF + PAYLOAD_SIZE])
    if calc_crc != stored_crc:
        return False, f"CRC mismatch: stored={stored_crc:#010x} calc={calc_crc:#010x}"
    return True, f"ok (crc={calc_crc:#010x}, len={len(data)})"


def fix_checksum(buf: bytearray) -> None:
    buf[0:16] = MAGIC
    crc = compute_header_crc(MAGIC, bytes(buf[PAYLOAD_OFF:PAYLOAD_OFF + PAYLOAD_SIZE]))
    struct.pack_into("<II", buf, 0x10, crc, PAYLOAD_SIZE)


def edit_slot(
    buf: bytearray,
    slot: int,
    *,
    valid: int = 1,
    loop_count: int = 1,
    part: int = 0,
    chapter: int = 1,
    day: int = 1,
    time_name: str = "morning",
    hours: int = 0,
    minutes: int = 0,
    affection: int = 50,
    discipline: int = 50,
) -> None:
    if not (0 <= slot < NUM_SLOTS):
        raise ValueError(f"slot must be 0..3, got {slot}")
    off = PAYLOAD_OFF + slot * SLOT_SIZE
    buf[off:off + SLOT_SIZE] = b"\x00" * SLOT_SIZE
    buf[off + 0x00] = valid & 0xFF
    buf[off + 0x01] = loop_count & 0xFF
    buf[off + 0x02] = part & 0xFF
    buf[off + 0x03] = chapter & 0xFF
    step = max(0, (day - 1) * 12 + TIME_OF_DAY[time_name])
    struct.pack_into("<h", buf, off + 0x0A, step)
    frames = (hours * 3600 + minutes * 60) * 60
    struct.pack_into("<I", buf, off + 0x0C, frames)
    for h in range(6):
        hoff = off + 0x12 + h * 4
        struct.pack_into("<bb", buf, hoff, max(-128, min(127, affection)), max(-128, min(127, discipline)))


def edit_system(
    buf: bytearray,
    *,
    unlock_all: bool = False,
    help_on: bool | None = None,
    text_speed: int | None = None,
) -> None:
    if unlock_all:
        for i in range(16):
            buf[SYS_OFF + i] = 0xFF
    if help_on is not None:
        if help_on:
            buf[SYS_OFF] |= 1
        else:
            buf[SYS_OFF] &= ~1
    if text_speed is not None:
        buf[SYS_OFF + 0x13] = text_speed & 0xFF


def make_default_base() -> bytes:
    """Reconstruct the exact byte-for-byte initial game-written 634-byte DeSmuME .dsv (crc=0x0196c478)."""
    buf = bytearray(b"\xff" * RAW_EEPROM_SIZE) + bytearray(DESMUME_FOOTER)
    buf[PAYLOAD_OFF:PAYLOAD_OFF + PAYLOAD_SIZE] = b"\x00" * PAYLOAD_SIZE
    buf[SYS_OFF + 0x00] = 0x01  # Help ON
    buf[SYS_OFF + 0x10] = 0x18  # voice_vol
    buf[SYS_OFF + 0x11] = 0x7F  # bgm_vol
    buf[SYS_OFF + 0x12] = 0x7F  # se_vol
    buf[SYS_OFF + 0x13] = 0x07  # text_speed
    fix_checksum(buf)
    return bytes(buf)


def load_base(base_path: Path) -> bytes:
    if base_path.exists():
        return base_path.read_bytes()
    return make_default_base()


def make_fixtures(base_path: Path, out_dir: Path) -> list[Path]:
    base = load_base(base_path)
    ok, msg = verify_save(base)
    if not ok:
        raise RuntimeError(f"base save invalid ({base_path}): {msg}")
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    # 1. Slot 1 valid save (loads into Part 1 Board via Title -> Continue -> Slot 1)
    b = bytearray(base)
    edit_slot(b, 0, valid=1, loop_count=1, part=0, chapter=1, day=2, time_name="afternoon", hours=1, minutes=23)
    edit_system(b, unlock_all=True, help_on=True)
    fix_checksum(b)
    p1 = out_dir / "test_slot1_board.dsv"
    p1.write_bytes(b)
    written.append(p1)

    # 2. Stress-style all 3 normal slots + max play time (99:59) + all unlocks (slot 3 empty for uniform Continue route)
    b = bytearray(base)
    edit_slot(b, 0, valid=1, loop_count=9, part=0, chapter=1, day=15, time_name="latenight", hours=99, minutes=59, affection=100, discipline=100)
    edit_slot(b, 1, valid=1, loop_count=2, part=1, chapter=2, day=5, time_name="night", hours=12, minutes=34, affection=80, discipline=75)
    edit_slot(b, 2, valid=1, loop_count=3, part=2, chapter=3, day=10, time_name="morning", hours=0, minutes=1, affection=100, discipline=100)
    edit_system(b, unlock_all=True, help_on=True, text_speed=0)
    fix_checksum(b)
    p2 = out_dir / "test_full_maxtime.dsv"
    p2.write_bytes(b)
    written.append(p2)

    return written


def make_stress_saves(base_path: Path, out_dir: Path) -> list[Path]:
    """Generate Phase 8 stress-save fixtures (max time, full slots + quick-save, corrupt CRC)."""
    base = load_base(base_path)
    ok, msg = verify_save(base)
    if not ok:
        raise RuntimeError(f"base save invalid ({base_path}): {msg}")
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    # 1. All 3 normal slots populated with max play time (99:59), loop 9, day 15 Late Night, all unlocked
    b = bytearray(base)
    edit_slot(b, 0, valid=1, loop_count=9, part=0, chapter=1, day=15, time_name="latenight", hours=99, minutes=59, affection=100, discipline=100)
    edit_slot(b, 1, valid=1, loop_count=2, part=1, chapter=2, day=5, time_name="night", hours=12, minutes=34, affection=80, discipline=75)
    edit_slot(b, 2, valid=1, loop_count=3, part=2, chapter=3, day=10, time_name="morning", hours=0, minutes=1, affection=100, discipline=100)
    edit_system(b, unlock_all=True, help_on=True, text_speed=0)
    fix_checksum(b)
    p1 = out_dir / "stress_maxtime.dsv"
    p1.write_bytes(b)
    written.append(p1)

    # 2. All 3 normal slots + Quick-Save slot (slot 3) populated (tests Quick-Save badge & overwrite warning)
    b = bytearray(base)
    edit_slot(b, 0, valid=1, loop_count=4, part=0, chapter=1, day=7, time_name="afternoon", hours=23, minutes=45, affection=90, discipline=85)
    edit_slot(b, 1, valid=1, loop_count=1, part=1, chapter=2, day=3, time_name="morning", hours=0, minutes=0, affection=0, discipline=0)
    edit_slot(b, 2, valid=1, loop_count=9, part=2, chapter=3, day=14, time_name="latenight", hours=99, minutes=59, affection=100, discipline=100)
    edit_slot(b, 3, valid=1, loop_count=5, part=0, chapter=1, day=12, time_name="afternoon", hours=55, minutes=55, affection=60, discipline=60)
    edit_system(b, unlock_all=True, help_on=True, text_speed=0)
    fix_checksum(b)
    p2 = out_dir / "stress_quicksave.dsv"
    p2.write_bytes(b)
    written.append(p2)

    # 3. Intentionally corrupted CRC save (valid magic, broken CRC -> triggers warning03 on cold boot)
    b = bytearray(base)
    b[0x10] ^= 0xFF
    p3 = out_dir / "stress_corrupt.dsv"
    p3.write_bytes(b)
    written.append(p3)

    return written


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", type=Path, default=DEFAULT_BASE, help="base .dsv save file")
    ap.add_argument("--out", type=Path, help="output .dsv save file")
    ap.add_argument("--verify", type=Path, help="verify an existing .dsv save file and exit")
    ap.add_argument("--make-fixtures", type=Path, help="write standard test save fixtures into DIR")
    ap.add_argument("--make-stress", type=Path, help="write Phase 8 stress save fixtures into DIR")
    ap.add_argument("--slot", type=int, choices=[0, 1, 2, 3], help="slot index to populate (0-2 normal, 3 quick-save)")
    ap.add_argument("--loop", type=int, default=1, help="playthrough count (周目)")
    ap.add_argument("--part", type=int, default=0, help="story part (0..3)")
    ap.add_argument("--chapter", type=int, default=1, help="sub-chapter (1..6)")
    ap.add_argument("--day", type=int, default=1, help="day number (1..30)")
    ap.add_argument("--time", choices=list(TIME_OF_DAY), default="morning")
    ap.add_argument("--hours", type=int, default=0)
    ap.add_argument("--minutes", type=int, default=0)
    ap.add_argument("--affection", type=int, default=50)
    ap.add_argument("--discipline", type=int, default=50)
    ap.add_argument("--unlock-all", action="store_true", help="unlock all CGs and minigames in Extras")
    ap.add_argument("--help-on", action="store_true")
    ap.add_argument("--help-off", action="store_true")
    ap.add_argument("--text-speed", type=int)
    a = ap.parse_args(argv)

    if a.verify:
        ok, msg = verify_save(a.verify.read_bytes())
        print(f"{a.verify}: {msg}")
        return 0 if ok else 1

    if a.make_fixtures:
        for p in make_fixtures(a.inp, a.make_fixtures):
            ok, msg = verify_save(p.read_bytes())
            print(f"wrote {p}: {msg}")
            if not ok:
                return 1
        return 0

    if a.make_stress:
        for p in make_stress_saves(a.inp, a.make_stress):
            if "corrupt" in p.name:
                print(f"wrote {p}: intentional corrupt CRC")
            else:
                ok, msg = verify_save(p.read_bytes())
                print(f"wrote {p}: {msg}")
                if not ok:
                    return 1
        return 0

    if not a.out:
        ap.error("need --out, --verify, --make-fixtures, or --make-stress")

    buf = bytearray(load_base(a.inp))
    ok, msg = verify_save(bytes(buf))
    if not ok:
        sys.exit(f"base save invalid: {msg}")
    if a.slot is not None:
        edit_slot(
            buf,
            a.slot,
            loop_count=a.loop,
            part=a.part,
            chapter=a.chapter,
            day=a.day,
            time_name=a.time,
            hours=a.hours,
            minutes=a.minutes,
            affection=a.affection,
            discipline=a.discipline,
        )
    help_flag = True if a.help_on else (False if a.help_off else None)
    edit_system(buf, unlock_all=a.unlock_all, help_on=help_flag, text_speed=a.text_speed)
    fix_checksum(buf)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(buf)
    ok, msg = verify_save(bytes(buf))
    print(f"wrote {a.out}: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
