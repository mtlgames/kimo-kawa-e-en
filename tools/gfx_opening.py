"""gfx_opening.py: Graphics generator for the 7 opening attract-reel character bio sprite sheets.

Reads gfx/opening.tsv and writes gfx/out/opening/<stem>/cNN.png.
opening/cell/tx_00 uses opening/cell/tx_00.NCLR (sky-blue fill idx 2, white outline idx 14).
opening/cell/tx01_* use opening/cell/tx_01.NCLR (pink fill idx 2, white outline idx 5).
"""
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "opening"
PAL_HEADER = "opening/cell/tx_00"
PAL_BIO = "opening/cell/tx_01"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"

FILL_BLUE = (82, 164, 222, 255)
FILL_PINK = (255, 123, 180, 255)
OUTLINE_WHITE = (255, 255, 255, 255)


def _redraw_header(cell_idx: int, en: str) -> Image.Image:
    """Redraw opening/cell/tx_00 c00..c05 (Name / Race header cells)."""
    orig = gfx.load_orig_cell(GROUP, "opening/cell/tx_00", cell_idx, pal_stem=PAL_HEADER)
    w, h = orig.size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    line1, line2 = en.split("\n")
    lbl1, val1 = [s.strip() for s in line1.split(":", 1)]
    lbl2, val2 = [s.strip() for s in line2.split(":", 1)]

    # Left column: strictly inside x=1..30, y=3..35 (shared 32x40 OAMs, avoids x=31 overlap & c05 x=32 gap)
    img = gfx.draw_pixel_text(
        img,
        (1, 5, 29, 12),
        f"{lbl1}:",
        fill=FILL_BLUE,
        outline=OUTLINE_WHITE,
        align="r",
        valign="m",
    )
    img = gfx.draw_pixel_text(
        img,
        (1, 22, 29, 12),
        f"{lbl2}:",
        fill=FILL_BLUE,
        outline=OUTLINE_WHITE,
        align="r",
        valign="m",
    )

    # Right column: strictly inside x=34..w-1, y=3..37 (covered by right OAMs in all 6 cells).
    # Use valign="t" so every capitalized name/species shares the exact same cap-top & baseline
    # regardless of whether it contains descenders (g, p, y).
    rw = w - 35
    img = gfx.draw_ttf_text(
        img,
        (34, 4, rw, 16),
        val1,
        font_key="display",
        size=14,
        fill=FILL_BLUE,
        stroke=(1, OUTLINE_WHITE),
        align="l",
        valign="t",
        pad=0,
        aa=False,
        alpha_thresh=90,
    )
    img = gfx.draw_ttf_text(
        img,
        (34, 21, rw, 16),
        val2,
        font_key="display",
        size=14,
        fill=FILL_BLUE,
        stroke=(1, OUTLINE_WHITE),
        align="l",
        valign="t",
        pad=0,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_bio(stem: str, en: str) -> Image.Image:
    """Redraw opening/cell/tx01_* c00 character bio paragraph sprites using crisp 11px pixel font."""
    orig = gfx.load_orig_cell(GROUP, stem, 0, pal_stem=PAL_BIO)
    w, h = orig.size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    nlines = len(en.split("\n"))
    if h <= 48:
        gap = 2
    elif nlines == 4:
        gap = 3
    else:
        gap = 4
    img = gfx.draw_pixel_text(
        img,
        (1, 0, w - 2, h),
        en,
        fill=FILL_PINK,
        outline=OUTLINE_WHITE,
        align="l",
        valign="m",
        line_gap=gap,
    )
    return img


def build() -> int:
    rows = [ln.split("\t") for ln in TSV.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()]
    for stem, cell_s, _jp, en_raw in rows:
        cell_idx = int(cell_s)
        en = en_raw.replace("\\n", "\n")
        if stem == "opening/cell/tx_00":
            img = _redraw_header(cell_idx, en)
        else:
            img = _redraw_bio(stem, en)
        gfx.save_out_cell(GROUP, stem, cell_idx, img)
    return len(rows)


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
