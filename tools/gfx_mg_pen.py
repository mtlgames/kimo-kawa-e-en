"""gfx_mg_pen.py: Graphics generator for the Spanking minigame (mg_pen) across all 6 character themes.

Reads gfx/mg_pen.tsv and writes:
  - 24 BG screens: mg10..15/screen/10..15pen_info01..03 (18) and 10..15pen_bg_up (6)
  - 1 banner sprite sheet: mg10/cell/10pen_tx (c00..c02; 11..15pen_tx auto-copied by gfx.py)
  - 6 gauge sprite sheets: mg10..15/cell/10..15pen_gg (only text cells c10, c17..c24)
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "mg_pen"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"
THEMES = (10, 11, 12, 13, 14, 15)

# Exact starburst polygon behind the headline on 10..15pen_info01
_STARBURST_POLY = [
    (116, 74),
    (138, 82),
    (140, 68),
    (157, 81),
    (171, 66),
    (179, 82),
    (206, 73),
    (199, 89),
    (225, 88),
    (204, 96),
    (228, 105),
    (203, 106),
    (208, 121),
    (182, 114),
    (169, 123),
    (157, 114),
    (139, 124),
    (134, 106),
    (116, 98),
    (131, 90),
]


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _dilate_mask(mask: np.ndarray, radius: int) -> np.ndarray:
    """Circular morphological dilation of a 2D bool mask."""
    if radius <= 0:
        return mask.copy()
    h, w = mask.shape
    out = np.zeros_like(mask)
    r2 = radius * radius + 0.5
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy > r2:
                continue
            y0_s = max(0, -dy)
            y1_s = min(h, h - dy)
            x0_s = max(0, -dx)
            x1_s = min(w, w - dx)
            out[y0_s + dy : y1_s + dy, x0_s + dx : x1_s + dx] |= mask[y0_s:y1_s, x0_s:x1_s]
    return out


def _render_glyph_mask(
    ch: str,
    font_key: str,
    size: int,
    *,
    angle: float = 0.0,
    xscale: float = 1.0,
    thresh: int = 115,
) -> np.ndarray:
    """Render one crisp binary glyph mask with optional rotation & xscale."""
    f = gfx.load_font(font_key, size)
    bb = f.getbbox(ch)
    if bb is None:
        return np.zeros((1, max(1, size // 3)), dtype=bool)
    gw, gh = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    pad = 8
    im = Image.new("L", (gw + 2 * pad, gh + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), ch, font=f, fill=255)
    if xscale != 1.0:
        im = im.resize((max(1, int(round(im.width * xscale))), im.height), Image.LANCZOS)
    if angle != 0.0:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    box = im.getbbox()
    if box is None:
        return np.zeros((1, 1), dtype=bool)
    im = im.crop(box)
    return np.array(im) >= thresh


def _draw_spanking_title(
    img: Image.Image,
    text: str,
    cx: int,
    cy: int,
    *,
    size: int = 33,
    xscale: float = 0.90,
) -> Image.Image:
    """Draw playful multicolor bouncy 'Spanking!' logo matching original お尻ペンペン! energy."""
    fills = [
        (164, 238, 139),  # S: pastel lime green (matches お)
        (246, 131, 164),  # p: rosy pink (matches 尻)
        (222, 164, 246),  # a: lavender (matches ペ)
        (255, 172, 98),   # n: warm orange (matches ン)
        (255, 230, 115),  # k: sunny yellow (matches ペ)
        (246, 131, 164),  # i: rosy pink (matches ン)
        (164, 238, 139),  # n: pastel lime green
        (222, 164, 246),  # g: lavender
        (246, 115, 148),  # !: coral pink (matches !)
    ]
    angles = [8.0, -5.0, 5.0, -4.0, 6.0, -5.0, 4.0, -6.0, -10.0]
    y_bounces = [-2, 3, -2, 2, -3, 1, -2, 3, -3]
    maroon = (131, 41, 49)
    white = (255, 255, 255)

    glyphs = []
    for i, ch in enumerate(text):
        ang = angles[i % len(angles)]
        sz = size + (4 if i == 0 else (3 if ch == "!" else 0))
        m = _render_glyph_mask(ch, "display-eb", sz, angle=ang, xscale=xscale, thresh=115)
        glyphs.append((ch, m, fills[i % len(fills)], y_bounces[i % len(y_bounces)]))

    # Compute tight overlapping x layout for chunky anime logo bounce
    kerns = []
    total_w = 0
    for i, (ch, m, _col, _yb) in enumerate(glyphs):
        gw = m.shape[1]
        if i == 0:
            x0 = 0
        else:
            prev_ch = glyphs[i - 1][0]
            overlap = 1 if prev_ch in ("S", "k", "i") else 2
            if ch == "!":
                overlap = 0
            x0 = total_w - overlap
        kerns.append(x0)
        total_w = max(total_w, x0 + gw)

    pad = 8
    ch_h = max(m.shape[0] for _, m, _, _ in glyphs) + 16
    cw = total_w + 2 * pad
    ch_tot = ch_h + 2 * pad
    base_y = ch_tot // 2

    # Compose onto a temporary transparent layer (draw back-to-front per letter: maroon -> white rim -> fill)
    layer = np.zeros((ch_tot, cw, 4), dtype=np.uint8)
    # First draw a subtle drop outline for all letters combined so letters lock together cleanly
    union_mask = np.zeros((ch_tot, cw), dtype=bool)
    placements = []
    for i, (ch, m, col, yb) in enumerate(glyphs):
        gh, gw = m.shape
        x0 = pad + kerns[i]
        # Align baseline slightly: descenders ('p', 'g') sit slightly lower, tall letters ('S','k','i','!') sit higher
        if ch in ("p", "g"):
            y0 = base_y - gh // 2 + 4 + yb
        elif ch in ("S", "k", "i", "!"):
            y0 = base_y - gh // 2 - 2 + yb
        else:
            y0 = base_y - gh // 2 + 1 + yb
        y0 = max(4, min(ch_tot - gh - 4, y0))
        placements.append((ch, m, col, x0, y0))
        union_mask[y0 : y0 + gh, x0 : x0 + gw] |= m

    # Dark maroon 3px outer outline + 1px drop offset
    outer = _dilate_mask(union_mask, 3)
    drop = np.zeros_like(outer)
    drop[1:, 1:] = outer[:-1, :-1]
    layer[outer | drop] = (*maroon, 255)

    # White 1px inner rim for glossy pop
    inner_rim = _dilate_mask(union_mask, 1)
    layer[inner_rim] = (*white, 255)

    # Draw each letter's candy fill + subtle dark separation + top specular shine
    for _ch, m, col, x0, y0 in placements:
        gh, gw = m.shape
        sub = np.zeros((ch_tot, cw), dtype=bool)
        sub[y0 : y0 + gh, x0 : x0 + gw] = m
        # 1px maroon border around each individual letter so adjacent colors stay crisp
        sep = _dilate_mask(sub, 1) & (~sub)
        layer[sep & union_mask] = (*maroon, 255)
        layer[sub] = (*col, 255)
        # Subtle white gloss highlight on upper-left interior pixels of each stroke
        eroded = np.zeros_like(sub)
        eroded[1:-1, 1:-1] = sub[1:-1, 1:-1] & sub[:-2, 1:-1] & sub[2:, 1:-1] & sub[1:-1, :-2] & sub[1:-1, 2:]
        shine = eroded.copy()
        # Keep only top 30% of each glyph for glossy accent
        shine[y0 + max(2, int(gh * 0.32)) :, :] = False
        # Shift shine 1px inside top edge
        layer[shine] = (
            min(255, (col[0] + 255) // 2),
            min(255, (col[1] + 255) // 2),
            min(255, (col[2] + 255) // 2),
            255,
        )

    l_img = Image.fromarray(layer, "RGBA")
    bbox = l_img.getbbox()
    if bbox is None:
        return img
    l_img = l_img.crop(bbox)
    out = img.convert("RGBA")
    px = cx - l_img.width // 2
    py = cy - l_img.height // 2
    out.alpha_composite(l_img, (max(0, px), max(0, py)))
    return out


def _draw_double_outlined_text(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    text: str,
    *,
    font_key: str = "display-eb",
    size: int = 24,
    fill: tuple[int, int, int] = (238, 156, 156),
    inner_stroke: tuple[int, int, int] = (131, 57, 49),
    outer_stroke: tuple[int, int, int] = (246, 197, 115),
    inner_r: int = 1,
    outer_r: int = 3,
    spacing: int = 3,
    xscale: float = 0.96,
) -> Image.Image:
    """Draw bold headline with crisp inner dark outline + outer golden halo (matches info01 headline)."""
    f = gfx.load_font(font_key, size)
    lines = text.split("\n")
    bboxes = [f.getbbox(ln) for ln in lines]
    ws = [max(1, bb[2] - bb[0]) for bb in bboxes]
    hs = [max(1, bb[3] - bb[1]) for bb in bboxes]
    max_w = max(ws)
    pad = outer_r + 6
    lh = max(hs) + spacing
    cw = max_w + 2 * pad
    ch = lh * len(lines) - spacing + 2 * pad

    mask_im = Image.new("L", (cw, ch), 0)
    d = ImageDraw.Draw(mask_im)
    for i, (ln, bb, lw) in enumerate(zip(lines, bboxes, ws)):
        x0 = pad + (max_w - lw) // 2 - bb[0]
        y0 = pad + i * lh - bb[1]
        d.text((x0, y0), ln, font=f, fill=255)
    if xscale != 1.0:
        mask_im = mask_im.resize((max(1, int(round(mask_im.width * xscale))), mask_im.height), Image.LANCZOS)

    fg = np.array(mask_im) >= 110
    inner = _dilate_mask(fg, inner_r)
    outer = _dilate_mask(fg, outer_r)

    layer = np.zeros((fg.shape[0], fg.shape[1], 4), dtype=np.uint8)
    layer[outer] = (*outer_stroke, 255)
    layer[inner] = (*inner_stroke, 255)
    layer[fg] = (*fill, 255)

    l_img = Image.fromarray(layer, "RGBA")
    bb = l_img.getbbox()
    if bb is None:
        return img
    l_img = l_img.crop(bb)
    rx, ry, rw, rh = rect
    px = rx + (rw - l_img.width) // 2
    py = ry + (rh - l_img.height) // 2
    out = img.convert("RGBA")
    out.alpha_composite(l_img, (px, py))
    return out


def _clear_bubble_text(img: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    """Clear pink/maroon Japanese text strictly inside a pure-white blue-outlined speech bubble."""
    arr = np.array(img.convert("RGBA"))
    x, y, w, h = rect
    sub = arr[y : y + h, x : x + w]
    r = sub[..., 0].astype(np.int32)
    g = sub[..., 1].astype(np.int32)
    b = sub[..., 2].astype(np.int32)
    # Keep blue speech-bubble border & sky-blue exterior outside the bubble
    is_blue_border = (b - r > 18) & (b > 120)
    is_sky = (b - r > 12) & (g > 175) & (b > 205)
    wall = is_blue_border | is_sky
    # Flood-fill from bubble center so clearing never leaks across the border onto exterior UI icons
    inside = np.zeros((h, w), dtype=bool)
    cy, cx = h // 2, w // 2
    if not wall[cy, cx]:
        stack = [(cy, cx)]
        inside[cy, cx] = True
        while stack:
            py, px = stack.pop()
            for ny, nx in ((py - 1, px), (py + 1, px), (py, px - 1), (py, px + 1)):
                if 0 <= ny < h and 0 <= nx < w and not inside[ny, nx] and not wall[ny, nx]:
                    inside[ny, nx] = True
                    stack.append((ny, nx))
    sub[inside] = (255, 255, 255, 255)
    arr[y : y + h, x : x + w] = sub
    return Image.fromarray(arr, "RGBA")


def _draw_bubble_text(
    img: Image.Image,
    rect: tuple[int, int, int, int],
    text: str,
    *,
    font_key: str = "narrow-b",
    size: int = 15,
    xscale: float = 1.0,
    spacing: int = 1,
    word_gap: int = 2,
) -> Image.Image:
    """Draw crisp rosy-pink text with dark maroon outline & clear word spacing inside speech bubbles."""
    f = gfx.load_font(font_key, size)
    lines = text.split("\n")
    fill_rgba = (222, 139, 172, 255)
    stroke_rgba = (148, 65, 82, 255)
    sw = 1
    asc, desc = f.getmetrics()
    lh = asc + desc + spacing

    # Measure each line as words separated by normal space + extra word_gap (since 1px stroke shrinks spaces)
    sp_w = int(round(f.getlength(" "))) + word_gap
    line_words: list[list[tuple[str, int, tuple[int, int, int, int]]]] = []
    line_ws: list[int] = []
    for ln in lines:
        words = ln.split(" ")
        w_info = []
        tot = 0
        for wi, w in enumerate(words):
            bb = f.getbbox(w or " ", stroke_width=sw)
            ww = max(1, bb[2] - bb[0])
            w_info.append((w, ww, bb))
            tot += ww + (sp_w if wi + 1 < len(words) else 0)
        line_words.append(w_info)
        line_ws.append(tot)

    max_lw = max(line_ws)
    layer = Image.new("RGBA", (max_lw + 12, lh * len(lines) + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for li, (w_info, lw) in enumerate(zip(line_words, line_ws)):
        x_cur = (max_lw - lw) // 2 + 6
        y0 = li * lh + 4
        for w, ww, bb in w_info:
            d.text((x_cur - bb[0], y0), w, font=f, fill=fill_rgba, stroke_width=sw, stroke_fill=stroke_rgba)
            x_cur += ww + sp_w

    tight = layer.getbbox()
    if tight is None:
        return img
    layer = layer.crop(tight)
    if xscale != 1.0:
        layer = layer.resize((max(1, int(round(layer.width * xscale))), layer.height), Image.LANCZOS)
    larr = np.array(layer)
    larr[..., 3] = np.where(larr[..., 3] >= 105, 255, 0)
    layer = Image.fromarray(larr, "RGBA")

    rx, ry, rw, rh = rect
    out = img.convert("RGBA")
    px = rx + (rw - layer.width) // 2
    py = ry + (rh - layer.height) // 2
    out.alpha_composite(layer, (px, py))
    return out


def _clear_orange_bar_tsuyosa(
    img: Image.Image,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
) -> Image.Image:
    """Clear white+brown つよさ pixels inside an orange horizontal power bar without touching borders/alpha."""
    arr = np.array(img.convert("RGBA"))
    sub = arr[y0:y1, x0:x1]
    r = sub[..., 0].astype(np.int32)
    g = sub[..., 1].astype(np.int32)
    b = sub[..., 2].astype(np.int32)
    a = sub[..., 3]
    # Pure orange interior is around (255, 139, 0); white/brown text pixels have either high B or dark R
    is_text = (a > 128) & ((b > 45) | (r < 225) | (g < 110) | (g > 185))
    # Preserve the top 1px yellow/orange highlight and bottom slanted dark-orange edge if near border
    sub[is_text] = (255, 139, 0, 255)
    arr[y0:y1, x0:x1] = sub
    return Image.fromarray(arr, "RGBA")


def _load_theme_stack(suf: str) -> np.ndarray:
    return np.stack(
        [np.array(gfx.load_orig_bg(GROUP, f"mg{n}/screen/{n}{suf}"))[..., :3].astype(np.float32) for n in THEMES],
        axis=0,
    )


def _redraw_info01(n: int, stack1: np.ndarray, labels: dict[str, str]) -> Image.Image:
    orig = gfx.load_orig_bg(GROUP, f"mg{n}/screen/{n}pen_info01")
    orig_arr = np.array(orig)
    std = stack1.std(axis=0).mean(axis=2)
    med = np.median(stack1, axis=0)
    yy, xx = np.indices((192, 256))

    # 1. Clean title oval poke-outs outside ellipse using cross-theme invariance mask
    cx, cy, rx, ry = 73.0, 41.0, 68.5, 29.8
    ell = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2

    def _poke_mask(_rgb: np.ndarray) -> np.ndarray:
        s = std[0:76, 0:156]
        m = med[0:76, 0:156]
        e = ell[0:76, 0:156]
        yl = yy[0:76, 0:156]
        is_panel = ((m[..., 2] - m[..., 0]) > 22) & (yl >= 41)
        return (s < 22) & (e >= 0.98) & (~is_panel)

    out = gfx.inpaint_mask(orig, (0, 0, 156, 76), _poke_mask, dilate=2, iters=120)
    oarr = np.array(out)
    oarr[(ell >= 0.91) & (ell <= 1.03)] = (230, 115, 115, 255)
    oarr[ell < 0.91] = (255, 255, 255, 255)

    # 2. Clean center headline (お尻を叩いて / しつけちゃおゥ!) while preserving diagonal light-blue sky stripes,
    # bear head, purple demon (horns + lavender head + eyes at x=152..208, y>=151), stars, top oval, and plushie tail.
    hx0, hy0, hx1, hy1 = 27, 65, 232, 155
    sub = oarr[hy0:hy1, hx0:hx1]
    ly, lx = np.indices((hy1 - hy0, hx1 - hx0))
    gx, gy = lx + hx0, ly + hy0
    r = sub[..., 0].astype(np.int32)
    g = sub[..., 1].astype(np.int32)
    b = sub[..., 2].astype(np.int32)

    # Cool sky-blue stripes always satisfy (b >= r + 4) & (g >= 185) & (b >= 205)
    is_sky_stripe = (b >= r + 4) & (g >= 185) & (b >= 205)
    # Dark brown/maroon JP text outline & warm pink/gold JP fills:
    is_dark_brown_txt = (r < 155) & (g < 120) & (b < 120)
    is_warm_txt = ((r > b + 10) & (g > 90)) | is_dark_brown_txt
    bear_head = (gx < 60) & (gy >= 141) & ((b > 195) | ((gy == 141) & (gx < 31))) & (~is_dark_brown_txt)
    # Protect purple demon strictly at y>=151: lavender/purple skin+horns (b>=145 & b>g+8) + dark outline/eyes inside head
    demon_body = (gx >= 153) & (gx <= 207) & (gy >= 151) & (~((r > 200) & (g > 150) & (b < 150))) & (
        ((b >= 140) & (b > g + 6))
        | ((gx >= 162) & (gx <= 198) & (gy >= 152))
        | ((gx >= 153) & (gx <= 159) & (gy >= 152) & (b > 100))
        | ((gx >= 200) & (gx <= 207) & (gy >= 152) & (b > 100))
    )
    keep = (
        is_sky_stripe
        | bear_head
        | demon_body
        | ((gx >= 216) & (gx <= 234) & (gy >= 89) & (gy <= 106))
        | (ell[hy0:hy1, hx0:hx1] <= 1.04)
        | ((gy < 74) & (gx > 150) & (g > r + 10))
        | ((gx < 33) & (gy >= 96) & (gy <= 118) & (~is_warm_txt))
        | ((r > 215) & (g > 235) & (b > 245))
    )
    # Sample a clean diagonal stripe sky pattern from untouched sky pixels (x=28..228, y=68..155)
    # Period of diagonal stripes along (x + y) is 16px; compute median sky color per (x + y) % 16 phase
    phase_sky = np.zeros((16, 4), dtype=np.uint8)
    for ph in range(16):
        pts = sub[is_sky_stripe & (((gx + gy) % 16) == ph)]
        if len(pts):
            phase_sky[ph] = np.median(pts, axis=0).astype(np.uint8)
        else:
            phase_sky[ph] = np.array([189, 230, 246, 255], dtype=np.uint8)
    sky_fill = phase_sky[(gx + gy) % 16]
    sub = np.where(keep[..., None], sub, sky_fill)
    oarr[hy0:hy1, hx0:hx1] = sub

    # Seamlessly restore the tiny 12px curve of the bear's forehead (x=30..44, y=141..147) where 'し' overlapped it
    bear_pink = tuple(int(v) for v in orig_arr[148, 30, :3]) + (255,)
    bear_ol = tuple(int(v) for v in orig_arr[141, 25, :3]) + (255,)
    for x in range(30, 48):
        # Gentle arc of bear's top head contour from (30, 141) curving down to (47, 145)
        y_top = int(round(141.0 + (max(0.0, float(x - 32)) ** 1.6) * 0.055))
        if y_top < 149:
            oarr[y_top, x] = bear_ol
            for y in range(y_top + 1, 151):
                px = oarr[y, x]
                # Replace any residual peach/brown of 'し' (or sky-blue) inside the bear forehead with bear_pink
                if int(px[2]) < 195 or (int(px[2]) > int(px[0]) + 10):
                    oarr[y, x] = bear_pink

    out = Image.fromarray(oarr, "RGBA")

    # Reconstruct crisp yellow starburst polygon with 1px warm orange border
    burst_layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(burst_layer)
    bd.polygon(_STARBURST_POLY, fill=(255, 238, 131, 255), outline=(238, 156, 49, 255))
    out.alpha_composite(burst_layer)

    # Restore untouched original little stars & oval border on top of starburst
    oarr = np.array(out)
    star_box = orig_arr[89:107, 216:235]
    sr, sg, sb = star_box[..., 0].astype(int), star_box[..., 1].astype(int), star_box[..., 2].astype(int)
    is_star = ~((sb > sr + 15) & (sg > 180))
    syy, sxx = np.indices((18, 19))
    in_star = ((sxx - 9.0) ** 2 + (syy - 8.5) ** 2) <= 8.5**2
    oarr[89:107, 216:235][is_star & in_star] = star_box[is_star & in_star]
    oval_mask = ell <= 1.03
    oarr[oval_mask] = np.where(
        (ell[oval_mask] < 0.91)[:, None],
        np.array([255, 255, 255, 255], dtype=np.uint8),
        np.array([230, 115, 115, 255], dtype=np.uint8),
    )
    out = Image.fromarray(oarr, "RGBA")

    # 3. Draw multicolor 'Spanking!' logo cleanly centered vertically inside the oval (cy=44)
    out = _draw_spanking_title(out, labels["title"], cx=75, cy=44, size=29, xscale=0.87)

    # 4. Draw double-outlined center headline with breathing room from right yellow star
    out = _draw_double_outlined_text(
        out,
        (20, 74, 198, 82),
        labels["headline"],
        font_key="display-eb",
        size=23,
        fill=(238, 156, 156),
        inner_stroke=(131, 57, 49),
        outer_stroke=(246, 197, 115),
        inner_r=1,
        outer_r=3,
        spacing=6,
        xscale=0.92,
    )
    return out


def _clean_bottom_caption(
    orig: Image.Image,
    stack: np.ndarray,
    rect: tuple[int, int, int, int],
) -> Image.Image:
    """Inpaint dark brown + white-halo bottom caption over themed wallpaper while preserving 2/3 & 3/3 circle."""
    std = stack.std(axis=0).mean(axis=2)
    med = np.median(stack, axis=0)
    x, y, w, h = rect

    def _mask(_rgb: np.ndarray) -> np.ndarray:
        s = std[y : y + h, x : x + w]
        m = med[y : y + h, x : x + w]
        ly, lx = np.indices((h, w))
        gx, gy = lx + x, ly + y
        # Preserve bottom-right page circle (centered around (232, 178), radius 24)
        in_circle = ((gx - 232) ** 2 + (gy - 178) ** 2) < 25**2
        dark = (m[..., 0] < 115) & (m[..., 1] < 95)
        white_halo = (m[..., 0] > 228) & (m[..., 1] > 228) & (m[..., 2] > 228)
        return ((s < 18) | dark | white_halo) & (~in_circle)

    return gfx.inpaint_mask(orig, rect, _mask, dilate=2, iters=120)


def _draw_bottom_caption(img: Image.Image, rect: tuple[int, int, int, int], text: str) -> Image.Image:
    """Draw bold dark-brown caption with thick crisp white glow (matches info02/info03 bottom text)."""
    return gfx.draw_ttf_text(
        img,
        rect,
        text,
        font_key="narrow-b",
        size=15,
        fill=(49, 24, 16, 255),
        stroke=(2, (255, 255, 255, 255)),
        align="l",
        valign="m",
        spacing=2,
        aa=False,
        alpha_thresh=100,
    )


def _redraw_info02(n: int, stack2: np.ndarray, labels: dict[str, str]) -> Image.Image:
    out = gfx.load_orig_bg(GROUP, f"mg{n}/screen/{n}pen_info02")

    # 1. Top speech bubble: 'この範囲に止める' -> 'Stop in this zone'
    out = _clear_bubble_text(out, (76, 22, 118, 32))
    out = gfx.draw_ttf_text(
        out,
        (80, 23, 110, 28),
        labels["bubble_top"],
        font_key="narrow-b",
        size=15,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=100,
    )

    # 2. Mid speech bubble: 'タイミングを合わせて' -> 'Time your tap!'
    out = _clear_bubble_text(out, (32, 70, 138, 25))
    out = gfx.draw_ttf_text(
        out,
        (34, 71, 134, 23),
        labels["bubble_mid"],
        font_key="narrow-b",
        size=16,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=100,
    )

    # 3. Power bar label: 'つよさ' -> 'Power'
    out = _clear_orange_bar_tsuyosa(out, 33, 114, 61, 125)
    out = gfx.draw_ttf_text(
        out,
        (33, 114, 29, 12),
        labels["power"],
        font_key="narrow-b",
        size=11,
        fill=(255, 255, 255, 255),
        stroke=(1, (131, 49, 16, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=95,
    )

    # 4. Bottom caption
    out = _clean_bottom_caption(out, stack2, (24, 151, 188, 39))
    out = _draw_bottom_caption(out, (24, 152, 186, 37), labels["bottom"])
    return out


def _redraw_info03(n: int, stack3: np.ndarray, labels: dict[str, str]) -> Image.Image:
    out = gfx.load_orig_bg(GROUP, f"mg{n}/screen/{n}pen_info03")

    # 1. Top speech bubble: 'ここをキープ!!' -> 'Keep it here!!'
    out = _clear_bubble_text(out, (66, 26, 106, 29))
    out = gfx.draw_ttf_text(
        out,
        (68, 27, 102, 26),
        labels["bubble_top"],
        font_key="narrow-b",
        size=16,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=100,
    )

    # 2. Mid speech bubble: '強さに気をつけて' -> 'Watch your power'
    out = _clear_bubble_text(out, (30, 71, 138, 25))
    out = gfx.draw_ttf_text(
        out,
        (32, 71, 134, 24),
        labels["bubble_mid"],
        font_key="narrow-b",
        size=16,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=100,
    )

    # 3. Power bar label: 'つよさ' -> 'Power'
    out = _clear_orange_bar_tsuyosa(out, 33, 114, 61, 125)
    out = gfx.draw_ttf_text(
        out,
        (33, 114, 29, 12),
        labels["power"],
        font_key="narrow-b",
        size=11,
        fill=(255, 255, 255, 255),
        stroke=(1, (131, 49, 16, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=95,
    )

    # 4. Bottom caption
    out = _clean_bottom_caption(out, stack3, (19, 151, 196, 39))
    out = _draw_bottom_caption(out, (19, 152, 194, 37), labels["bottom"])
    return out


def _redraw_bg_up(n: int, stacku: np.ndarray, labels: dict[str, str]) -> Image.Image:
    orig = gfx.load_orig_bg(GROUP, f"mg{n}/screen/{n}pen_bg_up")
    orig_arr = np.array(orig)
    stdu = stacku.std(axis=0).mean(axis=2)
    yy, xx = np.indices((192, 256))

    # 1. Clean title oval & poke-out of '!' at top-right
    cx, cy, rx, ry = 69.5, 31.0, 76.5, 35.5
    ell = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2

    def _poke_u(_rgb: np.ndarray) -> np.ndarray:
        s = stdu[0:72, 120:155]
        e = ell[0:72, 120:155]
        return (s < 22) & (e >= 0.98)

    out = gfx.inpaint_mask(orig, (120, 0, 35, 72), _poke_u, dilate=2, iters=100)
    oarr = np.array(out)
    bcol = tuple(int(v) for v in orig_arr[67, 70, :3]) + (255,)
    oarr[(ell >= 0.92) & (ell <= 1.03)] = bcol
    oarr[ell < 0.92] = (255, 255, 255, 255)
    out = Image.fromarray(oarr, "RGBA")

    # 2. Draw multicolor 'Spanking!' logo cleanly inside the top-left oval (no left edge clip!)
    out = _draw_spanking_title(out, labels["title"], cx=73, cy=32, size=31, xscale=0.86)

    # 3. Upper-left small bubble: 'てきとうな所で' -> 'At a good spot'
    out = _clear_bubble_text(out, (33, 95, 73, 21))
    out = gfx.draw_ttf_text(
        out,
        (35, 96, 70, 19),
        labels["bubble_top"],
        font_key="narrow-b",
        size=12,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        xscale=0.94,
        aa=False,
        alpha_thresh=100,
    )

    # 4. Lower-left bubble: '３回やって\nここで止めるべし' -> 'Hit 3 times and\nstop right here!'
    out = _clear_bubble_text(out, (34, 127, 104, 41))
    out = gfx.draw_ttf_text(
        out,
        (37, 128, 98, 39),
        labels["bubble_bot"],
        font_key="narrow-b",
        size=13,
        fill=(131, 41, 57, 255),
        stroke=(1, (255, 255, 255, 255)),
        align="c",
        valign="m",
        spacing=2,
        xscale=0.96,
        aa=False,
        alpha_thresh=100,
    )
    return out


def _render_banner_line(
    text: str,
    *,
    font_key: str,
    size: int,
    fill_top: tuple[int, int, int],
    fill_bot: tuple[int, int, int],
    rim_col: tuple[int, int, int],
    stroke_col: tuple[int, int, int],
    shadow_col: tuple[int, int, int],
    rim_r: int = 2,
    stroke_r: int = 4,
    shadow_off: tuple[int, int] = (3, 4),
    xscale: float = 1.0,
) -> Image.Image:
    """Render one lush layered anime banner text sprite with crisp 1-bit alpha (zero stray halo)."""
    f = gfx.load_font(font_key, size)
    bb = f.getbbox(text)
    gw, gh = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    pad = stroke_r + max(abs(shadow_off[0]), abs(shadow_off[1])) + 6
    im = Image.new("L", (gw + 2 * pad, gh + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), text, font=f, fill=255)
    if xscale != 1.0:
        im = im.resize((max(1, int(round(im.width * xscale))), im.height), Image.LANCZOS)

    fg = np.array(im) >= 110
    rim = _dilate_mask(fg, rim_r)
    stroke = _dilate_mask(fg, stroke_r)

    h, w = fg.shape
    sh = np.zeros_like(stroke)
    dx, dy = shadow_off
    sh[max(0, dy) : min(h, h + dy), max(0, dx) : min(w, w + dx)] = stroke[
        max(0, -dy) : min(h, h - dy), max(0, -dx) : min(w, w - dx)
    ]

    canvas = np.zeros((h, w, 4), dtype=np.uint8)
    canvas[sh] = (*shadow_col, 255)
    canvas[stroke] = (*stroke_col, 255)
    canvas[rim] = (*rim_col, 255)

    ys, xs = np.nonzero(fg)
    if len(ys):
        ymin, ymax = int(ys.min()), int(ys.max())
        denom = max(1, ymax - ymin)
        t = ((ys - ymin) / denom)[:, None]
        top_v = np.array(fill_top, dtype=np.float32)
        bot_v = np.array(fill_bot, dtype=np.float32)
        cols = np.clip(np.round(top_v * (1.0 - t) + bot_v * t), 0, 255).astype(np.uint8)
        canvas[ys, xs, :3] = cols
        canvas[ys, xs, 3] = 255

    out = Image.fromarray(canvas, "RGBA")
    box = out.getbbox()
    return out.crop(box) if box else out


def _redraw_tx(labels: dict[str, str]) -> list[tuple[int, Image.Image]]:
    """Build 10pen_tx c00..c02 (256x72 transparent sprites)."""
    results: list[tuple[int, Image.Image]] = []

    # c00: 'ゲームスタート!' -> 'Game Start!' (candy pink/lavender + white rim + teal stroke + coral shadow)
    c00 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    b0 = _render_banner_line(
        labels["c00"],
        font_key="display-eb",
        size=45,
        fill_top=(255, 189, 246),
        fill_bot=(238, 139, 222),
        rim_col=(255, 255, 255),
        stroke_col=(98, 164, 189),
        shadow_col=(222, 123, 115),
        rim_r=2,
        stroke_r=4,
        shadow_off=(3, 4),
        xscale=0.96,
    )
    c00.alpha_composite(b0, ((256 - b0.width) // 2, (72 - b0.height) // 2))
    results.append((0, c00))

    # c01: 'しつけ成功!' -> 'Discipline\nSuccess!' (2-line warm pink + white rim + peach stroke + maroon shadow)
    c01_top, c01_bot = labels["c01"].split("\n")
    c01 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    t1 = _render_banner_line(
        c01_top,
        font_key="display-eb",
        size=26,
        fill_top=(255, 180, 205),
        fill_bot=(246, 139, 172),
        rim_col=(255, 255, 255),
        stroke_col=(238, 164, 115),
        shadow_col=(98, 24, 24),
        rim_r=1,
        stroke_r=3,
        shadow_off=(2, 3),
        xscale=1.0,
    )
    b1 = _render_banner_line(
        c01_bot,
        font_key="display-eb",
        size=40,
        fill_top=(255, 172, 197),
        fill_bot=(238, 115, 148),
        rim_col=(255, 255, 255),
        stroke_col=(238, 164, 115),
        shadow_col=(98, 24, 24),
        rim_r=2,
        stroke_r=4,
        shadow_off=(3, 3),
        xscale=1.0,
    )
    c01.alpha_composite(t1, ((256 - t1.width) // 2, 0))
    c01.alpha_composite(b1, ((256 - b1.width) // 2, 72 - b1.height))
    results.append((1, c01))

    # c02: 'しつけ失敗!' -> 'Discipline\nFailed!' (warm 'Discipline' top + cool icy-blue 'Failed!' bottom!)
    c02_top, c02_bot = labels["c02"].split("\n")
    c02 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    t2 = _render_banner_line(
        c02_top,
        font_key="display-eb",
        size=26,
        fill_top=(255, 180, 205),
        fill_bot=(246, 139, 172),
        rim_col=(255, 255, 255),
        stroke_col=(238, 164, 115),
        shadow_col=(98, 24, 24),
        rim_r=1,
        stroke_r=3,
        shadow_off=(2, 3),
        xscale=1.0,
    )
    b2 = _render_banner_line(
        c02_bot,
        font_key="display-eb",
        size=40,
        fill_top=(189, 238, 255),
        fill_bot=(131, 205, 246),
        rim_col=(255, 255, 255),
        stroke_col=(8, 139, 230),
        shadow_col=(98, 24, 24),
        rim_r=2,
        stroke_r=4,
        shadow_off=(3, 3),
        xscale=1.0,
    )
    c02.alpha_composite(t2, ((256 - t2.width) // 2, 0))
    c02.alpha_composite(b2, ((256 - b2.width) // 2, 72 - b2.height))
    results.append((2, c02))

    return results


def _redraw_gg_c10(n: int, text: str) -> Image.Image:
    """Redraw 10..15pen_gg c10 (96x48): clear あと/回 and draw crisp cyan-outlined 'Left:'."""
    stem = f"mg{n}/cell/{n}pen_gg"
    img = gfx.load_orig_cell(GROUP, stem, 10)
    # Clear inside white box (x=3..85, y=10..26), keeping colored frame & shadow 100% untouched
    img = gfx.clear_rect(img, (3, 10, 83, 17), mode="solid", color=(255, 255, 255, 255))
    # Render bold chunky white glyphs with crisp 1px cyan outline + 1px pale-cyan rim (matches c00..c09 digits!)
    f = gfx.load_font("display", 16)
    bb = f.getbbox(text)
    gw, gh = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    pad = 4
    m_im = Image.new("L", (gw + 2 * pad, gh + 2 * pad), 0)
    ImageDraw.Draw(m_im).text((pad - bb[0], pad - bb[1]), text, font=f, fill=255)
    m_im = m_im.resize((max(1, int(round(m_im.width * 0.86))), m_im.height), Image.LANCZOS)
    fg = np.array(m_im) >= 115
    ol_in = _dilate_mask(fg, 1)
    ol_out = _dilate_mask(fg, 2)
    layer = np.zeros((fg.shape[0], fg.shape[1], 4), dtype=np.uint8)
    layer[ol_out] = (131, 222, 255, 255)
    layer[ol_in] = (0, 189, 246, 255)
    layer[fg] = (255, 255, 255, 255)
    l_img = Image.fromarray(layer, "RGBA")
    box = l_img.getbbox()
    if box:
        l_img = l_img.crop(box)
        px = 4 + (32 - l_img.width) // 2
        py = 10 + (16 - l_img.height) // 2
        img.alpha_composite(l_img, (px, py))
    return img


def _redraw_gg_power(n: int, cell_idx: int, text: str) -> Image.Image:
    """Redraw つよさ -> 'Power' on 10..15pen_gg c17..c24 (bottom-aligned orange power bar)."""
    stem = f"mg{n}/cell/{n}pen_gg"
    img = gfx.load_orig_cell(GROUP, stem, cell_idx)
    h = img.height
    # In c17 (h=51), つよさ sits at x=4..40, y=24..36 (i.e. h-27 .. h-15)
    y0 = h - 27
    y1 = h - 14
    img = _clear_orange_bar_tsuyosa(img, 3, y0, 41, y1)
    img = gfx.draw_ttf_text(
        img,
        (3, y0 - 1, 38, 14),
        text,
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, (139, 74, 0, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=95,
    )
    return img


def build() -> int:
    texts = _load_tsv()
    built = 0

    stack1 = _load_theme_stack("pen_info01")
    stack2 = _load_theme_stack("pen_info02")
    stack3 = _load_theme_stack("pen_info03")
    stacku = _load_theme_stack("pen_bg_up")

    # 1. 24 BG screens across all 6 character themes
    for n in THEMES:
        gfx.save_out_bg(
            GROUP,
            f"mg{n}/screen/{n}pen_info01",
            _redraw_info01(n, stack1, texts["mg10/screen/10pen_info01"]),
        )
        gfx.save_out_bg(
            GROUP,
            f"mg{n}/screen/{n}pen_info02",
            _redraw_info02(n, stack2, texts["mg10/screen/10pen_info02"]),
        )
        gfx.save_out_bg(
            GROUP,
            f"mg{n}/screen/{n}pen_info03",
            _redraw_info03(n, stack3, texts["mg10/screen/10pen_info03"]),
        )
        gfx.save_out_bg(
            GROUP,
            f"mg{n}/screen/{n}pen_bg_up",
            _redraw_bg_up(n, stacku, texts["mg10/screen/10pen_bg_up"]),
        )
        built += 4

    # 2. Banner sprite sheet: mg10/cell/10pen_tx (c00..c02; 11..15 auto-duped by manifest)
    for ci, im in _redraw_tx(texts["mg10/cell/10pen_tx"]):
        gfx.save_out_cell(GROUP, "mg10/cell/10pen_tx", ci, im)
        built += 1

    # 3. Gauge sprite sheets: mg10..15/cell/10..15pen_gg (only c10 and c17..c24 have JP text)
    gg_tx = texts["mg10/cell/10pen_gg"]
    for n in THEMES:
        stem = f"mg{n}/cell/{n}pen_gg"
        gfx.save_out_cell(GROUP, stem, 10, _redraw_gg_c10(n, gg_tx["c10"]))
        built += 1
        for ci in range(17, 25):
            gfx.save_out_cell(GROUP, stem, ci, _redraw_gg_power(n, ci, gg_tx["c17_24"]))
            built += 1

    return built


if __name__ == "__main__":
    n_built = build()
    print(f"gfx_{GROUP}: built {n_built} images")
