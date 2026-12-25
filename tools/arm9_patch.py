"""arm9_patch.py: verified ARM9 engine patches for Kimo Kawa E! (NDS) English VWF build.

Every patch verifies the exact original ARM9 instruction bytes before writing so a wrong ROM
revision or shifted offset fails loudly at build time (per pipeline.md).

Patches applied:
  1. TextBox::init hSpace (0x02025C20):       mov r0, #2 -> mov r0, #0
  2. DrawText1 instant hSpace (0x02025D18):   mov r0, #2 -> mov r0, #0
  3. DrawText1 typewriter hSpace (0x02025EB8): add r0, r0, #2 -> add r0, r0, #0
  4. Dialogue box X origin (0x020483FC):      mov ip, #0x0a -> mov ip, #0x10 (centers 224px canvas
     with symmetric 14px margins inside the x=2..253 dialogue box without touching OBJ VRAM size)
  5. SpeakerCenterX (0x02048628..0x02048640): replace /12 7-case switch with pixel centering
     max(4, (113 - width_px) >> 1) inside the 108px (x=2..109) nameplate inner frame.
  6. Backlog slot stride (0x0202DAC0):        mov r1, #0x72 (114B) -> mov r1, #0x120 (288B)
"""
from dataclasses import dataclass
import struct

import capstone
import keystone

ARM9_RAM_BASE = 0x02000000


@dataclass(frozen=True)
class ArmPatch:
    name: str
    va: int
    orig_hex: str
    asm: str


def _assemble_arm(asm_text: str, va: int) -> bytes:
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
    enc, count = ks.asm(asm_text, va)
    if not enc or count == 0:
        raise ValueError(f"keystone failed to assemble at 0x{va:08X}: {asm_text!r}")
    return bytes(enc)


PATCHES: tuple[ArmPatch, ...] = (
    ArmPatch(
        name="textbox_init_hspace_0",
        va=0x02025C20,
        orig_hex="0200a0e3",  # mov r0, #2
        asm="mov r0, #0",
    ),
    ArmPatch(
        name="drawtext1_instant_hspace_0",
        va=0x02025D18,
        orig_hex="0200a0e3",  # mov r0, #2
        asm="mov r0, #0",
    ),
    ArmPatch(
        name="drawtext1_typewriter_hspace_0",
        va=0x02025EB8,
        orig_hex="020080e2",  # add r0, r0, #2
        asm="add r0, r0, #0",
    ),
    ArmPatch(
        name="dialogue_box_x_16",
        va=0x020483FC,
        orig_hex="0ac0a0e3",  # mov ip, #0x0a
        asm="mov ip, #0x10",  # centers 224px canvas at x=16..239 inside x=2..253 frame
    ),
    ArmPatch(
        name="speaker_pixel_center",
        va=0x02048628,
        # ldr r2, [pc,#0x74]; lsr r1, r0, #0x1f; smull r0, r3, r2, r0; add r3, r1, r3, asr #1; cmp r3, #7; addls pc, pc, r3, lsl #2
        orig_hex="74209fe5a01fa0e19200c3e0c33081e0070053e303f18f90",
        asm="\n".join([
            "rsbs r0, r0, #115",
            "movmi r0, #0",
            "asr r0, r0, #1",
            "cmp r0, #4",
            "movlt r0, #4",
            "pop {r3, pc}",
        ]),
    ),
    ArmPatch(
        name="backlog_stride_288",
        va=0x0202DAC0,
        orig_hex="7210a0e3",  # mov r1, #0x72 (114 bytes/slot)
        asm="mov r1, #0x120",  # 288 bytes/slot (fits 255B dialogue + 30B speaker + 2 NULs)
    ),
)


def apply_patches(arm9: bytes, base: int = ARM9_RAM_BASE) -> tuple[bytes, list[tuple[int, bytes, bytes, str]]]:
    """Apply all verified ARM9 engine patches and return (patched_arm9, write_records).

    Each write record is (offset_in_arm9, expected_orig_bytes, new_bytes, patch_name).
    """
    buf = bytearray(arm9)
    writes: list[tuple[int, bytes, bytes, str]] = []
    for p in PATCHES:
        orig = bytes.fromhex(p.orig_hex)
        new = _assemble_arm(p.asm, p.va)
        if len(new) != len(orig):
            raise ValueError(
                f"patch {p.name} at 0x{p.va:08X}: assembled {len(new)}B != expected {len(orig)}B"
            )
        off = p.va - base
        actual = bytes(buf[off : off + len(orig)])
        if actual != orig:
            raise ValueError(
                f"patch {p.name} at 0x{p.va:08X}: original bytes mismatch "
                f"(got {actual.hex()}, expected {orig.hex()})"
            )
        buf[off : off + len(new)] = new
        writes.append((off, orig, new, p.name))
    return bytes(buf), writes


def check_no_swallowed_branch_targets(arm9: bytes, base: int = ARM9_RAM_BASE) -> list[str]:
    """Verify no ARM B/BL instruction in `arm9` lands strictly inside any patched span."""
    spans = [(p.name, p.va, p.va + len(bytes.fromhex(p.orig_hex))) for p in PATCHES]
    errors: list[str] = []
    for off in range(0, len(arm9) - 4, 4):
        w = struct.unpack_from("<I", arm9, off)[0]
        if (w & 0x0E000000) != 0x0A000000:
            continue
        imm = w & 0x00FFFFFF
        if imm & 0x00800000:
            imm -= 0x01000000
        src_va = base + off
        dst_va = src_va + 8 + (imm << 2)
        for name, lo, hi in spans:
            if lo < dst_va < hi and not (lo <= src_va < hi):
                errors.append(f"branch at 0x{src_va:08X} lands inside patch {name} (0x{lo:08X}..0x{hi:08X}) at 0x{dst_va:08X}")
    return errors


def disassemble_patches(arm9_patched: bytes, base: int = ARM9_RAM_BASE) -> dict[str, list[str]]:
    """Disassemble each patched span with capstone for test verification."""
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    out: dict[str, list[str]] = {}
    for p in PATCHES:
        n = len(bytes.fromhex(p.orig_hex))
        off = p.va - base
        lines = [
            f"0x{ins.address:08X}: {ins.mnemonic} {ins.op_str}".strip()
            for ins in md.disasm(arm9_patched[off : off + n], p.va)
        ]
        out[p.name] = lines
    return out
