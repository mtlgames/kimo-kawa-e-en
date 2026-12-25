"""gfx_ui_spr.py: Graphics generator for the 14 ui_spr sprite sheets (8bpp NCBR/NCGR + NCER).

Reads gfx/ui_spr.tsv and writes modified cells to gfx/out/ui_spr/<stem>/cNN.png.
Unmodified cells (icons, frames, numbers, already-English labels) are skipped so
nitro_gfx.import_cells preserves them bit-identically.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

GROUP = "ui_spr"
TSV = ROOT / "gfx" / f"{GROUP}.tsv"


def _load_tsv() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for ln in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not ln.strip():
            continue
        stem, _cells, label, _jp, en = ln.split("\t")
        out.setdefault(stem, {})[label] = en.replace("\\n", "\n")
    return out


def _keep_alpha(orig: Image.Image, edited: Image.Image) -> Image.Image:
    """Force output alpha channel to match original sprite alpha (no opaque halos outside sprite)."""
    oa = np.array(orig.convert("RGBA"))
    ea = np.array(edited.convert("RGBA"))
    ea[..., 3] = oa[..., 3]
    ea[oa[..., 3] == 0] = (0, 0, 0, 0)
    return Image.fromarray(ea, "RGBA")


def _erode_opaque(orig: Image.Image, px: int = 2) -> np.ndarray:
    """Return boolean mask of pixels at least `px` inside the opaque sprite silhouette."""
    m = np.array(orig.convert("RGBA"))[..., 3] >= 128
    for _ in range(px):
        e = m.copy()
        e[1:] &= m[:-1]
        e[:-1] &= m[1:]
        e[:, 1:] &= m[:, :-1]
        e[:, :-1] &= m[:, 1:]
        e[0, :] = False
        e[-1, :] = False
        e[:, 0] = False
        e[:, -1] = False
        m = e
    return m


# ---------------------------------------------------------------------------
# Shared UI helpers
# ---------------------------------------------------------------------------

def _redraw_b_back_cell(orig: Image.Image, en: str) -> Image.Image:
    """Redraw 'もどる' -> 'Back' on a 40x24 or 40x32 glossy blue B-button sprite cell."""
    # Find bottom row of opaque button so 40x24 and 40x32 both align identically
    oa = np.array(orig.convert("RGBA"))
    ys = np.nonzero(oa[..., 3] >= 128)[0]
    y_top = int(ys.min()) if len(ys) else 0
    # In 40x24 / 40x32 B-button cells, 'もどる' sits at y = y_top + 11 .. y_top + 22
    rx, ry, rw, rh = 2, y_top + 10, 36, 12

    def _modoru_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Mask white text and deep indigo/purple outline while keeping light cyan-blue button shine
        purple_ol = (b - g > 6) & (r < 190)
        white_txt = (r > 205) & (g > 205) & (b > 215)
        mid_aa = (r > 110) & (r < 210) & (g < 195) & (b > 155)
        return purple_ol | white_txt | mid_aa

    # Only inpaint inside opaque interior so transparent corners stay transparent
    interior = _erode_opaque(orig, px=1)
    # Build local mask clipped to interior
    sub_int = interior[ry : ry + rh, rx : rx + rw]
    img = gfx.inpaint_mask(
        orig,
        (rx, ry, rw, rh),
        lambda rgb: _modoru_mask(rgb) & sub_int,
        dilate=1,
        iters=100,
    )
    img = _keep_alpha(orig, img)
    img = gfx.draw_ttf_text(
        img,
        (3, y_top + 10, 34, 12),
        en,
        font_key="display",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(2, (90, 90, 172, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _brown_kanji_mask(rgb: np.ndarray) -> np.ndarray:
    """Detect dark-brown time-of-day kanji strokes (午前/午後/夜/深夜) on sky banners."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return ((r - b) > 15) & (r < 200) & (g < 170) & (b < 150)


def _redraw_time_banner(orig: Image.Image, kind: str, en: str) -> Image.Image:
    """Redraw 120x32 time-of-day banner (morning/afternoon/evening/late_night)."""
    if kind == "morning":
        box = (77, 4, 41, 26)
        fill_c, stroke_c = (115, 66, 41, 255), (255, 246, 205, 255)
    elif kind == "afternoon":
        box = (75, 4, 43, 26)
        fill_c, stroke_c = (115, 66, 41, 255), (255, 255, 222, 255)
    elif kind == "evening":
        box = (90, 4, 28, 26)
        fill_c, stroke_c = (99, 57, 41, 255), (246, 230, 197, 255)
    else:  # late_night
        box = (73, 4, 45, 26)
        fill_c, stroke_c = (99, 57, 41, 255), (238, 222, 189, 255)

    def _kanji_and_halo(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        brown = ((r - b) > 12) & (r < 205) & (g < 175) & (b < 155)
        # On evening/late_night purple-blue skies, also catch the pale cream outline halo around brown kanji
        if kind in ("evening", "late_night"):
            cream = (r > 190) & (g > 165) & (b < 200) & ((r - b) > 15)
            return brown | cream
        return brown

    img = gfx.inpaint_mask(orig, box, _kanji_and_halo, dilate=2, iters=140)
    # Restore 1px outer border identically
    oa = np.array(orig.convert("RGBA"))
    ca = np.array(img.convert("RGBA"))
    ca[0, :] = oa[0, :]
    ca[-1, :] = oa[-1, :]
    ca[:, 0] = oa[:, 0]
    ca[:, -1] = oa[:, -1]
    ca[..., 3] = oa[..., 3]
    img = Image.fromarray(ca, "RGBA")

    img = gfx.draw_ttf_text(
        img,
        (49, 4, 67, 24),
        en,
        font_key="narrow-b",
        size=15,
        fill=fill_c,
        stroke=(1, stroke_c),
        align="r",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _redraw_yes_no(orig: Image.Image, en: str, *, is_yes: bool) -> Image.Image:
    """Redraw 88x32 glossy pink 'はい' -> 'Yes' or blue 'いいえ' -> 'No' button."""
    if is_yes:
        img = gfx.clear_rect(orig, (20, 6, 48, 20), mode="vgrad")
        stroke_c = (238, 106, 148, 255)
    else:
        img = gfx.clear_rect(orig, (16, 6, 56, 20), mode="vgrad")
        stroke_c = (106, 123, 238, 255)
    img = gfx.draw_ttf_text(
        img,
        (14, 5, 60, 22),
        en,
        font_key="display",
        size=19,
        fill=(255, 255, 255, 255),
        stroke=(2, stroke_c),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _redraw_qsave_thumb(orig: Image.Image, rect: tuple[int, int, int, int], en: str) -> Image.Image:
    """Clear blue+white '中断データ' inside a 56x32 pastel thumbnail region and draw 'Quick-Save\\nData'."""
    rx, ry, rw, rh = rect

    def _qsave_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Blue text outline (115, 164, 197) has B > R + 18 & R < 200; white strokes have R,G,B > 228
        blue_ol = (b - r > 16) & (r < 215)
        white_txt = (r > 228) & (g > 228) & (b > 228)
        blue_aa = (b > 175) & (r < 195) & (g < 215)
        return blue_ol | white_txt | blue_aa

    img = gfx.inpaint_mask(orig, rect, _qsave_mask, dilate=1, iters=120)
    img = gfx.draw_ttf_text(
        img,
        (rx, ry, rw, rh),
        en,
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(2, (115, 164, 197, 255)),
        align="c",
        valign="m",
        spacing=0,
        pad=0,
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


# ---------------------------------------------------------------------------
# 1. title/cell/title_push (4 cells: c01..c04)
# ---------------------------------------------------------------------------

def _build_title_push(texts: dict[str, str]) -> int:
    stem = "title/cell/title_push"
    cells = [(1, "new_game"), (2, "continue"), (3, "extras"), (4, "options")]

    def _title_btn_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Salmon-pink glossy oval always has R - B >= 30; purple outline + white ink has R - B < 26
        return (r - b) < 28

    for ci, key in cells:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        img = gfx.inpaint_mask(orig, (26, 6, 108, 24), _title_btn_mask, dilate=2, iters=140)
        img = _keep_alpha(orig, img)
        img = gfx.draw_ttf_text(
            img,
            (20, 5, 120, 26),
            texts[key],
            font_key="display",
            size=20,
            fill=(255, 255, 255, 255),
            stroke=(2, (148, 106, 205, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
    return len(cells)


# ---------------------------------------------------------------------------
# 2. title/cell/title_prt (46 cells)
# ---------------------------------------------------------------------------

def _make_title_slot_patch(orig_card: Image.Image, text: str, slot_num: int) -> np.ndarray:
    """Build exact reusable patch for Slot 1 (y=0..31), Slot 2 (y=8..31), or Slot 3 (y=9..32).

    Keeping each slot patch strictly inside its OAM overlay bounds and pasting the exact same
    array across all 14 cards ensures nitro_gfx.import_cells deduplicates them to 1 shared tile span.
    """
    arr = np.array(orig_card.convert("RGBA"))
    if slot_num == 1:
        # Slot 1 uses base o10/o11 (y=0..31); clean cream vertical gradient inside x=4..75, y=9..26
        work = Image.fromarray(arr[:32, :].copy(), "RGBA")
        work = gfx.clear_rect(work, (4, 9, 72, 18), mode="vgrad")
        work = gfx.draw_ttf_text(
            work,
            (5, 8, 70, 19),
            text,
            font_key="display",
            size=17,
            fill=(255, 246, 213, 255),
            stroke=(2, (131, 90, 90, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        return np.array(work)
    if slot_num == 2:
        # Slot 2 overlay o00..o02 covers y=8..23; o03..o04 covers x=32..79, y=24..31;
        # x=0..31, y=24..31 exposes underlying base tid=117 (which has bottom 2px of スロット1!).
        # Clearing the full x=4..75, y=9..26 identically across all 14 Slot-2 cards updates
        # tid=117 once via alloc_cache (+16 tiles total) and aligns Slot 2 with Slot 1 & 3!
        work = Image.fromarray(arr[:32, :].copy(), "RGBA")
        work = gfx.clear_rect(work, (4, 9, 72, 18), mode="vgrad")
        work = gfx.draw_ttf_text(
            work,
            (5, 8, 70, 19),
            text,
            font_key="display",
            size=17,
            fill=(255, 246, 213, 255),
            stroke=(2, (148, 90, 90, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        return np.array(work)
    # Slot 3 overlay o00..o05 covers FULL x=0..79, y=9..32
    work = Image.fromarray(arr[9:33, :].copy(), "RGBA")
    work = gfx.clear_rect(work, (4, 0, 72, 18), mode="vgrad")
    work = gfx.draw_ttf_text(
        work,
        (5, 0, 70, 18),
        text,
        font_key="display",
        size=17,
        fill=(255, 246, 213, 255),
        stroke=(2, (148, 90, 90, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return np.array(work)


def _redraw_erase_all(orig: Image.Image, en: str) -> Image.Image:
    """Redraw 112x24 yellow-striped hazard pill 'データ全消去' -> 'Erase All Data'."""
    oa = np.array(orig.convert("RGBA"))
    ca = oa.copy()
    # Reconstruct clean 45-degree diagonal yellow/gold stripes inside x=28..105, y=3..19
    # Period is 28px along (x + y): gather dominant pure stripe color per phase from clean top/bottom rows
    phase_cols: dict[int, tuple[int, int, int]] = {}
    yellow = (255, 246, 106)
    gold = (205, 148, 74)
    for ph in range(28):
        samples = []
        for y in (3, 18, 19):
            for x in range(28, 106):
                if (x + y) % 28 == ph:
                    c = tuple(int(v) for v in oa[y, x, :3])
                    if c[0] > 180 and c[2] < 130:
                        samples.append(c)
        if samples:
            # Classify as bright yellow vs gold
            bright = sum(1 for s in samples if s[0] > 230)
            phase_cols[ph] = yellow if bright * 2 >= len(samples) else gold
        else:
            phase_cols[ph] = gold
    for y in range(4, 19):
        for x in range(28, 106):
            ca[y, x, :3] = phase_cols[(x + y) % 28]
    img = Image.fromarray(ca, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (29, 3, 76, 17),
        en,
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, (57, 41, 16, 255)),
        align="c",
        valign="m",
        xscale=0.90,
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _redraw_title_qsave_pill(orig: Image.Image, en: str, *, dim: bool) -> Image.Image:
    """Redraw 80x32 dimmed (c47) or bright (c48) pink pill '中断データ' -> 'Quick-Save\\nData'."""
    # Column x=4 is clean vertical pill gradient (x=6 already hits original text!)
    img = gfx.clear_rect(orig, (5, 5, 70, 22), mode="edge_left")
    if dim:
        fill_c, stroke_c = (189, 172, 172, 255), (115, 74, 74, 255)
    else:
        fill_c, stroke_c = (255, 246, 246, 255), (213, 90, 90, 255)
    img = gfx.draw_ttf_text(
        img,
        (6, 5, 68, 22),
        en,
        font_key="narrow-b",
        size=11,
        fill=fill_c,
        stroke=(1, stroke_c),
        align="c",
        valign="m",
        spacing=-1,
        xscale=0.92,
        pad=0,
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _build_title_prt(texts: dict[str, str]) -> int:
    stem = "title/cell/title_prt"
    count = 0

    # Build the 3 reusable slot-label patches once for 100% OAM deduplication
    c01_orig = gfx.load_orig_cell(GROUP, stem, 1)
    c02_orig = gfx.load_orig_cell(GROUP, stem, 2)
    c03_orig = gfx.load_orig_cell(GROUP, stem, 3)
    p_s1 = _make_title_slot_patch(c01_orig, texts["slot1"], 1)
    p_s2 = _make_title_slot_patch(c02_orig, texts["slot2"], 2)
    p_s3 = _make_title_slot_patch(c03_orig, texts["slot3"], 3)

    # Build reusable 56x32 Quick-Save thumbnail patch (o21..o23 at x=12..67, y=11..42 on c18, c29, c40)
    c18_orig = gfx.load_orig_cell(GROUP, stem, 18)
    c18_thumb_fixed = _redraw_qsave_thumb(c18_orig, (13, 12, 54, 29), texts["qsave_thumb"])
    p_qthumb = np.array(c18_thumb_fixed)[11:43, 12:68].copy()

    slot1_cells = [1] + list(range(8, 19)) + [52, 55]
    slot2_cells = [2] + list(range(19, 30)) + [53, 56]
    slot3_cells = [3] + list(range(30, 41)) + [54, 57]

    for ci in slot1_cells:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        arr = np.array(orig)
        y0 = 0 if ci == 1 else 56
        arr[y0 : y0 + 32, :] = p_s1
        if ci == 18:
            arr[11:43, 12:68] = p_qthumb
        gfx.save_out_cell(GROUP, stem, ci, Image.fromarray(arr, "RGBA"))
        count += 1

    for ci in slot2_cells:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        arr = np.array(orig)
        y0 = 0 if ci == 2 else 56
        arr[y0 : y0 + 32, :] = p_s2
        if ci == 29:
            arr[11:43, 12:68] = p_qthumb
        gfx.save_out_cell(GROUP, stem, ci, Image.fromarray(arr, "RGBA"))
        count += 1

    for ci in slot3_cells:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        arr = np.array(orig)
        y0 = 9 if ci == 3 else 65
        arr[y0 : y0 + 24, :] = p_s3
        if ci == 40:
            arr[11:43, 12:68] = p_qthumb
        gfx.save_out_cell(GROUP, stem, ci, Image.fromarray(arr, "RGBA"))
        count += 1

    # c42: B Back
    gfx.save_out_cell(GROUP, stem, 42, _redraw_b_back_cell(gfx.load_orig_cell(GROUP, stem, 42), texts["back"]))
    count += 1
    # c43: Erase All Data
    gfx.save_out_cell(GROUP, stem, 43, _redraw_erase_all(gfx.load_orig_cell(GROUP, stem, 43), texts["erase_all"]))
    count += 1
    # c47 (dim) & c48 (bright): Quick-Save Data
    gfx.save_out_cell(GROUP, stem, 47, _redraw_title_qsave_pill(gfx.load_orig_cell(GROUP, stem, 47), texts["qsave_btn"], dim=True))
    gfx.save_out_cell(GROUP, stem, 48, _redraw_title_qsave_pill(gfx.load_orig_cell(GROUP, stem, 48), texts["qsave_btn"], dim=False))
    count += 2
    return count


# ---------------------------------------------------------------------------
# 3 & 4. save/cell/save_prt (13 cells) & save/cell/load_prt (13 cells)
# ---------------------------------------------------------------------------

def _redraw_save_header_pill(orig: Image.Image, en: str) -> Image.Image:
    """Redraw 168x32 yellow-pink header pill (stays inside c00's overlay x=8..151, y=2..25!)."""
    # The peach-to-pink interior gradient is strictly horizontal (constant across y=5..23).
    # Copy clean row y=22 across y=5..21 inside x=14..151 for a 100% seamless gradient!
    arr = np.array(orig.convert("RGBA"))
    arr[5:22, 14:151] = arr[22:23, 14:151]
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (12, 4, 138, 19),
        en,
        font_key="display",
        size=16,
        fill=(255, 255, 255, 255),
        stroke=(2, (106, 164, 213, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _make_save_card_shared_patches(c02_orig: Image.Image, texts: dict[str, str]) -> dict[str, np.ndarray]:
    """Build reusable shared patches for save/load card cells (c02..c04, c39) for clean OAM dedup."""
    # 1. '周目' -> 'Run' inside o00 (93, 33, 32, 16)
    p_run = Image.fromarray(np.array(c02_orig)[33:49, 93:125].copy(), "RGBA")
    p_run = gfx.clear_rect(p_run, (2, 1, 28, 14), mode="solid", color=(238, 222, 213))
    p_run = gfx.draw_ttf_text(
        p_run,
        (1, 1, 30, 14),
        texts["playthrough"],
        font_key="display",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, (131, 74, 74, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 2. '深夜' -> 'Late Night' inside tid=157 (64..128, 64..96) — owl banner spans x<=123, y=55..84!
    # Keep inpaint strictly inside x=79..122 (local 15..58), y=64..83 (local 0..19) so beige card never bleeds in.
    def _night_kanji_halo(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        brown = ((r - b) > 10) & (r < 205) & (g < 175) & (b < 155)
        cream = (r > 175) & (g > 155) & (b < 205) & ((r - b) > 10)
        return brown | cream

    p_night = Image.fromarray(np.array(c02_orig)[64:96, 64:128].copy(), "RGBA")
    p_night = gfx.inpaint_mask(p_night, (15, 0, 44, 20), _night_kanji_halo, dilate=2, iters=140)
    # Restore bottom banner border row (local y=20 == orig y=84) and card outside x>=59 (orig x>=123)
    n_orig = np.array(c02_orig)[64:96, 64:128]
    n_cur = np.array(p_night)
    n_cur[20:, :] = n_orig[20:, :]
    n_cur[:, 59:] = n_orig[:, 59:]
    p_night = Image.fromarray(n_cur, "RGBA")
    p_night = gfx.draw_ttf_text(
        p_night,
        (2, 0, 56, 20),
        texts["late_night"],
        font_key="narrow-b",
        size=14,
        fill=(99, 57, 41, 255),
        stroke=(1, (238, 222, 189, 255)),
        align="r",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )

    # 3. 'プレイじかん' -> 'Play Time' at x=6..61, y=89..99 (straddles y=95/96 cleanly above the time box!)
    p_ptime = Image.fromarray(np.array(c02_orig)[88:102, 0:64].copy(), "RGBA")
    p_ptime = gfx.inpaint_mask(
        p_ptime,
        (5, 1, 57, 11),
        lambda rgb: rgb[..., 0] < 215,
        dilate=1,
        iters=100,
    )
    p_ptime = gfx.draw_pixel_text(
        p_ptime,
        (7, 1, 54, 11),
        texts["play_time"],
        fill=(115, 82, 74, 255),
        align="l",
        valign="m",
    )

    return {
        "run": np.array(p_run),
        "night": np.array(p_night),
        "ptime": np.array(p_ptime),
    }


def _redraw_save_card(orig: Image.Image, slot_en: str | None, patches: dict[str, np.ndarray]) -> Image.Image:
    """Apply slot header (strictly inside x=43..90, y=1..16) + shared patches to a 136x120 save card."""
    arr = np.array(orig.convert("RGBA"))
    arr[33:49, 93:125] = patches["run"]
    arr[64:96, 64:128] = patches["night"]
    arr[88:102, 0:64] = patches["ptime"]
    img = Image.fromarray(arr, "RGBA")
    if slot_en is not None:
        # Strictly inside c03/c04's unique overlay o01/o02 (43..91, 1..17)
        img = gfx.clear_rect(img, (44, 2, 45, 14), mode="solid", color=(205, 156, 131))
        img = gfx.draw_ttf_text(
            img,
            (43, 1, 47, 15),
            slot_en,
            font_key="display",
            size=13,
            fill=(255, 255, 255, 255),
            stroke=(1, (139, 115, 98, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
    return _keep_alpha(orig, img)


def _build_save_prt(texts: dict[str, str]) -> int:
    stem = "save/cell/save_prt"
    count = 0
    gfx.save_out_cell(GROUP, stem, 0, _redraw_save_header_pill(gfx.load_orig_cell(GROUP, stem, 0), texts["qsave_q"]))
    gfx.save_out_cell(GROUP, stem, 1, _redraw_save_header_pill(gfx.load_orig_cell(GROUP, stem, 1), texts["save_q"]))
    count += 2

    c02_orig = gfx.load_orig_cell(GROUP, stem, 2)
    patches = _make_save_card_shared_patches(c02_orig, texts)
    for ci, skey in [(2, "slot1"), (3, "slot2"), (4, "slot3"), (39, None)]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_save_card(orig, texts[skey] if skey else None, patches))
        count += 1

    for ci, kind in [(5, "evening"), (6, "morning"), (7, "afternoon")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_time_banner(orig, kind, texts[kind]))
        count += 1

    gfx.save_out_cell(GROUP, stem, 10, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 10), texts["yes"], is_yes=True))
    gfx.save_out_cell(GROUP, stem, 11, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 11), texts["no"], is_yes=False))
    gfx.save_out_cell(GROUP, stem, 34, _redraw_qsave_thumb(gfx.load_orig_cell(GROUP, stem, 34), (1, 1, 54, 30), texts["qsave_thumb"]))
    gfx.save_out_cell(GROUP, stem, 38, _redraw_b_back_cell(gfx.load_orig_cell(GROUP, stem, 38), texts["back"]))
    count += 4
    return count


def _build_load_prt(texts: dict[str, str]) -> int:
    stem = "save/cell/load_prt"
    count = 0
    gfx.save_out_cell(GROUP, stem, 0, _redraw_save_header_pill(gfx.load_orig_cell(GROUP, stem, 0), texts["start_game"]))
    gfx.save_out_cell(GROUP, stem, 1, _redraw_save_header_pill(gfx.load_orig_cell(GROUP, stem, 1), texts["erase_q"]))
    count += 2

    c02_orig = gfx.load_orig_cell(GROUP, stem, 2)
    patches = _make_save_card_shared_patches(c02_orig, texts)
    for ci, skey in [(2, "slot1"), (3, "slot2"), (4, "slot3")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_save_card(orig, texts[skey], patches))
        count += 1

    for ci, kind in [(5, "evening"), (6, "morning"), (7, "afternoon")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_time_banner(orig, kind, texts[kind]))
        count += 1

    # c08: 144x32 pink-blue glossy pill 'データ消去' -> 'Erase Data'
    c08 = gfx.load_orig_cell(GROUP, stem, 8)
    img08 = gfx.clear_rect(c08, (24, 6, 96, 17), mode="vgrad")
    img08 = gfx.draw_ttf_text(
        img08,
        (20, 5, 104, 19),
        texts["erase_btn"],
        font_key="display",
        size=16,
        fill=(255, 255, 255, 255),
        stroke=(2, (255, 131, 131, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 8, _keep_alpha(c08, img08))
    count += 1

    gfx.save_out_cell(GROUP, stem, 10, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 10), texts["yes"], is_yes=True))
    gfx.save_out_cell(GROUP, stem, 11, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 11), texts["no"], is_yes=False))
    gfx.save_out_cell(GROUP, stem, 34, _redraw_qsave_thumb(gfx.load_orig_cell(GROUP, stem, 34), (1, 1, 54, 30), texts["qsave_thumb"]))
    gfx.save_out_cell(GROUP, stem, 40, _redraw_b_back_cell(gfx.load_orig_cell(GROUP, stem, 40), texts["back"]))
    count += 4
    return count


# ---------------------------------------------------------------------------
# 5. adv/cell/adv_menu (5 cells: c00..c04) & board/cell/brd_cha_01 (c69)
# ---------------------------------------------------------------------------

def _redraw_menu_tab_pill(orig: Image.Image, en: str, *, clear_top: int) -> Image.Image:
    """Redraw the 40x24 mint/aqua 'メニュー' -> 'Menu' tab (used by adv_menu c00 and brd_cha_01 c69).

    `clear_top` starts at y=6 for adv_menu c00 (no X icon) and y=8 for brd_cha_01 c69 (preserves green X icon y=0..7).
    """
    oa = np.array(orig.convert("RGBA"))
    xs = np.nonzero(oa[..., 3] >= 128)[1]
    x0 = int(xs.min()) if len(xs) else 0
    bw = int(xs.max()) - x0 + 1 if len(xs) else orig.width
    interior = _erode_opaque(orig, px=1)
    rx, ry, rw, rh = x0 + 2, clear_top, bw - 4, 22 - clear_top
    sub_int = interior[ry : ry + rh, rx : rx + rw]

    def _menu_txt_mask(rgb: np.ndarray) -> np.ndarray:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Clean mint/aqua/lime button bg has g >= 200 and (g >= r + 15 or b >= 220 with r < 200)
        is_bg = (g >= 200) & ((g >= r + 15) | ((b >= 220) & (r < 200)))
        return (~is_bg) & sub_int

    img = gfx.inpaint_mask(orig, (rx, ry, rw, rh), _menu_txt_mask, dilate=1, iters=160)
    # On brd_cha_01 c69, prevent any brown bleed downward from the green X icon's bottom outline at y=7
    if clear_top == 8:
        arr = np.array(img)
        row8 = arr[8, x0 + 10 : x0 + 30, :3].astype(int)
        # Restore warm/brown pixels at y=8 inside the aqua gloss zone to clean aqua
        bad8 = (row8[:, 0] > row8[:, 2] - 25) | (row8[:, 1] < 215)
        arr[8, x0 + 10 : x0 + 30][bad8] = (148, 246, 255, 255)
        img = Image.fromarray(arr, "RGBA")
    img = _keep_alpha(orig, img)
    img = gfx.draw_ttf_text(
        img,
        (x0 + 3, 9, bw - 6, 13),
        en,
        font_key="narrow-b",
        size=13,
        fill=(255, 255, 255, 255),
        stroke=(1, (180, 139, 106, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _build_adv_menu(texts: dict[str, str]) -> int:
    stem = "adv/cell/adv_menu"
    # c00: 48x32 (button art in 0..39 x 0..23) round mint/blue tab 'メニュー' -> 'Menu'
    c00 = gfx.load_orig_cell(GROUP, stem, 0)
    gfx.save_out_cell(GROUP, stem, 0, _redraw_menu_tab_pill(c00, texts["menu"], clear_top=6))

    # c01..c04: 56x24 purple dropdown items with crisp 11px pixel font in bottom band y=13..22
    for ci, key in [(1, "back"), (2, "next"), (3, "skip"), (4, "window")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        img = gfx.clear_rect(orig, (5, 13, 46, 9), mode="vgrad")
        img = gfx.draw_pixel_text(
            img,
            (4, 13, 48, 10),
            texts[key],
            fill=(255, 255, 255, 255),
            align="c",
            valign="m",
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
    return 5


def _build_brd_cha_01(texts: dict[str, str]) -> int:
    stem = "board/cell/brd_cha_01"
    # c69: 40x24 round mint/blue X-button Menu tab on the main board bottom screen
    c69 = gfx.load_orig_cell(GROUP, stem, 69)
    gfx.save_out_cell(GROUP, stem, 69, _redraw_menu_tab_pill(c69, texts["menu"], clear_top=8))
    return 1


# ---------------------------------------------------------------------------
# 6. board/cell/brd_sts_chr00 (11 cells: c35..c41, c78..c81)
# ---------------------------------------------------------------------------

def _build_brd_sts_chr00(texts: dict[str, str]) -> int:
    stem = "board/cell/brd_sts_chr00"
    count = 0
    names = [(36, "korone"), (37, "maron"), (38, "sango"), (39, "doris"), (40, "sariel"), (41, "aira")]
    c37_img = None

    for ci, key in names:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        # Clone guaranteed-clean pink vertical gradient column x=20 into c37..c41's unique overlay (x=32..103, y=4..23)
        arr = np.array(orig)
        arr[4:24, 32:104] = arr[4:24, 20:21]
        img = Image.fromarray(arr, "RGBA")
        img = gfx.draw_ttf_text(
            img,
            (33, 4, 70, 20),
            texts[key],
            font_key="display",
            size=18,
            fill=(255, 255, 255, 255),
            stroke=(2, (123, 115, 180, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        out_im = _keep_alpha(orig, img)
        gfx.save_out_cell(GROUP, stem, ci, out_im)
        if ci == 37:
            c37_img = out_im
        count += 1

    # c35 (72x16): cropped slice matching c37[0:16, 24:96] (replaces cropped 'まろん')
    c35_orig = gfx.load_orig_cell(GROUP, stem, 35)
    assert c37_img is not None
    c35_crop = c37_img.crop((24, 0, 96, 16))
    gfx.save_out_cell(GROUP, stem, 35, _keep_alpha(c35_orig, c35_crop))
    count += 1

    for ci, kind in [(78, "morning"), (79, "afternoon"), (80, "evening"), (81, "late_night")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_time_banner(orig, kind, texts[kind]))
        count += 1
    return count


# ---------------------------------------------------------------------------
# 7. board/cell/config (9 cells: c01..c07, c09, c10)
# ---------------------------------------------------------------------------

def _build_config(texts: dict[str, str]) -> int:
    stem = "board/cell/config"
    count = 0

    # c01..c03: 168x32 orange-pink headers (c02/c03 unique overlay is y=8..23!)
    # Peach-to-pink interior gradient is strictly horizontal across y=7..23:
    # take per-column min(y=7, y=23) across x=8..160 so NEITHER the left highlight NOR the right sparkle smears,
    # and 100% of original Japanese text ('タイトルへもどりますか？') is wiped cleanly!
    for ci, key in [(1, "ret_title_q"), (2, "qsave_q"), (3, "game_config")]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        arr = np.array(orig)
        clean_row = np.minimum(arr[7:8, 8:160], arr[23:24, 8:160])
        arr[8:23, 8:160] = clean_row
        img = Image.fromarray(arr, "RGBA")
        img = gfx.draw_ttf_text(
            img,
            (8, 8, 152, 16),
            texts[key],
            font_key="narrow-b",
            size=15,
            fill=(255, 255, 255, 255),
            stroke=(2, (106, 164, 213, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
        count += 1

    # c04..c07: 152x32 pink-blue buttons
    # c05/c06 unique overlay is x=32..119, y=8..23; c07 unique overlay is x=40..103, y=8..23!
    # Keep c07 clear strictly inside x=40..103 while centering 'Back' at x=76 (matching c04..c06).
    btn_specs = [
        (4, "qsave", (32, 8, 88, 16), (32, 8, 88, 16)),
        (5, "options", (32, 8, 88, 16), (32, 8, 88, 16)),
        (6, "to_title", (32, 8, 88, 16), (32, 8, 88, 16)),
        (7, "back", (40, 8, 64, 16), (48, 8, 56, 16)),
    ]
    for ci, key, clear_r, draw_r in btn_specs:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        img = gfx.clear_rect(orig, clear_r, mode="vgrad")
        img = gfx.draw_ttf_text(
            img,
            draw_r,
            texts[key],
            font_key="display",
            size=15,
            fill=(255, 255, 255, 255),
            stroke=(2, (255, 131, 131, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
        count += 1

    gfx.save_out_cell(GROUP, stem, 9, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 9), texts["yes"], is_yes=True))
    gfx.save_out_cell(GROUP, stem, 10, _redraw_yes_no(gfx.load_orig_cell(GROUP, stem, 10), texts["no"], is_yes=False))
    count += 2
    return count


# ---------------------------------------------------------------------------
# 8. select/cell/crs_chr (4 cells: c00..c03)
# ---------------------------------------------------------------------------

def _build_crs_chr(texts: dict[str, str]) -> int:
    stem = "select/cell/crs_chr"
    # c00: 88x16 light-blue glossy header 'コース選択' -> 'Course Select'
    c00 = gfx.load_orig_cell(GROUP, stem, 0)
    img00 = gfx.clear_rect(c00, (6, 2, 76, 12), mode="vgrad")
    img00 = gfx.draw_ttf_text(
        img00,
        (4, 1, 80, 14),
        texts["course_select"],
        font_key="narrow-b",
        size=12,
        fill=(255, 255, 255, 255),
        stroke=(1, (139, 139, 213, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 0, _keep_alpha(c00, img00))

    # c01..c03: 88x24 lavender buttons
    for ci, key, xs in [(1, "remedial", 0.94), (2, "overseas", 1.0), (3, "camp", 1.0)]:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        img = gfx.clear_rect(orig, (6, 4, 76, 16), mode="vgrad")
        img = gfx.draw_ttf_text(
            img,
            (5, 4, 78, 16),
            texts[key],
            font_key="narrow-b",
            size=12,
            fill=(255, 255, 255, 255),
            stroke=(1, (115, 98, 172, 255)),
            align="c",
            valign="m",
            xscale=xs,
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
    return 4


# ---------------------------------------------------------------------------
# 9. select/cell/eiga_chr (7 cells: c01..c07)
# ---------------------------------------------------------------------------

def _build_eiga_chr(texts: dict[str, str]) -> int:
    stem = "select/cell/eiga_chr"
    # c01: 160x24 glossy blue header 'ジャンル選択' -> 'Genre Select'
    c01 = gfx.load_orig_cell(GROUP, stem, 1)
    img01 = gfx.clear_rect(c01, (18, 4, 124, 16), mode="vgrad")
    img01 = gfx.draw_ttf_text(
        img01,
        (16, 3, 128, 18),
        texts["genre_select"],
        font_key="display",
        size=15,
        fill=(255, 255, 255, 255),
        stroke=(1, (115, 156, 205, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 1, _keep_alpha(c01, img01))

    # c02..c07: 192x32 ticket buttons
    # c03..c06 unique overlay is x=48..143, y=0..23; c07 unique overlay is x=24..167, y=0..23!
    specs = [
        (2, "comedy", (48, 4, 96, 19)),
        (3, "animal", (48, 4, 96, 19)),
        (4, "romance", (48, 4, 96, 19)),
        (5, "historical", (48, 4, 96, 19)),
        (6, "horror", (48, 4, 96, 19)),
        (7, "success", (25, 4, 142, 19)),
    ]
    for ci, key, rect in specs:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        # Copy clean left edge column (x=rect[0]-1) across rect so zero horizontal smears occur
        img = gfx.clear_rect(orig, rect, mode="edge_left")
        img = gfx.draw_ttf_text(
            img,
            rect,
            texts[key],
            font_key="display",
            size=18,
            fill=(255, 255, 255, 255),
            stroke=(2, (156, 156, 164, 255)),
            align="c",
            valign="m",
            aa=False,
            alpha_thresh=90,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
    return 7


# ---------------------------------------------------------------------------
# 10. select/cell/sentaku_chr (7 cells: c01, c18..c20, c22..c24)
# ---------------------------------------------------------------------------

def _build_sentaku_chr(texts: dict[str, str]) -> int:
    stem = "select/cell/sentaku_chr"
    # c01: 128x24 golden-yellow header 'キャラクター選択' -> 'Character Select'
    c01 = gfx.load_orig_cell(GROUP, stem, 1)
    img01 = gfx.clear_rect(c01, (14, 4, 100, 16), mode="vgrad")
    img01 = gfx.draw_ttf_text(
        img01,
        (12, 3, 104, 18),
        texts["char_select"],
        font_key="narrow-b",
        size=14,
        fill=(255, 255, 255, 255),
        stroke=(2, (131, 197, 197, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    gfx.save_out_cell(GROUP, stem, 1, _keep_alpha(c01, img01))

    # Speech-bubble name tags (40x24 / 40x25)
    # c18..c20: down-right tail, text strictly in x=3..36, y=2..14 (inside c19/c20 overlay y=0..15!)
    # c22..c24: up-left tail, text strictly in x=3..36, y=9..21 (inside c23/c24 overlay y=9..24!)
    mint = (189, 246, 238)
    coral = (246, 148, 139, 255)
    bubble_specs = [
        (18, "korone", (3, 2, 34, 13), -1),
        (19, "maron", (3, 2, 34, 13), 0),
        (20, "sango", (3, 2, 34, 13), 0),
        (22, "aira", (3, 9, 34, 12), 0),
        (23, "sariel", (3, 9, 34, 12), 0),
        (24, "doris", (3, 9, 34, 12), 0),
    ]
    for ci, key, rect, tr in bubble_specs:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        img = gfx.clear_rect(orig, rect, mode="solid", color=mint)
        img = gfx.draw_pixel_text(
            img,
            rect,
            texts[key],
            fill=(255, 255, 255, 255),
            outline=coral,
            align="c",
            valign="m",
            tracking=tr,
        )
        gfx.save_out_cell(GROUP, stem, ci, _keep_alpha(orig, img))
    return 7


# ---------------------------------------------------------------------------
# 11, 12, 13. extra/cell/extra_cg_pt, extra_minia_pt, extra_minib_pt
# ---------------------------------------------------------------------------

def _redraw_extra_active_tab(orig: Image.Image, en: str) -> Image.Image:
    """Redraw 112x32 active Extras tab (gold end caps x=0..15 & 95..111, pink center x=16..94)."""
    # Column x=16 is guaranteed clean pink vertical gradient across all 3 active tabs!
    arr = np.array(orig.convert("RGBA"))
    arr[5:27, 17:95] = arr[5:27, 16:17]
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (18, 5, 76, 22),
        en,
        font_key="narrow-b",
        size=17,
        fill=(238, 106, 82, 255),
        stroke=(2, (246, 230, 230, 255)),
        align="c",
        valign="m",
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _redraw_extra_inactive_tab(
    orig: Image.Image,
    en: str,
    *,
    clean_x: int,
    fill_x0: int,
    fill_x1: int,
) -> Image.Image:
    """Redraw 72x32 or 80x32 inactive Extras tab by cloning clean vertical gradient column `clean_x`."""
    arr = np.array(orig.convert("RGBA"))
    arr[5:27, fill_x0:fill_x1] = arr[5:27, clean_x : clean_x + 1]
    img = Image.fromarray(arr, "RGBA")
    img = gfx.draw_ttf_text(
        img,
        (fill_x0, 6, fill_x1 - fill_x0, 20),
        en,
        font_key="narrow-b",
        size=14,
        fill=(180, 65, 41, 255),
        stroke=(1, (189, 172, 180, 255)),
        align="c",
        valign="m",
        xscale=0.92 if len(en) >= 9 else 1.0,
        aa=False,
        alpha_thresh=90,
    )
    return _keep_alpha(orig, img)


def _redraw_minigame_oval(
    orig: Image.Image,
    clear_rect: tuple[int, int, int, int],
    draw_rect: tuple[int, int, int, int],
    en: str,
    oval_bg_fn,
    *,
    size: int = 12,
    xscale: float = 1.0,
    spacing: int = 0,
    erode_px: int = 2,
    alpha_thresh: int = 90,
) -> Image.Image:
    """Clear achromatic white+dark-plum JP text & AA halos on colored minigame oval via chroma separation."""
    rx, ry, rw, rh = clear_rect
    interior = _erode_opaque(orig, px=erode_px)
    sub_int = interior[ry : ry + rh, rx : rx + rw]

    def _mg_text_mask(rgb: np.ndarray) -> np.ndarray:
        # Anything inside the text rect that is NOT clean colored oval background is text/AA halo!
        return (~oval_bg_fn(rgb)) & sub_int

    img = gfx.inpaint_mask(orig, clear_rect, _mg_text_mask, dilate=1, iters=160)
    img = _keep_alpha(orig, img)
    img = gfx.draw_ttf_text(
        img,
        draw_rect,
        en,
        font_key="narrow-b",
        size=size,
        fill=(255, 255, 255, 255),
        stroke=(1, (90, 74, 82, 255)),
        align="c",
        valign="m",
        xscale=xscale,
        spacing=spacing,
        pad=0,
        aa=False,
        alpha_thresh=alpha_thresh,
    )
    return _keep_alpha(orig, img)


def _build_extra_cg_pt(texts: dict[str, str]) -> int:
    stem = "extra/cell/extra_cg_pt"
    gfx.save_out_cell(GROUP, stem, 0, _redraw_extra_active_tab(gfx.load_orig_cell(GROUP, stem, 0), texts["cg_mode"]))
    return 1


def _build_extra_minia_pt(texts: dict[str, str]) -> int:
    stem = "extra/cell/extra_minia_pt"
    count = 0
    gfx.save_out_cell(GROUP, stem, 0, _redraw_extra_active_tab(gfx.load_orig_cell(GROUP, stem, 0), texts["character"]))
    # c07 (72x32): gold cap LEFT (x=5..17), plum x=18..71, clean_x=18
    gfx.save_out_cell(
        GROUP, stem, 7,
        _redraw_extra_inactive_tab(gfx.load_orig_cell(GROUP, stem, 7), texts["spanking"], clean_x=18, fill_x0=18, fill_x1=71),
    )
    # c08 (80x32): plum x=0..60, gold cap RIGHT (x=61..74), clean_x=1
    gfx.save_out_cell(
        GROUP, stem, 8,
        _redraw_extra_inactive_tab(gfx.load_orig_cell(GROUP, stem, 8), texts["cg_mode"], clean_x=1, fill_x0=1, fill_x1=61),
    )
    gfx.save_out_cell(GROUP, stem, 9, _redraw_b_back_cell(gfx.load_orig_cell(GROUP, stem, 9), texts["back"]))
    count += 4

    # Chrominance predicates for each oval's clean glossy background color (r,g,b are float32 in inpaint_mask)
    def bg_tan(rgb):
        return ((rgb[..., 0] - rgb[..., 2]) >= 28) & (rgb[..., 0] > 125)
    def bg_magenta(rgb):
        return ((rgb[..., 0] - rgb[..., 1]) >= 34) & ((rgb[..., 2] - rgb[..., 1]) >= 22) & (rgb[..., 0] > 125)
    def bg_coral(rgb):
        return ((rgb[..., 0] - rgb[..., 2]) >= 38) & (rgb[..., 0] > 145)
    def bg_lavender(rgb):
        return ((rgb[..., 2] - rgb[..., 1]) >= 28) & ((rgb[..., 0] - rgb[..., 1]) >= 22) & (rgb[..., 2] > 145)
    def bg_cyan(rgb):
        return ((rgb[..., 1] - rgb[..., 0]) >= 20) & (rgb[..., 1] > 145)
    def bg_teal(rgb):
        return ((rgb[..., 1] - rgb[..., 0]) >= 32) & (rgb[..., 1] > 125)

    # c10..c15: 6 character minigame ovals
    mg_specs = [
        # (cell, key, clear_rect, draw_rect, bg_fn, size, xscale, spacing, erode_px, thresh)
        (10, "cast_off",    (32, 16, 54, 29), (33, 18, 51, 22), bg_tan,      14, 1.0,   0, 2, 90),
        (11, "tebasaki",    (30,  7, 56, 29), (30,  9, 51, 24), bg_magenta,  11, 0.96, -2, 2, 112),
        (12, "treatment",   (31,  7, 56, 29), (30,  7, 53, 26), bg_coral,    12, 0.96,  0, 1, 90),
        (13, "stretching",  (32,  7, 54, 29), (30,  9, 50, 24), bg_lavender, 11, 0.92, -2, 2, 90),
        (14, "dash_catch",  (35,  7, 59, 29), (40,  7, 52, 26), bg_cyan,     13, 1.0,   0, 2, 90),
        (15, "worth_money", (34, 15, 60, 30), (36, 16, 54, 26), bg_teal,     11, 1.0,   0, 2, 90),
    ]
    for ci, key, cr, dr, bg_fn, sz, xs, sp, ep, th in mg_specs:
        orig = gfx.load_orig_cell(GROUP, stem, ci)
        gfx.save_out_cell(GROUP, stem, ci, _redraw_minigame_oval(orig, cr, dr, texts[key], bg_fn, size=sz, xscale=xs, spacing=sp, erode_px=ep, alpha_thresh=th))
        count += 1
    return count


def _build_extra_minib_pt(texts: dict[str, str]) -> int:
    stem = "extra/cell/extra_minib_pt"
    gfx.save_out_cell(GROUP, stem, 0, _redraw_extra_active_tab(gfx.load_orig_cell(GROUP, stem, 0), texts["spanking"]))
    # c07 (72x32): plum x=6..58, gold cap RIGHT (x=59..71), clean_x=6
    gfx.save_out_cell(
        GROUP, stem, 7,
        _redraw_extra_inactive_tab(gfx.load_orig_cell(GROUP, stem, 7), texts["character"], clean_x=6, fill_x0=6, fill_x1=59),
    )
    # c08 (80x32): gold cap LEFT (x=0..13), plum x=14..74, clean_x=15
    gfx.save_out_cell(
        GROUP, stem, 8,
        _redraw_extra_inactive_tab(gfx.load_orig_cell(GROUP, stem, 8), texts["cg_mode"], clean_x=15, fill_x0=15, fill_x1=74),
    )
    gfx.save_out_cell(GROUP, stem, 9, _redraw_b_back_cell(gfx.load_orig_cell(GROUP, stem, 9), texts["back"]))
    return 4


def build() -> int:
    texts = _load_tsv()
    total = 0
    total += _build_title_push(texts["title/cell/title_push"])
    total += _build_title_prt(texts["title/cell/title_prt"])
    total += _build_save_prt(texts["save/cell/save_prt"])
    total += _build_load_prt(texts["save/cell/load_prt"])
    total += _build_adv_menu(texts["adv/cell/adv_menu"])
    total += _build_brd_sts_chr00(texts["board/cell/brd_sts_chr00"])
    total += _build_config(texts["board/cell/config"])
    total += _build_brd_cha_01(texts["board/cell/brd_cha_01"])
    total += _build_crs_chr(texts["select/cell/crs_chr"])
    total += _build_eiga_chr(texts["select/cell/eiga_chr"])
    total += _build_sentaku_chr(texts["select/cell/sentaku_chr"])
    total += _build_extra_cg_pt(texts["extra/cell/extra_cg_pt"])
    total += _build_extra_minia_pt(texts["extra/cell/extra_minia_pt"])
    total += _build_extra_minib_pt(texts["extra/cell/extra_minib_pt"])
    return total


if __name__ == "__main__":
    n = build()
    print(f"gfx_{GROUP}: built {n} cell images")
