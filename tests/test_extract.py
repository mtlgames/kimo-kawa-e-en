"""Phase 4 extraction tests: table bijectivity, encode(decode()) roundtrip, full ROM coverage, and no-clobber.

Runs against the ORIGINAL ROM (`rom/Kimo Kawa E (Japan).nds`), `tbl/jp.tbl`, `tbl/en.tbl`, and `script/`.
"""
import json
from pathlib import Path
import re
import sys

import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))

import arm9_text  # noqa: E402
import check_rom  # noqa: E402
import extract  # noqa: E402
import nftr  # noqa: E402
import scriptbin  # noqa: E402
import tbl  # noqa: E402

HEX_ESCAPE_RE = re.compile(r"\[[0-9A-Fa-f]{2}\]")


def _find_sjis_kana_runs(blob: bytes, min_chars: int = 2) -> list[tuple[int, str]]:
    """Unmasked scan for Shift-JIS runs of >= min_chars containing at least one kana."""
    hits: list[tuple[int, str]] = []
    i = 0
    n = len(blob)
    while i < n - 1:
        b0, b1 = blob[i], blob[i + 1]
        c = (b0 << 8) | b1
        is_kana = 0x829F <= c <= 0x82F1 or 0x8340 <= c <= 0x8396
        is_kanji = (0x889F <= c <= 0x9FFC or 0xE040 <= c <= 0xEAA4) and 0x40 <= b1 <= 0xFC and b1 != 0x7F
        if is_kana or is_kanji:
            start = i
            cnt = 0
            while i < n - 1:
                b0, b1 = blob[i], blob[i + 1]
                c = (b0 << 8) | b1
                is_kana = 0x829F <= c <= 0x82F1 or 0x8340 <= c <= 0x8396
                is_kanji = (0x889F <= c <= 0x9FFC or 0xE040 <= c <= 0xEAA4) and 0x40 <= b1 <= 0xFC and b1 != 0x7F
                if is_kana or is_kanji:
                    i += 2
                    cnt += 1
                else:
                    break
            if cnt >= min_chars:
                txt = blob[start:i].decode("cp932", "replace")
                if any("\u3040" <= ch <= "\u30ff" for ch in txt):
                    hits.append((start, txt))
            continue
        i += 1
    return hits


@pytest.fixture(scope="module")
def orig_rom() -> ndspy.rom.NintendoDSRom:
    if not extract.DUMP.exists():
        pytest.skip("no dump in rom/")
    check_rom.check()
    return ndspy.rom.NintendoDSRom(extract.DUMP.read_bytes())


@pytest.fixture(scope="module")
def jp_table() -> tbl.Table:
    return tbl.Table.load(extract.JP_TBL)


@pytest.fixture(scope="module")
def en_table() -> tbl.Table:
    return tbl.Table.load(extract.EN_TBL)


def test_tables_bijective_and_complete(orig_rom: ndspy.rom.NintendoDSRom, jp_table: tbl.Table, en_table: tbl.Table):
    """tbl/jp.tbl covers all 6,953 LC12.NFTR codes + ASCII + \\n bijectively; tbl/en.tbl is valid."""
    font = nftr.unpack(orig_rom.files[orig_rom.filenames.idOf("LC12.NFTR")])
    cmap = font.char_map()
    assert len(cmap) == 6953

    # Every LC12.NFTR code maps cleanly in jp.tbl and roundtrips byte-exact
    for code in sorted(cmap):
        raw = code.to_bytes(2, "big") if code > 0xFF else bytes([code])
        dec, used = jp_table.decode(raw, 0, length=len(raw))
        assert used == len(raw)
        assert not HEX_ESCAPE_RE.search(dec), f"unexpected hex escape for 0x{code:04X}: {dec!r}"
        assert jp_table.encode(dec) == raw

    # Line break, space, and unknown-byte [XX] roundtrip
    for t in (jp_table, en_table):
        assert t.decode(b"A\x0a B", 0, length=4) == ("A\\n B", 4)
        assert t.encode("A\\n B") == b"A\x0a B"
        # Unknown byte does not terminate decoding and roundtrips via [XX]
        dec, used = t.decode(b"A\x01B", 0, length=3)
        assert dec == "A[01]B" and used == 3
        assert t.encode(dec) == b"A\x01B"

    # Every multi-byte entry in en.tbl exists in LC12.NFTR
    for code_bytes, ch in en_table.dec.items():
        assert en_table.encode(ch) == code_bytes
        if len(code_bytes) == 2:
            code = int.from_bytes(code_bytes, "big")
            assert code in cmap, f"en.tbl symbol {ch!r} (0x{code:04X}) missing from LC12.NFTR"


def test_roundtrip_speakers_and_arm9_repack(orig_rom: ndspy.rom.NintendoDSRom, jp_table: tbl.Table):
    """All 45 ARM9 speakers roundtrip encode(decode()) == orig and repack to byte-identical arm9.bin."""
    doc = json.loads((extract.SCRIPT_DIR / "speakers.json").read_text(encoding="utf-8"))
    orig_tbl = arm9_text.unpack_speakers(orig_rom.arm9, base=orig_rom.arm9RamAddress)
    entries = doc["entries"]
    assert len(entries) == 45
    assert doc["pool_order"] == orig_tbl.pool_order

    reencoded: list[bytes] = []
    for idx, (entry, orig_raw) in enumerate(zip(entries, orig_tbl.entries)):
        assert entry["id"] == f"speaker:{idx:02d}"
        assert entry["index"] == idx
        assert entry["box"] == "speaker"
        assert entry["orig_len"] == len(orig_raw)
        assert not HEX_ESCAPE_RE.search(entry["jp"])
        raw = jp_table.encode(entry["jp"])
        assert raw == orig_raw
        reencoded.append(raw)

    rebuilt_arm9 = arm9_text.pack_speakers_inplace(
        orig_rom.arm9,
        arm9_text.SpeakerTable(entries=reencoded, pool_order=doc["pool_order"]),
        base=orig_rom.arm9RamAddress,
    )
    assert rebuilt_arm9 == orig_rom.arm9


def test_roundtrip_all_scripts_and_binary_repack(orig_rom: ndspy.rom.NintendoDSRom, jp_table: tbl.Table):
    """Every extracted dialogue (9,662) and choice (156) string roundtrips byte-exact and repacks all 310 scripts."""
    spk_doc = json.loads((extract.SCRIPT_DIR / "speakers.json").read_text(encoding="utf-8"))
    speaker_names = [e["jp"] for e in spk_doc["entries"]]

    adv_files = sorted((extract.SCRIPT_DIR / "adv").glob("*.json"))
    assert len(adv_files) == 310

    dlg_count = 0
    choice_count = 0
    trailing_spaces = 0
    punct_only = 0

    for jpath in adv_files:
        doc = json.loads(jpath.read_text(encoding="utf-8"))
        stem = jpath.stem
        nitro_path = doc["source"]
        assert nitro_path == f"script/{stem}.bin"
        orig_bin = orig_rom.files[orig_rom.filenames.idOf(nitro_path)]
        sf = scriptbin.unpack(orig_bin)

        for local_idx, entry in enumerate(doc["entries"]):
            assert entry["id"] == f"{stem}:{local_idx:04d}"
            cmd = sf.commands[entry["cmd_idx"]]
            assert f"0x{cmd.orig_pos:06X}" == entry["offset"]
            assert f"0x{cmd.opcode:04X}" == entry["opcode"]
            assert not HEX_ESCAPE_RE.search(entry["jp"]), f"hex escape in {entry['id']}: {entry['jp']!r}"

            orig_raw = cmd.get_text_bytes()
            assert len(orig_raw) == entry["orig_len"]
            reenc = jp_table.encode(entry["jp"])
            assert reenc == orig_raw, f"roundtrip mismatch at {entry['id']}"

            if cmd.opcode == 0x0034:
                dlg_count += 1
                assert entry["box"] == "dialogue"
                assert entry["speaker_id"] == cmd.arg0
                assert entry["speaker"] == speaker_names[cmd.arg0]
                if entry["jp"] and not any("\u3040" <= ch <= "\u9fff" or ch.isalnum() for ch in entry["jp"].replace("\\n", "")):
                    punct_only += 1
            elif cmd.opcode == 0x0036:
                choice_count += 1
                assert entry["box"] == "choice"
                assert entry["choice_count"] == cmd.arg0
                assert entry["jp"].count("\\n") + 1 == cmd.arg0 + 1
            else:
                pytest.fail(f"unexpected opcode {entry['opcode']} in {entry['id']}")

            if entry["jp"].endswith((" ", "\u3000")):
                trailing_spaces += 1

            cmd.set_text_bytes(reenc)

        assert scriptbin.pack(sf) == orig_bin, f"repacked {nitro_path} differs from original"

    assert dlg_count == 9662
    assert choice_count == 156
    assert trailing_spaces == 8
    assert punct_only == 80


def test_coverage_scripts_full_rom(orig_rom: ndspy.rom.NintendoDSRom):
    """All 352 script/*.bin files are 100% covered: no missed text commands and no JP in other opcodes."""
    extracted_by_file: dict[str, set[int]] = {}
    for jpath in (extract.SCRIPT_DIR / "adv").glob("*.json"):
        doc = json.loads(jpath.read_text(encoding="utf-8"))
        extracted_by_file[doc["source"]] = {e["cmd_idx"] for e in doc["entries"]}

    all_scripts = scriptbin.iter_script_files(orig_rom)
    assert len(all_scripts) == 352

    text_script_count = 0
    empty_script_count = 0
    total_jumps = 0
    other_op_jp_hits: list[tuple[str, int, int, list[tuple[int, str]]]] = []

    for nitro_path, fid in all_scripts:
        sf = scriptbin.unpack(orig_rom.files[fid])
        expected_cmds: set[int] = set()
        for ci, cmd in enumerate(sf.commands):
            if cmd.opcode in scriptbin.JUMP_OPS:
                assert cmd.target_idx is not None
                total_jumps += 1
            if cmd.opcode in (0x0034, 0x0036):
                expected_cmds.add(ci)
            elif cmd.opcode == 0x006C:
                pytest.fail(f"unexpected 0x006C in {nitro_path} cmd {ci}")
            elif cmd.opcode == 0x0033:
                # Verified discarded scene comment (ARM9 0x02027904)
                pass
            elif cmd.opcode in (0x003F, 0x0041, 0x004D, 0x0053):
                # Script filename (pure ASCII)
                assert cmd.get_text_bytes().isascii()
            else:
                hits = _find_sjis_kana_runs(cmd.payload, min_chars=2)
                if hits:
                    other_op_jp_hits.append((nitro_path, ci, cmd.opcode, hits))

        got_cmds = extracted_by_file.get(nitro_path, set())
        assert got_cmds == expected_cmds, f"coverage mismatch in {nitro_path}"
        if expected_cmds:
            text_script_count += 1
        else:
            empty_script_count += 1

    assert text_script_count == 310
    assert empty_script_count == 42
    assert total_jumps == 848
    assert other_op_jp_hits == [], f"unexpected JP in non-text script opcodes: {other_op_jp_hits[:5]}"


def test_coverage_arm9_and_data_bins(orig_rom: ndspy.rom.NintendoDSRom):
    """ARM9 speaker pool has zero unexplained gaps; no unextracted JP in ARM9 rodata or bin/*.bin."""
    arm9 = orig_rom.arm9
    base = orig_rom.arm9RamAddress
    spk_tbl = arm9_text.unpack_speakers(arm9, base=base)

    # 1. Every byte inside the 432-byte speaker pool is either string payload or NUL alignment padding
    pool_start = arm9_text.SPEAKER_POOL_START_VA - base
    pool_end = arm9_text.SPEAKER_POOL_END_VA - base
    covered = bytearray(pool_end - pool_start)
    cursor = 0
    for idx in spk_tbl.pool_order:
        raw = spk_tbl.entries[idx]
        end = cursor + len(raw) + 1  # string + NUL
        assert arm9[pool_start + cursor : pool_start + cursor + len(raw)] == raw
        assert arm9[pool_start + cursor + len(raw)] == 0
        for p in range(cursor, end):
            covered[p] = 1
        pad = (4 - (end % 4)) % 4
        assert arm9[pool_start + end : pool_start + end + pad] == b"\x00" * pad
        for p in range(end, end + pad):
            covered[p] = 1
        cursor = end + pad
    assert cursor == len(covered) and all(covered), "unexplained gap in ARM9 speaker pool"

    # 2. Unmasked Shift-JIS kana scan of ARM9 .rodata/.data outside the speaker pool
    ro_start = 0x5B000
    ro_hits = [
        (base + ro_start + off, txt)
        for off, txt in _find_sjis_kana_runs(arm9[ro_start:], min_chars=2)
        if not (arm9_text.SPEAKER_POOL_START_VA <= base + ro_start + off < arm9_text.SPEAKER_POOL_END_VA)
    ]
    assert ro_hits == [], f"unextracted JP in ARM9 .rodata: {ro_hits}"

    # 3. No character name literals anywhere in ARM9 outside the speaker pool (CP932 or UTF-16LE)
    char_names = ("コロネ", "まろん", "珊瑚", "ドリス", "サリエル", "姶良", "海夢", "聖羅", "サタナキア", "ゴモリー")
    stray_names = []
    for name in char_names:
        for enc in ("cp932", "utf-16-le"):
            pat = name.encode(enc)
            pos = 0
            while (idx := arm9.find(pat, pos)) != -1:
                va = base + idx
                if not (arm9_text.SPEAKER_POOL_START_VA <= va < arm9_text.SPEAKER_POOL_END_VA):
                    stray_names.append((name, enc, hex(va)))
                pos = idx + 1
    assert stray_names == [], f"character name outside ARM9 speaker pool: {stray_names}"

    # 4. Save/Load play-time numeric literals (non-translatable UI digits) verified in place
    for d in range(10):
        off = 0x0205C98C - base + d * 3
        assert arm9[off : off + 3] == chr(ord("０") + d).encode("cp932") + b"\x00"
    colon_off = 0x02067B68 - base
    assert arm9[colon_off : colon_off + 3] == "：".encode("cp932") + b"\x00"

    # 5. Unmasked Shift-JIS kana scan across all bin/*.bin NitroFS files
    def _walk(folder, prefix=""):
        out = []
        for f in folder.files:
            p = f"{prefix}{f}"
            if p.startswith("bin/") and p.endswith(".bin"):
                out.append((p, orig_rom.filenames.idOf(p)))
        for d, sub in folder.folders:
            out.extend(_walk(sub, f"{prefix}{d}/"))
        return out

    bin_files = _walk(orig_rom.filenames)
    assert len(bin_files) == 28
    bin_hits = [(p, hits) for p, fid in bin_files if (hits := _find_sjis_kana_runs(orig_rom.files[fid], min_chars=2))]
    assert bin_hits == [], f"unexpected JP in bin/*.bin: {bin_hits}"


def test_global_ids_unique_and_no_clobber(tmp_path: Path):
    """All 9,863 IDs are globally unique; extract refuses to overwrite existing script files without --force."""
    seen: set[str] = set()
    for path in sorted(extract.SCRIPT_DIR.rglob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for entry in doc["entries"]:
            eid = entry["id"]
            assert eid not in seen, f"duplicate id {eid!r}"
            seen.add(eid)
    assert len(seen) == 9863

    if not extract.DUMP.exists():
        pytest.skip("no dump in rom/")

    # Test no-clobber guard + custom target language parameter
    out_script = tmp_path / "script"
    out_tbl = tmp_path / "tbl"
    stats = extract.extract(
        rom_path=extract.DUMP,
        script_dir=out_script,
        tbl_dir=out_tbl,
        lang="fr",
        force=False,
        regen_tables=True,
    )
    assert stats["total"] == 9863
    spk = json.loads((out_script / "speakers.json").read_text(encoding="utf-8"))
    assert "fr" in spk["entries"][0] and "en" not in spk["entries"][0]

    # Second run without force must raise FileExistsError
    with pytest.raises(FileExistsError):
        extract.extract(
            rom_path=extract.DUMP,
            script_dir=out_script,
            tbl_dir=out_tbl,
            lang="fr",
            force=False,
        )
