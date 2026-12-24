"""arm9_text.py: unpack and repack the ARM9 speaker name pointer table and string pool.

Verified layout in docs/re/text.md:
  - ARM9 load address: 0x02000000
  - Speaker pointer table: 0x0205B510 .. 0x0205B5C3 (45 u32 pointers)
  - Speaker string pool:   0x02064E64 .. 0x02065013 (432 bytes, 4-byte-aligned NUL-terminated Shift-JIS)
"""
from dataclasses import dataclass
import struct

ARM9_RAM_BASE = 0x02000000
SPEAKER_TABLE_VA = 0x0205B510
SPEAKER_COUNT = 45
SPEAKER_POOL_START_VA = 0x02064E64
SPEAKER_POOL_END_VA = 0x02065014  # 432 bytes total (0x1B0)


@dataclass
class SpeakerTable:
    entries: list[bytes]     # 45 raw byte strings (no trailing NUL)
    pool_order: list[int]    # speaker indices in ascending pool-offset order


def unpack_speakers(arm9: bytes, base: int = ARM9_RAM_BASE) -> SpeakerTable:
    """Read the 45 speaker name pointers and their NUL-terminated Shift-JIS strings."""
    tbl_off = SPEAKER_TABLE_VA - base
    ptrs = struct.unpack_from(f"<{SPEAKER_COUNT}I", arm9, tbl_off)

    entries: list[bytes] = []
    offset_pairs: list[tuple[int, int]] = []
    for idx, va in enumerate(ptrs):
        if not (SPEAKER_POOL_START_VA <= va < SPEAKER_POOL_END_VA):
            raise ValueError(f"speaker[{idx}] pointer 0x{va:08x} outside expected pool")
        off = va - base
        end = arm9.index(0, off)
        entries.append(arm9[off:end])
        offset_pairs.append((off, idx))

    offset_pairs.sort()
    pool_order = [idx for _, idx in offset_pairs]
    return SpeakerTable(entries=entries, pool_order=pool_order)


def pack_speakers_inplace(arm9: bytes, table: SpeakerTable, base: int = ARM9_RAM_BASE) -> bytes:
    """Write the 45 speaker strings back into the original 432-byte pool and update pointers.

    Preserving `table.pool_order` with 4-byte zero alignment produces a byte-identical ARM9
    when no entries are modified.
    """
    if len(table.entries) != SPEAKER_COUNT:
        raise ValueError(f"expected {SPEAKER_COUNT} speaker entries, got {len(table.entries)}")
    if sorted(table.pool_order) != list(range(SPEAKER_COUNT)):
        raise ValueError("pool_order must be a permutation of 0..44")

    pool_start = SPEAKER_POOL_START_VA - base
    pool_cap = SPEAKER_POOL_END_VA - SPEAKER_POOL_START_VA
    pool = bytearray()
    ptrs = [0] * SPEAKER_COUNT

    for idx in table.pool_order:
        raw = table.entries[idx]
        if b"\x00" in raw:
            raise ValueError(f"speaker[{idx}] contains embedded NUL")
        ptrs[idx] = SPEAKER_POOL_START_VA + len(pool)
        pool.extend(raw)
        pool.append(0)
        while len(pool) % 4 != 0:
            pool.append(0)

    if len(pool) > pool_cap:
        raise ValueError(f"speaker pool {len(pool)} bytes exceeds in-place capacity {pool_cap}")
    if len(pool) < pool_cap:
        pool.extend(b"\x00" * (pool_cap - len(pool)))

    out = bytearray(arm9)
    out[pool_start : pool_start + pool_cap] = pool
    tbl_off = SPEAKER_TABLE_VA - base
    struct.pack_into(f"<{SPEAKER_COUNT}I", out, tbl_off, *ptrs)
    return bytes(out)
