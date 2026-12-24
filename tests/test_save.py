"""Unit tests for the Kimo Kawa E! save editor (tools/debug/save.py)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "debug"))
import save as save_mod  # noqa: E402


def test_base_save_valid():
    data = save_mod.load_base(save_mod.DEFAULT_BASE)
    ok, msg = save_mod.verify_save(data)
    assert ok, msg
    # Byte-for-byte match against the real game-written base .dsv (crc=0x0196c478)
    assert data == save_mod.make_default_base()


def test_edit_and_crc_roundtrip(tmp_path):
    base = save_mod.load_base(save_mod.DEFAULT_BASE)
    buf = bytearray(base)
    save_mod.edit_slot(buf, 0, valid=1, loop_count=3, part=1, chapter=2, day=5, time_name="night", hours=12, minutes=34)
    save_mod.edit_system(buf, unlock_all=True, help_on=False, text_speed=0)
    save_mod.fix_checksum(buf)

    ok, msg = save_mod.verify_save(bytes(buf))
    assert ok, msg
    assert buf[save_mod.PAYLOAD_OFF] == 1
    assert buf[save_mod.SYS_OFF] == 0xFE
    assert buf[save_mod.SYS_OFF + 0x13] == 0

    # Flipping a payload byte must fail CRC verification
    corrupt = bytearray(buf)
    corrupt[save_mod.PAYLOAD_OFF + 5] ^= 0x01
    ok2, _ = save_mod.verify_save(bytes(corrupt))
    assert not ok2


def test_make_fixtures(tmp_path):
    written = save_mod.make_fixtures(save_mod.DEFAULT_BASE, tmp_path)
    assert len(written) >= 2
    for p in written:
        ok, msg = save_mod.verify_save(p.read_bytes())
        assert ok, f"{p}: {msg}"
