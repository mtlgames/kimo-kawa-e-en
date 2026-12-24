"""gfx_cgs.py: Graphics generator for the 20 Event CG & story text screens (group: cgs).

Covers:
  - adv/screen/adv_cg_31..48: 18 heroine speech-bubble CGs (3 per heroine), matching the original
    two-tone manga bubble style (cerulean-blue regular text + white-filled heroine-colored outlined
    emphasis words marked with *...* in gfx/cgs.tsv).
  - adv/screen/adv_cg_60: Korone Meido written in diagonal white chalk on the classroom chalkboard
    behind Korone and the homeroom teacher.
  - adv/screen/adv_bg_43: Honey's handwritten breakfast note on Kaimu's kitchen table (projected
    onto the tilted paper polygon in Patrick Hand with a red drawn heart).

Reads gfx/cgs.tsv and writes gfx/out/cgs/*.png.
"""
from collections import deque
import math
import re
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "cgs"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

MAIN_INK = (0, 115, 164, 255)
WHITE = (255, 255, 255, 255)

# Authentic heroine accent stroke colors sampled directly from each CG's .NCLR palette
HEROINE_ACCENT: dict[int, tuple[int, int, int, int]] = {
    31: (139, 189, 238, 255),  # Korone: sky blue
    32: (139, 189, 238, 255),
    33: (139, 189, 238, 255),
    34: (98, 205, 148, 255),   # Maron: mint green
    35: (98, 205, 148, 255),
    36: (98, 205, 148, 255),
    37: (98, 205, 148, 255),   # Sango: seafoam/mint
    38: (98, 205, 148, 255),
    39: (98, 205, 148, 255),
    40: (205, 98, 148, 255),   # Doris: rose pink
    41: (205, 98, 148, 255),
    42: (205, 98, 148, 255),
    43: (213, 131, 131, 255),  # Sariel: coral salmon
    44: (213, 131, 131, 255),
    45: (213, 131, 131, 255),
    46: (205, 139, 197, 255),  # Aira: soft lavender
    47: (205, 139, 197, 255),
    48: (205, 139, 197, 255),
}

# Per-CG optical center offset (dx, dy) & base font sizes (reg_size, acc_size)
# Center defaults to the centroid of the eroded bubble interior mask.
BUBBLE_TUNING: dict[int, tuple[int, int, int, int]] = {
    # cid: (dx, dy, reg_size, acc_size)
    31: (0, 0, 13, 19),
    32: (-3, 4, 13, 18),
    33: (-4, 0, 14, 19),
    34: (-4, 1, 12, 16),
    35: (2, 1, 13, 17),
    36: (4, 0, 13, 16),
    37: (-6, 5, 12, 16),
    38: (-2, 1, 13, 17),
    39: (4, 0, 12, 16),
    40: (-2, -1, 13, 17),
    41: (2, 4, 13, 18),
    42: (4, 2, 12, 16),
    43: (2, 0, 12, 16),
    44: (-4, 0, 12, 16),
    45: (4, 1, 12, 15),
    46: (-6, 2, 13, 17),
    47: (2, 3, 13, 17),
    48: (-6, 1, 13, 17),
}


def _load_tsv() -> dict[str, str]:
    out: dict[str, str] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, _slot, _jp, en = ln.split("\t")
        out[stem] = en.replace("\\n", "\n")
    return out


def _erode(mask: np.ndarray, radius: int) -> np.ndarray:
    m = mask.copy()
    for _ in range(radius):
        padded = np.pad(m, 1, mode="constant", constant_values=False)
        m = (
            padded[1:-1, 1:-1]
            & padded[:-2, 1:-1]
            & padded[2:, 1:-1]
            & padded[1:-1, :-2]
            & padded[1:-1, 2:]
        )
    return m


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    m = mask.copy()
    for _ in range(radius):
        padded = np.pad(m, 1, mode="constant", constant_values=False)
        m = (
            padded[1:-1, 1:-1]
            | padded[:-2, 1:-1]
            | padded[2:, 1:-1]
            | padded[1:-1, :-2]
            | padded[1:-1, 2:]
        )
    return m


def _find_bubble_interior(arr: np.ndarray) -> np.ndarray:
    """Locate the #1 speech bubble interior (pure-white flood-fill + enclosed holes)."""
    H, W = arr.shape[:2]
    white = (arr[..., 0] >= 246) & (arr[..., 1] >= 246) & (arr[..., 2] >= 246)
    visited = np.zeros((H, W), dtype=bool)
    best_pts: list[tuple[int, int]] = []
    for y in range(H):
        for x in range(W):
            if white[y, x] and not visited[y, x]:
                q = deque([(y, x)])
                visited[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < H and 0 <= nx < W and white[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            q.append((ny, nx))
                if len(pts) > len(best_pts):
                    best_pts = pts

    wmask = np.zeros((H, W), dtype=bool)
    for y, x in best_pts:
        wmask[y, x] = True

    # Seal any bubble opening along screen edges so glyphs touching x=0/255 or y=0/191 stay enclosed
    closed = wmask.copy()
    for ys in (np.nonzero(wmask[:, 0])[0],):
        if len(ys) >= 2:
            closed[ys.min() : ys.max() + 1, 0] = True
    for ys in (np.nonzero(wmask[:, W - 1])[0],):
        if len(ys) >= 2:
            closed[ys.min() : ys.max() + 1, W - 1] = True
    for xs in (np.nonzero(wmask[0, :])[0],):
        if len(xs) >= 2:
            closed[0, xs.min() : xs.max() + 1] = True
    for xs in (np.nonzero(wmask[H - 1, :])[0],):
        if len(xs) >= 2:
            closed[H - 1, xs.min() : xs.max() + 1] = True

    pad = np.zeros((H + 2, W + 2), dtype=bool)
    pad[1:-1, 1:-1] = closed
    ext = np.zeros_like(pad)
    q = deque([(0, 0)])
    ext[0, 0] = True
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H + 2 and 0 <= nx < W + 2 and not pad[ny, nx] and not ext[ny, nx]:
                ext[ny, nx] = True
                q.append((ny, nx))
    return ~ext[1:-1, 1:-1]


def _parse_rich_line(line: str) -> list[tuple[str, bool]]:
    """Split a line into (text, is_accent) segments using *...* markers."""
    segs: list[tuple[str, bool]] = []
    pos = 0
    for m in re.finditer(r"\*([^*]+)\*", line):
        if m.start() > pos:
            segs.append((line[pos : m.start()], False))
        segs.append((m.group(1), True))
        pos = m.end()
    if pos < len(line):
        segs.append((line[pos:], False))
    return segs


def _render_rich_block(
    text: str,
    reg_size: int,
    acc_size: int,
    accent_stroke: tuple[int, int, int, int],
    *,
    line_gap: int = 2,
) -> Image.Image:
    """Render multi-line speech-bubble text with cerulean regular + outlined white accent words."""
    f_reg = gfx.load_font("sans-b", reg_size)
    f_acc = gfx.load_font("display-eb", acc_size)
    sw = 2

    lines = text.split("\n")
    line_imgs: list[Image.Image] = []
    for ln in lines:
        segs = _parse_rich_line(ln)
        # Render each segment on a generous baseline-aligned strip
        asc_r, desc_r = f_reg.getmetrics()
        asc_a, desc_a = f_acc.getmetrics()
        base_y = max(asc_r, asc_a) + sw + 4
        strip_h = base_y + max(desc_r, desc_a) + sw + 6
        # Compute total width using font advances
        total_w = 12
        seg_advs: list[int] = []
        for s, is_acc in segs:
            f = f_acc if is_acc else f_reg
            adv = int(math.ceil(f.getlength(s)))
            # Extra padding around accented words so their 2px stroke never crowds adjacent letters
            seg_advs.append(adv + (3 if is_acc else 0))
            total_w += adv + (4 if is_acc else 0)
        strip = Image.new("RGBA", (max(8, total_w + 8), strip_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(strip)
        x = 6
        for (s, is_acc), adv in zip(segs, seg_advs):
            if is_acc:
                # Slight vertical lift to keep big accent words optically centered with regular text
                d.text(
                    (x + 1, base_y - asc_a),
                    s,
                    font=f_acc,
                    fill=WHITE,
                    stroke_width=sw,
                    stroke_fill=accent_stroke,
                )
                x += adv + 1
            else:
                d.text((x, base_y - asc_r), s, font=f_reg, fill=MAIN_INK)
                x += adv
        bb = strip.getbbox()
        if bb is not None:
            strip = strip.crop(bb)
        line_imgs.append(strip)

    max_w = max(im.width for im in line_imgs)
    total_h = sum(im.height for im in line_imgs) + line_gap * (len(line_imgs) - 1)
    canvas = Image.new("RGBA", (max_w, total_h), (0, 0, 0, 0))
    y = 0
    for im in line_imgs:
        canvas.alpha_composite(im, ((max_w - im.width) // 2, y))
        y += im.height + line_gap

    # Clean faint alpha specks (< 48) before NDS 8bpp quantization
    arr = np.array(canvas)
    arr[arr[..., 3] < 48, 3] = 0
    return Image.fromarray(arr, "RGBA")


def _redraw_bubble_cg(cid: int, text: str) -> Image.Image:
    stem = f"adv/screen/adv_cg_{cid}"
    img = gfx.load_orig_bg(GROUP, stem)
    arr = np.array(img)
    interior = _find_bubble_interior(arr)

    # Clear bubble interior to crisp pure white (keeps bubble outline & outer artwork 100% untouched!)
    arr[interior] = WHITE
    out = Image.fromarray(arr, "RGBA")

    # Safe margin mask: keep >= 2px white margin away from colored bubble border (and >= 3px from screen edge)
    safe = _erode(interior, 2)
    safe[:2, :] = False
    safe[-2:, :] = False
    safe[:, :3] = False
    safe[:, -3:] = False

    # Optical center: centroid of heavily eroded core (ignores the narrow speech tail!)
    core = _erode(interior, 8)
    if not np.any(core):
        core = safe
    cys, cxs = np.nonzero(core)
    cx0 = int(round(float(cxs.mean())))
    cy0 = int(round(float(cys.mean())))

    dx, dy, reg_sz, acc_sz = BUBBLE_TUNING[cid]
    cx, cy = cx0 + dx, cy0 + dy
    accent_col = HEROINE_ACCENT[cid]

    # Auto-fit inside `safe`: shrink sizes by 1px steps if any ink pixel would ever escape `safe`
    H, W = arr.shape[:2]
    best_block = None
    best_pos = (0, 0)
    for shrink in range(0, 7):
        rs = max(9, reg_sz - shrink)
        as_ = max(11, acc_sz - shrink)
        block = _render_rich_block(text, rs, as_, accent_col, line_gap=2 if rs >= 12 else 1)
        bw, bh = block.size
        ink = np.array(block)[..., 3] >= 64
        # Try small nudge offsets around (cx, cy) to maximize clearance if nearly fitting
        placed = False
        for ndy in (0, -2, 2, -4, 4, -6, 6):
            for ndx in (0, -2, 2, -4, 4, -6, 6, -10, 10):
                px = cx + ndx - bw // 2
                py = cy + ndy - bh // 2
                if px < 0 or py < 0 or px + bw > W or py + bh > H:
                    continue
                if np.all(safe[py : py + bh, px : px + bw][ink]):
                    best_block = block
                    best_pos = (px, py)
                    placed = True
                    break
            if placed:
                break
        if placed:
            break

    if best_block is None:
        raise ValueError(f"{stem}: text {text!r} did not fit cleanly inside speech bubble safe mask")

    out.alpha_composite(best_block, best_pos)
    return out


def _redraw_chalkboard_cg60(text: str) -> Image.Image:
    """Erase diagonal Japanese chalk '芽衣戸コロネ' on adv_cg_60 and draw diagonal chalk 'Korone Meido'."""
    img = gfx.load_orig_bg(GROUP, "adv/screen/adv_cg_60")
    arr = np.array(img)
    H, W = arr.shape[:2]
    Y, X = np.mgrid[0:H, 0:W]

    # Classify foreground characters (Korone on right, teacher on bottom-left) vs teal chalkboard:
    # Chalkboard & chalk strokes ALWAYS satisfy B >= R - 2 and G >= R + 6 (cool cyan-teal or near-white cyan);
    # whereas Korone's pink hair/skin, yellow ribbons, brown outlines, and teacher's pink shirt have warm R >= B
    # or low brightness. Also exclude wooden frame (X + Y <= 71).
    r = arr[..., 0].astype(np.int16)
    g = arr[..., 1].astype(np.int16)
    b = arr[..., 2].astype(np.int16)

    # Generous polygon enclosing ALL strokes of 芽衣戸コロネ (including the top-right bar of ネ above
    # Korone's bow, the mid-right strokes near her hair/ahoge, and the bottom tip of 芽 near the teacher).
    # Color filtering below ensures Korone's pink hair, yellow bow, brown outlines, white wing, and the
    # teacher's pink shirt are NEVER modified!
    poly_img = Image.new("L", (W, H), 0)
    ImageDraw.Draw(poly_img).polygon(
        [
            (25, 92),
            (116, 0),
            (152, 0),
            (152, 23),
            (130, 32),
            (116, 48),
            (100, 62),
            (94, 86),
            (58, 128),
            (32, 128),
        ],
        fill=255,
    )
    text_poly = np.array(poly_img) > 0

    # Protect Korone's white wing at top-right (x >= 148, y >= 18) and left wing (x >= 87, y >= 78)
    # and her pale yellow bow/hair (warm r >= b - 6 or dark outline g < 180)
    wing_protect = ((X >= 149) & (Y >= 17)) | ((X >= 88) & (Y >= 78))

    # Clean chalkboard pixels (outside text_poly, inside chalkboard half-plane X + Y >= 74, strict cool teal)
    clean_board = (
        (~text_poly)
        & (~wing_protect)
        & (X + Y >= 74)
        & (X <= 155)
        & (Y <= 145)
        & ((b - r) >= 28)
        & ((g - r) >= 20)
        & (r <= 202)
        & (g >= 180)
    )
    # Fit a smooth 2D linear gradient plane to the clean chalkboard (R, G, B = a*X + b*Y + c)
    cy, cx = np.nonzero(clean_board)
    A = np.stack([cx.astype(np.float64), cy.astype(np.float64), np.ones(len(cx), dtype=np.float64)], axis=1)
    plane = np.zeros((H, W, 3), dtype=np.float64)
    for ch in range(3):
        coef, *_ = np.linalg.lstsq(A, arr[cy, cx, ch].astype(np.float64), rcond=None)
        plane[..., ch] = coef[0] * X + coef[1] * Y + coef[2]
    plane_u8 = np.clip(np.round(plane), 0, 255).astype(np.uint8)

    # Identify chalkboard & chalk pixels inside text_poly (strictly cool cyan/white, never pink/yellow/dark):
    # Note: Korone's ahoge is warm pink/brown (r >= b - 8 or g < 185); her bow is warm yellow (r > b);
    # teacher's pink shirt collar has r > b. Chalk strokes always have b >= r + 4 and g >= r + 3 (or pure bright cyan-white).
    is_chalk_or_board = (
        text_poly
        & (~wing_protect)
        & (X + Y >= 72)
        & ((b - r) >= 6)
        & ((g - r) >= 4)
        & (g >= 182)
    )
    is_bright_chalk = (
        text_poly
        & (~wing_protect)
        & (X + Y >= 72)
        & (r >= 204)
        & (g >= 220)
        & (b >= 224)
        & (r <= b + 2)
        & (Y <= 122)  # stay above teacher's white shirt highlight
    )
    # Catch the faint pale chalk tip of 芽 just above teacher's pink collar around (32..46, 118..126)
    is_bottom_chalk = (
        text_poly
        & (X >= 32)
        & (X <= 50)
        & (Y >= 112)
        & (Y <= 127)
        & ((b - r) >= 4)
        & (g >= 195)
    )
    erase_mask = is_chalk_or_board | is_bright_chalk | is_bottom_chalk

    # Softly blend erased area onto fitted board gradient (exact smooth teal, zero kanji ghosts!)
    out_arr = arr.copy()
    out_arr[erase_mask, :3] = plane_u8[erase_mask]
    out_arr[erase_mask, 3] = 255

    # Build a clean chalkboard visibility mask (where drawn chalk is allowed to appear, behind Korone/teacher)
    board_visible = clean_board | erase_mask

    # Render chalk text 'Korone Meido' on a flat high-res layer, then rotate along chalkboard diagonal (~45 deg CCW)
    scale = 2
    f = gfx.load_font("hand", 21 * scale)
    bb = f.getbbox(text, stroke_width=1)
    tw, th = bb[2] - bb[0] + 16, bb[3] - bb[1] + 16
    flat = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(flat)
    # Soft darker teal chalk smudge underneath (+2, +2) just like the original CG
    d.text((8 - bb[0] + 2, 8 - bb[1] + 2), text, font=f, fill=(140, 200, 212, 140), stroke_width=1, stroke_fill=(140, 200, 212, 120))
    # Bright crisp white-cyan chalk letters
    d.text((8 - bb[0], 8 - bb[1]), text, font=f, fill=(246, 255, 255, 245), stroke_width=1, stroke_fill=(230, 246, 250, 220))

    rot = flat.rotate(44.5, resample=Image.BICUBIC, expand=True)
    rot = rot.resize((rot.width // scale, rot.height // scale), Image.LANCZOS)
    rarr = np.array(rot)
    rarr[rarr[..., 3] < 48, 3] = 0
    rot = Image.fromarray(rarr, "RGBA")

    # Place centered cleanly along the wide-open chalkboard diagonal (away from Korone's bow & ahoge)
    px = 72 - rot.width // 2
    py = 58 - rot.height // 2

    # Composite ONLY over `board_visible` so Korone's ahoge/bow/hair and teacher always stay in front!
    full_chalk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full_chalk.alpha_composite(rot, (px, py))
    carr = np.array(full_chalk)
    carr[~board_visible] = (0, 0, 0, 0)

    out = Image.fromarray(out_arr, "RGBA")
    out.alpha_composite(Image.fromarray(carr, "RGBA"))
    return out


def _find_persp_coeffs(dst_pts: list[tuple[float, float]], src_pts: list[tuple[float, float]]) -> list[float]:
    """Solve 8-parameter PIL PERSPECTIVE transform mapping output (dst) coords -> input (src) coords."""
    matrix = []
    rhs = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.extend([u, v])
    A = np.array(matrix, dtype=np.float64)
    B = np.array(rhs, dtype=np.float64)
    return np.linalg.solve(A, B).tolist()


def _draw_heart(d: ImageDraw.ImageDraw, cx: float, cy: float, size: float, fill: tuple[int, int, int, int]) -> None:
    pts = []
    for k in range(36):
        t = 2.0 * math.pi * k / 36.0
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * size / 32.0, cy + hy * size / 32.0))
    d.polygon(pts, fill=fill)


def _redraw_note_bg43(text: str) -> Image.Image:
    """Erase Japanese handwriting on adv_bg_43's note paper and perspective-warp English Patrick Hand note."""
    img = gfx.load_orig_bg(GROUP, "adv/screen/adv_bg_43")
    arr = np.array(img)
    H, W = arr.shape[:2]

    # Locate the exact note paper polygon by flood-filling uniform paper color ~(189, 197, 205) from (85, 55)
    paper_like = (
        (arr[..., 0] >= 175) & (arr[..., 0] <= 205)
        & (arr[..., 1] >= 182) & (arr[..., 1] <= 212)
        & (arr[..., 2] >= 190) & (arr[..., 2] <= 220)
    )
    vis = np.zeros((H, W), dtype=bool)
    q = deque([(55, 85)])
    vis[55, 85] = True
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H and 0 <= nx < W and paper_like[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True
                q.append((ny, nx))

    pad = np.zeros((H + 2, W + 2), dtype=bool)
    pad[1:-1, 1:-1] = vis
    ext = np.zeros_like(pad)
    q = deque([(0, 0)])
    ext[0, 0] = True
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H + 2 and 0 <= nx < W + 2 and not pad[ny, nx] and not ext[ny, nx]:
                ext[ny, nx] = True
                q.append((ny, nx))
    paper_full = ~ext[1:-1, 1:-1]

    # Erode by 1px so paper edge & drop-shadow remain 100% original
    paper_clean = _erode(paper_full, 1)
    arr[paper_clean] = (189, 197, 205, 255)
    out = Image.fromarray(arr, "RGBA")

    # Render English handwritten note on a clean high-res flat canvas (260 x 210) with crisp open counters
    CW, CH = 260, 210
    note = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(note)
    ink = (74, 88, 92, 255)
    heart_col = (148, 74, 80, 255)
    f_hdr = gfx.load_font("hand", 40)
    f_body = gfx.load_font("hand", 34)
    f_sig = gfx.load_font("hand", 34)

    lines = text.split("\n")
    # Line 0: "To Kaimu!" (no stroke bloat so every counter stays wide open after downscaling)
    d.text((12, 4), lines[0], font=f_hdr, fill=ink)
    # Lines 1..3: body lines; handle ♥ symbol with drawn red heart
    y = 50
    for ln in lines[1:-1]:
        if "♥" in ln:
            body_part = ln.replace("♥", "").rstrip()
            d.text((16, y), body_part, font=f_body, fill=ink)
            w_end = int(f_body.getlength(body_part))
            _draw_heart(d, 16 + w_end + 16, y + 20, 22.0, heart_col)
        else:
            d.text((16, y), ln, font=f_body, fill=ink)
        y += 37
    # Signature line right-aligned at bottom
    sig = lines[-1]
    sig_w = int(f_sig.getlength(sig))
    d.text((CW - sig_w - 14, 162), sig, font=f_sig, fill=ink)

    # Perspective-warp flat note across the full inset paper quadrilateral (measured directly from adv_bg_43)
    dst_quad = [(43.0, 36.0), (115.0, 20.0), (156.0, 66.0), (74.0, 88.0)]
    src_quad = [(0.0, 0.0), (float(CW), 0.0), (float(CW), float(CH)), (0.0, float(CH))]
    coeffs = _find_persp_coeffs(dst_quad, src_quad)
    warped = note.transform((W, H), Image.Transform.PERSPECTIVE, coeffs, resample=Image.BICUBIC)

    # Clip strictly to eroded paper interior & trim faint alpha specks
    warr = np.array(warped)
    warr[~_erode(paper_clean, 1)] = (0, 0, 0, 0)
    warr[warr[..., 3] < 40, 3] = 0
    out.alpha_composite(Image.fromarray(warr, "RGBA"))
    return out


def build() -> int:
    texts = _load_tsv()
    built = 0
    for cid in range(31, 49):
        stem = f"adv/screen/adv_cg_{cid}"
        gfx.save_out_bg(GROUP, stem, _redraw_bubble_cg(cid, texts[stem]))
        built += 1

    gfx.save_out_bg(GROUP, "adv/screen/adv_cg_60", _redraw_chalkboard_cg60(texts["adv/screen/adv_cg_60"]))
    built += 1

    gfx.save_out_bg(GROUP, "adv/screen/adv_bg_43", _redraw_note_bg43(texts["adv/screen/adv_bg_43"]))
    built += 1

    return built


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
