"""gfx_mg04.py: Graphics generator for mg04 (Sariel's 'Quick Treatment!' minigame, 5 BGs + 1 sprite cell).

Reads gfx/mg04.tsv and writes gfx/out/mg04/*.png and gfx/out/mg04/mg04__cell__04ten_uif/c10.png.
"""
from collections import deque
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "mg04"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

MAROON_INK = (90, 32, 24, 255)
CHALK_WHITE = (246, 246, 246, 255)
CHALK_PINK = (246, 180, 222, 255)
CHALK_CYAN = (205, 238, 246, 255)


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _chalk_text_mask(rgb: np.ndarray) -> np.ndarray:
    """Detect chalk text (white, pink, cyan) on the diagonal emerald chalkboard."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    is_board = (r <= 60) & (g >= 140) & (g <= 178) & (b >= 102) & (b <= 136)
    return ~is_board


def _clear_chalk(img: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    return gfx.inpaint_mask(img, rect, _chalk_text_mask, dilate=1, iters=120)


def _clear_title_sticker(img: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    """Flood-fill exterior up to the hot-pink sticker border, then clear interior text to pure white."""
    arr = np.array(img.convert("RGBA"))
    x0, y0, w, h = rect
    sub = arr[y0 : y0 + h, x0 : x0 + w, :3].astype(np.int32)
    r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]
    # Hot-pink outer sticker border: high R, low G, mid-high B (e.g. [205, 65, 131] and AA pink)
    is_pink_wall = (r > 165) & (g < 125) & (b > 95) & ((r - g) > 65)

    outside = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not is_pink_wall[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if not is_pink_wall[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not outside[ny, nx] and not is_pink_wall[ny, nx]:
                outside[ny, nx] = True
                q.append((ny, nx))

    interior = (~outside) & (~is_pink_wall)
    # Keep soft pink inner AA right next to the pink wall, clear all maroon/tan text pixels to pure white
    arr_sub = arr[y0 : y0 + h, x0 : x0 + w]
    is_maroon_or_tan = (r < 220) | (g < 210) | (b < 210)
    # Avoid clearing pink anti-aliasing strictly adjacent to the pink wall where b > g + 15 and r > 205
    is_pink_aa = (r > 200) & (b > g + 12)
    clear_px = interior & is_maroon_or_tan & (~is_pink_aa)
    arr_sub[clear_px] = (255, 255, 255, 255)
    arr[y0 : y0 + h, x0 : x0 + w] = arr_sub
    return Image.fromarray(arr, "RGBA")


def _redraw_info00(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg04/screen/04ten_info00")

    # 1. Clear top banner (←十字ボタンでせつめいページ送り→) at x=35..222, y=13..30
    def _top_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_white = (r > 238) & (g > 238) & (b > 235)
        is_purple = (b > g + 2) & (g < 215)
        # Anti-aliased violet-gray edge around purple outline
        is_edge = (r < 200) & (g < 205) & (b > 145) & (b >= g - 2)
        return is_white | is_purple | is_edge

    img = gfx.inpaint_mask(img, (35, 13, 187, 17), _top_mask, dilate=1, iters=120)
    hint_str = f"\u2190  {labels['top_hint']}  \u2192"
    img = gfx.draw_ttf_text(
        img,
        (14, 14, 228, 16),
        hint_str,
        font_key="display",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(2, (123, 98, 156, 255)),
        align="c",
        valign="m",
        xscale=0.96,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Clear both gradient pills using clean interior vertical column x=82
    arr = np.array(img)
    arr[48:77, 83:173] = arr[48:77, 82:83]
    arr[114:144, 83:173] = arr[114:144, 82:83]
    img = Image.fromarray(arr, "RGBA")

    img = gfx.draw_ttf_text(
        img,
        (80, 48, 96, 29),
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
        (80, 114, 96, 30),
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
    def _bot_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_white = (r > 235) & (g > 235) & (b > 218)
        is_teal = (r < 175) & (b > r + 4)
        is_cyan = (r < 185) & (g < 225) & (b > 170)
        return is_white | is_teal | is_cyan

    img = gfx.inpaint_mask(img, (58, 167, 140, 21), _bot_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (28, 168, 200, 19),
        labels["bot_hint"],
        font_key="display",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 139, 164, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    orig = gfx.load_orig_bg(GROUP, "mg04/screen/04ten_info01")
    # Save original ☆ icon from exact clean bounds (167, 120, 177, 130) keying out green chalkboard
    star_crop = orig.crop((167, 120, 177, 130)).copy()
    sarr = np.array(star_crop)
    bg_m = ~_chalk_text_mask(sarr[..., :3])
    sarr[bg_m, 3] = 0
    star_sprite = Image.fromarray(sarr, "RGBA")

    img = orig.copy()
    # 1. Title badge: 治療は迅速に! -> Quick Treatment!
    img = _clear_title_sticker(img, (76, 51, 102, 28))
    img = gfx.draw_ttf_text(
        img,
        (82, 56, 91, 18),
        labels["title"],
        font_key="narrow-b",
        size=15,
        fill=MAROON_INK,
        align="c",
        valign="m",
        xscale=0.95,
        aa=True,
    )

    # 2. Chalkboard intro: ケガをしているサリエルを / 治療してあげよう☆
    img = _clear_chalk(img, (58, 100, 140, 34))
    lines = labels["intro"].split("\n")
    img = gfx.draw_ttf_text(
        img,
        (56, 102, 144, 15),
        lines[0],
        font_key="sans-b",
        size=13,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        aa=True,
    )
    font = gfx.load_font("sans-b", 13)
    lw1 = int(round(font.getlength(lines[1])))
    total_w = lw1 + 3 + star_sprite.width
    x1 = 128 - total_w // 2
    img = gfx.draw_ttf_text(
        img,
        (x1, 118, lw1 + 6, 15),
        lines[1],
        font_key="sans-b",
        size=13,
        fill=CHALK_WHITE,
        align="l",
        valign="m",
        aa=True,
    )
    img.alpha_composite(star_sprite, (x1 + lw1 + 3, 120))
    return img


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg04/screen/04ten_info02")

    # 1. Small title badge: 治療は迅速に! -> Quick Treatment!
    img = _clear_title_sticker(img, (48, 22, 78, 25))
    img = gfx.draw_ttf_text(
        img,
        (53, 27, 68, 16),
        labels["title"],
        font_key="narrow-b",
        size=11,
        fill=MAROON_INK,
        align="c",
        valign="m",
        xscale=0.92,
        aa=True,
    )

    # 2. Cut (切りきず) above horizontal line at y=73..75
    img = _clear_chalk(img, (135, 57, 45, 16))
    img = gfx.draw_ttf_text(
        img,
        (134, 57, 44, 16),
        labels["cut"],
        font_key="sans-b",
        size=12,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        aa=True,
    )

    # 3. Bruise (打ち身) above horizontal line at y=102..105 (left of diagonal leg at x=210)
    img = _clear_chalk(img, (176, 85, 34, 17))
    img = gfx.draw_ttf_text(
        img,
        (171, 86, 40, 16),
        labels["bruise"],
        font_key="narrow-b",
        size=12,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        aa=True,
    )

    # 4. Stamina Gauge (体力ゲージ) above white line at y=128..130; extend white line cleanly left to x=64
    img = _clear_chalk(img, (78, 114, 50, 14))
    arr = np.array(img)
    arr[128:130, 64:79] = arr[128:130, 82:83]
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (61, 113, 66, 15),
        labels["stamina"],
        font_key="narrow-b",
        size=11,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        aa=True,
    )

    # 5. Bottom 2-line description between the two outline stars (x=48..208, y=136..165)
    img = _clear_chalk(img, (47, 136, 161, 28))
    img = gfx.draw_ttf_text(
        img,
        (46, 138, 164, 25),
        labels["desc"],
        font_key="narrow-b",
        size=12,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        spacing=-2,
        aa=True,
    )
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg04/screen/04ten_info03")

    # 1. Small title badge: 治療は迅速に! -> Quick Treatment!
    img = _clear_title_sticker(img, (48, 22, 78, 25))
    img = gfx.draw_ttf_text(
        img,
        (53, 27, 68, 16),
        labels["title"],
        font_key="narrow-b",
        size=11,
        fill=MAROON_INK,
        align="c",
        valign="m",
        xscale=0.92,
        aa=True,
    )

    # 2. Top-left clear condition: 時間内に / きちんと回復出来たらクリア！
    # Keep line 1 strictly left of the hanging pink bandage ribbon (x<116)!
    img = _clear_chalk(img, (31, 50, 84, 14))
    img = _clear_chalk(img, (31, 62, 128, 15))
    top_lines = labels["top_desc"].split("\n")
    img = gfx.draw_ttf_text(
        img,
        (32, 50, 84, 14),
        top_lines[0],
        font_key="narrow-b",
        size=12,
        fill=CHALK_WHITE,
        align="l",
        valign="m",
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (32, 63, 144, 14),
        top_lines[1],
        font_key="narrow-b",
        size=12,
        fill=CHALK_WHITE,
        align="l",
        valign="m",
        aa=True,
    )

    # 3. Pink callout text above white line: キズが見えている時に / タイミング良くタッチ！！
    # Keep strictly clear of Sariel's chalk foot (y>=123) and above the white callout line (y<=143)!
    img = _clear_chalk(img, (137, 121, 86, 22))
    img = gfx.draw_ttf_text(
        img,
        (140, 122, 84, 21),
        labels["touch_desc"],
        font_key="narrow-b",
        size=11,
        fill=CHALK_PINK,
        align="r",
        valign="b",
        spacing=-3,
        aa=True,
    )

    # 4. Bottom penalty text between the two outline stars (x=54..202, y=148..173)
    img = _clear_chalk(img, (54, 149, 148, 25))
    img = gfx.draw_ttf_text(
        img,
        (53, 149, 150, 24),
        labels["penalty_desc"],
        font_key="narrow-b",
        size=12,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        spacing=-3,
        aa=True,
    )
    return img


def _redraw_ten(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg04/screen/04ten")

    # 1. Title badge: 治療は迅速に! -> Quick Treatment!
    img = _clear_title_sticker(img, (66, 20, 102, 28))
    img = gfx.draw_ttf_text(
        img,
        (72, 25, 91, 18),
        labels["title"],
        font_key="narrow-b",
        size=15,
        fill=MAROON_INK,
        align="c",
        valign="m",
        xscale=0.95,
        aa=True,
    )

    # 2. Cut (切りきず) under pink line at y=103
    img = _clear_chalk(img, (35, 105, 48, 15))
    img = gfx.draw_ttf_text(
        img,
        (35, 105, 48, 15),
        labels["cut"],
        font_key="sans-b",
        size=12,
        fill=CHALK_WHITE,
        align="c",
        valign="m",
        aa=True,
    )

    # 3. Bruise (打ち身) under cyan line at y=121
    img = _clear_chalk(img, (148, 122, 42, 16))
    img = gfx.draw_ttf_text(
        img,
        (146, 122, 46, 16),
        labels["bruise"],
        font_key="narrow-b",
        size=12,
        fill=CHALK_CYAN,
        align="c",
        valign="m",
        aa=True,
    )
    return img


def _redraw_uif_c10() -> Image.Image:
    """Draw razor-sharp 16x16 transparent 'sec' sprite matching c10's white-on-red style."""
    # Hand-tuned 14x7 pixel bitmap for lowercase 's e c' (each 4x7 with 1px gap), centered with 1px red outline
    glyph_rows = [
        ".XX...XX...XX.",
        "X..X.X..X.X..X",
        "X....X..X.X...",
        ".XX..XXXX.X...",
        "...X.X....X...",
        "X..X.X..X.X..X",
        ".XX...XX...XX.",
    ]
    h, w = 16, 16
    fg = np.zeros((h, w), dtype=bool)
    ox, oy = 1, 5
    for r, row in enumerate(glyph_rows):
        for c, ch in enumerate(row):
            if ch == "X":
                fg[oy + r, ox + c] = True

    # 8-connected 1px bright red outline matching c10's (255, 24, 24) border
    ol = np.zeros((h, w), dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            ys, xs = np.nonzero(fg)
            py, px = ys + dy, xs + dx
            ok = (py >= 0) & (py < h) & (px >= 0) & (px < w)
            ol[py[ok], px[ok]] = True
    ol &= ~fg

    # Subtle 1px outer soft-pink glow on bottom/right only where space permits (matching original c10)
    glow = np.zeros((h, w), dtype=bool)
    for dy, dx in ((1, 0), (0, 1), (-1, 0)):
        ys, xs = np.nonzero(ol)
        py, px = ys + dy, xs + dx
        ok = (py >= 0) & (py < h) & (px >= 0) & (px < w)
        glow[py[ok], px[ok]] = True
    glow &= ~(fg | ol)

    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[glow] = (255, 139, 139, 255)
    arr[ol] = (255, 24, 24, 255)
    arr[fg] = (255, 255, 255, 255)
    return Image.fromarray(arr, "RGBA")


def build() -> int:
    texts = _load_tsv()
    bg_builders = {
        "mg04/screen/04ten_info00": _redraw_info00,
        "mg04/screen/04ten_info01": _redraw_info01,
        "mg04/screen/04ten_info02": _redraw_info02,
        "mg04/screen/04ten_info03": _redraw_info03,
        "mg04/screen/04ten": _redraw_ten,
    }
    for stem, fn in bg_builders.items():
        gfx.save_out_bg(GROUP, stem, fn(texts[stem]))

    # Sprite sheet: only cell c10 ('秒' -> 'sec') contains Japanese text
    gfx.save_out_cell(GROUP, "mg04/cell/04ten_uif", 10, _redraw_uif_c10())
    return len(bg_builders) + 1


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
