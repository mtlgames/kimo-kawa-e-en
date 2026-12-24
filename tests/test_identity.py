"""Phase 3 identity build tests: unpack -> repack with no edits -> byte-identical.

Kept green forever across all later phases by testing each binary codec directly and running
build.build(identity=True) into a temporary path against rom/Kimo Kawa E (Japan).nds.
"""
import hashlib
import struct
import sys
from pathlib import Path

import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))

import arm9_text  # noqa: E402
import build  # noqa: E402
import check_rom  # noqa: E402
import nftr  # noqa: E402
import scriptbin  # noqa: E402


@pytest.fixture(scope="module")
def orig_bytes() -> bytes:
    if not build.DUMP.exists():
        pytest.skip("no dump in rom/")
    check_rom.check()
    return build.DUMP.read_bytes()


@pytest.fixture(scope="module")
def orig_rom(orig_bytes: bytes) -> ndspy.rom.NintendoDSRom:
    return ndspy.rom.NintendoDSRom(orig_bytes)


def test_scriptbin_jump_relocation():
    """Unit test (no ROM required): growing/shrinking strings updates forward and backward jumps."""
    # Build a synthetic script:
    #   cmd 0: 0x004C conditional jump -> cmd 3
    #   cmd 1: 0x0034 dialogue (speaker 6, "Hi")
    #   cmd 2: 0x0035 wait
    #   cmd 3: 0x0034 dialogue (speaker 0, "End")
    #   cmd 4: 0x003E backward jump -> cmd 1
    def mk_cmd(op: int, payload: bytes) -> bytes:
        return struct.pack("<HI", op, 6 + len(payload)) + payload

    c1 = mk_cmd(0x0034, struct.pack("<I", 6) + bytes([2]) + b"Hi\x00")
    c2 = mk_cmd(0x0035, b"")
    c3 = mk_cmd(0x0034, struct.pack("<I", 0) + bytes([3]) + b"End\x00")
    pos0 = 4
    pos1 = pos0 + 10
    pos2 = pos1 + len(c1)
    pos3 = pos2 + len(c2)
    pos4 = pos3 + len(c3)
    raw = (
        struct.pack("<I", 0)
        + mk_cmd(0x004C, struct.pack("<i", pos3 - pos0))
        + c1
        + c2
        + c3
        + mk_cmd(0x003E, struct.pack("<i", pos1 - pos4))
    )

    sf = scriptbin.unpack(raw)
    assert len(sf.commands) == 5
    assert sf.commands[0].target_idx == 3
    assert sf.commands[4].target_idx == 1
    assert scriptbin.pack(sf) == raw

    # Grow cmd 1 by 10 bytes and shrink cmd 3 by 2 bytes; jumps must still land on cmds 3 and 1
    sf.commands[1].set_text_bytes(b"Hello, world")
    sf.commands[3].set_text_bytes(b"X")
    repacked = scriptbin.pack(sf)
    sf2 = scriptbin.unpack(repacked)
    assert sf2.commands[0].target_idx == 3
    assert sf2.commands[4].target_idx == 1
    assert sf2.commands[1].get_text_bytes() == b"Hello, world"
    assert sf2.commands[3].get_text_bytes() == b"X"


def _assert_bytes_equal(got: bytes, want: bytes, label: str) -> None:
    if got != want:
        first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        pytest.fail(
            f"{label}: byte mismatch (len {len(got)} vs {len(want)}, first diff at 0x{first:x}: "
            f"{got[first:first + 8].hex()} vs {want[first:first + 8].hex()})"
        )


def test_scriptbin_identity_all_352(orig_rom: ndspy.rom.NintendoDSRom):
    scripts = scriptbin.iter_script_files(orig_rom)
    assert len(scripts) == 352

    total_cmds = 0
    total_jumps = 0
    for path, fid in scripts:
        raw = orig_rom.files[fid]
        sf = scriptbin.unpack(raw)
        repacked = scriptbin.pack(sf)
        _assert_bytes_equal(repacked, raw, path)
        total_cmds += len(sf.commands)
        total_jumps += sum(1 for c in sf.commands if c.opcode in scriptbin.JUMP_OPS)

    assert total_cmds == 46637
    assert total_jumps == 848


def test_nftr_identity(orig_rom: ndspy.rom.NintendoDSRom):
    raw = orig_rom.files[orig_rom.filenames.idOf("LC12.NFTR")]
    font = nftr.unpack(raw)
    assert len(font.glyphs) == 6953
    assert len(font.width_tables) == 1
    assert len(font.cmaps) == 72
    _assert_bytes_equal(nftr.pack(font), raw, "LC12.NFTR")


def test_arm9_speakers_identity(orig_rom: ndspy.rom.NintendoDSRom):
    table = arm9_text.unpack_speakers(orig_rom.arm9, base=orig_rom.arm9RamAddress)
    assert len(table.entries) == 45
    assert table.entries[6].decode("cp932") == "海夢（かいむ）"
    assert table.entries[44] == b""
    repacked = arm9_text.pack_speakers_inplace(orig_rom.arm9, table, base=orig_rom.arm9RamAddress)
    _assert_bytes_equal(repacked, orig_rom.arm9, "arm9.bin")


def test_full_rom_identity_build(orig_bytes: bytes, tmp_path: Path):
    out_path = tmp_path / "identity.nds"
    build.build(out=out_path, identity=True)
    rebuilt = out_path.read_bytes()
    assert len(rebuilt) == len(orig_bytes)
    assert hashlib.sha1(rebuilt).hexdigest() == hashlib.sha1(orig_bytes).hexdigest()
    _assert_bytes_equal(rebuilt, orig_bytes, "identity.nds")
