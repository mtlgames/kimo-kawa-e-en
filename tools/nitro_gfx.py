"""nitro_gfx.py: Nitro 2D graphics (NCLR / NCGR / NCBR / NSCR / NCER) render & lossless re-import for Kimo Kawa E! (NDS).

All Nitro graphics in Kimo Kawa E! are uncompressed 8bpp (256-color) or 4bpp assets:
  - BG screens: .NCLR + .NCGR (8x8 tiled) + .NSCR (tilemap)
  - Sprites:    .NCLR + .NCBR (1D linear bitmap, flags=0x1) or .NCGR (tiled) + .NCER (OAM cell bank)

Design guarantees:
  - Untouched pixels keep their EXACT original palette indices (bit-identical preservation of artwork).
  - Modified pixels map to the nearest opaque color in the asset's existing .NCLR palette (index 0
    stays transparent for sprites), so shared palettes never break.
  - Shared tiles/OAM spans are detected automatically and reallocated cleanly when needed.
"""
from dataclasses import dataclass
import struct
import numpy as np
from PIL import Image

# Standard NDS OAM (shape, size) -> (width, height) in pixels
OAM_SIZES: dict[tuple[int, int], tuple[int, int]] = {
    (0, 0): (8, 8),   (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8),  (1, 1): (32, 8),  (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16),  (2, 1): (8, 32),  (2, 2): (16, 32), (2, 3): (32, 64),
}


def _bgr555_to_rgb(val: int) -> tuple[int, int, int]:
    r = (val & 0x1F) * 255 // 31
    g = ((val >> 5) & 0x1F) * 255 // 31
    b = ((val >> 10) & 0x1F) * 255 // 31
    return (r, g, b)


def parse_nclr(data: bytes) -> list[tuple[int, int, int]]:
    """Parse Nitro .NCLR (RLCN/TTLP) -> list of RGB tuples (up to 256 colors)."""
    if data[:4] != b"RLCN":
        raise ValueError(f"not NCLR (got {data[:4]!r})")
    off = struct.unpack_from("<H", data, 12)[0]
    cmag, csz, fmt = struct.unpack_from("<4sII", data, off)
    if cmag != b"TTLP":
        raise ValueError(f"expected TTLP, got {cmag!r}")
    pal_size = struct.unpack_from("<I", data, off + 16)[0]
    pal_off = struct.unpack_from("<I", data, off + 20)[0]
    start = off + 8 + pal_off
    # Many Kimo Kawa E! NCLRs have pal_size=512 at off+16 or off+20; compute safely from chunk end
    end = min(len(data), off + csz)
    raw = data[start:end]
    if pal_size and start + pal_size <= len(data):
        raw = data[start : start + pal_size]
    if not raw:
        # Fallback: standard 16-byte TTLP header -> palette starts at off + 24
        raw = data[off + 24 : off + csz]
    n = len(raw) // 2
    return [_bgr555_to_rgb(struct.unpack_from("<H", raw, i * 2)[0]) for i in range(n)]


@dataclass
class NCGR:
    raw: bytes
    chunk_off: int
    data_start: int
    data_len: int
    w_tiles: int
    h_tiles: int
    fmt: int          # 3 = 4bpp, 4 = 8bpp
    map_mode: int
    tile_flags: int   # bit 0: 1 = linear (NCBR), 0 = 8x8 tiled (NCGR)
    pixels: bytearray

    @property
    def bpp(self) -> int:
        return 4 if self.fmt == 3 else 8

    @property
    def is_linear(self) -> bool:
        return bool(self.tile_flags & 1)

    @property
    def tile_bytes(self) -> int:
        return 32 if self.bpp == 4 else 64


def parse_ncgr(data: bytes) -> NCGR:
    """Parse Nitro .NCGR / .NCBR (RGCN/RAHC)."""
    if data[:4] != b"RGCN":
        raise ValueError(f"not NCGR/NCBR (got {data[:4]!r})")
    off = struct.unpack_from("<H", data, 12)[0]
    cmag, csz, h_tiles, w_tiles, fmt, map_mode, tile_flags, dsz, doff = struct.unpack_from(
        "<4sIHHIIIII", data, off
    )
    if cmag != b"RAHC":
        raise ValueError(f"expected RAHC, got {cmag!r}")
    data_start = off + 8 + doff
    return NCGR(
        raw=data,
        chunk_off=off,
        data_start=data_start,
        data_len=dsz,
        w_tiles=w_tiles,
        h_tiles=h_tiles,
        fmt=fmt,
        map_mode=map_mode,
        tile_flags=tile_flags,
        pixels=bytearray(data[data_start : data_start + dsz]),
    )


def pack_ncgr(g: NCGR) -> bytes:
    """Repack NCGR/NCBR preserving header and any trailing chunks (e.g. SOPC)."""
    orig = g.raw
    new_dsz = len(g.pixels)
    delta = new_dsz - g.data_len
    tail = orig[g.data_start + g.data_len :]
    out = bytearray(orig[: g.data_start]) + g.pixels + tail
    # Update total file size, RAHC chunk size, and pixel data size
    orig_file_sz = struct.unpack_from("<I", orig, 8)[0]
    orig_chunk_sz = struct.unpack_from("<I", orig, g.chunk_off + 4)[0]
    struct.pack_into("<I", out, 8, orig_file_sz + delta)
    struct.pack_into("<I", out, g.chunk_off + 4, orig_chunk_sz + delta)
    struct.pack_into("<I", out, g.chunk_off + 24, new_dsz)
    return bytes(out)


@dataclass
class NSCR:
    raw: bytes
    chunk_off: int
    data_start: int
    width: int
    height: int
    entries: list[int]


def parse_nscr(data: bytes) -> NSCR:
    """Parse Nitro .NSCR (RCSN/NRCS)."""
    if data[:4] != b"RCSN":
        raise ValueError(f"not NSCR (got {data[:4]!r})")
    off = struct.unpack_from("<H", data, 12)[0]
    cmag, csz, sw, sh, cmode, bmode, dsz = struct.unpack_from("<4sIHHHHI", data, off)
    if cmag != b"NRCS":
        raise ValueError(f"expected NRCS, got {cmag!r}")
    data_start = off + 20
    entries = list(struct.unpack_from(f"<{dsz // 2}H", data, data_start))
    return NSCR(raw=data, chunk_off=off, data_start=data_start, width=sw, height=sh, entries=entries)


def pack_nscr(s: NSCR) -> bytes:
    out = bytearray(s.raw)
    struct.pack_into(f"<{len(s.entries)}H", out, s.data_start, *s.entries)
    return bytes(out)


@dataclass
class OamObj:
    idx: int
    file_off: int     # offset of (attr0, attr1, attr2) inside NCER file
    attr0: int
    attr1: int
    attr2: int

    @property
    def shape(self) -> int:
        return (self.attr0 >> 14) & 3

    @property
    def size_code(self) -> int:
        return (self.attr1 >> 14) & 3

    @property
    def size(self) -> tuple[int, int]:
        return OAM_SIZES[(self.shape, self.size_code)]

    @property
    def is_8bpp(self) -> bool:
        return bool(self.attr0 & 0x2000)

    @property
    def rs_mode(self) -> int:
        """OAM rotation/scaling mode bits (attr0 bits 8..9): 1=affine, 3=double-size affine."""
        return (self.attr0 >> 8) & 3

    @property
    def is_affine(self) -> bool:
        return bool(self.attr0 & 0x0100)

    @property
    def hflip(self) -> bool:
        # When affine bit is set, attr1 bits 9..13 are the affine matrix index, not flip flags
        return False if self.is_affine else bool(self.attr1 & 0x1000)

    @property
    def vflip(self) -> bool:
        return False if self.is_affine else bool(self.attr1 & 0x2000)

    @property
    def x(self) -> int:
        v = self.attr1 & 0x1FF
        return v - 512 if v >= 256 else v

    @property
    def y(self) -> int:
        v = self.attr0 & 0xFF
        return v - 256 if v >= 128 else v

    @property
    def draw_x(self) -> int:
        """Unrotated hardware top-left X (double-size affine rs==3 centers sprite in 2*ow box)."""
        return self.x + (self.size[0] // 2 if self.rs_mode == 3 else 0)

    @property
    def draw_y(self) -> int:
        """Unrotated hardware top-left Y (double-size affine rs==3 centers sprite in 2*oh box)."""
        return self.y + (self.size[1] // 2 if self.rs_mode == 3 else 0)

    @property
    def tile_id(self) -> int:
        return self.attr2 & 0x3FF

    @tile_id.setter
    def tile_id(self, val: int) -> None:
        self.attr2 = (self.attr2 & ~0x3FF) | (val & 0x3FF)

    @property
    def pal_bank(self) -> int:
        return (self.attr2 >> 12) & 0xF


@dataclass
class NCER:
    raw: bytes
    mapping: int
    cells: list[list[OamObj]]

    @property
    def tile_step_bytes(self) -> int:
        return 32 << self.mapping


def parse_ncer(data: bytes) -> NCER:
    """Parse Nitro .NCER (RECN/KBEC) cell bank and OAM sub-objects."""
    if data[:4] != b"RECN":
        raise ValueError(f"not NCER (got {data[:4]!r})")
    off = struct.unpack_from("<H", data, 12)[0]
    cmag, csz, ncells, bank_attr, bank_off, mapping = struct.unpack_from("<4sIHHII", data, off)
    if cmag != b"KBEC":
        raise ValueError(f"expected KBEC, got {cmag!r}")
    cell_entry_size = 16 if (bank_attr & 1) else 8
    table_base = off + 8 + bank_off
    oam_base = table_base + ncells * cell_entry_size
    cells: list[list[OamObj]] = []
    for ci in range(ncells):
        eoff = table_base + ci * cell_entry_size
        n_oams, _readonly, oam_rel = struct.unpack_from("<HHI", data, eoff)
        objs: list[OamObj] = []
        for oi in range(n_oams):
            foff = oam_base + oam_rel + oi * 6
            a0, a1, a2 = struct.unpack_from("<HHH", data, foff)
            objs.append(OamObj(idx=oi, file_off=foff, attr0=a0, attr1=a1, attr2=a2))
        cells.append(objs)
    return NCER(raw=data, mapping=mapping, cells=cells)


def pack_ncer(c: NCER) -> bytes:
    out = bytearray(c.raw)
    for objs in c.cells:
        for obj in objs:
            struct.pack_into("<HHH", out, obj.file_off, obj.attr0, obj.attr1, obj.attr2)
    return bytes(out)


def _get_tile_8x8(g: NCGR, tid: int) -> np.ndarray:
    """Return 8x8 uint8 array of palette indices for tile `tid`."""
    if g.bpp == 8:
        start = tid * 64
        if start + 64 > len(g.pixels):
            return np.zeros((8, 8), dtype=np.uint8)
        return np.frombuffer(g.pixels[start : start + 64], dtype=np.uint8).reshape(8, 8).copy()
    start = tid * 32
    if start + 32 > len(g.pixels):
        return np.zeros((8, 8), dtype=np.uint8)
    raw = np.frombuffer(g.pixels[start : start + 32], dtype=np.uint8)
    lo = raw & 0x0F
    hi = (raw >> 4) & 0x0F
    out = np.empty(64, dtype=np.uint8)
    out[0::2] = lo
    out[1::2] = hi
    return out.reshape(8, 8)


def _put_tile_8x8(g: NCGR, tid: int, arr: np.ndarray) -> None:
    if g.bpp == 8:
        start = tid * 64
        if start + 64 > len(g.pixels):
            g.pixels.extend(b"\x00" * (start + 64 - len(g.pixels)))
        g.pixels[start : start + 64] = arr.astype(np.uint8).tobytes()
    else:
        start = tid * 32
        if start + 32 > len(g.pixels):
            g.pixels.extend(b"\x00" * (start + 32 - len(g.pixels)))
        flat = arr.astype(np.uint8).reshape(-1)
        packed = (flat[0::2] & 0x0F) | ((flat[1::2] & 0x0F) << 4)
        g.pixels[start : start + 32] = packed.tobytes()


def render_bg(nclr_bytes: bytes, ncgr_bytes: bytes, nscr_bytes: bytes, *, transparent_zero: bool = False) -> Image.Image:
    """Render an NDS BG screen (.NCLR + .NCGR + .NSCR) to an RGBA PIL Image."""
    pal = parse_nclr(nclr_bytes)
    g = parse_ncgr(ncgr_bytes)
    s = parse_nscr(nscr_bytes)
    tw, th = s.width // 8, s.height // 8
    idx_grid = np.zeros((s.height, s.width), dtype=np.uint8)
    pal_arr = np.zeros((256, 4), dtype=np.uint8)
    for i, (r, gr, b) in enumerate(pal[:256]):
        pal_arr[i] = (r, gr, b, 0 if (transparent_zero and i == 0) else 255)

    for ty in range(th):
        for tx in range(tw):
            entry = s.entries[ty * tw + tx]
            tid = entry & 0x3FF
            hflip = bool(entry & 0x0400)
            vflip = bool(entry & 0x0800)
            pbank = (entry >> 12) & 0xF
            tile = _get_tile_8x8(g, tid)
            if hflip:
                tile = tile[:, ::-1]
            if vflip:
                tile = tile[::-1, :]
            if g.bpp == 4:
                tile = tile + pbank * 16
            idx_grid[ty * 8 : (ty + 1) * 8, tx * 8 : (tx + 1) * 8] = tile

    rgba = pal_arr[idx_grid]
    return Image.fromarray(rgba, "RGBA")


def _nearest_palette_idx(rgb: np.ndarray, pal_rgb: np.ndarray, start_idx: int = 0) -> np.ndarray:
    """Map (N, 3) uint8 RGB array to nearest palette index in `pal_rgb[start_idx:]`."""
    # Chunked squared Euclidean distance in RGB space
    sub = pal_rgb[start_idx:].astype(np.int32)
    pts = rgb.astype(np.int32)
    out = np.empty(len(pts), dtype=np.uint8)
    step = 4096
    for i in range(0, len(pts), step):
        chunk = pts[i : i + step]
        d = ((chunk[:, None, :] - sub[None, :, :]) ** 2).sum(axis=2)
        out[i : i + step] = np.argmin(d, axis=1).astype(np.uint8) + start_idx
    return out


def import_bg(
    nclr_bytes: bytes,
    ncgr_bytes: bytes,
    nscr_bytes: bytes,
    new_img: Image.Image,
    *,
    transparent_zero: bool = False,
) -> tuple[bytes, bytes]:
    """Re-import an edited RGBA BG image into (.NCGR, .NSCR).

    Untouched pixels preserve their exact original palette index. If a modified tile is shared
    or flipped in .NSCR, a fresh tile is allocated cleanly in .NCGR (up to 1024 tiles).
    """
    pal = parse_nclr(nclr_bytes)
    g = parse_ncgr(ncgr_bytes)
    s = parse_nscr(nscr_bytes)
    if g.bpp != 8:
        raise NotImplementedError("4bpp BG import not needed yet; extend if a 4bpp BG appears")
    orig_rgba = np.array(render_bg(nclr_bytes, ncgr_bytes, nscr_bytes, transparent_zero=transparent_zero))
    new_rgba = np.array(new_img.convert("RGBA"))
    if new_rgba.shape != orig_rgba.shape:
        raise ValueError(f"size mismatch: new {new_rgba.shape[:2]} != orig {orig_rgba.shape[:2]}")

    tw, th = s.width // 8, s.height // 8
    pal_rgb = np.array(pal[:256], dtype=np.uint8)
    if len(pal_rgb) < 256:
        pad = np.zeros((256 - len(pal_rgb), 3), dtype=np.uint8)
        pal_rgb = np.vstack([pal_rgb, pad])

    # Count how many screen cells reference each tile_id
    use_count: dict[int, int] = {}
    for entry in s.entries:
        tid = entry & 0x3FF
        use_count[tid] = use_count.get(tid, 0) + 1

    next_tid = len(g.pixels) // 64
    # On NDS hardware BG layers, palette index 0 is ALWAYS transparent; never map opaque pixels to 0.
    opaque_start = 1 if len(pal) >= 2 else 0

    for ty in range(th):
        for tx in range(tw):
            y0, y1 = ty * 8, (ty + 1) * 8
            x0, x1 = tx * 8, (tx + 1) * 8
            o_blk = orig_rgba[y0:y1, x0:x1]
            n_blk = new_rgba[y0:y1, x0:x1]
            diff_mask = np.any(o_blk != n_blk, axis=2)
            if not np.any(diff_mask):
                continue

            pos = ty * tw + tx
            entry = s.entries[pos]
            tid = entry & 0x3FF
            hflip = bool(entry & 0x0400)
            vflip = bool(entry & 0x0800)

            # Reconstruct exact original index grid for this 8x8 screen cell
            tile_idx = _get_tile_8x8(g, tid)
            if hflip:
                tile_idx = tile_idx[:, ::-1]
            if vflip:
                tile_idx = tile_idx[::-1, :]
            tile_idx = tile_idx.copy()

            # Map only modified pixels to nearest palette color
            ys, xs = np.nonzero(diff_mask)
            if transparent_zero:
                alphas = n_blk[ys, xs, 3]
                trans = alphas < 128
                if np.any(trans):
                    tile_idx[ys[trans], xs[trans]] = 0
                opaque = ~trans
                if np.any(opaque):
                    mapped = _nearest_palette_idx(n_blk[ys[opaque], xs[opaque], :3], pal_rgb, start_idx=opaque_start)
                    tile_idx[ys[opaque], xs[opaque]] = mapped
            else:
                mapped = _nearest_palette_idx(n_blk[ys, xs, :3], pal_rgb, start_idx=opaque_start)
                tile_idx[ys, xs] = mapped

            if use_count[tid] == 1 and not hflip and not vflip:
                _put_tile_8x8(g, tid, tile_idx)
            else:
                # Allocate a new unflipped tile so we don't clobber other occurrences
                if next_tid >= 1024:
                    raise ValueError("BG tile overflow: exceeded 1024 tiles")
                _put_tile_8x8(g, next_tid, tile_idx)
                s.entries[pos] = (entry & 0xF000) | next_tid
                use_count[tid] -= 1
                use_count[next_tid] = 1
                next_tid += 1

    return pack_ncgr(g), pack_nscr(s)


def cell_bbox(objs: list[OamObj]) -> tuple[int, int, int, int]:
    """Return (min_x, min_y, width, height) covering all OAM sub-objects of a cell."""
    if not objs:
        return (0, 0, 1, 1)
    xs0 = [o.draw_x for o in objs]
    ys0 = [o.draw_y for o in objs]
    xs1 = [o.draw_x + o.size[0] for o in objs]
    ys1 = [o.draw_y + o.size[1] for o in objs]
    x0, y0 = min(xs0), min(ys0)
    return (x0, y0, max(xs1) - x0, max(ys1) - y0)


def _read_oam_pixels(g: NCGR, c: NCER, obj: OamObj) -> np.ndarray:
    """Return (oh, ow) uint8 array of palette indices for one OAM sub-object (before hflip/vflip)."""
    ow, oh = obj.size
    byte_off = obj.tile_id * c.tile_step_bytes
    if obj.is_8bpp:
        nbytes = ow * oh
        raw = bytes(g.pixels[byte_off : byte_off + nbytes])
        if len(raw) < nbytes:
            raw += b"\x00" * (nbytes - len(raw))
        if g.is_linear:
            arr = np.frombuffer(raw, dtype=np.uint8).reshape(oh, ow).copy()
        else:
            arr = np.zeros((oh, ow), dtype=np.uint8)
            tw, th = ow // 8, oh // 8
            for ty in range(th):
                for tx in range(tw):
                    t = (ty * tw + tx) * 64
                    arr[ty * 8 : (ty + 1) * 8, tx * 8 : (tx + 1) * 8] = np.frombuffer(
                        raw[t : t + 64], dtype=np.uint8
                    ).reshape(8, 8)
    else:
        nbytes = (ow * oh) // 2
        raw = bytes(g.pixels[byte_off : byte_off + nbytes])
        if len(raw) < nbytes:
            raw += b"\x00" * (nbytes - len(raw))
        r = np.frombuffer(raw, dtype=np.uint8)
        unpacked = np.empty(ow * oh, dtype=np.uint8)
        unpacked[0::2] = r & 0x0F
        unpacked[1::2] = (r >> 4) & 0x0F
        if g.is_linear:
            arr = unpacked.reshape(oh, ow).copy()
        else:
            arr = np.zeros((oh, ow), dtype=np.uint8)
            tw, th = ow // 8, oh // 8
            for ty in range(th):
                for tx in range(tw):
                    t = (ty * tw + tx) * 64
                    arr[ty * 8 : (ty + 1) * 8, tx * 8 : (tx + 1) * 8] = unpacked[t : t + 64].reshape(8, 8)
    return arr


def _write_oam_pixels(g: NCGR, c: NCER, obj: OamObj, arr: np.ndarray) -> None:
    """Write (oh, ow) uint8 array of palette indices back into NCGR/NCBR for one OAM sub-object."""
    ow, oh = obj.size
    byte_off = obj.tile_id * c.tile_step_bytes
    if obj.is_8bpp:
        if g.is_linear:
            raw = arr.astype(np.uint8).tobytes()
        else:
            buf = bytearray(ow * oh)
            tw, th = ow // 8, oh // 8
            for ty in range(th):
                for tx in range(tw):
                    t = (ty * tw + tx) * 64
                    buf[t : t + 64] = arr[ty * 8 : (ty + 1) * 8, tx * 8 : (tx + 1) * 8].astype(np.uint8).tobytes()
            raw = bytes(buf)
    else:
        if g.is_linear:
            flat = arr.astype(np.uint8).reshape(-1)
        else:
            chunks = []
            tw, th = ow // 8, oh // 8
            for ty in range(th):
                for tx in range(tw):
                    chunks.append(arr[ty * 8 : (ty + 1) * 8, tx * 8 : (tx + 1) * 8].reshape(-1))
            flat = np.concatenate(chunks)
        raw = ((flat[0::2] & 0x0F) | ((flat[1::2] & 0x0F) << 4)).astype(np.uint8).tobytes()
    end = byte_off + len(raw)
    if end > len(g.pixels):
        g.pixels.extend(b"\x00" * (end - len(g.pixels)))
    g.pixels[byte_off:end] = raw


def render_cell(
    nclr_bytes: bytes,
    ncbr_bytes: bytes,
    ncer_bytes: bytes,
    cell_idx: int,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Render one NCER cell to RGBA PIL Image (index 0 = transparent). Returns (img, (min_x, min_y, w, h))."""
    pal = parse_nclr(nclr_bytes)
    g = parse_ncgr(ncbr_bytes)
    c = parse_ncer(ncer_bytes)
    objs = c.cells[cell_idx]
    bx, by, bw, bh = cell_bbox(objs)

    pal_arr = np.zeros((256, 4), dtype=np.uint8)
    for i, (r, gr, b) in enumerate(pal[:256]):
        pal_arr[i] = (r, gr, b, 0 if i == 0 else 255)

    canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
    # In NDS OAM, earlier objects have HIGHER priority (drawn on top of later objects)
    for obj in reversed(objs):
        arr = _read_oam_pixels(g, c, obj)
        if obj.hflip:
            arr = arr[:, ::-1]
        if obj.vflip:
            arr = arr[::-1, :]
        ox, oy = obj.draw_x - bx, obj.draw_y - by
        oh, ow = arr.shape
        if obj.is_8bpp:
            mask = arr != 0
            rgba = pal_arr[arr]
        else:
            mask = arr != 0
            rgba = pal_arr[arr + obj.pal_bank * 16]
        dst = canvas[oy : oy + oh, ox : ox + ow]
        dst[mask] = rgba[mask]

    return Image.fromarray(canvas, "RGBA"), (bx, by, bw, bh)


def import_cells(
    nclr_bytes: bytes,
    ncbr_bytes: bytes,
    ncer_bytes: bytes,
    cell_edits: dict[int, Image.Image],
) -> tuple[bytes, bytes]:
    """Re-import edited RGBA images for one or more cells into (.NCBR/.NCGR, .NCER).

    Detects shared OAM tile spans across cells and automatically allocates fresh space at the
    end of .NCBR/.NCGR when an edited OAM overlaps another unedited cell's tiles.
    """
    pal = parse_nclr(nclr_bytes)
    g = parse_ncgr(ncbr_bytes)
    c = parse_ncer(ncer_bytes)

    pal_rgb = np.array(pal[:256], dtype=np.uint8)
    if len(pal_rgb) < 256:
        pal_rgb = np.vstack([pal_rgb, np.zeros((256 - len(pal_rgb), 3), dtype=np.uint8)])

    # Map every byte span used by every (cell_idx, obj_idx)
    def span_of(obj: OamObj) -> tuple[int, int]:
        ow, oh = obj.size
        nbytes = ow * oh if obj.is_8bpp else (ow * oh) // 2
        st = obj.tile_id * c.tile_step_bytes
        return (st, st + nbytes)

    all_spans: list[tuple[int, int, int, int]] = []
    for ci, objs in enumerate(c.cells):
        for oi, o in enumerate(objs):
            st, en = span_of(o)
            all_spans.append((ci, oi, st, en))

    def is_shared(ci: int, oi: int, st: int, en: int) -> bool:
        for cj, oj, s2, e2 in all_spans:
            if (cj, oj) != (ci, oi) and max(st, s2) < min(en, e2):
                return True
        return False

    # Deduplicate newly allocated identical OAM pixel blobs (e.g. title_prt's 42 shared Slot-1/2/3 cards)
    alloc_cache: dict[tuple[int, int, bool, bytes], tuple[int, int, int]] = {}

    # Phase 1: compute all edited OAM arrays so identical edits across ALL users of a shared span
    # can overwrite in place instead of growing the .NCBR/.NCGR and leaving orphaned Japanese tiles.
    pending: list[tuple[int, int, OamObj, int, int, np.ndarray]] = []
    for cell_idx, new_img in sorted(cell_edits.items()):
        orig_img, (bx, by, bw, bh) = render_cell(nclr_bytes, ncbr_bytes, ncer_bytes, cell_idx)
        orig_rgba = np.array(orig_img)
        new_rgba = np.array(new_img.convert("RGBA"))
        if new_rgba.shape != orig_rgba.shape:
            raise ValueError(
                f"cell {cell_idx}: size mismatch {new_rgba.shape[:2]} != orig {orig_rgba.shape[:2]}"
            )

        objs = c.cells[cell_idx]
        # Track which canvas pixels have already been claimed by higher-priority OAMs
        claimed = np.zeros((bh, bw), dtype=bool)
        for oi, obj in enumerate(objs):
            ow, oh = obj.size
            ox, oy = obj.draw_x - bx, obj.draw_y - by
            o_sub = orig_rgba[oy : oy + oh, ox : ox + ow]
            n_sub = new_rgba[oy : oy + oh, ox : ox + ow]
            cl_sub = claimed[oy : oy + oh, ox : ox + ow]

            diff = np.any(o_sub != n_sub, axis=2) & (~cl_sub)
            # Mark opaque pixels of this OAM as claimed for lower-priority OAMs behind it
            claimed[oy : oy + oh, ox : ox + ow] |= (n_sub[..., 3] >= 128)
            if not np.any(diff):
                continue

            if not obj.is_8bpp:
                raise NotImplementedError(f"cell {cell_idx} obj {oi}: 4bpp sprite import not yet needed")

            arr = _read_oam_pixels(g, c, obj)
            if obj.hflip:
                arr = arr[:, ::-1]
            if obj.vflip:
                arr = arr[::-1, :]
            arr = arr.copy()

            ys, xs = np.nonzero(diff)
            alphas = n_sub[ys, xs, 3]
            trans = alphas < 128
            if np.any(trans):
                arr[ys[trans], xs[trans]] = 0
            opaque = ~trans
            if np.any(opaque):
                mapped = _nearest_palette_idx(n_sub[ys[opaque], xs[opaque], :3], pal_rgb, start_idx=1)
                arr[ys[opaque], xs[opaque]] = mapped

            if obj.vflip:
                arr = arr[::-1, :]
            if obj.hflip:
                arr = arr[:, ::-1]

            st, en = span_of(obj)
            pending.append((cell_idx, oi, obj, st, en, arr))

    # A shared span (st, en) can be overwritten in place if every (cj, oj) overlapping it
    # has an identical pending edit on the exact same (st, en) span.
    pending_by_obj = {(ci, oi): (st, en, arr.astype(np.uint8).tobytes()) for ci, oi, _obj, st, en, arr in pending}
    inplace_spans: set[tuple[int, int]] = set()
    for _ci, _oi, _obj, st, en, arr in pending:
        if (st, en) in inplace_spans:
            continue
        want = arr.astype(np.uint8).tobytes()
        users = [(cj, oj, s2, e2) for cj, oj, s2, e2 in all_spans if max(st, s2) < min(en, e2)]
        if len(users) > 1 and all(
            (cj, oj) in pending_by_obj and pending_by_obj[(cj, oj)] == (st, en, want)
            for cj, oj, _s2, _e2 in users
        ):
            inplace_spans.add((st, en))

    # Phase 2: apply edits
    written_inplace: set[tuple[int, int]] = set()
    for cell_idx, oi, obj, st, en, arr in pending:
        if (st, en) in inplace_spans:
            if (st, en) not in written_inplace:
                _write_oam_pixels(g, c, obj, arr)
                written_inplace.add((st, en))
            continue
        ow, oh = obj.size
        if is_shared(cell_idx, oi, st, en):
            blob_key = (ow, oh, obj.is_8bpp, arr.astype(np.uint8).tobytes())
            if blob_key in alloc_cache:
                new_tid, aligned, nbytes = alloc_cache[blob_key]
                obj.tile_id = new_tid
                all_spans = [
                    (cell_idx, oi, aligned, aligned + nbytes) if (x0 == cell_idx and x1 == oi) else (x0, x1, x2, x3)
                    for (x0, x1, x2, x3) in all_spans
                ]
                continue
            # Reallocate to aligned end of pixel buffer
            step = c.tile_step_bytes
            aligned = (len(g.pixels) + step - 1) // step * step
            if aligned > len(g.pixels):
                g.pixels.extend(b"\x00" * (aligned - len(g.pixels)))
            new_tid = aligned // step
            if new_tid > 0x3FF:
                raise ValueError(f"cell {cell_idx} obj {oi}: OAM tile_id overflow ({new_tid} > 1023)")
            obj.tile_id = new_tid
            nbytes = ow * oh if obj.is_8bpp else (ow * oh) // 2
            alloc_cache[blob_key] = (new_tid, aligned, nbytes)
            all_spans = [
                (cell_idx, oi, aligned, aligned + nbytes) if (x0 == cell_idx and x1 == oi) else (x0, x1, x2, x3)
                for (x0, x1, x2, x3) in all_spans
            ]
        _write_oam_pixels(g, c, obj, arr)

    return pack_ncgr(g), pack_ncer(c)
