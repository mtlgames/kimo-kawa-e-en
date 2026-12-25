"""gfx_mg03.py: Graphics generator for mg03 (Doris's 'Cast-Off' minigame, 6 BGs).

Reads gfx/mg03.tsv and writes gfx/out/mg03/*.png.
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "mg03"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

GRAY_BG = (172, 180, 189)
PURPLE_OUTLINE = (115, 106, 148, 255)
RED_INK = (205, 65, 74, 255)


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _draw_italic_bar_title(img: Image.Image, rect: tuple[int, int, int, int], text: str) -> Image.Image:
    """Draw thin airy italic 'Cast-Off' matching the original dark-slate bar title."""
    out = img.convert("RGBA")
    rx, ry, rw, rh = rect
    # Render on transparent layer, apply slight italic shear, then composite
    layer = Image.new("RGBA", (rw + 24, rh + 8), (0, 0, 0, 0))
    layer = gfx.draw_ttf_text(
        layer,
        (6, 2, rw + 12, rh + 4),
        text,
        font_key="hand",
        size=19,
        fill=(222, 222, 230, 255),
        align="l",
        valign="m",
        aa=True,
    )
    # Apply subtle italic slant (top shifts right)
    shear = 0.28
    sheared = layer.transform(
        layer.size,
        Image.AFFINE,
        (1, shear, -shear * (layer.height * 0.5), 0, 1, 0),
        resample=Image.BICUBIC,
    )
    bb = sheared.getbbox()
    if bb:
        sheared = sheared.crop(bb)
        arr = np.array(sheared)
        arr[arr[..., 3] < 64, 3] = 0
        sheared = Image.fromarray(arr, "RGBA")
        x = rx + 6
        y = ry + (rh - sheared.height) // 2
        out.alpha_composite(sheared, (x, y))
    return out


def _clear_slate_bar_text(
    img: Image.Image, x0: int, y0: int, x1: int, y1: int, bar_rgb: tuple[int, int, int], *, info_corner: bool = False
) -> Image.Image:
    """Replace only light-gray text pixels inside the dark-slate bar, keeping rounded corners & art intact."""
    arr = np.array(img.convert("RGBA"))
    reg = arr[y0:y1, x0:x1, :3].astype(np.int32)
    # Bar interior is ~[82..90, 106, 123]; title text is light gray-blue (b > 128, not green wallpaper)
    is_green_bg = (reg[..., 1] > 180) & (reg[..., 1] - reg[..., 2] > 5)
    is_red_art = (reg[..., 0] > 130) & (reg[..., 0] - reg[..., 2] > 25)
    is_text = (~is_green_bg) & (~is_red_art) & ((reg[..., 0] > 94) | (reg[..., 1] > 114) | (reg[..., 2] > 130))
    # Also keep exact bottom-left rounded border outline (dark pixels r<72)
    is_dark_border = (reg[..., 0] < 72) & (reg[..., 1] < 95)
    mask = is_text & (~is_dark_border)
    sub = arr[y0:y1, x0:x1]
    sub[mask] = (*bar_rgb, 255)
    arr[y0:y1, x0:x1] = sub
    if info_corner:
        # Clean the tiny stray white tail of 'キ' that crossed the bottom-left corner arc at x=22..29, y=177..185
        # Mirror the clean bottom-left arc shape: for y=177..184, pixels inside bar get bar_rgb, outside stay green
        corner_min_x = {177: 23, 178: 23, 179: 24, 180: 24, 181: 25, 182: 26, 183: 27, 184: 29}
        for cy, cx_in in corner_min_x.items():
            for cx in range(21, 31):
                r, g, b = int(arr[cy, cx, 0]), int(arr[cy, cx, 1]), int(arr[cy, cx, 2])
                if cx >= cx_in:
                    if r > 94 or b > 130:
                        arr[cy, cx] = (*bar_rgb, 255)
                elif cx == cx_in - 1:
                    if r > 120 and b > 135 and (g - b) < 15:
                        arr[cy, cx] = (*bar_rgb, 255)
                else:
                    # Outside corner: restore pale green wallpaper if polluted by white キ tail
                    if r > 120 and b > 135 and abs(g - b) < 20:
                        arr[cy, cx] = arr[cy, 20]
    return Image.fromarray(arr, "RGBA")


def _redraw_info00(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg03/screen/03cst_info00")
    arr = np.array(img)

    # 1. Clear top banner text (←十字ボタンでせつめいページ送り→) at x=35..222, y=13..30
    # Background is cyan-green roses + pale yellow stars + thin red-orange arc.
    # Text is pure white with purple-lavender outline (b >= g - 2 and r/g/b purple/white).
    def _top_text_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Orange circle arc has R > 180, G < 150, B < 100 — preserve it!
        is_arc = (r > 165) & (g < 155) & (b < 110)
        is_white = (r > 218) & (g > 218) & (b > 225)
        is_purple = (b > g - 6) & (r < 225) & (g < 210) & (~is_arc)
        # Anti-aliased halo around purple outline on cyan/green bg
        is_halo = (r > 125) & (g < 215) & (b > 145) & (g - r < 45) & (~is_arc)
        return (is_white | is_purple | is_halo) & (~is_arc)

    img = gfx.inpaint_mask(img, (35, 13, 187, 17), _top_text_mask, dilate=1, iters=120)

    # Draw crisp arrows + English top hint using Baloo 2 (unified with mg00..02)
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

    # 2. Clear both gradient pills using a clean interior column (x=83 is strictly clean vertical gradient)
    arr = np.array(img)
    # Top teal-blue pill interior: x=83..172, y=48..77 (avoids left gloss x<=80 and right dots x>=175)
    arr[48:77, 83:173] = arr[48:77, 82:83]
    # Bottom pink-coral pill interior: x=83..172, y=114..144
    arr[114:144, 83:173] = arr[114:144, 82:83]
    img = Image.fromarray(arr, "RGBA")

    # Draw 'How to Play' on top pill (cream-yellow fill, pink-rose outline matching original)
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
    # Draw 'Start' on bottom pill (cream-yellow fill, pink-rose outline matching original)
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
    # Background is pale green/cream roses & stars (G > 200, R > 155).
    # Text is pure white + teal-blue outline (R < 155, B >= R).
    def _bot_text_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_white = (r > 235) & (g > 235) & (b > 225)
        is_teal = (r < 168) & (b > r + 4)
        is_cyan_halo = (r < 180) & (g < 225) & (b > 175)
        return is_white | is_teal | is_cyan_halo

    img = gfx.inpaint_mask(img, (58, 167, 140, 21), _bot_text_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (40, 168, 176, 18),
        labels["bot_hint"],
        font_key="display-eb",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 139, 164, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg03/screen/03cst_info01")

    # 1. White speech bubble: 制限時間。 -> Time limit.
    img = gfx.clear_rect(img, (98, 34, 72, 20), mode="solid", color=(255, 255, 255))
    img = gfx.draw_ttf_text(
        img,
        (92, 33, 82, 22),
        labels["time_limit"],
        font_key="round",
        size=14,
        fill=(0, 0, 0, 255),
        align="c",
        valign="m",
        aa=True,
    )

    # 2. Small white speech bubble: 秒 -> sec
    img = gfx.clear_rect(img, (73, 63, 16, 15), mode="solid", color=(255, 255, 255))
    img = gfx.draw_ttf_text(
        img,
        (71, 63, 20, 15),
        labels["sec"],
        font_key="narrow-b",
        size=11,
        fill=(65, 148, 180, 255),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 3. 時の神 -> God of Time (overlaps top of left brown blob at x=24..34, y=91..98 — preserve brown!)
    def _purple_white_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Brown blob has R > B + 20 (around [156, 115, 106])
        is_brown = (r - b > 20) & (r < 175) & (g < 140)
        is_gray = (np.abs(r - 172) < 8) & (np.abs(g - 180) < 8) & (np.abs(b - 189) < 8)
        return (~is_brown) & (~is_gray)

    img = gfx.inpaint_mask(img, (25, 84, 38, 15), _purple_white_mask, dilate=1, iters=100)
    img = gfx.draw_ttf_text(
        img,
        (25, 82, 46, 15),
        labels["time_god"],
        font_key="narrow-b",
        size=10,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="l",
        valign="m",
        xscale=0.88,
        pad=0,
        aa=False,
        alpha_thresh=90,
    )

    # 4. 無くなるとやばい -> Don't let it run out!
    img = gfx.clear_rect(img, (133, 62, 95, 17), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (132, 62, 96, 17),
        labels["dont_run_out"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 5. Chibi Doris speech bubble: ・・・。 -> ... (also clear bottom-right '。' speck at x=155..160, y=97)
    img = gfx.clear_rect(img, (124, 87, 42, 10), mode="solid", color=(255, 255, 255))
    img = gfx.clear_rect(img, (155, 97, 6, 1), mode="solid", color=(255, 255, 255))
    img = gfx.draw_ttf_text(
        img,
        (124, 84, 42, 14),
        labels["dots"],
        font_key="sans-b",
        size=14,
        fill=(0, 0, 0, 255),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 6. どりす -> Doris
    img = gfx.clear_rect(img, (26, 134, 38, 17), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (25, 134, 40, 17),
        labels["doris"],
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 7. いろんなパーツ。/ 本体にくっつけれる -> Various parts.\nAttach to her body!
    img = gfx.clear_rect(img, (120, 111, 107, 29), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (119, 111, 108, 28),
        labels["parts_desc"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="l",
        valign="m",
        spacing=0,
        aa=False,
        alpha_thresh=90,
    )

    # 8. Dark slate bar title: キャスト・オフ -> Cast-Off
    img = _clear_slate_bar_text(img, 22, 166, 155, 185, (82, 106, 123), info_corner=True)
    img = _draw_italic_bar_title(img, (28, 166, 140, 19), labels["title"])
    return img


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg03/screen/03cst_info02")

    # 1. Header: あるべき姿にすべし！ -> Restore her true form!
    img = gfx.clear_rect(img, (82, 33, 147, 20), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (78, 32, 152, 22),
        labels["header"],
        font_key="narrow-b",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, PURPLE_OUTLINE),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 2. Bullet list: ・どりすあたま / ・どりすうで / ・どりすあし
    img = gfx.clear_rect(img, (147, 101, 71, 41), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (146, 101, 74, 40),
        labels["parts_list"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="l",
        valign="m",
        spacing=0,
        aa=False,
        alpha_thresh=90,
    )

    # 3. Dark slate bar title
    img = _clear_slate_bar_text(img, 22, 166, 155, 185, (90, 106, 123), info_corner=True)
    img = _draw_italic_bar_title(img, (28, 166, 140, 19), labels["title"])
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg03/screen/03cst_info03")

    # 1. Header: シークレットセットもあるよ！ / （でも完成させないと怒られます。）
    img = gfx.clear_rect(img, (80, 38, 148, 29), mode="solid", color=GRAY_BG)
    img = gfx.draw_ttf_text(
        img,
        (77, 37, 152, 31),
        labels["header"],
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="c",
        valign="m",
        spacing=2,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Dark slate bar title
    img = _clear_slate_bar_text(img, 22, 166, 155, 185, (82, 106, 123), info_corner=True)
    img = _draw_italic_bar_title(img, (28, 166, 140, 19), labels["title"])
    return img


def _quad_bezier(
    p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], steps: int = 16
) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _draw_red_arrow(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], head_len: float = 6.0) -> None:
    """Draw a clean hand-drawn-style red polyline arrow matching the original 03cst callouts."""
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i + 1]], fill=RED_INK, width=1)
    x0, y0 = pts[-3] if len(pts) >= 3 else pts[-2]
    x1, y1 = pts[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    for da in (2.55, -2.55):
        hx = x1 + head_len * math.cos(ang + da)
        hy = y1 + head_len * math.sin(ang + da)
        draw.line([(x1, y1), (hx, hy)], fill=RED_INK, width=1)


def _redraw_cst(labels: dict[str, str]) -> Image.Image:
    orig = gfx.load_orig_bg(GROUP, "mg03/screen/03cst")
    # Save original ☆ icon from (192, 127, 210, 143) with gray keyed out so we can stamp it cleanly!
    star_crop = orig.crop((192, 127, 210, 143)).copy()
    sarr = np.array(star_crop)
    dist = np.abs(sarr[..., :3].astype(np.int32) - np.array(GRAY_BG)).max(axis=2)
    sarr[dist <= 12, 3] = 0
    star_sprite = Image.fromarray(sarr, "RGBA")

    img = orig.copy()
    # Clear the entire text + red circles + red arrows region cleanly to flat gray (stop above brown boxes at y=144!)
    img = gfx.clear_rect(img, (34, 89, 192, 55), mode="solid", color=GRAY_BG)
    # Clear old red arrow going up-left from circle 1 (x=36..62, y=60..89)
    arr = np.array(img)
    sub_up = arr[60:90, 36:66, :3]
    is_red_up = (sub_up[..., 0].astype(int) - sub_up[..., 2].astype(int)) > 25
    arr[60:90, 36:66][is_red_up] = (*GRAY_BG, 255)
    # Clear old 3 bright-red arrows pointing down (x=70..160, y=142..160) — strictly bright red, never dark brown boxes!
    sub_dn = arr[142:160, 70:160, :3].astype(int)
    is_red_dn = (sub_dn[..., 0] > 180) & ((sub_dn[..., 0] - sub_dn[..., 1]) > 55) & ((sub_dn[..., 0] - sub_dn[..., 2]) > 55)
    arr[142:160, 70:160][is_red_dn] = (*GRAY_BG, 255)
    img = Image.fromarray(arr, "RGBA")

    # Measure exact line positions so red ovals align DEAD-ON with 'timer' (line 0) and 'parts' (line 1)!
    lines = labels["banner"].split("\n")
    font = gfx.load_font("narrow-b", 15)
    line_ys = [91, 112, 132]
    cx = 128

    def word_span(line: str, target: str) -> tuple[int, int]:
        lw = font.getlength(line)
        x_start = cx - lw / 2.0
        idx = line.index(target)
        x0 = x_start + font.getlength(line[:idx])
        x1 = x0 + font.getlength(target)
        return int(round(x0)), int(round(x1))

    tx0, tx1 = word_span(lines[0], "timer")
    px0, px1 = word_span(lines[1], "parts")

    # Draw red ovals & smooth Bezier arrows BEHIND the text (just like the original!)
    draw = ImageDraw.Draw(img)
    # Oval 1 around 'timer' on line 0
    draw.ellipse([tx0 - 5, line_ys[0] - 2, tx1 + 5, line_ys[0] + 15], outline=RED_INK, width=2)
    # Smooth curve from upper-left of oval 1 curving well to the left of chibi Doris up to the '16' timer
    _draw_red_arrow(draw, _quad_bezier((tx0 - 4, line_ys[0]), (56, 86), (42, 62)), head_len=6.0)

    # Oval 2 around 'parts' on line 1
    draw.ellipse([px0 - 5, line_ys[1] - 2, px1 + 5, line_ys[1] + 15], outline=RED_INK, width=2)
    # Three smooth downward arrows from bottom of oval 2 toward the brown parts along the bottom
    pmx = (px0 + px1) // 2
    pby = line_ys[1] + 15
    _draw_red_arrow(draw, _quad_bezier((px0 - 1, pby - 1), (95, 137), (80, 152)), head_len=6.0)
    _draw_red_arrow(draw, _quad_bezier((pmx - 1, pby), (122, 142), (112, 155)), head_len=6.0)
    _draw_red_arrow(draw, _quad_bezier((px1 + 1, pby - 1), (154, 140), (146, 153)), head_len=6.0)

    # Draw lines 0 and 1 centered at cx=128
    for i in (0, 1):
        img = gfx.draw_ttf_text(
            img,
            (34, line_ys[i] - 1, 188, 16),
            lines[i],
            font_key="narrow-b",
            size=15,
            fill=(255, 255, 255, 255),
            stroke=(1, PURPLE_OUTLINE),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )

    # Draw line 2 + snug ☆ centered together at cx=128
    lw2 = int(round(font.getlength(lines[2])))
    star_w = 15
    total_w2 = lw2 + 2 + star_w
    x2_start = cx - total_w2 // 2
    img = gfx.draw_ttf_text(
        img,
        (x2_start, line_ys[2] - 1, lw2 + 8, 16),
        lines[2],
        font_key="narrow-b",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(1, PURPLE_OUTLINE),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    img.alpha_composite(star_sprite, (x2_start + lw2 + 2, line_ys[2] - 2))

    # Bottom dark slate bar title (right of Doris's red shoe, x=111..252, y=167..190)
    img = _clear_slate_bar_text(img, 111, 167, 252, 190, (82, 106, 123))
    img = _draw_italic_bar_title(img, (124, 168, 120, 20), labels["title"])
    return img


def _redraw_cst_bg(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg03/screen/03cst_bg")
    # Clear blue 秒 inside the white speech bubble (x=49..68, y=41..60)
    arr = np.array(img)
    sub = arr[40:61, 48:70, :3]
    # Replace blue/cyan text pixels inside the white bubble with pure white (preserve brown border)
    is_blue = (sub[..., 2].astype(int) > sub[..., 0].astype(int) + 12) & (sub[..., 0] < 235)
    arr[40:61, 48:70][is_blue] = (255, 255, 255, 255)
    img = Image.fromarray(arr, "RGBA")

    img = gfx.draw_ttf_text(
        img,
        (51, 42, 18, 17),
        labels["sec"],
        font_key="narrow-b",
        size=11,
        fill=(0, 115, 189, 255),
        align="c",
        valign="m",
        xscale=0.95,
        aa=False,
        alpha_thresh=90,
    )
    return img


def build() -> int:
    texts = _load_tsv()
    builders = {
        "mg03/screen/03cst_info00": _redraw_info00,
        "mg03/screen/03cst_info01": _redraw_info01,
        "mg03/screen/03cst_info02": _redraw_info02,
        "mg03/screen/03cst_info03": _redraw_info03,
        "mg03/screen/03cst": _redraw_cst,
        "mg03/screen/03cst_bg": _redraw_cst_bg,
    }
    for stem, fn in builders.items():
        img = fn(texts[stem])
        gfx.save_out_bg(GROUP, stem, img)
    return len(builders)


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
