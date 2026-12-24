"""gfx_credits.py: Graphics generator for all 28 Staff & Voice Cast credit screens (stf/screen/stf_00..27).

Reads gfx/credits.tsv and writes gfx/out/credits/stf__screen__stf_00..27.png.
Uses PT Sans Bold (sans-b) for role/character headings and PT Sans Regular (sans) for names/companies.
Preserves the SuperSweep logo art on stf_21 pixel-identically and keeps half-screen text zones
(right half on stf_04..10, left half on stf_11..18) within their original bounding margins.
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "credits"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

# Pure neutral grayscale levels present in stf_21.NCLR (avoids cyan tint on AA edges near logo colors)
STF21_GRAYS = np.array([0, 16, 32, 49, 65, 82, 98, 115, 139, 156, 172, 205, 255], dtype=np.int16)


def _draw_star_rgba(size: int, color: tuple[int, int, int, int]) -> Image.Image:
    """Render a crisp 4x-supersampled 5-pointed solid star of pixel height/width `size`."""
    scale = 4
    s = size * scale
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = s / 2.0, s / 2.0 + 0.04 * s
    r_out = s * 0.46
    r_in = r_out * 0.40
    pts = []
    for i in range(10):
        ang = -math.pi / 2.0 + i * math.pi / 5.0
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=color)
    out = im.resize((size, size), Image.LANCZOS)
    arr = np.array(out)
    arr[arr[..., 3] < 48, 3] = 0
    return Image.fromarray(arr, "RGBA")


def _draw_square_rgba(size: int, color: tuple[int, int, int, int]) -> Image.Image:
    """Render a crisp 1px-stroked hollow square of dimension `size x size`."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, size - 1, size - 1), outline=color, width=1)
    return im


def _draw_line(
    img: Image.Image,
    x_left: int,
    x_right: int,
    y_top: int,
    text: str,
    *,
    font_key: str,
    size: int,
    fill: tuple[int, int, int, int],
    align: str = "c",
) -> Image.Image:
    """Draw a single baseline-consistent line inside [x_left, x_right] at vertical top `y_top`.

    Handles custom vector glyphs for □ (flanking hollow squares in □SPRITE□) and ★ (in Kossy★)
    since PT Sans does not contain those Unicode symbols.
    """
    out = img.convert("RGBA")
    f = gfx.load_font(font_key, size)
    asc, desc = f.getmetrics()
    line_h = asc + desc

    has_squares = text.startswith("□") and text.endswith("□")
    has_star = text.endswith("★")
    core = text[1:-1] if has_squares else (text[:-1] if has_star else text)

    # Render core text onto a temporary layer with exact baseline at y = asc + 2
    bb = f.getbbox(core)
    tw = max(1, bb[2] - bb[0])
    pad_x = 4
    layer = Image.new("RGBA", (tw + 2 * pad_x, line_h + 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((pad_x - bb[0], 2), core, font=f, fill=fill)

    # Trim faint alpha halos (< 48) that can create stray dots on 8bpp quantization
    larr = np.array(layer)
    larr[larr[..., 3] < 48, 3] = 0
    layer = Image.fromarray(larr, "RGBA")

    # Crop horizontally tight while preserving exact vertical baseline coordinate (top = y=2)
    tbox = layer.getbbox()
    if tbox is None:
        return out
    lx0, _, lx1, _ = tbox
    core_img = layer.crop((lx0, 2, lx1, 2 + line_h))
    core_w = core_img.width

    # Cap height reference (using uppercase 'H') for aligning custom square/star glyphs cleanly
    hbb = f.getbbox("H")
    cap_top = hbb[1]
    cap_bot = hbb[3]
    cap_h = max(7, cap_bot - cap_top)

    if has_squares:
        sq_sz = cap_h
        gap = 5
        total_w = sq_sz + gap + core_w + gap + sq_sz
        x0 = x_left + {"l": 0, "c": (x_right - x_left - total_w) // 2, "r": x_right - x_left - total_w}[align]
        sq = _draw_square_rgba(sq_sz, fill)
        out.alpha_composite(sq, (x0, y_top + cap_top))
        out.alpha_composite(core_img, (x0 + sq_sz + gap, y_top))
        out.alpha_composite(sq, (x0 + sq_sz + gap + core_w + gap, y_top + cap_top))
    elif has_star:
        star_sz = cap_h + 1
        gap = 2
        total_w = core_w + gap + star_sz
        x0 = x_left + {"l": 0, "c": (x_right - x_left - total_w) // 2, "r": x_right - x_left - total_w}[align]
        star = _draw_star_rgba(star_sz, fill)
        out.alpha_composite(core_img, (x0, y_top))
        out.alpha_composite(star, (x0 + core_w + gap, y_top + cap_top - 1))
    else:
        x0 = x_left + {"l": 0, "c": (x_right - x_left - core_w) // 2, "r": x_right - x_left - core_w}[align]
        out.alpha_composite(core_img, (x0, y_top))

    return out


def _snap_stf21_grays(img: Image.Image) -> Image.Image:
    """Snap drawn white/gray text in stf_21 (outside the y=30..83 SuperSweep logo) to pure neutral grays."""
    arr = np.array(img)
    for y0, y1 in ((0, 30), (84, 192)):
        sub = arr[y0:y1, :, :3].astype(np.int16)
        lum = sub[..., 0]  # white text on black has R == G == B
        idx = np.argmin(np.abs(lum[..., None] - STF21_GRAYS[None, None, :]), axis=2)
        snapped = STF21_GRAYS[idx].astype(np.uint8)
        arr[y0:y1, :, 0] = snapped
        arr[y0:y1, :, 1] = snapped
        arr[y0:y1, :, 2] = snapped
    return Image.fromarray(arr, "RGBA")


# Per-screen layout specifications:
# Each item: (slot, font_key, size, x_left, x_right, y_top, align)
# - stf_00..24: dark theme (white text on black)
# - stf_25..27: light theme (black text on white)
# - stf_04..10: right-half zone x=114..250 (left half reserved for character art)
# - stf_11..18: left-half zone x=14..128  (right half reserved for character art)
# - stf_21:     preserves SuperSweep logo at y=30..83 untouched
LAYOUTS: dict[str, tuple[str, list[tuple[str, str, int, int, int, int, str]]]] = {
    "stf/screen/stf_00": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 76, "c"),
            ("name1", "sans", 16, 8, 248, 96, "c"),
        ],
    ),
    "stf/screen/stf_01": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 36, "c"),
            ("name1", "sans", 16, 8, 248, 59, "c"),
            ("role2", "sans-b", 12, 8, 248, 108, "c"),
            ("name2", "sans", 16, 8, 248, 132, "c"),
        ],
    ),
    "stf/screen/stf_02": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 76, "c"),
            ("name1", "sans", 16, 8, 248, 96, "c"),
        ],
    ),
    "stf/screen/stf_03": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 18, "c"),
            ("name1", "sans", 16, 8, 248, 38, "c"),
            ("role2", "sans-b", 12, 8, 248, 75, "c"),
            ("name2", "sans", 16, 8, 248, 95, "c"),
            ("role3", "sans-b", 12, 8, 248, 134, "c"),
            ("name3", "sans", 16, 8, 248, 154, "c"),
        ],
    ),
    "stf/screen/stf_04": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 52, "l"),
            ("name1", "sans", 14, 114, 250, 70, "l"),
            ("role2", "sans-b", 12, 114, 250, 102, "l"),
            ("name2", "sans", 14, 114, 250, 120, "l"),
        ],
    ),
    "stf/screen/stf_05": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 16, "l"),
            ("name1", "sans", 14, 114, 250, 33, "l"),
            ("role2", "sans-b", 12, 114, 250, 64, "l"),
            ("name2", "sans", 14, 114, 250, 81, "l"),
            ("role3", "sans-b", 12, 114, 250, 113, "l"),
            ("name3_1", "sans", 14, 114, 250, 130, "l"),
            ("name3_2", "sans", 14, 114, 250, 151, "l"),
        ],
    ),
    "stf/screen/stf_06": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 50, "l"),
            ("name1_1", "sans", 14, 114, 250, 69, "l"),
            ("name1_2", "sans", 14, 114, 250, 92, "l"),
        ],
    ),
    "stf/screen/stf_07": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 24, "l"),
            ("name1", "sans", 14, 114, 250, 42, "l"),
            ("role2", "sans-b", 12, 114, 250, 77, "l"),
            ("name2_1", "sans", 14, 114, 250, 96, "l"),
            ("name2_2", "sans", 14, 114, 250, 119, "l"),
            ("name2_3", "sans", 14, 114, 250, 142, "l"),
        ],
    ),
    "stf/screen/stf_08": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 25, "l"),
            ("name1", "sans", 14, 114, 250, 44, "l"),
            ("role2", "sans-b", 12, 114, 250, 77, "l"),
            ("name2", "sans", 14, 114, 250, 96, "l"),
            ("role3", "sans-b", 12, 114, 250, 131, "l"),
            ("name3", "sans", 14, 114, 250, 150, "l"),
        ],
    ),
    "stf/screen/stf_09": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 36, "l"),
            ("name1_1", "sans", 14, 114, 250, 56, "l"),
            ("name1_2", "sans", 14, 114, 250, 79, "l"),
            ("name1_3", "sans", 14, 114, 250, 102, "l"),
            ("name1_4", "sans", 14, 114, 250, 125, "l"),
        ],
    ),
    "stf/screen/stf_10": (
        "dark",
        [
            ("role1", "sans-b", 12, 114, 250, 14, "l"),
            ("name1_1", "sans", 14, 114, 250, 32, "l"),
            ("name1_2", "sans", 14, 114, 250, 54, "l"),
            ("name1_3", "sans", 14, 114, 250, 76, "l"),
            ("role2", "sans-b", 12, 114, 250, 111, "l"),
            ("name2_1", "sans", 14, 114, 250, 129, "l"),
            ("name2_2", "sans", 14, 114, 250, 151, "l"),
        ],
    ),
    "stf/screen/stf_11": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_12": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_13": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_14": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_15": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_16": (
        "dark",
        [
            ("role1", "sans-b", 15, 16, 128, 60, "l"),
            ("name1", "sans", 15, 16, 128, 97, "l"),
        ],
    ),
    "stf/screen/stf_17": (
        "dark",
        [
            ("role1", "sans-b", 12, 14, 128, 22, "l"),
            ("name1", "sans", 14, 14, 128, 39, "l"),
            ("role2", "sans-b", 12, 14, 128, 72, "l"),
            ("name2", "sans", 14, 14, 128, 89, "l"),
            ("role3", "sans-b", 12, 14, 128, 123, "l"),
            ("name3", "sans", 14, 14, 128, 140, "l"),
        ],
    ),
    "stf/screen/stf_18": (
        "dark",
        [
            ("role1", "sans-b", 12, 14, 128, 22, "l"),
            ("name1", "sans", 14, 14, 128, 39, "l"),
            ("role2", "sans-b", 12, 14, 128, 72, "l"),
            ("name2", "sans", 14, 14, 128, 89, "l"),
            ("role3", "sans-b", 12, 14, 128, 123, "l"),
            ("name3", "sans", 14, 14, 128, 140, "l"),
        ],
    ),
    "stf/screen/stf_19": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 34, "c"),
            ("name1", "sans", 16, 8, 248, 54, "c"),
            ("role2", "sans-b", 12, 8, 248, 85, "c"),
            ("name2_1", "sans", 16, 8, 248, 105, "c"),
            ("name2_2", "sans", 16, 8, 248, 127, "c"),
        ],
    ),
    "stf/screen/stf_20": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 16, "c"),
            ("name1_1", "sans", 15, 8, 248, 36, "c"),
            ("name1_2", "sans", 15, 8, 248, 57, "c"),
            ("role2", "sans-b", 12, 8, 248, 92, "c"),
            ("name2_1", "sans", 15, 8, 248, 111, "c"),
            ("name2_2", "sans", 15, 8, 248, 132, "c"),
            ("name2_3", "sans", 15, 8, 248, 153, "c"),
        ],
    ),
    "stf/screen/stf_21": (
        "dark_keep_logo",
        [
            ("role1", "sans-b", 12, 8, 248, 11, "c"),
            ("left1", "sans", 13, 6, 126, 94, "c"),
            ("left2", "sans", 13, 6, 126, 118, "c"),
            ("left3", "sans", 13, 6, 126, 142, "c"),
            ("right1", "sans", 13, 130, 250, 94, "c"),
            ("right2", "sans", 13, 130, 250, 118, "c"),
            ("right3", "sans", 13, 130, 250, 142, "c"),
        ],
    ),
    "stf/screen/stf_22": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 31, "c"),
            ("name1", "sans", 16, 8, 248, 51, "c"),
            ("role2", "sans-b", 12, 8, 248, 103, "c"),
            ("name2", "sans", 16, 8, 248, 123, "c"),
        ],
    ),
    "stf/screen/stf_23": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 12, "c"),
            ("company", "sans", 14, 8, 248, 32, "c"),
            ("left1", "sans", 13, 8, 126, 64, "c"),
            ("left2", "sans", 13, 8, 126, 88, "c"),
            ("left3", "sans", 13, 8, 126, 112, "c"),
            ("left4", "sans", 13, 8, 126, 136, "c"),
            ("right1", "sans", 13, 130, 248, 64, "c"),
            ("right2", "sans", 13, 130, 248, 88, "c"),
            ("right3", "sans", 13, 130, 248, 112, "c"),
        ],
    ),
    "stf/screen/stf_24": (
        "dark",
        [
            ("role1", "sans-b", 12, 8, 248, 12, "c"),
            ("company", "sans", 14, 8, 248, 31, "c"),
            ("left1", "sans", 13, 8, 126, 56, "c"),
            ("left2", "sans", 13, 8, 126, 80, "c"),
            ("left3", "sans", 13, 8, 126, 104, "c"),
            ("right1", "sans", 13, 130, 248, 56, "c"),
            ("right2", "sans", 13, 130, 248, 80, "c"),
            ("bottom", "sans", 14, 8, 248, 142, "c"),
        ],
    ),
    "stf/screen/stf_25": (
        "light",
        [
            ("role1", "sans-b", 12, 8, 248, 76, "c"),
            ("name1", "sans", 16, 8, 248, 96, "c"),
        ],
    ),
    "stf/screen/stf_26": (
        "light",
        [
            ("role1", "sans-b", 12, 8, 248, 76, "c"),
            ("name1", "sans", 16, 8, 248, 96, "c"),
        ],
    ),
    "stf/screen/stf_27": (
        "light",
        [
            ("role1", "sans-b", 12, 8, 248, 12, "c"),
            ("item1", "sans", 12, 8, 248, 35, "c"),
            ("item2", "sans", 12, 8, 248, 51, "c"),
            ("item3", "sans", 12, 8, 248, 67, "c"),
            ("item4", "sans", 12, 8, 248, 83, "c"),
            ("item5", "sans", 12, 8, 248, 99, "c"),
            ("item6", "sans", 12, 8, 248, 115, "c"),
            ("item7", "sans", 12, 8, 248, 131, "c"),
            ("item8", "sans", 12, 8, 248, 147, "c"),
            ("item9", "sans", 12, 8, 248, 163, "c"),
        ],
    ),
}


def _load_tsv() -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, slot, _jp, en = ln.split("\t")
        data.setdefault(stem, {})[slot] = en
    return data


def _render_screen(stem: str, slots: dict[str, str]) -> Image.Image:
    theme, spec = LAYOUTS[stem]
    img = gfx.load_orig_bg(GROUP, stem)
    if theme == "dark":
        img = gfx.clear_rect(img, (0, 0, 256, 192), mode="solid", color=(0, 0, 0))
        fill = (255, 255, 255, 255)
    elif theme == "dark_keep_logo":
        # Preserve SuperSweep blue logo band y=30..83 untouched
        img = gfx.clear_rect(img, (0, 0, 256, 30), mode="solid", color=(0, 0, 0))
        img = gfx.clear_rect(img, (0, 84, 256, 108), mode="solid", color=(0, 0, 0))
        fill = (255, 255, 255, 255)
    elif theme == "light":
        img = gfx.clear_rect(img, (0, 0, 256, 192), mode="solid", color=(255, 255, 255))
        fill = (0, 0, 0, 255)
    else:
        raise ValueError(f"unknown theme {theme!r}")

    for slot, font_key, size, xl, xr, yt, align in spec:
        img = _draw_line(img, xl, xr, yt, slots[slot], font_key=font_key, size=size, fill=fill, align=align)

    if theme == "dark_keep_logo":
        img = _snap_stf21_grays(img)
    return img


def build() -> int:
    table = _load_tsv()
    count = 0
    for stem in sorted(LAYOUTS):
        img = _render_screen(stem, table[stem])
        gfx.save_out_bg(GROUP, stem, img)
        count += 1
    return count


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
