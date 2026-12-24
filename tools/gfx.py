"""gfx.py: shared graphics-text rendering, clearing, verification, and ROM re-import library for Kimo Kawa E! (NDS).

Every font used here is an open-licence font committed under fonts/ (listed in docs/fonts.md):
  - sans / sans-b:      PT Sans Regular / Bold (SIL OFL 1.1)
  - narrow / narrow-b:  PT Sans Narrow Regular / Bold (SIL OFL 1.1)
  - round:              Varela Round Regular (SIL OFL 1.1)
  - display:            Baloo 2 Bold (SIL OFL 1.1)
  - impact:             Anton Regular (SIL OFL 1.1)
  - hand:               Patrick Hand Regular (SIL OFL 1.1)
  - pixel:              fonts/vwf_11px.png (MIT, crisp 11px bitmap font for <=11px sprite labels)

Usage:
    python -X utf8 tools/gfx.py --group ui_bg       # run one group generator
    python -X utf8 tools/gfx.py --all               # run all registered group generators
    python -X utf8 tools/gfx.py --check             # verify all generated PNGs & nitro_gfx import dry-run
"""
import argparse
import importlib
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import font_en  # noqa: E402
import nitro_gfx as ng  # noqa: E402
from skill import SKILL  # noqa: E402

FONTS_DIR = ROOT / "fonts"
GFX_DIR = ROOT / "gfx"
GFX_OUT = GFX_DIR / "out"
ORIG_DIR = ROOT / "work" / "gfx" / "orig"
MANIFEST_JSON = GFX_DIR / "manifest.json"
DUMP = ROOT / "rom" / "Kimo Kawa E (Japan).nds"
_ROM_CACHE = None


def _get_rom():
    global _ROM_CACHE
    if _ROM_CACHE is None:
        import ndspy.rom
        _ROM_CACHE = ndspy.rom.NintendoDSRom.fromFile(str(DUMP))
    return _ROM_CACHE


def load_manifest() -> dict:
    return json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))

FONT_FILES: dict[str, tuple[str, int | None]] = {
    "sans": ("PT_Sans-Web-Regular.ttf", None),
    "sans-b": ("PT_Sans-Web-Bold.ttf", None),
    "narrow": ("PT_Sans-Narrow-Web-Regular.ttf", None),
    "narrow-b": ("PT_Sans-Narrow-Web-Bold.ttf", None),
    "round": ("VarelaRound-Regular.ttf", None),
    "display": ("Baloo2[wght].ttf", 700),
    "display-eb": ("Baloo2[wght].ttf", 800),
    "impact": ("Anton-Regular.ttf", None),
    "hand": ("PatrickHand-Regular.ttf", None),
}

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_PIXEL_CACHE: dict[int, tuple[np.ndarray, int]] | None = None


def load_font(key: str, size: int) -> ImageFont.FreeTypeFont:
    k = (key, size)
    if k not in _FONT_CACHE:
        fname, wght = FONT_FILES[key]
        path = FONTS_DIR / fname
        f = ImageFont.truetype(str(path), size)
        if wght is not None:
            try:
                f.set_variation_by_axes([wght])
            except Exception:
                pass
        _FONT_CACHE[k] = f
    return _FONT_CACHE[k]


def _get_pixel_glyphs() -> dict[int, tuple[np.ndarray, int]]:
    """Load 11x11 bitmap glyphs from fonts/vwf_11px.png as (mask_11x11, advance)."""
    global _PIXEL_CACHE
    if _PIXEL_CACHE is None:
        sheet = Image.open(font_en.FONT_PNG).convert("RGB")
        px = sheet.load()
        out: dict[int, tuple[np.ndarray, int]] = {}
        sx, sy = font_en.CELL_W + 1, font_en.CELL_H + 1
        for code in range(0x20, 0x7F):
            idx = code - 0x20
            cx = (idx % font_en.GRID_COLS) * sx
            cy = (idx // font_en.GRID_COLS) * sy
            mask = np.zeros((font_en.CELL_H, font_en.CELL_W), dtype=bool)
            for y in range(font_en.CELL_H):
                for x in range(font_en.CELL_W):
                    if px[cx + x, cy + y][0] >= 128:
                        mask[y, x] = True
            adv = sum(1 for x in range(font_en.CELL_W) if px[cx + x, cy + font_en.CELL_H][1] >= 128)
            out[code] = (mask, adv)
        _PIXEL_CACHE = out
    return _PIXEL_CACHE


def clear_rect(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    *,
    mode: str = "solid",
    color: tuple[int, ...] | None = None,
    white_min: int = 180,
    dark_max: int | None = None,
    iters: int = 60,
) -> Image.Image:
    """Clear Japanese text inside rect=(x, y, w, h) on a copy of img (or in place on RGBA)."""
    out = img.convert("RGBA")
    x, y, w, h = rect
    arr = np.array(out)
    H, W = arr.shape[:2]

    if mode == "transparent":
        arr[y : y + h, x : x + w] = (0, 0, 0, 0)
        return Image.fromarray(arr, "RGBA")

    if mode == "solid":
        if color is None:
            # Sample corners just inside/outside rect
            c = arr[max(0, y - 1), max(0, x - 1)]
            fill = tuple(int(v) for v in c)
        else:
            fill = color if len(color) == 4 else (*color, 255)
        arr[y : y + h, x : x + w] = fill
        return Image.fromarray(arr, "RGBA")

    if mode == "vgrad":
        # Each row inside rect interpolates linearly between the pixel immediately left and right of rect
        xl = max(0, x - 1)
        xr = min(W - 1, x + w)
        t = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
        left = arr[y : y + h, xl : xl + 1, :].astype(np.float32)
        right = arr[y : y + h, xr : xr + 1, :].astype(np.float32)
        arr[y : y + h, x : x + w] = np.clip(np.round(left * (1.0 - t) + right * t), 0, 255).astype(np.uint8)
        return Image.fromarray(arr, "RGBA")

    if mode == "hgrad":
        # Each column inside rect interpolates linearly between the pixel immediately above and below rect
        yt = max(0, y - 1)
        yb = min(H - 1, y + h)
        t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
        top = arr[yt : yt + 1, x : x + w, :].astype(np.float32)
        bot = arr[yb : yb + 1, x : x + w, :].astype(np.float32)
        arr[y : y + h, x : x + w] = np.clip(np.round(top * (1.0 - t) + bot * t), 0, 255).astype(np.uint8)
        return Image.fromarray(arr, "RGBA")

    if mode == "edge_left":
        xl = max(0, x - 1)
        arr[y : y + h, x : x + w] = arr[y : y + h, xl : xl + 1, :]
        return Image.fromarray(arr, "RGBA")

    if mode == "edge_top":
        yt = max(0, y - 1)
        arr[y : y + h, x : x + w] = arr[yt : yt + 1, x : x + w, :]
        return Image.fromarray(arr, "RGBA")

    if mode in ("inpaint_white", "inpaint_dark"):
        sys.path.append(str(Path(SKILL) / "scripts"))
        import typeset as ts
        return ts.inpaint(out, (x, y, x + w, y + h), white_min=white_min, iters=iters, dark_max=dark_max)

    raise ValueError(f"unknown clear mode {mode!r}")


def inpaint_mask(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    mask_fn,
    *,
    dilate: int = 1,
    iters: int = 100,
) -> Image.Image:
    """Inpaint pixels matching `mask_fn(reg_rgb)` inside rect=(x, y, w, h) by harmonic diffusion."""
    out = img.convert("RGBA")
    arr = np.array(out).astype(np.float32)
    x, y, w, h = rect
    # Include a 2px border context around rect so boundary values diffuse cleanly inward
    H, W = arr.shape[:2]
    x0, y0 = max(0, x - 2), max(0, y - 2)
    x1, y1 = min(W, x + w + 2), min(H, y + h + 2)
    reg = arr[y0:y1, x0:x1].copy()
    mask = np.zeros((y1 - y0, x1 - x0), dtype=bool)
    inner = reg[y - y0 : y - y0 + h, x - x0 : x - x0 + w, :3]
    mask[y - y0 : y - y0 + h, x - x0 : x - x0 + w] = mask_fn(inner)
    for _ in range(dilate):
        m = mask.copy()
        m[1:] |= mask[:-1]
        m[:-1] |= mask[1:]
        m[:, 1:] |= mask[:, :-1]
        m[:, :-1] |= mask[:, 1:]
        # Keep dilation strictly inside rect
        m[: y - y0, :] = False
        m[y - y0 + h :, :] = False
        m[:, : x - x0] = False
        m[:, x - x0 + w :] = False
        mask = m
    known = ~mask
    cur = reg.copy()
    cur[mask] = 0.0
    # First flood unknown pixels outward-in so every masked pixel gets an initial value
    for _ in range(iters):
        if not np.any(mask & ~known):
            break
        wsum = np.zeros(mask.shape, dtype=np.float32)
        acc = np.zeros_like(reg)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = np.roll(known, (dy, dx), (0, 1))
            v = np.roll(cur, (dy, dx), (0, 1))
            wsum += k
            acc += v * k[..., None]
        fill = mask & ~known & (wsum > 0)
        cur[fill] = acc[fill] / wsum[fill, None]
        known |= fill
    # Jacobi harmonic smoothing inside mask for seamless gradients
    for _ in range(40):
        avg = (
            np.roll(cur, 1, 0) + np.roll(cur, -1, 0) + np.roll(cur, 1, 1) + np.roll(cur, -1, 1)
        ) * 0.25
        cur[mask] = avg[mask]
    arr[y : y + h, x : x + w] = cur[y - y0 : y - y0 + h, x - x0 : x - x0 + w]
    return Image.fromarray(np.clip(np.round(arr), 0, 255).astype(np.uint8), "RGBA")


def draw_pixel_text(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    text: str,
    *,
    fill: tuple[int, int, int, int] = (255, 255, 255, 255),
    outline: tuple[int, int, int, int] | None = None,
    align: str = "c",
    valign: str = "m",
    line_gap: int = 1,
    tracking: int = 0,
) -> Image.Image:
    """Render crisp 11px pixel bitmap text (fonts/vwf_11px.png) inside rect=(x, y, w, h)."""
    out = img.convert("RGBA")
    arr = np.array(out)
    glyphs = _get_pixel_glyphs()
    lines = text.split("\n")
    line_h = 10  # cap rows 1..8 + descenders 9..10
    total_h = len(lines) * line_h + (len(lines) - 1) * line_gap
    rx, ry, rw, rh = rect
    y_start = ry + {"t": 0, "m": (rh - total_h) // 2, "b": rh - total_h}[valign]

    # Build foreground mask in local box coords (with 1px margin for outline)
    H, W = arr.shape[:2]
    fg = np.zeros((H, W), dtype=bool)
    for li, ln in enumerate(lines):
        lw = sum(glyphs.get(ord(c), glyphs[0x3F])[1] + tracking for c in ln) - (tracking if ln else 0)
        x_cur = rx + {"l": 0, "c": (rw - lw) // 2, "r": rw - lw}[align]
        y_cur = y_start + li * (line_h + line_gap) - 1
        for ch in ln:
            mask, adv = glyphs.get(ord(ch), glyphs[0x3F])
            ys, xs = np.nonzero(mask)
            py = y_cur + ys
            px = x_cur + xs
            ok = (py >= 0) & (py < H) & (px >= 0) & (px < W)
            fg[py[ok], px[ok]] = True
            x_cur += adv + tracking

    if outline is not None:
        ol = np.zeros_like(fg)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                ys, xs = np.nonzero(fg)
                py, px = ys + dy, xs + dx
                ok = (py >= 0) & (py < H) & (px >= 0) & (px < W)
                ol[py[ok], px[ok]] = True
        ol &= ~fg
        arr[ol] = outline if len(outline) == 4 else (*outline, 255)
    arr[fg] = fill if len(fill) == 4 else (*fill, 255)
    return Image.fromarray(arr, "RGBA")


def wrap_ttf(text: str, font_key: str, size: int, max_w: int, xscale: float = 1.0) -> str:
    """Greedy word-wrap preserving explicit newlines."""
    f = load_font(font_key, size)
    out = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            cand = f"{cur} {word}".strip()
            if cur and f.getlength(cand) * xscale > max_w:
                out.append(cur)
                cur = word
            else:
                cur = cand
        out.append(cur)
    return "\n".join(out)


def draw_ttf_text(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    text: str,
    *,
    font_key: str = "sans-b",
    size: int | None = None,
    max_size: int = 36,
    min_size: int = 8,
    fill: tuple[int, ...] = (255, 255, 255, 255),
    stroke: tuple[int, tuple[int, ...]] | None = None,
    shadow: tuple[int, int, tuple[int, ...]] | None = None,
    align: str = "c",
    valign: str = "m",
    xscale: float = 1.0,
    spacing: int = 1,
    pad: int = 1,
    aa: bool = True,
    alpha_thresh: int = 80,
    auto_wrap: bool = False,
) -> Image.Image:
    """Draw anti-aliased or crisp thresholded TTF text inside rect=(x, y, w, h)."""
    out = img.convert("RGBA")
    rx, ry, rw, rh = rect
    fill_rgba = fill if len(fill) == 4 else (*fill, 255)
    sw = stroke[0] if stroke else 0
    s_rgba = (stroke[1] if len(stroke[1]) == 4 else (*stroke[1], 255)) if stroke else None

    def measure(sz: int):
        f = load_font(font_key, sz)
        txt = wrap_ttf(text, font_key, sz, max(1, rw - 2 * pad - 2 * sw), xscale=xscale) if auto_wrap else text
        lines = txt.split("\n")
        # Use exact tight bbox per line for clean vertical & horizontal centering
        bboxes = [f.getbbox(ln or " ", stroke_width=sw) for ln in lines]
        ws = [max(1, bb[2] - bb[0]) for bb in bboxes]
        asc, desc = f.getmetrics()
        lh = asc + desc + spacing
        tw = int(round(max(ws) * xscale)) + (abs(shadow[0]) if shadow else 0)
        th = lh * len(lines) - spacing + 2 * sw + (abs(shadow[1]) if shadow else 0)
        return f, lines, bboxes, ws, lh, tw, th

    if size is None:
        sz = max_size
        while sz > min_size:
            f, lines, bboxes, ws, lh, tw, th = measure(sz)
            if tw <= rw - 2 * pad and th <= rh - 2 * pad:
                break
            sz -= 1
    else:
        sz = size
    f, lines, bboxes, ws, lh, tw, th = measure(sz)

    layer_w = max(ws) + 2 * sw + 8
    layer_h = lh * len(lines) + 2 * sw + 8
    layer = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    max_lw = max(ws)
    for i, (ln, bb, lw) in enumerate(zip(lines, bboxes, ws)):
        x0 = {"l": 0, "c": (max_lw - lw) // 2, "r": max_lw - lw}[align] + sw + 4 - bb[0]
        y0 = i * lh + sw + 2
        d.text((x0, y0), ln, font=f, fill=fill_rgba, stroke_width=sw, stroke_fill=s_rgba)

    # Crop tight around drawn ink so centering is visually exact!
    tight = layer.getbbox()
    if tight is None:
        return out
    layer = layer.crop(tight)

    if xscale != 1.0:
        new_w = max(1, int(round(layer.width * xscale)))
        layer = layer.resize((new_w, layer.height), Image.LANCZOS)

    # Remove faint alpha halos that turn into stray dots on 8bpp quantization
    larr = np.array(layer)
    if not aa:
        larr[..., 3] = np.where(larr[..., 3] >= alpha_thresh, 255, 0)
    else:
        larr[larr[..., 3] < 48, 3] = 0
    layer = Image.fromarray(larr, "RGBA")

    # Clip/fit inside rect
    x = rx + {"l": pad, "c": (rw - layer.width) // 2, "r": rw - layer.width - pad}[align]
    y = ry + {"t": pad, "m": (rh - layer.height) // 2, "b": rh - layer.height - pad}[valign]

    if shadow:
        sh_col = shadow[2] if len(shadow[2]) == 4 else (*shadow[2], 255)
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", layer.size, sh_col), mask=layer.split()[3])
        sx, sy = x + shadow[0], y + shadow[1]
        out.alpha_composite(sh, (max(0, sx), max(0, sy)))

    # Clip to canvas safely
    cx0, cy0 = max(0, -x), max(0, -y)
    cx1 = min(layer.width, out.width - x)
    cy1 = min(layer.height, out.height - y)
    if cx1 > cx0 and cy1 > cy0:
        out.alpha_composite(layer.crop((cx0, cy0, cx1, cy1)), (x + cx0, y + cy0))
    return out


def load_orig_bg(group: str, stem: str, *, pal_stem: str | None = None) -> Image.Image:
    p = ORIG_DIR / group / (stem.replace("/", "__") + ".png")
    if p.exists():
        return Image.open(p).convert("RGBA")
    rom = _get_rom()
    ps = pal_stem or stem
    nclr = rom.files[rom.filenames.idOf(ps + ".NCLR")]
    ncgr = rom.files[rom.filenames.idOf(stem + ".NCGR")]
    nscr = rom.files[rom.filenames.idOf(stem + ".NSCR")]
    t0 = stem.startswith("adv/screen/adv_bg_up_time")
    return ng.render_bg(nclr, ncgr, nscr, transparent_zero=t0)


def save_out_bg(group: str, stem: str, img: Image.Image) -> Path:
    p = GFX_OUT / group / (stem.replace("/", "__") + ".png")
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p)
    return p


def load_orig_cell(group: str, stem: str, cell_idx: int, *, pal_stem: str | None = None) -> Image.Image:
    p = ORIG_DIR / group / stem.replace("/", "__") / f"c{cell_idx:02d}.png"
    if p.exists():
        return Image.open(p).convert("RGBA")
    rom = _get_rom()
    ps = pal_stem or stem
    nclr = rom.files[rom.filenames.idOf(ps + ".NCLR")]
    ext = ".NCBR" if rom.filenames.idOf(stem + ".NCBR") is not None else ".NCGR"
    ncbr = rom.files[rom.filenames.idOf(stem + ext)]
    ncer = rom.files[rom.filenames.idOf(stem + ".NCER")]
    return ng.render_cell(nclr, ncbr, ncer, cell_idx)[0]


def save_out_cell(group: str, stem: str, cell_idx: int, img: Image.Image) -> Path:
    p = GFX_OUT / group / stem.replace("/", "__") / f"c{cell_idx:02d}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p)
    return p


# Registered group generator module names (each has build() -> list[dict] of audit records)
GROUPS = [
    "ui_bg",
    "adv_hud",
    "ui_spr",
    "opening",
    "mg00",
    "mg01",
    "mg02",
    "mg03",
    "mg04",
    "mg05",
    "mg_pen",
    "cgs",
    "credits",
]


def run_groups(names: list[str]) -> int:
    for name in names:
        mod_name = f"gfx_{name}"
        mod = importlib.import_module(mod_name)
        n = mod.build()
        print(f"gfx_{name}: built {n} image(s)")
    return 0


def check_all(rom_path: Path = DUMP) -> int:
    """Verify every asset in gfx/manifest.json has a matching gfx/out/ image and imports cleanly."""
    import ndspy.rom
    manifest = load_manifest()
    rom = ndspy.rom.NintendoDSRom.fromFile(str(rom_path))
    missing = 0
    errors = 0
    bg_ok = 0
    spr_ok = 0

    for item in manifest["bg"]:
        grp, stem, pal = item["group"], item["stem"], item["pal"]
        out_p = GFX_OUT / grp / (stem.replace("/", "__") + ".png")
        if not out_p.exists():
            missing += 1
            print(f"MISSING BG  {grp}: {stem}")
            continue
        try:
            img = Image.open(out_p).convert("RGBA")
            nclr = rom.files[rom.filenames.idOf(pal + ".NCLR")]
            ncgr = rom.files[rom.filenames.idOf(stem + ".NCGR")]
            nscr = rom.files[rom.filenames.idOf(stem + ".NSCR")]
            t0 = stem.startswith("adv/screen/adv_bg_up_time")
            ng.import_bg(nclr, ncgr, nscr, img, transparent_zero=t0)
            bg_ok += 1
        except Exception as exc:
            errors += 1
            print(f"ERROR   BG  {grp}: {stem}: {exc}")

    for item in manifest["spr"]:
        grp, stem, ext, pal = item["group"], item["stem"], item["ext"], item["pal"]
        cdir = GFX_OUT / grp / stem.replace("/", "__")
        cell_files = sorted(cdir.glob("c[0-9][0-9].png")) if cdir.is_dir() else []
        if not cell_files:
            missing += 1
            print(f"MISSING SPR {grp}: {stem}")
            continue
        try:
            edits = {int(p.stem[1:]): Image.open(p).convert("RGBA") for p in cell_files}
            nclr = rom.files[rom.filenames.idOf(pal + ".NCLR")]
            ncbr = rom.files[rom.filenames.idOf(stem + ext)]
            ncer = rom.files[rom.filenames.idOf(stem + ".NCER")]
            ng.import_cells(nclr, ncbr, ncer, edits)
            spr_ok += 1
        except Exception as exc:
            errors += 1
            print(f"ERROR   SPR {grp}: {stem}: {exc}")

    print(f"gfx check: BG {bg_ok}/{len(manifest['bg'])}, SPR {spr_ok}/{len(manifest['spr'])}, missing={missing}, errors={errors}")
    return 1 if (missing or errors) else 0


def expected_nitro_files() -> set[str]:
    """Return the exact set of NitroFS file paths written by apply_to_rom()."""
    manifest = load_manifest()
    files: set[str] = set()
    for item in manifest["bg"]:
        for s in (item["stem"], *item["dups"]):
            files.add(s + ".NCGR")
            files.add(s + ".NSCR")
    for item in manifest["spr"]:
        ext = item["ext"]
        for s in (item["stem"], *item["dups"]):
            files.add(s + ext)
            files.add(s + ".NCER")
    return files


def apply_to_rom(rom, *, strict: bool = True) -> set[str]:
    """Re-import all gfx/out/ PNGs (and their documented duplicates) into `rom`.

    When `strict=True`, raises FileNotFoundError if any asset listed in `gfx/manifest.json`
    is missing from `gfx/out/`, ensuring no graphics table is silently skipped.
    Returns the set of modified NitroFS file paths.
    """
    manifest = load_manifest()
    touched: set[str] = set()
    bg_count = 0
    spr_count = 0

    for item in manifest["bg"]:
        grp, stem, pal, dups = item["group"], item["stem"], item["pal"], item["dups"]
        out_p = GFX_OUT / grp / (stem.replace("/", "__") + ".png")
        if not out_p.exists():
            if strict:
                raise FileNotFoundError(f"missing redrawn BG graphic: {out_p}")
            continue
        img = Image.open(out_p).convert("RGBA")
        nclr = rom.files[rom.filenames.idOf(pal + ".NCLR")]
        ncgr_fid = rom.filenames.idOf(stem + ".NCGR")
        nscr_fid = rom.filenames.idOf(stem + ".NSCR")
        t0 = stem.startswith("adv/screen/adv_bg_up_time")
        new_ncgr, new_nscr = ng.import_bg(nclr, rom.files[ncgr_fid], rom.files[nscr_fid], img, transparent_zero=t0)
        rom.files[ncgr_fid] = new_ncgr
        rom.files[nscr_fid] = new_nscr
        touched.add(stem + ".NCGR")
        touched.add(stem + ".NSCR")
        for d in dups:
            rom.files[rom.filenames.idOf(d + ".NCGR")] = new_ncgr
            rom.files[rom.filenames.idOf(d + ".NSCR")] = new_nscr
            touched.add(d + ".NCGR")
            touched.add(d + ".NSCR")
        bg_count += 1

    for item in manifest["spr"]:
        grp, stem, ext, pal, dups = item["group"], item["stem"], item["ext"], item["pal"], item["dups"]
        cdir = GFX_OUT / grp / stem.replace("/", "__")
        cell_files = sorted(cdir.glob("c[0-9][0-9].png")) if cdir.is_dir() else []
        if not cell_files:
            if strict:
                raise FileNotFoundError(f"missing redrawn SPR graphic cells: {cdir}")
            continue
        edits = {int(p.stem[1:]): Image.open(p).convert("RGBA") for p in cell_files}
        nclr = rom.files[rom.filenames.idOf(pal + ".NCLR")]
        ncbr_fid = rom.filenames.idOf(stem + ext)
        ncer_fid = rom.filenames.idOf(stem + ".NCER")
        new_ncbr, new_ncer = ng.import_cells(nclr, rom.files[ncbr_fid], rom.files[ncer_fid], edits)
        rom.files[ncbr_fid] = new_ncbr
        rom.files[ncer_fid] = new_ncer
        touched.add(stem + ext)
        touched.add(stem + ".NCER")
        for d in dups:
            rom.files[rom.filenames.idOf(d + ext)] = new_ncbr
            rom.files[rom.filenames.idOf(d + ".NCER")] = new_ncer
            touched.add(d + ext)
            touched.add(d + ".NCER")
        spr_count += 1

    if strict and (bg_count != len(manifest["bg"]) or spr_count != len(manifest["spr"])):
        raise ValueError(
            f"gfx import mismatch: wrote {bg_count}/{len(manifest['bg'])} BG, {spr_count}/{len(manifest['spr'])} SPR"
        )
    return touched


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", action="append", help="Group(s) to generate.")
    ap.add_argument("--all", action="store_true", help="Run all existing gfx_<group>.py generators.")
    ap.add_argument("--check", action="store_true", help="Verify every asset in manifest exists and imports cleanly.")
    args = ap.parse_args(argv)

    if args.group:
        return run_groups(args.group)
    if args.all:
        existing = [g for g in GROUPS if (ROOT / "tools" / f"gfx_{g}.py").exists()]
        return run_groups(existing)
    if args.check:
        return check_all()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
