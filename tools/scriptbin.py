"""scriptbin.py: unpack and repack Kimo Kawa E! script/*.bin bytecode files.

Format (verified across all 352 script/*.bin files in docs/re/text.md):
  - 4-byte header: u32 = 0x00000000
  - Stream of variable-length command records from offset 4 to EOF:
      u16 opcode
      u32 size          (total record length including the 6-byte header, >= 6)
      u8  payload[size - 6]
  - Intra-script jumps (0x003E, 0x0040, 0x004C, 0x0052): payload is int32 rel_offset,
    with target_pos = cmd_start_pos + rel_offset landing on an exact command boundary.
  - String-bearing opcodes store u8 len, char[len], 0x00 after 0, 1, or 2 u32 arguments.
"""
from dataclasses import dataclass
import struct

JUMP_OPS = frozenset({0x003E, 0x0040, 0x004C, 0x0052})
SIMPLE_STR_OPS = frozenset({0x0033, 0x003F, 0x0041, 0x004D, 0x0053})
ARG1_STR_OPS = frozenset({0x0034, 0x0036})
ARG2_STR_OPS = frozenset({0x006C})
STRING_OPS = SIMPLE_STR_OPS | ARG1_STR_OPS | ARG2_STR_OPS


def str_prefix_len(opcode: int) -> int:
    if opcode in SIMPLE_STR_OPS:
        return 0
    if opcode in ARG1_STR_OPS:
        return 4
    if opcode in ARG2_STR_OPS:
        return 8
    raise ValueError(f"opcode 0x{opcode:04x} is not a string-bearing opcode")


@dataclass
class Command:
    opcode: int
    payload: bytes
    orig_pos: int = 0
    target_idx: int | None = None

    @property
    def arg0(self) -> int:
        if len(self.payload) < 4:
            raise ValueError(f"opcode 0x{self.opcode:04x} payload too short for arg0")
        return struct.unpack_from("<I", self.payload, 0)[0]

    def get_text_bytes(self) -> bytes:
        pfx = str_prefix_len(self.opcode)
        if len(self.payload) < pfx + 2:
            raise ValueError(f"opcode 0x{self.opcode:04x} truncated string payload")
        slen = self.payload[pfx]
        if len(self.payload) != pfx + 1 + slen + 1 or self.payload[-1] != 0:
            raise ValueError(
                f"opcode 0x{self.opcode:04x} malformed string: len={slen}, "
                f"payload={len(self.payload)}, tail=0x{self.payload[-1]:02x}"
            )
        return self.payload[pfx + 1 : pfx + 1 + slen]

    def set_text_bytes(self, raw: bytes) -> None:
        pfx = str_prefix_len(self.opcode)
        if len(raw) > 255:
            raise ValueError(f"string length {len(raw)} exceeds u8 max (255)")
        if b"\x00" in raw:
            raise ValueError("string bytes must not contain embedded NUL")
        self.payload = self.payload[:pfx] + bytes([len(raw)]) + raw + b"\x00"


@dataclass
class ScriptFile:
    header: int
    commands: list[Command]


def unpack(data: bytes) -> ScriptFile:
    """Parse a script/*.bin byte buffer into a ScriptFile with resolved jump targets."""
    if len(data) < 4:
        raise ValueError(f"script too short ({len(data)} bytes)")
    header = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    commands: list[Command] = []
    pos_to_idx: dict[int, int] = {}

    while pos < len(data):
        if pos + 6 > len(data):
            raise ValueError(f"truncated command header at offset 0x{pos:x}")
        opcode, size = struct.unpack_from("<HI", data, pos)
        if size < 6 or pos + size > len(data):
            raise ValueError(f"invalid command size {size} for opcode 0x{opcode:04x} at 0x{pos:x}")
        payload = data[pos + 6 : pos + size]
        cmd = Command(opcode=opcode, payload=payload, orig_pos=pos)
        if opcode in STRING_OPS:
            cmd.get_text_bytes()  # validate structure
        pos_to_idx[pos] = len(commands)
        commands.append(cmd)
        pos += size

    for idx, cmd in enumerate(commands):
        if cmd.opcode in JUMP_OPS:
            if len(cmd.payload) != 4:
                raise ValueError(f"jump opcode 0x{cmd.opcode:04x} at cmd {idx} has payload len {len(cmd.payload)}")
            rel = struct.unpack_from("<i", cmd.payload, 0)[0]
            target_pos = cmd.orig_pos + rel
            if target_pos not in pos_to_idx:
                raise ValueError(
                    f"jump opcode 0x{cmd.opcode:04x} at 0x{cmd.orig_pos:x} -> 0x{target_pos:x} "
                    "does not land on a command boundary"
                )
            cmd.target_idx = pos_to_idx[target_pos]

    return ScriptFile(header=header, commands=commands)


def pack(script: ScriptFile) -> bytes:
    """Serialize a ScriptFile back to bytes, recomputing sizes and all relative jump offsets."""
    positions: list[int] = []
    pos = 4
    for cmd in script.commands:
        positions.append(pos)
        if cmd.opcode in JUMP_OPS:
            pos += 6 + 4
        else:
            pos += 6 + len(cmd.payload)

    out = bytearray(pos)
    struct.pack_into("<I", out, 0, script.header)
    for idx, cmd in enumerate(script.commands):
        cpos = positions[idx]
        if cmd.opcode in JUMP_OPS:
            if cmd.target_idx is None or not (0 <= cmd.target_idx < len(positions)):
                raise ValueError(f"jump cmd {idx} has invalid target_idx={cmd.target_idx}")
            rel = positions[cmd.target_idx] - cpos
            payload = struct.pack("<i", rel)
        else:
            payload = cmd.payload
        size = 6 + len(payload)
        struct.pack_into("<HI", out, cpos, cmd.opcode, size)
        out[cpos + 6 : cpos + size] = payload

    return bytes(out)


def iter_script_files(rom) -> list[tuple[str, int]]:
    """Return sorted (nitrofs_path, file_id) pairs for all script/*.bin files in an ndspy ROM."""
    found: list[tuple[str, int]] = []

    def _walk(folder, prefix: str = "") -> None:
        for fname in folder.files:
            path = f"{prefix}{fname}"
            if path.startswith("script/") and path.endswith(".bin"):
                found.append((path, rom.filenames.idOf(path)))
        for dname, sub in folder.folders:
            _walk(sub, f"{prefix}{dname}/")

    _walk(rom.filenames)
    found.sort(key=lambda item: item[0])
    return found
