"""gfx_mg00.py: Graphics generator for mg00 (Korone's 'Dash & Catch' minigame).

Reads gfx/mg00.tsv and writes:
  - gfx/out/mg00/mg00__screen__00bal_info00..03.png, 00ball.png (5 BGs)
  - gfx/out/mg00/mg00__cell__00bal_uif/c00, c05..c10, c25.png (8 modified sprite cells)
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import nitro_gfx as ng  # noqa: E402

GROUP = "mg00"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _clean_dash_catch_banner(img: Image.Image, *, small: bool, x_off: int = 0, y_off: int = 0) -> Image.Image:
    """Remove Japanese 'ダッシュ&キャッチ' ink from the cloud+sky banner while preserving frame, cloud, and ball."""
    arr = np.array(img.convert("RGBA"))
    if small:
        # Banner on 00bal_info02 and 00bal_info03: x=62..194, y=8..48
        bx, by, bw, bh = 62, 8, 133, 40
        dash_rect = (63, 12, 60, 26)
        amp_rect = (111, 20, 20, 24)
        catch_rect = (125, 22, 62, 23)
    else:
        # Large banner on 00bal_info01 (x_off=0, y_off=0) and 00ball (x_off=-4, y_off=-49)
        bx, by, bw, bh = 42 + x_off, 52 + y_off, 182, 54
        dash_rect = (44 + x_off, 55 + y_off, 80, 32)
        amp_rect = (111 + x_off, 68 + y_off, 25, 34)
        catch_rect = (128 + x_off, 73 + y_off, 85, 30)

    out = Image.fromarray(arr, "RGBA")

    # 1. Clean magenta/yellow 'ダッシュ' on sky-gradient left side (preserve brown frame & bouncing ball)
    # First clean strictly inside the banner sky interior so inpaint doesn't bleed outside the rounded frame
    if small:
        inner_dash = (65, 14, 58, 24)
        outer_dash = (63, 11, 24, 18)
        top_y, left_x, rad = 12, 63, 7
    else:
        inner_dash = (44 + x_off, 60 + y_off, 80, 27)
        outer_dash = (40 + x_off, 54 + y_off, 36, 26)
        top_y, left_x, rad = 58 + y_off, 41 + x_off, 9

    def _dash_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_brown = (r < 195) & (g < 165) & (b < 155) & (r >= b - 8)
        is_magenta = (b > g + 4) | ((r > 195) & (b > 165) & (g < 225))
        is_yellow = (r > 228) & (g > 220) & (b < 205)
        is_orange = (r > 210) & (g > 130) & (g < 210) & (b < 140)
        return (is_magenta | is_yellow | is_orange) & (~is_brown)

    out = gfx.inpaint_mask(out, inner_dash, _dash_mask, dilate=1, iters=140)
    # Clean any overhang of 'ダ' onto the top-left corner frame, then restore crisp rounded brown frame!
    # Exclude interior banner pixels from outer_dash inpaint so brown frame cannot bleed into the sky!
    def _outer_dash_mask(rgb: np.ndarray) -> np.ndarray:
        return _dash_mask(rgb)

    if not small and y_off < 0:
        # On 00ball (top banner), restore clean sky inside the top-left banner interior using horizontal sky fill
        oarr = np.array(out)
        # Copy clean vertical sky column at x=78+x_off across x=left_x+3..74+x_off inside y=top_y+2..top_y+18
        sx = 78 + x_off
        for y in range(top_y + 2, top_y + 19):
            for x in range(left_x + 3, 74 + x_off):
                r, g, b = int(oarr[y, x, 0]), int(oarr[y, x, 1]), int(oarr[y, x, 2])
                # Replace any residual magenta/brown smudge above the ball (y < top_y + 16 or x < 48)
                if (b > g + 4) or (r < 200 and g < 175 and y < top_y + 17):
                    oarr[y, x, :3] = oarr[y, sx, :3]
        out = Image.fromarray(oarr, "RGBA")
    else:
        out = gfx.inpaint_mask(out, outer_dash, _outer_dash_mask, dilate=1, iters=120)
    d = ImageDraw.Draw(out)
    # Restore clean top-left rounded corner of banner frame in exact brown (164, 123, 123)
    d.arc([left_x, top_y, left_x + rad * 2, top_y + rad * 2], start=180, end=270, fill=(164, 123, 123, 255), width=2)
    d.line([(left_x + rad, top_y), (left_x + 36, top_y)], fill=(164, 123, 123, 255), width=2)
    d.line([(left_x, top_y + rad), (left_x, top_y + 24)], fill=(164, 123, 123, 255), width=2)

    # 2. Clean orange '&' and periwinkle 'キャッチ' (mostly over pure white cloud, left edge over sky)
    def _amp_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_brown = (r < 185) & (g < 155) & (b < 150) & (abs(r.astype(int) - g.astype(int)) < 50)
        is_orange = (r > 195) & (b < 160) & (r > b + 25)
        is_purple = (b > 150) & (b > r + 15) & (g < 205)
        is_cyan_fill = (b > 210) & (r < 195) & (g > 180) & (g < 235)
        # Also catch white core of '&' right next to orange by checking pure white inside amp_rect on sky side
        return (is_orange | is_purple | is_cyan_fill) & (~is_brown)

    out = gfx.inpaint_mask(out, amp_rect, _amp_mask, dilate=1, iters=120)

    # Inside catch_rect, the cloud background is pure white (255,255,255) except brown outline at bottom
    def _catch_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Keep brown cloud outline: r > b + 15 and r < 195 and g < 165
        is_brown = (r < 195) & (g < 165) & (b < 160) & (r >= b)
        # Everything non-white and non-brown inside catch_rect is Catch ink/outline/AA
        is_white = (r > 242) & (g > 242) & (b > 242)
        return (~is_white) & (~is_brown)

    out = gfx.inpaint_mask(out, catch_rect, _catch_mask, dilate=1, iters=140)

    # Also clean any stray white interior of '&' that sat on the lime sky left of the cloud border
    if small:
        # Check narrow strip around '&' left of cloud
        def _amp_white_sky(rgb: np.ndarray) -> np.ndarray:
            r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
            return (r > 240) & (g > 240) & (b > 230)
        out = gfx.inpaint_mask(out, (112, 23, 13, 18), _amp_white_sky, dilate=1, iters=80)
    else:
        def _amp_white_sky(rgb: np.ndarray) -> np.ndarray:
            r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
            return (r > 240) & (g > 240) & (b > 230)
        out = gfx.inpaint_mask(out, (112 + x_off, 72 + y_off, 17, 24), _amp_white_sky, dilate=1, iters=80)

    return out


def _draw_dash_catch_banner(
    img: Image.Image,
    en_dash: str,
    en_catch: str,
    *,
    small: bool,
    x_off: int = 0,
    y_off: int = 0,
) -> Image.Image:
    out = _clean_dash_catch_banner(img, small=small, x_off=x_off, y_off=y_off)
    if small:
        # Dash (left, cream fill + bright pink/magenta outline)
        out = gfx.draw_ttf_text(
            out,
            (67, 12, 54, 24),
            en_dash,
            font_key="display-eb",
            size=19,
            fill=(255, 255, 213, 255),
            stroke=(2, (230, 106, 246, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        # & (center, white fill + orange outline)
        out = gfx.draw_ttf_text(
            out,
            (113, 22, 18, 20),
            "&",
            font_key="display-eb",
            size=17,
            fill=(255, 255, 255, 255),
            stroke=(2, (238, 172, 82, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        # Catch (right cloud, pale sky-blue fill + periwinkle outline)
        out = gfx.draw_ttf_text(
            out,
            (130, 22, 58, 22),
            en_catch,
            font_key="display-eb",
            size=19,
            fill=(189, 230, 255, 255),
            stroke=(2, (115, 98, 205, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
    else:
        # Large banner on 00bal_info01 & 00ball
        out = gfx.draw_ttf_text(
            out,
            (47 + x_off, 54 + y_off, 74, 30),
            en_dash,
            font_key="display-eb",
            size=26,
            fill=(255, 255, 213, 255),
            stroke=(3, (230, 106, 246, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        out = gfx.draw_ttf_text(
            out,
            (111 + x_off, 69 + y_off, 24, 28),
            "&",
            font_key="display-eb",
            size=24,
            fill=(255, 255, 255, 255),
            stroke=(3, (238, 172, 82, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        out = gfx.draw_ttf_text(
            out,
            (133 + x_off, 71 + y_off, 78, 30),
            en_catch,
            font_key="display-eb",
            size=26,
            fill=(189, 230, 255, 255),
            stroke=(3, (115, 98, 205, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
    return out


def _redraw_info00(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info00")
    info01 = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info01")

    # 1. Restore clean top wallpaper behind '←十字ボタンでせつめいページ送り→' from info01 (stop at x=219 before info01's corner button!)
    arr = np.array(img)
    arr1 = np.array(info01)
    arr[12:30, 32:219] = arr1[12:30, 32:219]
    img = Image.fromarray(arr, "RGBA")

    # Draw top D-Pad hint in Baloo 2 (supports ← and →!) white with dusty rose outline
    img = gfx.draw_ttf_text(
        img,
        (16, 13, 224, 16),
        labels["dpad_hint"],
        font_key="display",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(2, (205, 115, 139, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Teal & Pink pills: per-row min(x=80, x=175) avoids BOTH top-left & bottom-right white sparkles!
    arr = np.array(img)
    arr[47:77, 81:175] = np.minimum(arr[47:77, 80:81], arr[47:77, 175:176])
    arr[114:144, 81:175] = np.minimum(arr[114:144, 80:81], arr[114:144, 175:176])
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (76, 50, 102, 30),
        labels["howto"],
        font_key="display-eb",
        size=18,
        fill=(255, 255, 197, 255),
        stroke=(2, (238, 123, 156, 255)),
        align="c",
        valign="m",
        xscale=0.88,
        aa=False,
        alpha_thresh=90,
    )

    # 3. Pink pill ('はじめる' -> 'Start'): already cleared cleanly from right-edge column x=175 above
    img = gfx.draw_ttf_text(
        img,
        (74, 117, 108, 30),
        labels["start"],
        font_key="display-eb",
        size=22,
        fill=(255, 255, 197, 255),
        stroke=(2, (238, 123, 156, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 4. Bottom line ('Aボタンではじめるよ。' -> 'Press A to start!')
    # Mask white text + teal/cyan outline without touching warm pink/brown paws
    def _bot_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_cyan = (b > r + 10) | ((g > r + 5) & (b > 120))
        is_white = (r > 235) & (g > 235) & (b > 235)
        is_blue_aa = (r < 190) & (b > 130) & (b > r - 5)
        return is_cyan | is_white | is_blue_aa

    img = gfx.inpaint_mask(img, (59, 167, 138, 21), _bot_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (40, 168, 176, 18),
        labels["press_a"],
        font_key="display-eb",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (41, 131, 156, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info01")
    img = _draw_dash_catch_banner(img, labels["title_l"], labels["title_r"], small=False)

    # Clear 2-line brown+white body text ('ボールを使って / コロネと遊んであげよう!!')
    def _body_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_dark = (r < 165) & (g < 130) & (b < 130)
        is_white = (r > 240) & (g > 235) & (b > 195)
        return is_dark | is_white

    img = gfx.inpaint_mask(img, (32, 117, 192, 46), _body_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (34, 116, 188, 46),
        labels["body"],
        font_key="display",
        size=16,
        fill=(82, 41, 41, 255),
        stroke=(2, (255, 255, 246, 255)),
        align="c",
        valign="m",
        spacing=2,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info02")
    info03 = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info03")

    img = _draw_dash_catch_banner(img, labels["title_l"], labels["title_r"], small=True)

    # 1. Minimap 'ちかく' (Near) and 'とおく' (Far)
    def _minimap_lbl_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_blue = (b > r + 15) & (b > g + 5)
        is_white = (r > 225) & (g > 225) & (b > 235)
        return is_blue | is_white

    img = gfx.inpaint_mask(img, (32, 65, 25, 11), _minimap_lbl_mask, dilate=1, iters=80)
    img = gfx.inpaint_mask(img, (112, 65, 23, 11), _minimap_lbl_mask, dilate=1, iters=80)
    img = gfx.draw_pixel_text(
        img, (31, 65, 26, 11), labels["near"],
        fill=(255, 255, 255, 255), outline=(74, 90, 230, 255), align="l", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (112, 65, 24, 11), labels["far"],
        fill=(255, 255, 255, 255), outline=(74, 90, 230, 255), align="r", valign="m",
    )

    # 2. 'コロネの位置' -> 'Korone's\nPosition'
    def _brown_white_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_dark = (r < 140) & (g < 115) & (b < 115)
        is_white = (r > 235) & (g > 235) & (b > 230)
        return is_dark | is_white

    img = gfx.inpaint_mask(img, (26, 79, 73, 17), _brown_white_mask, dilate=1, iters=100)
    img = gfx.draw_pixel_text(
        img, (25, 79, 75, 22), labels["korone_pos"],
        fill=(82, 41, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m", line_gap=0,
    )

    # 3. 'ボールの位置' -> 'Ball Position' (copy clean cloud+sky patch from info03 above arrow y=49..65!)
    arr = np.array(img)
    arr3 = np.array(info03)
    arr[49:65, 136:208] = arr3[49:65, 136:208]
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_pixel_text(
        img, (134, 51, 78, 13), labels["ball_pos"],
        fill=(82, 41, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )

    # 4. Yellow instruction box interior (x=106..219, y=81..126) -> solid cream-yellow
    img = gfx.clear_rect(img, (106, 81, 114, 46), mode="solid", color=(255, 255, 189))
    img = gfx.draw_pixel_text(
        img, (106, 82, 114, 21), labels["box_1"],
        fill=(230, 98, 8, 255), align="l", valign="m", line_gap=1,
    )
    img = gfx.draw_pixel_text(
        img, (106, 105, 114, 21), labels["box_2"],
        fill=(230, 98, 8, 255), align="l", valign="m", line_gap=1,
    )

    # 5. Grass button labels ('ジャンプ', '左に走る', '右へ走る')
    def _grass_lbl_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Grass is mid-green (r~110..150, g~165..195, b~125..155)
        is_dark = (r < 115) & (g < 120) & (b < 115)
        is_white = (r > 210) & (g > 210) & (b > 210)
        return is_dark | is_white

    img = gfx.inpaint_mask(img, (108, 134, 41, 13), _grass_lbl_mask, dilate=1, iters=80)
    img = gfx.inpaint_mask(img, (74, 144, 43, 13), _grass_lbl_mask, dilate=1, iters=80)
    img = gfx.inpaint_mask(img, (141, 144, 43, 13), _grass_lbl_mask, dilate=1, iters=80)

    img = gfx.draw_pixel_text(
        img, (108, 135, 40, 12), labels["lbl_jump"],
        fill=(82, 41, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (72, 144, 45, 12), labels["lbl_left"],
        fill=(82, 41, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (136, 144, 46, 12), labels["lbl_right"],
        fill=(82, 41, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )

    # 6. Tiny labels on the bottom edge of the 3 orange buttons ('ダッシュ', 'ジャンプ', 'ダッシュ')
    def _mini_btn_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Pink/magenta outline or bright white over grass/orange button
        is_pink = (r > 145) & (b > 95) & (r > g + 20)
        is_white = (r > 220) & (g > 210) & (b > 205)
        return is_pink | is_white

    img = gfx.inpaint_mask(img, (92, 165, 73, 11), _mini_btn_mask, dilate=1, iters=80)
    for bx, txt in [(91, labels["btn_dash"]), (116, labels["btn_jump"]), (140, labels["btn_dash"])]:
        img = gfx.draw_ttf_text(
            img, (bx, 164, 24, 12), txt,
            font_key="narrow-b", size=9,
            fill=(255, 255, 255, 255), stroke=(1, (172, 49, 74, 255)),
            align="c", valign="m", xscale=0.88, aa=False, alpha_thresh=100,
        )
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg00/screen/00bal_info03")
    img = _draw_dash_catch_banner(img, labels["title_l"], labels["title_r"], small=True)

    # 1. Yellow instruction box interior (x=37..127, y=61..127) -> solid cream-yellow
    img = gfx.clear_rect(img, (38, 62, 88, 64), mode="solid", color=(255, 255, 189))
    img = gfx.draw_pixel_text(
        img, (39, 63, 86, 35), labels["box_1"],
        fill=(230, 98, 8, 255), align="l", valign="t", line_gap=1,
    )
    img = gfx.draw_pixel_text(
        img, (39, 102, 86, 23), labels["box_2"],
        fill=(230, 98, 8, 255), align="l", valign="t", line_gap=1,
    )

    # 2. Red alert 'これ注意!!!' -> 'Watch out!!!' (preserve red arrow below y=102!)
    def _red_alert_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        is_red = (r > 180) & (r > g + 40)
        is_white = (r > 235) & (g > 235) & (b > 235)
        return is_red | is_white

    img = gfx.inpaint_mask(img, (171, 88, 57, 14), _red_alert_mask, dilate=1, iters=100)
    img = gfx.draw_pixel_text(
        img, (166, 89, 65, 12), labels["alert"],
        fill=(255, 0, 41, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )
    return img


def _draw_tiny_star(img: Image.Image, cx: float, cy: float, r_out: float, r_in: float, fill, outline) -> Image.Image:
    out = img.convert("RGBA")
    d = ImageDraw.Draw(out)
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    # Draw outline by offsetting star 1px in 8 directions, then draw fill
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            d.polygon([(px + dx, py + dy) for px, py in pts], fill=outline)
    d.polygon(pts, fill=fill)
    return out


def _redraw_ball_top(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg00/screen/00ball")
    img = _draw_dash_catch_banner(img, labels["title_l"], labels["title_r"], small=False, x_off=-4, y_off=-49)

    # 1. Left cloud caption ('水たまりをさけて / はしらせろぉ☆')
    # Background is pinkish-white cloud (255,238,238) + pale cyan sky (180,230,230); text+outline have b > g + 8
    def _purple_caption_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        return (b.astype(int) - g.astype(int)) > 7

    img = gfx.inpaint_mask(img, (26, 66, 88, 35), _purple_caption_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (33, 66, 90, 34),
        labels["caption"],
        font_key="display",
        size=11,
        fill=(131, 90, 222, 255),
        stroke=(2, (246, 164, 255, 255)),
        align="c",
        valign="m",
        spacing=2,
        xscale=0.88,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Center cloud caption ('追え!!' -> 'Chase it!!') — stay below arrow tip at y=110
    img = gfx.inpaint_mask(img, (105, 111, 47, 17), _purple_caption_mask, dilate=1, iters=100)
    img = gfx.draw_ttf_text(
        img,
        (98, 110, 62, 18),
        labels["chase"],
        font_key="display",
        size=14,
        fill=(131, 90, 222, 255),
        stroke=(2, (246, 164, 255, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _render_cell_oams(stem: str, cell_idx: int, keep_oam_indices: list[int]) -> Image.Image:
    """Render only the selected background OAM sub-objects of an NCER cell (exact clean art without JP overlays)."""
    rom = gfx._get_rom()
    nclr = rom.files[rom.filenames.idOf(stem + ".NCLR")]
    ncbr = rom.files[rom.filenames.idOf(stem + ".NCBR")]
    ncer = rom.files[rom.filenames.idOf(stem + ".NCER")]
    pal = ng.parse_nclr(nclr)
    g = ng.parse_ncgr(ncbr)
    c = ng.parse_ncer(ncer)
    objs = c.cells[cell_idx]
    bx, by, bw, bh = ng.cell_bbox(objs)

    pal_arr = np.zeros((256, 4), dtype=np.uint8)
    for i, (r, gr, b) in enumerate(pal[:256]):
        pal_arr[i] = (r, gr, b, 0 if i == 0 else 255)

    canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
    for oi in reversed(keep_oam_indices):
        obj = objs[oi]
        arr = ng._read_oam_pixels(g, c, obj)
        if obj.hflip:
            arr = arr[:, ::-1]
        if obj.vflip:
            arr = arr[::-1, :]
        ox, oy = obj.draw_x - bx, obj.draw_y - by
        oh, ow = arr.shape
        mask = arr != 0
        canvas[oy : oy + oh, ox : ox + ow][mask] = pal_arr[arr][mask]
    return Image.fromarray(canvas, "RGBA")


def _build_uif_cells(labels: dict[str, str]) -> int:
    stem = "mg00/cell/00bal_uif"
    count = 0

    # c00 (150x24): distance bar — clean OAMs [4..8], draw 'Near' inside x=0..40, 'Far' inside x=110..150
    c00 = _render_cell_oams(stem, 0, [4, 5, 6, 7, 8])
    c00 = gfx.draw_ttf_text(
        c00,
        (1, 11, 38, 12),
        labels["c00_near"],
        font_key="display-eb",
        size=11,
        fill=(255, 255, 255, 255),
        stroke=(1, (74, 90, 230, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    c00 = gfx.draw_ttf_text(
        c00,
        (111, 11, 38, 12),
        labels["c00_far"],
        font_key="display-eb",
        size=11,
        fill=(255, 255, 255, 255),
        stroke=(1, (74, 90, 230, 255)),
        align="r",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 0, c00)
    count += 1

    # c05..c06 (40x32): Jump button (unpressed / pressed) — clean OAM [2]
    for ci in (5, 6):
        im = _render_cell_oams(stem, ci, [2])
        im = gfx.draw_ttf_text(
            im,
            (1, 18, 38, 13),
            labels["c05_jump"],
            font_key="display-eb",
            size=12,
            fill=(255, 255, 255, 255),
            stroke=(1, (164, 24, 57, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, im)
        count += 1

    # c07..c10 (48x32): Dash button (R/L, unpressed/pressed) — clean OAM [2] centered at x=20
    for ci in (7, 8, 9, 10):
        im = _render_cell_oams(stem, ci, [2])
        im = gfx.draw_ttf_text(
            im,
            (2, 18, 36, 13),
            labels["c07_dash"],
            font_key="display-eb",
            size=12,
            fill=(255, 255, 255, 255),
            stroke=(1, (164, 24, 57, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, im)
        count += 1

    # c25 (80x16): 'いくぞー！' -> 'Here we go!' speech bubble
    c25 = gfx.load_orig_cell(GROUP, stem, 25)
    c25 = gfx.clear_rect(c25, (14, 3, 58, 10), mode="solid", color=(255, 255, 255))
    c25 = gfx.draw_pixel_text(
        c25,
        (13, 3, 60, 10),
        labels["c25_go"],
        fill=(65, 65, 65, 255),
        align="c",
        valign="m",
    )
    gfx.save_out_cell(GROUP, stem, 25, c25)
    count += 1

    return count


def build() -> int:
    data = _load_tsv()
    bgs = [
        ("mg00/screen/00bal_info00", _redraw_info00),
        ("mg00/screen/00bal_info01", _redraw_info01),
        ("mg00/screen/00bal_info02", _redraw_info02),
        ("mg00/screen/00bal_info03", _redraw_info03),
        ("mg00/screen/00ball", _redraw_ball_top),
    ]
    n = 0
    for stem, fn in bgs:
        gfx.save_out_bg(GROUP, stem, fn(data[stem]))
        n += 1
    n += _build_uif_cells(data["mg00/cell/00bal_uif"])
    return n


if __name__ == "__main__":
    print(f"gfx_{GROUP}: built {build()} image(s)")
