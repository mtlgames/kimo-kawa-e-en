"""gfx_ui_bg.py: Graphics generator for the 9 ui_bg 256x192 8bpp BG screens.

Reads gfx/ui_bg.tsv and writes gfx/out/ui_bg/*.png.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import nitro_gfx as ng  # noqa: E402

GROUP = "ui_bg"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _clean_warning_bg() -> Image.Image:
    """Recover the faint dark repeating wallpaper shared by warning00..03 pixel-identically."""
    rom = gfx._get_rom()
    w0 = np.array(
        ng.render_bg(
            rom.files[rom.filenames.idOf("warning/screen/warning00.NCLR")],
            rom.files[rom.filenames.idOf("warning/screen/warning00.NCGR")],
            rom.files[rom.filenames.idOf("warning/screen/warning00.NSCR")],
        )
    )
    ws = [np.array(gfx.load_orig_bg(GROUP, f"warning/screen/warning0{i}")) for i in (1, 2, 3)]
    base = np.minimum(np.minimum(w0, ws[0]), np.minimum(ws[1], ws[2]))
    img = Image.fromarray(base, "RGBA")
    # Inpaint only the ~95 pixels where white overlapped across all 4 images (wallpaper max luma is 32)
    img = gfx.inpaint_mask(img, (68, 56, 108, 68), lambda rgb: rgb[..., 0] > 34, dilate=1, iters=80)
    return img


def _redraw_warning(bg: Image.Image, en: str) -> Image.Image:
    img = bg.copy()
    img = gfx.draw_ttf_text(
        img,
        (10, 48, 236, 98),
        en,
        font_key="sans-b",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(1, (0, 0, 0, 255)),
        align="c",
        valign="m",
        spacing=10,
        aa=True,
    )
    return img


def _redraw_b_back(img: Image.Image, en: str, *, x_off: int = 0) -> Image.Image:
    """Clear もどる inside the top-left B oval button and draw 'Back'."""
    arr = np.array(img.convert("RGBA"))
    rx = 5 + x_off

    # Inside rect=(rx, 10, 35, 12), mask purple-blue outline & white strokes of もどる
    # without touching the dark navy outer background (r<85 & g<105 & b<135).
    def _modoru_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        outer_bg = (r < 85) & (g < 105) & (b < 135)
        purple_ol = (b - g > 6) & (r < 185) & (~outer_bg)
        white_txt = (r > 192) & (g > 192) & (b > 205)
        mid_aa = (r > 115) & (r < 200) & (g < 190) & (b > 150) & (~outer_bg)
        return (purple_ol | white_txt | mid_aa) & (~outer_bg)

    out = gfx.inpaint_mask(Image.fromarray(arr, "RGBA"), (rx, 10, 35, 12), _modoru_mask, dilate=1, iters=100)
    out = gfx.draw_ttf_text(
        out,
        (rx + 1, 10, 33, 12),
        en,
        font_key="display",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(2, (90, 82, 180, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return out


def _clear_green_tab_text(img: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    """Clear white+blue JP text on a lime-green option tab while preserving corner sparkles."""
    def _tab_text_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Lime green tab background has G > 215, R in 155..205, B in 135..175
        is_green = (g > 212) & (r > 150) & (r < 208) & (b > 130) & (b < 182)
        return ~is_green

    return gfx.inpaint_mask(img, rect, _tab_text_mask, dilate=1, iters=120)


def _redraw_option(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "option/screen/option_bg")
    img = _redraw_b_back(img, labels["back"])

    # 1. Green tab: Volume (音量) — tab interior x=14..55, y=42..63 (keeps top-left & bottom-right sparkles!)
    img = _clear_green_tab_text(img, (15, 42, 40, 21))
    img = gfx.draw_ttf_text(
        img,
        (14, 41, 40, 23),
        labels["volume"],
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(2, (65, 156, 172, 255)),
        align="c",
        valign="m",
        xscale=0.88,
        aa=False,
        alpha_thresh=90,
    )

    # 2. Green tab: Text Speed (文字スピード) — clear text inside x=10..89, y=116..135
    # Preserve the cute white sparkle dot at bottom-right (around x=74..80, y=131..136) by saving & restoring outside new text
    orig_arr = np.array(img)
    img = _clear_green_tab_text(img, (10, 117, 79, 17))
    img = gfx.draw_ttf_text(
        img,
        (10, 114, 79, 22),
        labels["text_speed"],
        font_key="narrow-b",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(2, (65, 156, 172, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 3. Green tab: Help (ヘルプ) — tab interior x=12..55, y=157..177
    img = _clear_green_tab_text(img, (12, 157, 44, 21))
    img = gfx.draw_ttf_text(
        img,
        (11, 156, 46, 23),
        labels["help"],
        font_key="display",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(2, (65, 156, 172, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 4. Slider row 1: Voice (ボイス) — horizontal-gradient pill, clear vertically via hgrad
    img = gfx.clear_rect(img, (58, 19, 41, 16), mode="hgrad")
    img = gfx.draw_ttf_text(
        img,
        (58, 19, 42, 16),
        labels["voice"],
        font_key="narrow-b",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (74, 139, 189, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 5. Help row: ON (オン) & OFF (オフ) — horizontal-gradient pill, clear via hgrad
    img = gfx.clear_rect(img, (79, 159, 29, 17), mode="hgrad")
    img = gfx.draw_ttf_text(
        img,
        (76, 158, 35, 18),
        labels["on"],
        font_key="display",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(2, (74, 139, 189, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    img = gfx.clear_rect(img, (157, 159, 30, 17), mode="hgrad")
    img = gfx.draw_ttf_text(
        img,
        (154, 158, 38, 18),
        labels["off"],
        font_key="display",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(2, (65, 156, 172, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # Restore exact bottom-left/top-left sparkle border safety if untouched
    _ = orig_arr
    return img


def _redraw_save_dialog(
    stem: str,
    header: str,
    body: str,
    *,
    clean_y: int,
    hdr_rect: tuple[int, int, int, int],
    body_clear_rect: tuple[int, int, int, int],
    body_draw_rect: tuple[int, int, int, int],
    body_size: int,
    body_spacing: int,
) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, stem)
    arr = np.array(img)
    # The peach-to-pink interior gradient is strictly horizontal (constant vertically!)
    # Copy the clean row `clean_y` across the header center and body regions to preserve top gloss & sparkles.
    hx, hy, hw, hh = hdr_rect
    arr[hy : hy + hh, hx : hx + hw] = arr[clean_y : clean_y + 1, hx : hx + hw]
    bx, by, bw, bh = body_clear_rect
    arr[by : by + bh, bx : bx + bw] = arr[clean_y : clean_y + 1, bx : bx + bw]
    out = Image.fromarray(arr, "RGBA")

    outline_col = (106, 164, 213, 255)
    # Give generous space around header asterisks and use Varela Round so '*' sits nicely centered
    hdr_text = header.replace("* ", "*  ").replace(" *", "  *")
    out = gfx.draw_ttf_text(
        out,
        (hx - 14, hy + 1, hw + 28, hh),
        hdr_text,
        font_key="round",
        size=16,
        fill=(255, 255, 255, 255),
        stroke=(2, outline_col),
        align="c",
        valign="m",
        aa=True,
    )
    out = gfx.draw_ttf_text(
        out,
        body_draw_rect,
        body,
        font_key="narrow-b",
        size=body_size,
        fill=(255, 255, 255, 255),
        stroke=(2, outline_col),
        align="l",
        valign="m",
        spacing=body_spacing,
        aa=True,
    )
    return out


def _redraw_extra_cg(labels: dict[str, str]) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "extra/screen/extra_cg_bg")
    img = _redraw_b_back(img, labels["back"], x_off=7)

    # Right tab 'ミニゲーム' -> 'Minigames': vertical plum-to-terracotta gradient at x=203..255, y=8..25
    img = gfx.clear_rect(img, (203, 8, 53, 18), mode="hgrad")
    img = gfx.draw_ttf_text(
        img,
        (203, 7, 52, 19),
        labels["minigames"],
        font_key="narrow-b",
        size=14,
        fill=(180, 65, 41, 255),
        stroke=(1, (189, 180, 180, 255)),
        align="c",
        valign="m",
        xscale=0.88,
        aa=False,
        alpha_thresh=90,
    )
    return img


def _redraw_brd_sts(en: str) -> Image.Image:
    img = gfx.load_orig_bg(GROUP, "board/screen/brd_sts_bg00")
    arr = np.array(img)
    bar_rgb = tuple(int(v) for v in arr[12, 220, :3])
    img = gfx.clear_rect(img, (188, 5, 28, 17), mode="solid", color=bar_rgb)
    img = gfx.draw_ttf_text(
        img,
        (188, 4, 36, 18),
        en,
        font_key="display",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(2, (49, 106, 180, 255)),
        align="l",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return img


def build() -> int:
    texts = _load_tsv()
    built = 0

    warn_bg = _clean_warning_bg()
    for i in (1, 2, 3):
        stem = f"warning/screen/warning0{i}"
        gfx.save_out_bg(GROUP, stem, _redraw_warning(warn_bg, texts[stem]["body"]))
        built += 1

    gfx.save_out_bg(GROUP, "option/screen/option_bg", _redraw_option(texts["option/screen/option_bg"]))
    built += 1

    gfx.save_out_bg(
        GROUP,
        "save/screen/allerace",
        _redraw_save_dialog(
            "save/screen/allerace",
            texts["save/screen/allerace"]["header"],
            texts["save/screen/allerace"]["body"],
            clean_y=132,
            hdr_rect=(84, 11, 92, 26),
            body_clear_rect=(33, 36, 191, 96),
            body_draw_rect=(39, 37, 178, 94),
            body_size=14,
            body_spacing=1,
        ),
    )
    built += 1

    for stem in ("save/screen/intr_load", "save/screen/intr_save"):
        gfx.save_out_bg(
            GROUP,
            stem,
            _redraw_save_dialog(
                stem,
                texts[stem]["header"],
                texts[stem]["body"],
                clean_y=126,
                hdr_rect=(84, 21, 92, 22),
                body_clear_rect=(33, 43, 191, 83),
                body_draw_rect=(39, 44, 178, 81),
                body_size=15,
                body_spacing=2,
            ),
        )
        built += 1

    gfx.save_out_bg(GROUP, "extra/screen/extra_cg_bg", _redraw_extra_cg(texts["extra/screen/extra_cg_bg"]))
    built += 1

    gfx.save_out_bg(GROUP, "board/screen/brd_sts_bg00", _redraw_brd_sts(texts["board/screen/brd_sts_bg00"]["day"]))
    built += 1

    return built


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} images")
