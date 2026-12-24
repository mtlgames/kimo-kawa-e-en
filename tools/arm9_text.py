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

# Verified crt0 / autoload layout (docs/re/rom-and-code.md + crt0 disassembly):
#   do_autoload runs BEFORE crt0 zeros static BSS [mp[3]..mp[4]) = [0x02068740..0x020A0480).
#   Therefore a 3rd resident autoload block placed at 0x020A0480 survives BSS zeroing intact
#   as long as mp[4] stays 0x020A0480 and OS_GetInitArenaLo (0x02004B14) is raised to 0x020A0480 + size.
MODULE_PARAMS_VA = 0x02000B9C
ARENA_LO_LITERAL_VA = 0x02004B14
ORIG_AUTOLOAD_LIST_VA = 0x02068AC0
ORIG_AUTOLOAD_LIST_END_VA = 0x02068AD8
ORIG_ARENA_LO_VA = 0x020A0480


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


def pack_speakers_auto(arm9: bytes, table: SpeakerTable, base: int = ARM9_RAM_BASE) -> bytes:
    """Pack speaker strings in-place if they fit in the original 432B pool, else append a 3rd autoload block.

    When relocating to 0x020A0480, zeros the vacated 432B original pool so leftover-Japanese scans stay clean.
    """
    if len(table.entries) != SPEAKER_COUNT:
        raise ValueError(f"expected {SPEAKER_COUNT} speaker entries, got {len(table.entries)}")
    if sorted(table.pool_order) != list(range(SPEAKER_COUNT)):
        raise ValueError("pool_order must be a permutation of 0..44")

    pool = bytearray()
    rel_offs = [0] * SPEAKER_COUNT
    for idx in table.pool_order:
        raw = table.entries[idx]
        if b"\x00" in raw:
            raise ValueError(f"speaker[{idx}] contains embedded NUL")
        rel_offs[idx] = len(pool)
        pool.extend(raw)
        pool.append(0)
        while len(pool) % 4 != 0:
            pool.append(0)

    pool_cap = SPEAKER_POOL_END_VA - SPEAKER_POOL_START_VA
    if len(pool) <= pool_cap:
        return pack_speakers_inplace(arm9, table, base=base)

    # Relocate to a 3rd resident autoload block at 0x020A0480 (32-byte aligned for cacheline safety).
    mp_off = MODULE_PARAMS_VA - base
    al_start, al_end, al_data, bss_start, bss_end = struct.unpack_from("<5I", arm9, mp_off)
    if (al_start, al_end, bss_end) != (ORIG_AUTOLOAD_LIST_VA, ORIG_AUTOLOAD_LIST_END_VA, ORIG_ARENA_LO_VA):
        raise ValueError(
            f"unexpected module params: al=0x{al_start:08X}..0x{al_end:08X}, bss_end=0x{bss_end:08X}"
        )
    arena_off = ARENA_LO_LITERAL_VA - base
    if struct.unpack_from("<I", arm9, arena_off)[0] != ORIG_ARENA_LO_VA:
        raise ValueError("unexpected OS_GetInitArenaLo literal at 0x02004B14")
    al_list_off = al_start - base
    if al_end - base != len(arm9):
        raise ValueError(f"expected autoload list at end of arm9 (0x{al_end - base:X} vs 0x{len(arm9):X})")

    while len(pool) % 32 != 0:
        pool.append(0)
    dest_va = ORIG_ARENA_LO_VA
    new_arena_lo = dest_va + len(pool)

    orig_al_entries = arm9[al_list_off : al_end - base]
    new_al_entry = struct.pack("<3I", dest_va, len(pool), 0)
    new_al_list_va = ORIG_AUTOLOAD_LIST_VA + len(pool)
    new_al_list_end_va = new_al_list_va + len(orig_al_entries) + len(new_al_entry)

    out = bytearray(arm9[:al_list_off])
    out.extend(pool)
    out.extend(orig_al_entries)
    out.extend(new_al_entry)

    # Update module params (keep bss_end = ORIG_ARENA_LO_VA so crt0 does NOT zero our autoload block!)
    struct.pack_into("<2I", out, mp_off, new_al_list_va, new_al_list_end_va)
    # Raise OS_GetInitArenaLo so the heap starts above our relocated speaker pool
    struct.pack_into("<I", out, arena_off, new_arena_lo)
    # Zero the vacated original 432B speaker pool
    orig_pool_off = SPEAKER_POOL_START_VA - base
    out[orig_pool_off : orig_pool_off + pool_cap] = b"\x00" * pool_cap
    # Repoint all 45 speaker table entries
    ptrs = [dest_va + rel_offs[i] for i in range(SPEAKER_COUNT)]
    struct.pack_into(f"<{SPEAKER_COUNT}I", out, SPEAKER_TABLE_VA - base, *ptrs)
    return bytes(out)
