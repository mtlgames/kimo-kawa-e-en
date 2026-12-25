"""gfx_adv_hud.py: Pilot graphics generator for ADV top-screen day pill (7 themes) & time-of-day banners (4).

Reads gfx/adv_hud.tsv and writes gfx/out/adv_hud/*.png.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "adv_hud"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"


def _redraw_day(stem: str, en: str) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, stem)
    arr = np.array(img)
    # Sample inner pill gray-brown fill at (x=245, y=56), keeping the pill bevel border intact
    pill_rgb = tuple(int(v) for v in arr[56, 245, :3])
    # Clear 日目 cleanly inside x=208..244, y=47..65 (37x19)
    img = gfx.clear_rect(img, (208, 47, 37, 19), mode="solid", color=pill_rgb)
    # Draw white bold rounded text with slate-blue outline matching the original pill badge
    img = gfx.draw_ttf_text(
        img,
        (207, 47, 39, 19),
        en,
        font_key="display",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (115, 139, 189, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def _brown_kanji_mask(rgb: np.ndarray) -> np.ndarray:
    """Detect the brown kanji ink (R > B + 20, dark-to-mid luminance) on time00..03 banners."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return ((r - b) > 15) & (r < 200) & (g < 170) & (b < 150)


def _redraw_time(stem: str, en: str) -> Image.Image:
    orig = gfx.load_orig_bg(GROUP, stem)
    if stem.endswith("time00"):
        box = (89, 44, 39, 24)
        fill_c, stroke_c = (115, 66, 41, 255), (255, 246, 205, 255)
    elif stem.endswith("time01"):
        box = (87, 45, 41, 23)
        fill_c, stroke_c = (115, 66, 41, 255), (255, 255, 222, 255)
    elif stem.endswith("time02"):
        box = (103, 45, 25, 23)
        fill_c, stroke_c = (99, 57, 41, 255), (246, 230, 197, 255)
    else:
        box = (86, 46, 42, 22)
        fill_c, stroke_c = (99, 57, 41, 255), (238, 222, 189, 255)

    img = gfx.inpaint_mask(orig, box, _brown_kanji_mask, dilate=2, iters=120)

    # Preserve exact 1px border & alpha outside x=13..128, y=40..67
    orig_arr = np.array(orig)
    cur_arr = np.array(img)
    cur_arr[:, :, 3] = orig_arr[:, :, 3]
    cur_arr[39, :] = orig_arr[39, :]
    cur_arr[68, :] = orig_arr[68, :]
    cur_arr[:, 12] = orig_arr[:, 12]
    cur_arr[:, 129] = orig_arr[:, 129]
    img = Image.fromarray(cur_arr, "RGBA")

    img = gfx.draw_ttf_text(
        img,
        (56, 44, 71, 23),
        en,
        font_key="sans-b",
        size=13,
        fill=fill_c,
        stroke=(1, stroke_c),
        align="r",
        valign="m",
        xscale=0.92,
        aa=False,
        alpha_thresh=90,
    )
    return img


def build() -> int:
    rows = [ln.split("\t") for ln in TSV.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()]
    for stem, kind, _jp, en in rows:
        img = _redraw_day(stem, en) if kind == "day" else _redraw_time(stem, en)
        gfx.save_out_bg(GROUP, stem, img)
    return len(rows)


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
