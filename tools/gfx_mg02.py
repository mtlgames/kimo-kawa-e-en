"""gfx_mg02.py: Graphics generator for mg02 (Sango's 'The Worth of Money...' minigame).

Reads gfx/mg02.tsv and writes:
  - gfx/out/mg02/mg02__screen__02oka_info00..03.png, 02oka.png (5 BGs)
  - gfx/out/mg02/mg02__cell__02oka_obj/c11, c28, c30..c33.png (6 modified sprite cells)
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import nitro_gfx as ng  # noqa: E402

GROUP = "mg02"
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
    img = gfx.load_orig_bg(GROUP, "mg02/screen/02oka_info00")

    # 1. Top hint: white + purple-magenta outline over blue/aqua bunny wallpaper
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


def _redraw_gold_plaque(
    img: Image.Image,
    clean_rect: tuple[int, int, int, int],
    text_rect: tuple[int, int, int, int],
    title: str,
    *,
    size: int,
    xscale: float = 0.92,
) -> Image.Image:
    """Clean black 'お金の価値は…' ink off the ornate gold plaque (preserving yellow scrollwork) and draw English title."""
    def _black_ink_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Plaque cream/yellow/orange always has r > 205 & g > 130; black/dark-brown ink & AA has r < 200 & g < 185
        return (r < 200) & (g < 185)

    out = gfx.inpaint_mask(img, clean_rect, _black_ink_mask, dilate=1, iters=120)
    out = gfx.draw_ttf_text(
        out,
        text_rect,
        title,
        font_key="narrow-b",
        size=size,
        fill=(24, 8, 8, 255),
        stroke=(1, (246, 230, 164, 255)),
        align="c",
        valign="m",
        xscale=xscale,
        aa=True,
    )
    return out


def _redraw_info01(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg02/screen/02oka_info01")

    # 1. Ornate gold plaque ('お金の価値は…' -> 'The Worth of Money...')
    img = _redraw_gold_plaque(
        img, (44, 65, 169, 30), (42, 65, 172, 28), labels["title"], size=22, xscale=0.92
    )

    # 2. Body text below plaque (horizontally uniform vertical-gradient gold-tan card!)
    img = gfx.clear_rect(img, (34, 120, 188, 34), mode="edge_left")
    img = gfx.draw_ttf_text(
        img,
        (36, 118, 184, 38),
        labels["body"],
        font_key="round",
        size=15,
        fill=(65, 24, 24, 255),
        align="c",
        valign="m",
        spacing=4,
        aa=True,
    )
    return img


def _redraw_info02(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg02/screen/02oka_info02")

    # 1. Small top gold plaque
    img = _redraw_gold_plaque(
        img, (72, 21, 114, 20), (68, 20, 120, 20), labels["title"], size=14, xscale=0.90
    )

    # 2. Pointer labels on asphalt ('さんごの位置' & 'さんごの所持金') — dark brown + bright white outline
    def _asphalt_lbl_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Asphalt is neutral gray-green (160..195); text is dark (<130) or bright white (>215)
        return (r < 140) | (g < 140) | ((r > 212) & (g > 212) & (b > 212))

    # Stop x=104 before the brown arrow at x=105..116!
    img = gfx.inpaint_mask(img, (41, 69, 63, 14), _asphalt_lbl_mask, dilate=1, iters=90)
    # Stop y=116 above the brown ↓ arrow at y=117..129!
    img = gfx.inpaint_mask(img, (31, 102, 75, 14), _asphalt_lbl_mask, dilate=1, iters=90)

    sango_pos_2l = labels["sango_pos"].replace(" ", "\n", 1)
    img = gfx.draw_pixel_text(
        img,
        (35, 68, 66, 20),
        sango_pos_2l,
        fill=(65, 24, 24, 255),
        outline=(255, 255, 255, 255),
        align="c",
        valign="m",
        line_gap=0,
    )
    img = gfx.draw_pixel_text(
        img,
        (35, 103, 72, 12),
        labels["sango_money"],
        fill=(65, 24, 24, 255),
        outline=(255, 255, 255, 255),
        align="l",
        valign="m",
    )

    # 3. Bottom cream-yellow box interior (strictly inside orange border x=44..211, y=152..175)
    img = gfx.clear_rect(img, (46, 153, 164, 21), mode="solid", color=(246, 230, 172))
    img = gfx.draw_pixel_text(
        img,
        (46, 152, 164, 23),
        labels["box"],
        fill=(82, 32, 32, 255),
        align="c",
        valign="m",
        line_gap=2,
    )
    return img


def _redraw_info03(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg02/screen/02oka_info03")

    # 1. Small top gold plaque
    img = _redraw_gold_plaque(
        img, (72, 21, 114, 20), (68, 20, 120, 20), labels["title"], size=14, xscale=0.90
    )

    # 2. Upper-right alert ('! が出た時は / 気をつけてね。') over speckled gray asphalt
    def _alert_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Asphalt is ~160..195 gray-green; text is dark brown (<145) or red (r - g > 25)
        return (g < 155) | (b < 155) | ((r - g) > 25)

    img = gfx.inpaint_mask(img, (145, 62, 70, 25), _alert_mask, dilate=1, iters=100)

    # Draw 'When ! appears,\nwatch out!' with bold RED '!' matching original!
    img = gfx.draw_pixel_text(
        img, (139, 63, 25, 11), "When",
        fill=(65, 24, 24, 255), outline=(230, 238, 230, 255), align="l", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (167, 63, 7, 11), "!",
        fill=(222, 24, 24, 255), outline=(255, 255, 255, 255), align="c", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (176, 63, 44, 11), labels["warn_1"],
        fill=(65, 24, 24, 255), outline=(230, 238, 230, 255), align="l", valign="m",
    )
    img = gfx.draw_pixel_text(
        img, (146, 75, 68, 11), labels["warn_2"],
        fill=(65, 24, 24, 255), outline=(230, 238, 230, 255), align="c", valign="m",
    )

    # 3. Bottom cream-yellow box interior (strictly inside orange border x=44..211, y=152..175)
    img = gfx.clear_rect(img, (46, 153, 164, 21), mode="solid", color=(246, 230, 172))
    img = gfx.draw_pixel_text(
        img,
        (46, 152, 164, 23),
        labels["box"],
        fill=(82, 32, 32, 255),
        align="c",
        valign="m",
        line_gap=2,
    )
    return img


def _redraw_oka_top(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "mg02/screen/02oka")

    # 1. Top ornate gold plaque
    img = _redraw_gold_plaque(
        img, (46, 27, 168, 28), (42, 26, 174, 28), labels["title"], size=22, xscale=0.92
    )

    # 2. Gold-cream labels on dark chocolate-brown background ('回収するお金', '拾う', '落とす')
    # Background is dark brown (r<160, g<100, b<70); gold text has r>165 & g>115 & b>75!
    def _gold_text_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        return (r > 158) & (g > 105)

    img = gfx.inpaint_mask(img, (51, 73, 94, 19), _gold_text_mask, dilate=1, iters=100)
    img = gfx.inpaint_mask(img, (44, 157, 32, 18), _gold_text_mask, dilate=1, iters=90)
    img = gfx.inpaint_mask(img, (121, 157, 42, 18), _gold_text_mask, dilate=1, iters=90)

    img = gfx.draw_ttf_text(
        img,
        (34, 73, 128, 19),
        labels["heading"],
        font_key="display",
        size=15,
        fill=(238, 213, 148, 255),
        shadow=(1, 1, (74, 24, 8, 255)),
        align="c",
        valign="m",
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (30, 157, 62, 18),
        labels["pickup"],
        font_key="display",
        size=15,
        fill=(238, 213, 148, 255),
        shadow=(1, 1, (65, 24, 8, 255)),
        align="c",
        valign="m",
        aa=True,
    )
    img = gfx.draw_ttf_text(
        img,
        (114, 157, 56, 18),
        labels["drop"],
        font_key="display",
        size=15,
        fill=(238, 213, 148, 255),
        shadow=(1, 1, (65, 24, 8, 255)),
        align="c",
        valign="m",
        aa=True,
    )
    return img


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


def _make_candy_sign_patch(orig_c28: Image.Image, en_sweets: str) -> tuple[Image.Image, np.ndarray]:
    """Clean 'おかし' off the tilted 48x76 candy-shop storefront sign and draw sheared 'CANDY'.

    Returns (patch_48x76, in_board_mask) so callers paste ONLY pixels strictly inside the yellow billboard
    and never overwrite the peeking shopkeeper in c30..c32!
    """
    sign = orig_c28.crop((0, 0, 48, 76)).convert("RGBA")
    arr = np.array(sign)
    # Polygon mask strictly inside the yellow storefront billboard (x=7..47, sloping down-right!)
    H, W = arr.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    top_y = 3.0 + (xx - 7.0) * (14.0 / 40.0)
    bot_y = 42.0 + (xx - 7.0) * (31.0 / 40.0)
    in_board = (xx >= 7) & (xx <= 47) & (yy >= top_y) & (yy <= bot_y)

    # Erase ALL pink/purple/white 'おかし' ink inside billboard while preserving ONLY the decorative polka-dots
    # (white circle at ~(24, 11), orange-green circle at ~(37, 19), orange circle at ~(31, 61))
    r = arr[..., 0].astype(int)
    g = arr[..., 1].astype(int)
    b = arr[..., 2].astype(int)
    dot1 = ((xx - 24) ** 2 + (yy - 11) ** 2) <= 13
    dot2 = ((xx - 37) ** 2 + (yy - 19) ** 2) <= 32
    dot3 = ((xx - 30) ** 2 + (yy - 61) ** 2) <= 22
    is_dot = dot1 | dot2 | dot3
    # Anything inside billboard that isn't yellow bg (255,230,164) and isn't a decorative dot is 'おかし' ink/halo!
    is_letter = in_board & (~is_dot) & ((b > 170) | (g < 216) | (r < 245))
    arr[is_letter] = (255, 230, 164, 255)
    sign = Image.fromarray(arr, "RGBA")

    # Render 'CANDY' onto a clean horizontal strip, then perspective-shear downward along the storefront!
    strip = Image.new("RGBA", (42, 24), (0, 0, 0, 0))
    strip = gfx.draw_ttf_text(
        strip,
        (0, 0, 42, 24),
        en_sweets,
        font_key="display-eb",
        size=14,
        fill=(205, 90, 156, 255),
        stroke=(2, (255, 255, 255, 255)),
        align="c",
        valign="m",
        xscale=0.86,
        aa=False,
        alpha_thresh=90,
    )
    # Apply vertical shear: each column x shifts down by dy = round(x * 0.56)
    sarr = np.array(strip)
    out_arr = np.array(sign)
    x0, y0 = 7, 15
    for sx in range(sarr.shape[1]):
        dy = int(round(sx * 0.56))
        for sy in range(sarr.shape[0]):
            if sarr[sy, sx, 3] >= 128:
                dx = x0 + sx
                dy_pos = y0 + sy + dy
                if 7 <= dx < 48 and 0 <= dy_pos < H and in_board[dy_pos, dx]:
                    out_arr[dy_pos, dx] = sarr[sy, sx]
    return Image.fromarray(out_arr, "RGBA"), in_board


def _build_oka_obj(labels: dict[str, str]) -> int:
    stem = "mg02/cell/02oka_obj"
    count = 0

    # 1. c11 (139x24): progress bar — clean OAMs [4..7], draw green ovals + 'Start' & 'Goal'
    c11 = _render_cell_oams(stem, 11, [4, 5, 6, 7])
    d = ImageDraw.Draw(c11)
    d.ellipse([2, 14, 37, 23], fill=(0, 180, 8, 255))
    d.ellipse([101, 14, 136, 23], fill=(0, 180, 8, 255))
    c11 = gfx.draw_ttf_text(
        c11,
        (1, 10, 38, 13),
        labels["c11_start"],
        font_key="display-eb",
        size=12,
        fill=(255, 213, 140, 255),
        stroke=(1, (230, 115, 8, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    c11 = gfx.draw_ttf_text(
        c11,
        (100, 10, 38, 13),
        labels["c11_goal"],
        font_key="display-eb",
        size=12,
        fill=(255, 213, 140, 255),
        stroke=(1, (230, 115, 8, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 11, c11)
    count += 1

    # 2. c28, c30, c31, c32: candy shop storefront (paste ONLY in_board pixels so shopkeeper is untouched!)
    orig_c28 = gfx.load_orig_cell(GROUP, stem, 28)
    sign_patch, in_board = _make_candy_sign_patch(orig_c28, labels["c28_sweets"])
    patch_arr = np.array(sign_patch)
    for ci, x_off in [(28, 0), (30, 16), (31, 24), (32, 32)]:
        im = gfx.load_orig_cell(GROUP, stem, ci)
        im_arr = np.array(im)
        sub = im_arr[0:76, x_off : x_off + 48]
        sub[in_board] = patch_arr[in_board]
        im_arr[0:76, x_off : x_off + 48] = sub
        gfx.save_out_cell(GROUP, stem, ci, Image.fromarray(im_arr, "RGBA"))
        count += 1

    # 3. c33 (24x72): vertical speech bubble 'いらっしゃい！' -> vertical stacked 'WELCOME!'
    c33 = gfx.load_orig_cell(GROUP, stem, 33)
    c33 = gfx.clear_rect(c33, (4, 6, 14, 54), mode="solid", color=(255, 255, 255))
    chars = list(labels["c33_welcome"])
    # Stack 8 crisp uppercase letters neatly inside x=4..18, y=5..61 (7px per slot!)
    for idx, ch in enumerate(chars):
        c33 = gfx.draw_ttf_text(
            c33,
            (3, 5 + idx * 7, 16, 7),
            ch,
            font_key="sans-b",
            size=8,
            fill=(57, 49, 49, 255),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=115,
        )
    gfx.save_out_cell(GROUP, stem, 33, c33)
    count += 1

    return count


def build() -> int:
    data = _load_tsv()
    bgs = [
        ("mg02/screen/02oka_info00", _redraw_info00),
        ("mg02/screen/02oka_info01", _redraw_info01),
        ("mg02/screen/02oka_info02", _redraw_info02),
        ("mg02/screen/02oka_info03", _redraw_info03),
        ("mg02/screen/02oka", _redraw_oka_top),
    ]
    n = 0
    for stem, fn in bgs:
        gfx.save_out_bg(GROUP, stem, fn(data[stem]))
        n += 1
    n += _build_oka_obj(data["mg02/cell/02oka_obj"])
    return n


if __name__ == "__main__":
    print(f"gfx_{GROUP}: built {build()} image(s)")
