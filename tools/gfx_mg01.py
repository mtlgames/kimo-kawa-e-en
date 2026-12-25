"""gfx_mg01.py: Graphics generator for mg01 (Maron's 'Tebasaki in Peril' minigame).

Reads gfx/mg01.tsv and writes:
  - gfx/out/mg01/mg01__screen__01teb_info00..04.png, 01teb_bg_up.png (6 BGs)
  - gfx/out/mg01/mg01__cell__01teb_tx/c00..c02.png (3 sprite cells)
  - gfx/out/mg01/mg01__cell__01teb_uifnuko/c00..c01.png (2 sprite cells)
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import nitro_gfx as ng  # noqa: E402

GROUP = "mg01"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _redraw_info00(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info00")

    # 1. Top hint: white + purple-magenta outline over cyan/aqua skull wallpaper
    def _top_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        is_white = (r > 235) & (g > 235) & (b > 235)
        is_purple = (b - g > 6) & (r > 95)
        is_lavender = (r > 155) & (g < 210) & (b > 155) & (g - r < 25)
        return is_white | is_purple | is_lavender

    img = gfx.inpaint_mask(img, (34, 12, 188, 19), _top_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (16, 13, 224, 16),
        labels["dpad_hint"],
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

    # 3. Pink pill ('はじめる' -> 'Start'): cleared cleanly from right-edge column x=175 above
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

    # 4. Bottom hint ('Aボタンではじめるよ。' -> 'Press A to start!')
    def _bot_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        is_cyan = (b > r + 12) | ((g > r + 8) & (b > 125))
        is_white = (r > 235) & (g > 235) & (b > 235)
        is_blue_aa = (r < 185) & (b > 130) & (b > r + 2)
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


def _clean_red_slime_header(img: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    """Remove white title lettering inside the dripping crimson-to-orange slime banner."""
    def _white_on_red(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Pure crimson-to-orange slime has r=155..190, g=10..85, b=8..35 (red-orange!)
        # White text + pink AA has b > 45 or g > 92 or r > 195
        return (b > 42) | (g > 92) | (r > 196)

    return gfx.inpaint_mask(img, rect, _white_on_red, dilate=1, iters=140)


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info01")
    # 1. Red dripping banner title ('九死にテバサキ' -> 'Tebasaki in Peril')
    img = _clean_red_slime_header(img, (52, 23, 154, 49))
    img = gfx.draw_ttf_text(
        img,
        (52, 22, 154, 42),
        labels["title"],
        font_key="impact",
        size=24,
        fill=(255, 255, 255, 255),
        shadow=(2, 2, (98, 24, 24, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=True,
    )

    # 2. Dark doorway interior (pure horizontal-uniform vertical gradient!)
    img = gfx.clear_rect(img, (60, 104, 136, 70), mode="edge_left")
    img = gfx.draw_ttf_text(
        img,
        (58, 102, 140, 72),
        labels["body"],
        font_key="narrow-b",
        size=15,
        fill=(246, 246, 246, 255),
        shadow=(1, 1, (32, 24, 41, 255)),
        align="c",
        valign="m",
        spacing=5,
        aa=True,
    )
    return img


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info02")
    info01 = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info01")
    info03 = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info03")

    # 1. Red dripping banner ('制限時間守りきれ' -> 'Survive the Time Limit')
    img = _clean_red_slime_header(img, (54, 17, 150, 39))
    img = gfx.draw_ttf_text(
        img,
        (54, 16, 150, 36),
        labels["title"],
        font_key="impact",
        size=20,
        fill=(255, 255, 255, 255),
        shadow=(2, 2, (98, 24, 24, 255)),
        align="c",
        valign="m",
        xscale=0.88,
        aa=True,
    )

    # 2. Restore clean left wooden door (skull + doorframe!) from info01 where captions overlapped
    arr = np.array(img)
    arr1 = np.array(info01)
    arr3 = np.array(info03)
    arr[78:102, 26:55] = arr1[78:102, 26:55]
    arr[144:168, 22:55] = arr1[144:168, 22:55]
    # Restore clean right doorframe + moss behind '時の神' from info01 (door) + info03 (moss)
    arr[146:164, 200:220] = arr1[146:164, 200:220]
    arr[146:163, 170:200] = arr3[146:163, 170:200]
    img = Image.fromarray(arr, "RGBA")

    # Clean remaining white text on mossy floor ('飢えた野獣から' x=55..124, '追跡を振り切れ！' x=55..128)
    def _white_on_moss(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Moss floor is olive (r~125..155, g~125..155, b~75..105); white text + gray AA has b > 120 or (r > 175 & g > 175)
        return (b > 122) | ((r > 175) & (g > 170))

    img = gfx.inpaint_mask(img, (55, 80, 72, 21), _white_on_moss, dilate=1, iters=100)
    img = gfx.inpaint_mask(img, (55, 146, 76, 20), _white_on_moss, dilate=1, iters=100)

    # Draw upper-left & lower-left white captions inside doorway (clear of black door skull!)
    img = gfx.draw_ttf_text(
        img,
        (46, 80, 114, 20),
        labels["top_cap"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, (49, 41, 32, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    img = gfx.draw_ttf_text(
        img,
        (46, 146, 118, 20),
        labels["bot_cap"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, (49, 41, 32, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 3. '時の神' -> 'God of Time' (black with pale outline above arrow pointing to clock-worm)
    img = gfx.draw_pixel_text(
        img,
        (165, 148, 60, 14),
        labels["time_god"],
        fill=(16, 8, 16, 255),
        outline=(222, 222, 213, 255),
        align="c",
        valign="m",
    )

    # 4. Bottom pink-to-peach timer bar ('制限時間' -> 'Time Limit')
    # Pure horizontal gradient inside x=54..136, y=175..191
    img = gfx.clear_rect(img, (54, 175, 84, 17), mode="vgrad")
    img = gfx.draw_ttf_text(
        img,
        (50, 175, 92, 17),
        labels["time_bar"],
        font_key="impact",
        size=14,
        fill=(16, 8, 16, 255),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info03")
    info01 = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info01")

    # 1. Red dripping banner ('おとりを活用せよ' -> 'Use Decoys Wisely')
    img = _clean_red_slime_header(img, (54, 17, 150, 39))
    img = gfx.draw_ttf_text(
        img,
        (54, 16, 150, 36),
        labels["title"],
        font_key="impact",
        size=22,
        fill=(255, 255, 255, 255),
        shadow=(2, 2, (98, 24, 24, 255)),
        align="c",
        valign="m",
        xscale=0.92,
        aa=True,
    )

    # 2. Restore clean left wooden door from info01 where captions overlapped
    arr = np.array(img)
    arr1 = np.array(info01)
    arr[73:95, 42:55] = arr1[73:95, 42:55]
    arr[140:176, 12:55] = arr1[140:176, 12:55]
    img = Image.fromarray(arr, "RGBA")

    # Clean white text on moss ('肉の方が好き' x=55..122 — keep original ⇒ arrow at x=122..138!)
    def _white_on_moss(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        return (b > 122) | ((r > 175) & (g > 170))

    img = gfx.inpaint_mask(img, (55, 74, 67, 20), _white_on_moss, dilate=1, iters=100)
    img = gfx.inpaint_mask(img, (55, 141, 95, 36), _white_on_moss, dilate=1, iters=100)

    # Draw 'Prefers meat' right to the left of the original white ⇒ arrow!
    img = gfx.draw_ttf_text(
        img,
        (46, 75, 76, 18),
        labels["meat_cap"],
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, (49, 41, 32, 255)),
        align="r",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    # Draw 2-line bottom caption cleanly inside the doorway
    img = gfx.draw_ttf_text(
        img,
        (48, 142, 124, 34),
        labels["bot_cap"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, (49, 41, 32, 255)),
        align="c",
        valign="m",
        spacing=2,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_info04(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_info04")

    # 1. Red dripping banner ('結果こそ全て。' -> 'Results Are Everything.')
    img = _clean_red_slime_header(img, (64, 17, 130, 39))
    img = gfx.draw_ttf_text(
        img,
        (54, 16, 150, 36),
        labels["title"],
        font_key="impact",
        size=20,
        fill=(255, 255, 255, 255),
        shadow=(2, 2, (98, 24, 24, 255)),
        align="c",
        valign="m",
        xscale=0.86,
        aa=True,
    )

    # 2. Dark doorway body text (horizontally uniform dark stripes — stop BEFORE spiky white bubble at x>=135, y>=128!)
    img = gfx.clear_rect(img, (60, 84, 136, 44), mode="edge_left")
    img = gfx.clear_rect(img, (60, 128, 66, 18), mode="edge_left")
    img = gfx.draw_ttf_text(
        img,
        (56, 79, 130, 60),
        labels["body"],
        font_key="narrow-b",
        size=11,
        fill=(238, 238, 238, 255),
        align="l",
        valign="t",
        spacing=2,
        xscale=0.90,
        aa=True,
    )

    # 3. Bottom spiky white scream bubble ('ピィィ!!! ピィィィィ!!' -> 'CHEEP!!!' / 'CHEEEEEP!!')
    # Flood-fill strictly inside the white bubble from pure white pixels (y>=148), then close any
    # 1-2px AA speckle islands surrounded by interior white while preserving the brown jagged outline.
    arr = np.array(img)
    h, w = arr.shape[:2]
    r = arr[..., 0].astype(int)
    g = arr[..., 1].astype(int)
    b = arr[..., 2].astype(int)
    is_white = (r > 235) & (g > 235) & (b > 235)
    is_katakana = (r < 236) & (np.abs(r - b) <= 10) & (np.abs(r - g) <= 10)
    is_brown_border = (r - b > 24) & (r < 165) & (g < 120)
    region = np.zeros((h, w), dtype=bool)
    region[148:192, 34:214] = True
    visited = is_white & region
    passable = (is_white | is_katakana) & region
    for _ in range(100):
        nxt = visited.copy()
        nxt[1:] |= visited[:-1]
        nxt[:-1] |= visited[1:]
        nxt[:, 1:] |= visited[:, :-1]
        nxt[:, :-1] |= visited[:, 1:]
        nxt &= passable
        if np.array_equal(nxt, visited):
            break
        visited = nxt
    # Close leftover 1-2px katakana AA speckle islands surrounded by white interior (never crossing brown border!)
    for _ in range(6):
        cnt = np.zeros((h, w), dtype=np.int32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                cnt += np.roll(np.roll(visited, dy, axis=0), dx, axis=1)
        visited |= ((cnt >= 4) & region & (~is_brown_border)) | ((cnt >= 6) & region)
    wipe = visited & (~is_white)
    arr[wipe] = (255, 255, 255, 255)
    img = Image.fromarray(arr, "RGBA")

    # Draw chaotic bird-screech SFX inside the two halves of the white spiky scream bubble!
    img = gfx.draw_ttf_text(
        img,
        (46, 170, 68, 20),
        labels["sfx_l"],
        font_key="impact",
        size=16,
        fill=(0, 0, 0, 255),
        align="c",
        valign="m",
        xscale=0.88,
        aa=False,
        alpha_thresh=90,
    )
    img = gfx.draw_ttf_text(
        img,
        (120, 158, 90, 30),
        labels["sfx_r"],
        font_key="impact",
        size=21,
        fill=(0, 0, 0, 255),
        align="c",
        valign="m",
        xscale=0.86,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_bg_up(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg01/screen/01teb_bg_up")

    # 1. Top dripping solid crimson banner ('九死にテバサキ' -> 'Tebasaki in Peril')
    # Extend to x=237 to catch the last stroke of キ next to the drumstick, excluding orange drumstick pixels!
    def _banner_white_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        is_drumstick = (r > 200) & (g > 110) & (b < 110)
        is_drumstick_ol = (r < 110) & (g < 80) & (b < 80)
        is_text = (g > 76) | (b > 82) | (r > 192)
        return is_text & (~is_drumstick) & (~is_drumstick_ol)

    img = gfx.inpaint_mask(img, (18, 12, 219, 41), _banner_white_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (16, 12, 214, 38),
        labels["title"],
        font_key="impact",
        size=28,
        fill=(255, 255, 255, 255),
        shadow=(2, 2, (115, 32, 41, 255)),
        align="c",
        valign="m",
        xscale=0.95,
        aa=True,
    )

    # 2. Parchment red handwritten labels — lift ONLY red crayon pixels (r - g > 36) to preserve cork texture!
    def _red_crayon_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        return (r - g) > 36

    # 'まもれ!' (x=80..135, y=106..143 — also clears old diagonal underline below!)
    img = gfx.inpaint_mask(img, (80, 106, 56, 38), _red_crayon_mask, dilate=1, iters=100)
    # 'まてー!!' inside jagged pink burst (x=81..129, y=144..166)
    img = gfx.inpaint_mask(img, (81, 145, 48, 20), _red_crayon_mask, dilate=1, iters=100)
    # '肉の方が\n好き' (x=133..200, y=132..177 — stop before Maron's pink ribbon at x=201!)
    img = gfx.inpaint_mask(img, (133, 132, 68, 44), _red_crayon_mask, dilate=1, iters=100)
    def _red_not_pink(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        return ((r - g) > 65) & (b < 115)
    img = gfx.inpaint_mask(img, (198, 152, 16, 25), _red_not_pink, dilate=1, iters=80)

    # Draw matching bold hand-drawn marker labels (double-struck 1px for chunky red crayon weight!)
    for dx in (0, 1):
        img = gfx.draw_ttf_text(
            img,
            (80 + dx, 108, 62, 22),
            labels["protect"],
            font_key="hand",
            size=15,
            fill=(230, 49, 82, 255),
            align="c",
            valign="m",
            xscale=0.92,
            aa=False,
            alpha_thresh=90,
        )
    # Cute red crayon underline under 'Protect him!'
    d = ImageDraw.Draw(img)
    d.line([(84, 131), (134, 127)], fill=(230, 49, 82, 255), width=2)

    img = gfx.draw_ttf_text(
        img,
        (76, 145, 58, 20),
        labels["wait"],
        font_key="display",
        size=13,
        fill=(230, 49, 65, 255),
        align="c",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=95,
    )

    for dx in (0, 1):
        img = gfx.draw_ttf_text(
            img,
            (134 + dx, 129, 66, 36),
            labels["meat"],
            font_key="hand",
            size=15,
            fill=(230, 49, 65, 255),
            align="c",
            valign="m",
            spacing=-2,
            aa=False,
            alpha_thresh=90,
        )
    return img


def _draw_bubble_banner_line(
    canvas: Image.Image,
    rect: tuple[int, int, int, int],
    text: str,
    *,
    size: int,
    fill: tuple[int, int, int, int],
    inner_stroke: tuple[int, int, int, int],
    outer_stroke: tuple[int, int, int, int],
    shadow: tuple[int, int, tuple[int, int, int, int]],
    xscale: float = 1.0,
) -> Image.Image:
    """Render glossy multi-outlined bubble banner text (matches 01teb_tx c00..c02 anime arcade style)."""
    # 1. Outer drop shadow + outer halo
    out = gfx.draw_ttf_text(
        canvas, rect, text,
        font_key="display-eb", size=size,
        fill=outer_stroke, stroke=(4, outer_stroke), shadow=shadow,
        align="c", valign="m", xscale=xscale, aa=False, alpha_thresh=90,
    )
    # 2. Inner crisp rim + bright fill
    out = gfx.draw_ttf_text(
        out, rect, text,
        font_key="display-eb", size=size,
        fill=fill, stroke=(2, inner_stroke),
        align="c", valign="m", xscale=xscale, aa=False, alpha_thresh=90,
    )
    return out


def _build_teb_tx(labels: dict[str, str]) -> int:
    stem = "mg01/cell/01teb_tx"

    # c00 (256x72): 'Game Start!' — glossy pink-lavender + cyan rim + coral-peach drop shadow
    c00 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    c00 = _draw_bubble_banner_line(
        c00, (6, 8, 244, 56), labels["c00"],
        size=40,
        fill=(246, 164, 238, 255),
        inner_stroke=(255, 238, 246, 255),
        outer_stroke=(106, 164, 189, 255),
        shadow=(4, 4, (213, 131, 123, 255)),
        xscale=0.95,
    )
    gfx.save_out_cell(GROUP, stem, 0, c00)

    # c01 (256x72): 'Discipline' (top, cream-pink) + 'Success!' (bottom, rosy-pink) + maroon shadow
    c01 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    c01 = _draw_bubble_banner_line(
        c01, (16, 1, 224, 28), labels["c01_top"],
        size=22,
        fill=(255, 238, 246, 255),
        inner_stroke=(246, 180, 131, 255),
        outer_stroke=(197, 139, 106, 255),
        shadow=(3, 3, (90, 16, 16, 255)),
    )
    c01 = _draw_bubble_banner_line(
        c01, (10, 27, 236, 42), labels["c01_bot"],
        size=36,
        fill=(246, 131, 164, 255),
        inner_stroke=(255, 238, 246, 255),
        outer_stroke=(246, 180, 131, 255),
        shadow=(4, 4, (90, 16, 16, 255)),
    )
    gfx.save_out_cell(GROUP, stem, 1, c01)

    # c02 (256x72): 'Discipline' (top, cream-pink) + 'Failed!' (bottom, icy-blue) + maroon shadow
    c02 = Image.new("RGBA", (256, 72), (0, 0, 0, 0))
    c02 = _draw_bubble_banner_line(
        c02, (16, 1, 224, 28), labels["c02_top"],
        size=22,
        fill=(255, 238, 246, 255),
        inner_stroke=(246, 180, 131, 255),
        outer_stroke=(197, 139, 106, 255),
        shadow=(3, 3, (90, 16, 16, 255)),
    )
    c02 = _draw_bubble_banner_line(
        c02, (10, 27, 236, 42), labels["c02_bot"],
        size=36,
        fill=(139, 205, 246, 255),
        inner_stroke=(238, 246, 255, 255),
        outer_stroke=(0, 156, 255, 255),
        shadow=(4, 4, (90, 16, 16, 255)),
    )
    gfx.save_out_cell(GROUP, stem, 2, c02)
    return 3


def _render_cell_oams(stem: str, cell_idx: int, keep_oam_indices: list[int]) -> Image.Image:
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


def _build_uifnuko(labels: dict[str, str]) -> int:
    stem = "mg01/cell/01teb_uifnuko"
    txt = labels["chomp"]

    # c00 (96x53): clean caterpillar OAMs [4..16]; draw 'Chomp' into OAM [0..1] (0,2,32,24) & [2..3] (64,0,32,24)
    c00 = _render_cell_oams(stem, 0, list(range(4, 17)))
    for rect in [(0, 4, 32, 18), (64, 2, 32, 18)]:
        c00 = gfx.draw_ttf_text(
            c00, rect, txt,
            font_key="narrow-b", size=12,
            fill=(213, 213, 213, 255), stroke=(1, (82, 57, 90, 255)),
            align="c", valign="m", xscale=0.92, aa=False, alpha_thresh=90,
        )
    gfx.save_out_cell(GROUP, stem, 0, c00)

    # c01 (88x50): clean caterpillar OAMs [4..13]; draw 'Chomp' into OAM [0..1] (7,0,32,24) & [2..3] (56,26,32,24)
    c01 = _render_cell_oams(stem, 1, list(range(4, 14)))
    for rect in [(7, 2, 32, 18), (56, 28, 32, 18)]:
        c01 = gfx.draw_ttf_text(
            c01, rect, txt,
            font_key="narrow-b", size=12,
            fill=(213, 213, 213, 255), stroke=(1, (82, 57, 90, 255)),
            align="c", valign="m", xscale=0.92, aa=False, alpha_thresh=90,
        )
    gfx.save_out_cell(GROUP, stem, 1, c01)
    return 2


def build() -> int:
    data = _load_tsv()
    bgs = [
        ("mg01/screen/01teb_info00", _redraw_info00),
        ("mg01/screen/01teb_info01", _redraw_info01),
        ("mg01/screen/01teb_info02", _redraw_info02),
        ("mg01/screen/01teb_info03", _redraw_info03),
        ("mg01/screen/01teb_info04", _redraw_info04),
        ("mg01/screen/01teb_bg_up", _redraw_bg_up),
    ]
    n = 0
    for stem, fn in bgs:
        gfx.save_out_bg(GROUP, stem, fn(data[stem]))
        n += 1
    n += _build_teb_tx(data["mg01/cell/01teb_tx"])
    n += _build_uifnuko(data["mg01/cell/01teb_uifnuko"])
    return n


if __name__ == "__main__":
    print(f"gfx_{GROUP}: built {build()} image(s)")
