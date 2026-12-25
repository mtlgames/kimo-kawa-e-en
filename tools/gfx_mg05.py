"""gfx_mg05.py: Graphics generator for mg05 (Aira's 'Stretching Exercises' minigame, 5 BGs + 5 sprite cells).

Reads gfx/mg05.tsv and writes gfx/out/mg05/*.png and gfx/out/mg05/mg05__cell__05str_tx/c00..c04.png.
"""
from collections import deque
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "mg05"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

CHARCOAL = (49, 49, 49, 255)
CYAN_BOX = (197, 255, 255)
PINK_LABEL = (238, 106, 205, 255)
RED_LABEL = (246, 90, 90, 255)
BROWN_SFX = (123, 82, 82, 255)
ORANGE_SFX = (230, 148, 74, 255)


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _redraw_plaque(
    img: Image.Image,
    title: str,
    *,
    clean_col: int,
    clear_x0: int,
    clear_x1: int,
    y0: int,
    y1: int,
    font_size: int,
    xscale: float = 0.90,
) -> Image.Image:
    """Clear 柔軟体操 on the vertical-gradient silver plaque (including bottom stub rows) and draw bold title."""
    arr = np.array(img.convert("RGBA"))
    arr[y0:y1, clear_x0:clear_x1] = arr[y0:y1, clean_col : clean_col + 1]
    out = Image.fromarray(arr, "RGBA")
    out = gfx.draw_ttf_text(
        out,
        (clear_x0, y0 + 2, clear_x1 - clear_x0, (y1 - 2) - y0 - 4),
        title,
        font_key="impact",
        size=font_size,
        fill=CHARCOAL,
        align="c",
        valign="m",
        xscale=xscale,
        aa=True,
    )
    return out


def _redraw_info00(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg05/screen/05str_info00")

    # 1. Clear top banner (←十字ボタンでせつめいページ送り→) at x=35..222, y=13..30
    # Background is bright cyan sky + cyan-blue ribbons (G >= 180 and R < 150, or pure pale cyan).
    # Text is pure white + purple outline (R >= 115, G < 210, B > G - 2).
    def _top_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_white = (r > 210) & (g > 210) & (b > 220)
        is_purple = (r > 105) & (g < 208) & (b > 140) & (r >= g - 35)
        is_ribbon_overlap = (r > 95) & (g < 175) & (b > 150) & ((r - g) > -25)
        return is_white | is_purple | is_ribbon_overlap

    img = gfx.inpaint_mask(img, (35, 13, 187, 17), _top_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (16, 13, 224, 16),
        labels["top_hint"],
        font_key="display",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(2, (123, 98, 156, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Clear both gradient pills using clean vertical gradient column x=82
    arr = np.array(img)
    arr[48:77, 83:173] = arr[48:77, 82:83]
    arr[114:144, 83:173] = arr[114:144, 82:83]
    img = Image.fromarray(arr, "RGBA")

    img = gfx.draw_ttf_text(
        img,
        (80, 51, 96, 29),
        labels["btn_info"],
        font_key="display",
        size=19,
        fill=(255, 255, 197, 255),
        stroke=(2, (222, 115, 172, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=85,
    )
    img = gfx.draw_ttf_text(
        img,
        (80, 117, 96, 30),
        labels["btn_start"],
        font_key="display",
        size=22,
        fill=(255, 255, 197, 255),
        stroke=(2, (222, 115, 172, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=85,
    )

    # 3. Clear bottom hint (Aボタンではじめるよ。) at x=58..198, y=167..188
    # Background is pink/peach ribbons & pale yellow stars (R >= 220, R > B + 5).
    # Text is pure white + teal-blue outline (B > R - 5 and R < 225, or pure white R>248&G>248&B>245).
    def _bot_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_white = (r > 246) & (g > 244) & (b > 235)
        is_teal = (b >= r - 8) & (r < 225)
        return is_white | is_teal

    img = gfx.inpaint_mask(img, (58, 167, 140, 21), _bot_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (40, 168, 176, 18),
        labels["bot_hint"],
        font_key="display-eb",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (24, 131, 156, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg05/screen/05str_info01")
    img = _redraw_plaque(
        img,
        labels["title"],
        clean_col=38,
        clear_x0=39,
        clear_x1=217,
        y0=80,
        y1=127,
        font_size=28,
        xscale=0.84,
    )
    return img


def _clear_cyan_text(img: Image.Image, x0: int, y0: int, x1: int, y1: int) -> Image.Image:
    """Clear dark charcoal Japanese text inside the solid pastel-cyan [197, 255, 255] box without touching hair."""
    arr = np.array(img.convert("RGBA"))
    sub = arr[y0:y1, x0:x1]
    r = sub[..., 0].astype(np.int32)
    g = sub[..., 1].astype(np.int32)
    b = sub[..., 2].astype(np.int32)
    # Exclude warm brown outlines (r > b + 8) and purple hair (b > g + 10 and r > 120)
    is_hair_or_outline = ((r - b) > 8) | ((b - g) > 10)
    # Any pixel inside the box that isn't pure cyan or hair/outline is text or text AA
    is_not_cyan = (r < 194) | (g < 250) | (b < 250)
    sub[is_not_cyan & (~is_hair_or_outline)] = (*CYAN_BOX, 255)
    arr[y0:y1, x0:x1] = sub
    return Image.fromarray(arr, "RGBA")


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg05/screen/05str_info02")
    img = _redraw_plaque(
        img,
        labels["title"],
        clean_col=50,
        clear_x0=51,
        clear_x1=205,
        y0=20,
        y1=61,
        font_size=24,
        xscale=0.82,
    )

    # 1. Clear cyan box cleanly (exact solid fill in hair-free zones + safe mask along hair curve!)
    img = gfx.clear_rect(img, (35, 74, 82, 20), mode="solid", color=CYAN_BOX)
    img = gfx.clear_rect(img, (35, 94, 73, 10), mode="solid", color=CYAN_BOX)
    img = gfx.clear_rect(img, (35, 104, 67, 34), mode="solid", color=CYAN_BOX)
    img = _clear_cyan_text(img, 102, 92, 118, 112)

    img = gfx.draw_ttf_text(
        img,
        (35, 74, 82, 34),
        labels["box_top"],
        font_key="narrow-b",
        size=11,
        fill=CHARCOAL,
        align="l",
        valign="t",
        spacing=-3,
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (35, 112, 68, 26),
        labels["box_bot"],
        font_key="narrow-b",
        size=11,
        fill=CHARCOAL,
        align="l",
        valign="t",
        spacing=-3,
        aa=True,
    )

    # 2. Pink 'ギリ2マーク' -> 'Limit Mark' above the pink curved arrow (x=182..226, y=106..119)
    # Background is vertical cream gradient; clear pink text pixels via inpaint_mask
    def _pink_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        return (g < 235) | (b > g + 5)

    img = gfx.inpaint_mask(img, (183, 106, 43, 13), _pink_mask, dilate=1, iters=80)
    img = gfx.draw_ttf_text(
        img,
        (178, 105, 49, 14),
        labels["limit_mark"],
        font_key="narrow-b",
        size=11,
        fill=PINK_LABEL,
        align="c",
        valign="m",
        aa=True,
    )

    # 3. Pink '負担ゲージ' -> 'Strain Gauge' left of the pink curved arrow (x=42..96, y=148..160)
    img = gfx.inpaint_mask(img, (43, 148, 53, 13), _pink_mask, dilate=1, iters=80)
    img = gfx.draw_ttf_text(
        img,
        (34, 147, 63, 14),
        labels["strain_gauge"],
        font_key="narrow-b",
        size=12,
        fill=PINK_LABEL,
        align="r",
        valign="m",
        aa=True,
    )
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg05/screen/05str_info03")
    img = _redraw_plaque(
        img,
        labels["title"],
        clean_col=50,
        clear_x0=51,
        clear_x1=205,
        y0=22,
        y1=62,
        font_size=24,
        xscale=0.82,
    )

    # 1. Cyan box text (right of Aira's hair/ponytail!)
    # Solid fill in hair-free cyan regions + safe mask around ponytail tip
    img = gfx.clear_rect(img, (140, 74, 80, 41), mode="solid", color=CYAN_BOX)
    img = gfx.clear_rect(img, (155, 115, 65, 19), mode="solid", color=CYAN_BOX)
    img = _clear_cyan_text(img, 140, 114, 156, 124)

    lines = labels["box_text"].split("\n")
    # Draw lines 0..2 strictly inside cyan inner margin (x=142..218), lines 3..4 right of ponytail (x=154..218)
    img = gfx.draw_ttf_text(
        img,
        (142, 74, 76, 36),
        "\n".join(lines[:3]),
        font_key="narrow-b",
        size=10,
        fill=CHARCOAL,
        align="l",
        valign="t",
        xscale=0.90,
        spacing=-2,
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (154, 109, 64, 24),
        "\n".join(lines[3:]),
        font_key="narrow-b",
        size=10,
        fill=CHARCOAL,
        align="l",
        valign="t",
        xscale=0.92,
        spacing=-2,
        aa=True,
    )

    # 2. Red 'これ注意。' -> 'Watch this!' below the red upward arrow (x=33..72, y=132..145)
    img = gfx.inpaint_mask(img, (33, 132, 39, 13), lambda rgb: rgb[..., 1] < 235, dilate=1, iters=80)
    img = gfx.draw_ttf_text(
        img,
        (33, 131, 44, 15),
        labels["watch_this"],
        font_key="narrow-b",
        size=10,
        fill=RED_LABEL,
        align="c",
        valign="m",
        xscale=0.90,
        aa=True,
    )

    # 3. Brown handwritten 'あうぁ' -> 'Augh!' above Aira's head (x=59..86, y=76..91)
    # Avoid the red sweat circle on the left (x<=62) by masking only brownish pixels (r<210 & g<190)
    def _brown_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_red_ring = (r > 210) & (g < 140)
        return (g < 220) & (~is_red_ring)

    img = gfx.inpaint_mask(img, (59, 75, 27, 17), _brown_mask, dilate=1, iters=80)
    img = gfx.draw_ttf_text(
        img,
        (60, 74, 28, 16),
        labels["groan"],
        font_key="hand",
        size=12,
        fill=BROWN_SFX,
        align="c",
        valign="m",
        aa=True,
    )

    # 4. Orange handwritten 'ガンバッ' -> 'Go!' near pink cat on bottom-right (orig orange bbox x=147..174, y=145..159)
    # Preserve the pink cat outline on the right (b>140 & r>180 & g<175)
    def _orange_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_cream = (r > 235) & (g > 235) & (b > 220)
        is_cat_pink = (b > 140) & (r > 180) & (g < 175)
        return (~is_cream) & (~is_cat_pink)

    img = gfx.inpaint_mask(img, (144, 144, 34, 18), _orange_mask, dilate=1, iters=90)
    img = gfx.draw_ttf_text(
        img,
        (141, 147, 30, 15),
        labels["cheer"],
        font_key="hand",
        size=13,
        fill=ORANGE_SFX,
        align="c",
        valign="m",
        aa=True,
    )
    return img


def _clear_spiky_bubble(img: Image.Image) -> Image.Image:
    """Clear Aira's spiky orange-bordered speech bubble interior to pure white using outside-in flood fill."""
    arr = np.array(img.convert("RGBA"))
    bx0, by0, bx1, by1 = 62, 56, 246, 128
    sub = arr[by0:by1, bx0:bx1, :3].astype(np.int32)
    r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]
    h, w = r.shape

    # Orange bubble outline + top plaque blue/brown edge form a closed boundary around the bubble.
    # Dilate wall by 1px (4-conn -> closes any 8-connected diagonal border pixels) BEFORE outside flood-fill,
    # then restore the exact original border pixels outside the strict interior!
    is_orange = (r > 185) & (g > 75) & (g < 190) & (b < 85)
    is_plaque_edge = (np.arange(h)[:, None] <= 3)  # y <= 59 seals top where plaque clips bubble
    wall = is_orange | is_plaque_edge
    # Close diagonal corners by 1px dilation
    wall_closed = wall.copy()
    wall_closed[1:, :] |= wall[:-1, :]
    wall_closed[:-1, :] |= wall[1:, :]
    wall_closed[:, 1:] |= wall[:, :-1]
    wall_closed[:, :-1] |= wall[:, 1:]

    outside = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not wall_closed[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if not wall_closed[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    # Also seed the cream dip between the top plaque and upper-right orange spike at (185, 61)
    for sx_abs, sy_abs in ((185, 61),):
        sx, sy = sx_abs - bx0, sy_abs - by0
        if not wall_closed[sy, sx] and not outside[sy, sx]:
            outside[sy, sx] = True
            q.append((sy, sx))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not outside[ny, nx] and not wall_closed[ny, nx]:
                outside[ny, nx] = True
                q.append((ny, nx))

    # Strict interior: everything NOT reachable from outside, minus ONLY the exterior orange/plaque border
    # (any red-orange pixels from '連打' sitting strictly inside the bubble get wiped cleanly to white!)
    out_dil = outside.copy()
    for _ in range(3):
        d = out_dil.copy()
        d[1:, :] |= out_dil[:-1, :]
        d[:-1, :] |= out_dil[1:, :]
        d[:, 1:] |= out_dil[:, :-1]
        d[:, :-1] |= out_dil[:, 1:]
        out_dil = d
    outer_border = wall_closed & out_dil
    interior = (~outside) & (~outer_border) & (~is_plaque_edge)
    # Never overwrite the plaque bottom border (y <= 59) or the clean upper-right orange dip (x>=152, y<=67)
    interior[:4, :] = False
    arr_orig = arr.copy()
    arr_sub = arr[by0:by1, bx0:bx1]
    arr_sub[interior] = (255, 255, 255, 255)
    arr[by0:by1, bx0:bx1] = arr_sub
    arr[58:68, 152:232] = arr_orig[58:68, 152:232]
    return Image.fromarray(arr, "RGBA")


def _redraw_bg_up(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg05/screen/05str_bg_up")

    # 1. Silver plaque title: 柔軟体操 -> Stretching Exercises
    img = _redraw_plaque(
        img,
        labels["title"],
        clean_col=36,
        clear_x0=37,
        clear_x1=220,
        y0=8,
        y1=56,
        font_size=28,
        xscale=0.84,
    )

    # 2. Aira's spiky orange-bordered speech bubble: outside-in flood fill keeps orange spikes 100% intact!
    img = _clear_spiky_bubble(img)

    # Draw Aira's 3-line shout matching original white-fill + bold black outline, with 'RAPID-TAP' in red outline!
    # Line 1: Hey!
    img = gfx.draw_ttf_text(
        img,
        (88, 66, 72, 17),
        labels["aira_line1"],
        font_key="display-eb",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 41, 41, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # Line 2: 'RAPID-TAP' (red outline) + 'the screen' (black outline)
    part_red = "RAPID-TAP"
    part_blk = labels["aira_line2"][len(part_red) :].lstrip()
    f_l2 = gfx.load_font("narrow-b", 15)
    w_red = int(round(f_l2.getlength(part_red)))
    img = gfx.draw_ttf_text(
        img,
        (90, 83, w_red + 10, 17),
        part_red,
        font_key="narrow-b",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (255, 24, 24, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    img = gfx.draw_ttf_text(
        img,
        (90 + w_red + 7, 83, 110, 17),
        part_blk,
        font_key="narrow-b",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 41, 41, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # Line 3: and help me already!
    img = gfx.draw_ttf_text(
        img,
        (88, 99, 130, 16),
        labels["aira_line3"],
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 41, 41, 255)),
        align="l",
        valign="m",
        xscale=0.90,
        aa=False,
        alpha_thresh=90,
    )

    # 3. Pink cat's blue-outlined oval speech bubble — keep exact hand-drawn red oval & red arrow intact!
    arr = np.array(img)
    def _clear_non_red_blue(x0: int, y0: int, x1: int, y1: int, *, clear_red: bool = False):
        sub = arr[y0:y1, x0:x1]
        r = sub[..., 0].astype(np.int32)
        g = sub[..., 1].astype(np.int32)
        b = sub[..., 2].astype(np.int32)
        is_blue_border = (b > r + 25) & (b > g + 25) & (r < 140)
        is_red = (r > 170) & (r - g > 50) & (r - b > 50)
        mask = (~is_blue_border) & (True if clear_red else (~is_red))
        sub[mask] = (255, 255, 255, 255)
        arr[y0:y1, x0:x1] = sub

    _clear_non_red_blue(141, 121, 174, 138, clear_red=False)   # この inside red oval
    _clear_non_red_blue(174, 121, 215, 138, clear_red=False)   # 部分で right of red oval
    _clear_non_red_blue(138, 138, 176, 142, clear_red=False)   # stray gray specks just below red oval
    _clear_non_red_blue(176, 138, 215, 142, clear_red=True)    # top of red キープ! right of red oval
    _clear_non_red_blue(133, 141, 217, 155, clear_red=True)    # ゲージをキープ！ on line 2
    img = Image.fromarray(arr, "RGBA")

    # Draw 'THIS' inside the hand-drawn red oval & 'zone!' to its right
    img = gfx.draw_ttf_text(
        img,
        (142, 123, 30, 14),
        labels["cat_circle"],
        font_key="narrow-b",
        size=12,
        fill=(41, 41, 41, 255),
        align="c",
        valign="m",
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (174, 123, 36, 14),
        labels["cat_right"],
        font_key="narrow-b",
        size=12,
        fill=(41, 41, 41, 255),
        align="l",
        valign="m",
        aa=True,
    )

    # Line 2: 'KEEP' (red) + 'the gauge here!' (dark charcoal) centered cleanly inside blue oval
    l2 = labels["cat_line2"]
    kw = "KEEP"
    rest = l2[len(kw) :].lstrip()
    f_cat = gfx.load_font("narrow-b", 10)
    xs = 0.92
    w_kw = int(round(f_cat.getlength(kw) * xs))
    w_rest = int(round(f_cat.getlength(rest) * xs))
    gap = 2
    x_l2 = 176 - (w_kw + gap + w_rest) // 2
    img = gfx.draw_ttf_text(
        img,
        (x_l2, 142, w_kw + 4, 14),
        kw,
        font_key="narrow-b",
        size=10,
        fill=(255, 0, 0, 255),
        align="l",
        valign="m",
        xscale=xs,
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (x_l2 + w_kw + gap, 142, w_rest + 6, 14),
        rest,
        font_key="narrow-b",
        size=10,
        fill=(41, 41, 41, 255),
        align="l",
        valign="m",
        xscale=xs,
        aa=True,
    )
    return img


def _render_styled_text_layer(
    text: str,
    *,
    font_key: str,
    size: int,
    xscale: float,
    fill_top: tuple[int, int, int],
    fill_bot: tuple[int, int, int],
    inner_stroke: tuple[int, int, int],
    inner_w: int,
    outer_stroke: tuple[int, int, int],
    outer_w: int,
    shadow_col: tuple[int, int, int] | None,
    shadow_off: tuple[int, int] = (2, 3),
    shear: float = 0.14,
) -> Image.Image:
    """Render glossy slanted anime banner lettering matching 05str_tx's exact visual aesthetic."""
    f = gfx.load_font(font_key, size)
    bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad = outer_w + inner_w + 14
    cw, ch = tw + 2 * pad, th + 2 * pad

    # Render clean high-contrast glyph alpha mask
    mask_im = Image.new("L", (cw, ch), 0)
    d = ImageDraw.Draw(mask_im)
    d.text((pad - bb[0], pad - bb[1]), text, font=f, fill=255)

    # Apply xscale and forward italic slant
    if xscale != 1.0:
        nw = max(1, int(round(cw * xscale)))
        mask_im = mask_im.resize((nw, ch), Image.LANCZOS)
        cw = nw
    if shear != 0.0:
        mask_im = mask_im.transform(
            (cw + 16, ch),
            Image.AFFINE,
            (1, shear, -shear * (ch * 0.5) - 6, 0, 1, 0),
            resample=Image.BICUBIC,
        )
        cw = mask_im.width

    # Threshold core mask cleanly for crisp 8bpp edges
    core = (np.array(mask_im) >= 110).astype(np.uint8) * 255
    core_im = Image.fromarray(core, "L")

    def dilate_disc(m_im: Image.Image, r: int) -> np.ndarray:
        if r <= 0:
            return np.array(m_im) >= 128
        # Circular dilation via MaxFilter + slight smoothing threshold for super-smooth rounded anime outlines
        sz = 2 * r + 1
        out_m = m_im.filter(ImageFilter.MaxFilter(sz))
        if r >= 2:
            out_m = out_m.filter(ImageFilter.GaussianBlur(radius=r * 0.35))
        return np.array(out_m) >= 110

    m_core = core >= 128
    m_inner = dilate_disc(core_im, inner_w)
    m_outer = dilate_disc(core_im, inner_w + outer_w)

    # Compute tight vertical span of core for glossy top-to-bottom fill gradient
    ys_c, _ = np.nonzero(m_core)
    y_min, y_max = int(ys_c.min()), int(ys_c.max())
    span = max(1, y_max - y_min)

    canvas = np.zeros((ch + 8, cw + 8, 4), dtype=np.uint8)
    ox, oy = 2, 2

    # 1. Offset drop shadow (if any)
    if shadow_col is not None:
        sx, sy = shadow_off
        sh_y, sh_x = np.nonzero(m_outer)
        canvas[oy + sh_y + sy, ox + sh_x + sx] = (*shadow_col, 255)

    # 2. Outer stroke
    ou_y, ou_x = np.nonzero(m_outer)
    canvas[oy + ou_y, ox + ou_x] = (*outer_stroke, 255)

    # 3. Inner stroke
    in_y, in_x = np.nonzero(m_inner)
    canvas[oy + in_y, ox + in_x] = (*inner_stroke, 255)

    # 4. Glossy vertical gradient core fill (bright white-tinted top highlight -> saturated bottom)
    co_y, co_x = np.nonzero(m_core)
    t = np.clip((co_y - y_min) / span, 0.0, 1.0)
    # Bright gloss band across top 38% transitioning smoothly to fill_bot
    t_gloss = np.clip((t - 0.12) / 0.72, 0.0, 1.0)
    for c_idx in range(3):
        vals = np.round(fill_top[c_idx] * (1.0 - t_gloss) + fill_bot[c_idx] * t_gloss).astype(np.uint8)
        canvas[oy + co_y, ox + co_x, c_idx] = vals
    canvas[oy + co_y, ox + co_x, 3] = 255

    im_out = Image.fromarray(canvas, "RGBA")
    tight = im_out.getbbox()
    return im_out.crop(tight) if tight else im_out


def _center_on(size: tuple[int, int], layer: Image.Image) -> Image.Image:
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    x = (size[0] - layer.width) // 2
    y = (size[1] - layer.height) // 2
    out.alpha_composite(layer, (max(0, x), max(0, y)))
    return out


def _compose_two_tone(size: tuple[int, int], left: Image.Image, right: Image.Image, gap: int = 2) -> Image.Image:
    """Compose smaller left word ('Discipline') + larger right word ('Success!'/'Failed!') matching original layout."""
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    total_w = left.width + gap + right.width
    x0 = (size[0] - total_w) // 2
    # Align bottoms roughly like original しつけ + 成功!/失敗!
    base_y = (size[1] + right.height) // 2
    y_l = base_y - left.height - 2
    y_r = base_y - right.height
    out.alpha_composite(left, (max(0, x0), max(0, y_l)))
    out.alpha_composite(right, (max(0, x0 + left.width + gap), max(0, y_r)))
    return out


def _build_tx_cells(labels: dict[str, str]) -> dict[int, Image.Image]:
    # Exact palette colors verified from mg05/cell/05str_tx.NCLR
    pink_style = dict(
        fill_top=(255, 238, 246),
        fill_bot=(246, 131, 164),
        inner_stroke=(246, 180, 131),
        inner_w=2,
        outer_stroke=(197, 139, 106),
        outer_w=2,
        shadow_col=(90, 16, 16),
        shadow_off=(2, 3),
    )
    blue_style = dict(
        fill_top=(238, 246, 255),
        fill_bot=(139, 205, 246),
        inner_stroke=(0, 156, 255),
        inner_w=2,
        outer_stroke=(32, 123, 189),
        outer_w=2,
        shadow_col=(90, 16, 16),
        shadow_off=(2, 3),
    )
    start_style = dict(
        fill_top=(255, 238, 246),
        fill_bot=(238, 148, 238),
        inner_stroke=(106, 164, 189),
        inner_w=2,
        outer_stroke=(213, 131, 123),
        outer_w=2,
        shadow_col=(197, 131, 131),
        shadow_off=(2, 2),
    )

    cells: dict[int, Image.Image] = {}
    # c00 (256x72): Game Start!
    l0 = _render_styled_text_layer(labels["c00"], font_key="display-eb", size=44, xscale=0.88, **start_style)
    cells[0] = _center_on((256, 72), l0)

    # c01 (256x72): Discipline Success!
    disc1 = _render_styled_text_layer("Discipline", font_key="display-eb", size=26, xscale=0.80, **pink_style)
    succ1 = _render_styled_text_layer("Success!", font_key="display-eb", size=38, xscale=0.82, **pink_style)
    cells[1] = _compose_two_tone((256, 72), disc1, succ1, gap=3)

    # c02 (256x72): Discipline Failed! (pink Discipline + blue Failed!, exact match to しつけ失敗!)
    disc2 = _render_styled_text_layer("Discipline", font_key="display-eb", size=26, xscale=0.84, **pink_style)
    fail2 = _render_styled_text_layer("Failed!", font_key="display-eb", size=40, xscale=0.88, **blue_style)
    cells[2] = _compose_two_tone((256, 72), disc2, fail2, gap=4)

    # c03 (144x72): Success!
    l3 = _render_styled_text_layer(labels["c03"], font_key="display-eb", size=38, xscale=0.80, **pink_style)
    cells[3] = _center_on((144, 72), l3)

    # c04 (152x72): Failed!
    l4 = _render_styled_text_layer(labels["c04"], font_key="display-eb", size=42, xscale=0.88, **blue_style)
    cells[4] = _center_on((152, 72), l4)
    return cells


def build() -> int:
    texts = _load_tsv()
    bg_builders = {
        "mg05/screen/05str_info00": _redraw_info00,
        "mg05/screen/05str_info01": _redraw_info01,
        "mg05/screen/05str_info02": _redraw_info02,
        "mg05/screen/05str_info03": _redraw_info03,
        "mg05/screen/05str_bg_up": _redraw_bg_up,
    }
    for stem, fn in bg_builders.items():
        gfx.save_out_bg(GROUP, stem, fn(texts[stem]))

    tx_cells = _build_tx_cells(texts["mg05/cell/05str_tx"])
    for ci, img in tx_cells.items():
        gfx.save_out_cell(GROUP, "mg05/cell/05str_tx", ci, img)
    return len(bg_builders) + len(tx_cells)


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
