"""nftr.py: byte-exact unpack and repack for Nintendo DS NFTR (RTFN) font files.

Verified against Kimo Kawa E!'s LC12.NFTR (v1.01, 139,812 bytes, 6,953 11x11 1bpp glyphs,
1 HDWC width table, 72 PAMC Shift-JIS character map blocks).
"""
from dataclasses import dataclass, field
import struct


@dataclass
class WidthTable:
    first: int
    last: int
    widths: list[tuple[int, int, int]]  # (left: s8, width: u8, advance: u8)


@dataclass
class CMapBlock:
    first: int
    last: int
    map_type: int
    start_glyph: int = 0
    entries: list[int] = field(default_factory=list)
    pairs: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class NFTR:
    bom: int
    version: int
    font_type: int
    linefeed: int
    default_char: int
    def_left: int
    def_width: int
    def_advance: int
    encoding: int
    cell_w: int
    cell_h: int
    cell_len: int
    baseline: int
    max_width: int
    bpp: int
    flags: int
    glyphs: list[bytes]
    width_tables: list[WidthTable]
    cmaps: list[CMapBlock]
    fnif_extra: bytes = b""

    def char_map(self) -> dict[int, int]:
        """Return a mapping of character code -> glyph index across all CMAP blocks."""
        mapping: dict[int, int] = {}
        for cm in self.cmaps:
            if cm.map_type == 0:
                for i in range(cm.last - cm.first + 1):
                    mapping[cm.first + i] = cm.start_glyph + i
            elif cm.map_type == 1:
                for i, gid in enumerate(cm.entries):
                    if gid != 0xFFFF:
                        mapping[cm.first + i] = gid
            elif cm.map_type == 2:
                for code, gid in cm.pairs:
                    if gid != 0xFFFF:
                        mapping[code] = gid
        return mapping

    def glyph_width(self, glyph_idx: int) -> tuple[int, int, int]:
        """Return (left, width, advance) for a glyph index, or the default metrics."""
        for wt in self.width_tables:
            if wt.first <= glyph_idx <= wt.last:
                return wt.widths[glyph_idx - wt.first]
        return (self.def_left, self.def_width, self.def_advance)


def _align4(n: int) -> int:
    return (n + 3) & ~3


def unpack(data: bytes) -> NFTR:
    """Parse an NFTR byte buffer into an NFTR dataclass."""
    magic, bom, version, file_size, header_size, num_blocks = struct.unpack_from("<4sHHIHH", data, 0)
    if magic != b"RTFN":
        raise ValueError(f"unexpected NFTR magic: {magic!r}")
    if file_size != len(data):
        raise ValueError(f"NFTR header file_size {file_size} != actual {len(data)}")

    off = header_size
    fnif_fields = None
    fnif_extra = b""
    plgc_fields = None
    glyphs: list[bytes] = []
    width_tables: list[WidthTable] = []
    cmaps: list[CMapBlock] = []

    for _ in range(num_blocks):
        bmagic, bsize = struct.unpack_from("<4sI", data, off)
        body = data[off + 8 : off + bsize]
        if bmagic == b"FNIF":
            ftype, lfeed, defc, dl, dw, da, enc, _oc, _ow, _om = struct.unpack_from("<BBHbBBBIII", body, 0)
            fnif_fields = (ftype, lfeed, defc, dl, dw, da, enc)
            fnif_extra = body[20:]
        elif bmagic == b"PLGC":
            cw, ch, clen, bl, mw, bpp, flg = struct.unpack_from("<BBHBBBB", body, 0)
            plgc_fields = (cw, ch, clen, bl, mw, bpp, flg)
            gbytes = body[8:]
            if len(gbytes) % clen != 0:
                raise ValueError(f"PLGC glyph data {len(gbytes)} not divisible by cell_len {clen}")
            glyphs = [gbytes[i : i + clen] for i in range(0, len(gbytes), clen)]
        elif bmagic == b"HDWC":
            first, last, _nxt = struct.unpack_from("<HHI", body, 0)
            count = last - first + 1
            widths = [struct.unpack_from("<bBB", body, 8 + 3 * i) for i in range(count)]
            width_tables.append(WidthTable(first=first, last=last, widths=widths))
        elif bmagic == b"PAMC":
            first, last, mtype, _nxt = struct.unpack_from("<HHII", body, 0)
            if mtype == 0:
                start_glyph = struct.unpack_from("<H", body, 12)[0]
                cmaps.append(CMapBlock(first=first, last=last, map_type=0, start_glyph=start_glyph))
            elif mtype == 1:
                count = last - first + 1
                entries = list(struct.unpack_from(f"<{count}H", body, 12))
                cmaps.append(CMapBlock(first=first, last=last, map_type=1, entries=entries))
            elif mtype == 2:
                count = struct.unpack_from("<H", body, 12)[0]
                pairs = [struct.unpack_from("<HH", body, 14 + 4 * i) for i in range(count)]
                cmaps.append(CMapBlock(first=first, last=last, map_type=2, pairs=pairs))
            else:
                raise ValueError(f"unknown PAMC map_type {mtype}")
        else:
            raise ValueError(f"unknown NFTR block magic {bmagic!r} at 0x{off:x}")
        off += bsize

    if off != len(data):
        raise ValueError(f"NFTR blocks ended at {off}, expected {len(data)}")
    if fnif_fields is None or plgc_fields is None:
        raise ValueError("NFTR missing required FNIF or PLGC block")

    return NFTR(
        bom=bom,
        version=version,
        font_type=fnif_fields[0],
        linefeed=fnif_fields[1],
        default_char=fnif_fields[2],
        def_left=fnif_fields[3],
        def_width=fnif_fields[4],
        def_advance=fnif_fields[5],
        encoding=fnif_fields[6],
        cell_w=plgc_fields[0],
        cell_h=plgc_fields[1],
        cell_len=plgc_fields[2],
        baseline=plgc_fields[3],
        max_width=plgc_fields[4],
        bpp=plgc_fields[5],
        flags=plgc_fields[6],
        glyphs=glyphs,
        width_tables=width_tables,
        cmaps=cmaps,
        fnif_extra=fnif_extra,
    )


def pack(font: NFTR) -> bytes:
    """Serialize an NFTR dataclass back to bytes, recomputing block sizes and linked offsets."""
    header_size = 16
    fnif_size = 8 + 20 + len(font.fnif_extra)

    plgc_body = bytearray()
    plgc_body.extend(
        struct.pack(
            "<BBHBBBB",
            font.cell_w,
            font.cell_h,
            font.cell_len,
            font.baseline,
            font.max_width,
            font.bpp,
            font.flags,
        )
    )
    for g in font.glyphs:
        if len(g) != font.cell_len:
            raise ValueError(f"glyph length {len(g)} != cell_len {font.cell_len}")
        plgc_body.extend(g)
    plgc_size = _align4(8 + len(plgc_body))
    plgc_block = struct.pack("<4sI", b"PLGC", plgc_size) + bytes(plgc_body) + b"\x00" * (plgc_size - 8 - len(plgc_body))

    plgc_off = header_size + fnif_size
    cwdh_start_off = plgc_off + plgc_size

    # Pre-build HDWC blocks with linked next-block body pointers
    hdwc_blocks: list[bytes] = []
    cur = cwdh_start_off
    for i, wt in enumerate(font.width_tables):
        expected_count = wt.last - wt.first + 1
        if len(wt.widths) != expected_count:
            raise ValueError(f"HDWC block {i} width count {len(wt.widths)} != {expected_count}")
        raw_len = 8 + 8 + 3 * expected_count
        bsize = _align4(raw_len)
        nxt = (cur + bsize + 8) if (i + 1 < len(font.width_tables)) else 0
        buf = bytearray(bsize)
        struct.pack_into("<4sIHHI", buf, 0, b"HDWC", bsize, wt.first, wt.last, nxt)
        for j, (l, w, a) in enumerate(wt.widths):
            struct.pack_into("<bBB", buf, 16 + 3 * j, l, w, a)
        hdwc_blocks.append(bytes(buf))
        cur += bsize

    cmap_start_off = cur

    # Pre-build PAMC blocks with linked next-block body pointers
    pamc_blocks: list[bytes] = []
    for i, cm in enumerate(font.cmaps):
        if cm.map_type == 0:
            payload = struct.pack("<H", cm.start_glyph)
        elif cm.map_type == 1:
            expected_count = cm.last - cm.first + 1
            if len(cm.entries) != expected_count:
                raise ValueError(f"PAMC block {i} entry count {len(cm.entries)} != {expected_count}")
            payload = struct.pack(f"<{expected_count}H", *cm.entries)
        elif cm.map_type == 2:
            payload = struct.pack("<H", len(cm.pairs)) + b"".join(
                struct.pack("<HH", code, gid) for code, gid in cm.pairs
            )
        else:
            raise ValueError(f"unknown PAMC map_type {cm.map_type}")
        raw_len = 20 + len(payload)
        bsize = _align4(raw_len)
        nxt = (cur + bsize + 8) if (i + 1 < len(font.cmaps)) else 0
        buf = bytearray(bsize)
        struct.pack_into("<4sIHHII", buf, 0, b"PAMC", bsize, cm.first, cm.last, cm.map_type, nxt)
        buf[20 : 20 + len(payload)] = payload
        pamc_blocks.append(bytes(buf))
        cur += bsize

    total_size = cur
    num_blocks = 2 + len(hdwc_blocks) + len(pamc_blocks)

    header = struct.pack("<4sHHIHH", b"RTFN", font.bom, font.version, total_size, header_size, num_blocks)
    fnif_block = (
        struct.pack(
            "<4sIBBHbBBBIII",
            b"FNIF",
            fnif_size,
            font.font_type,
            font.linefeed,
            font.default_char,
            font.def_left,
            font.def_width,
            font.def_advance,
            font.encoding,
            plgc_off + 8,
            (cwdh_start_off + 8) if hdwc_blocks else 0,
            (cmap_start_off + 8) if pamc_blocks else 0,
        )
        + font.fnif_extra
    )

    return b"".join([header, fnif_block, plgc_block, *hdwc_blocks, *pamc_blocks])
