"""Cold-boot emulator QA tour for Kimo Kawa E! (NDS).

Runs every scene, menu, stress save, minigame tutorial/gameplay, speech-bubble CG, credits card,
ADV top-screen theme/time banner, speaker nameplate, widest dialogue, and widest choice on any ROM
(EN build or original JP ROM for EN|JP side-by-side visual QA) using $SKILL/scripts/pool.py.

Usage:
    python -X utf8 tools/tour.py --rom build/kimokawae_en.nds --out work/qa/tour --jobs 5
    python -X utf8 tools/tour.py --rom "rom/Kimo Kawa E (Japan).nds" --out work/qa/tour_jp --jobs 5
    python -X utf8 tools/tour.py --rom build/kimokawae_en.nds --out work/qa/tour --only warnings adv_choices
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export_boxes  # noqa: E402
import font_en  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402

EMU_PY = str(Path(SKILL) / "scripts" / "emu.py")
SHEET_PY = str(Path(SKILL) / "scripts" / "sheet.py")
WARP_LUA = str(ROOT / "tools" / "debug" / "warp.lua")
POST_LUA = str(ROOT / "tools" / "debug" / "post_actions.lua")
WARN_READ_LUA = str(ROOT / "tools" / "debug" / "warn_read.lua")
WARN_CORRUPT_LUA = str(ROOT / "tools" / "debug" / "warn_corrupt.lua")
GFX_TOUR_LUA = str(ROOT / "tools" / "debug" / "gfx_tour.lua")
RUN_VIEWER_PY = str(ROOT / "tools" / "debug" / "run_viewer.py")
SCENES_TSV = ROOT / "tools" / "debug" / "scenes.tsv"

# ARM9 scene vtables for scenes not in scenes.tsv (mg11..15)
EXTRA_FLAGS = {
    "mg11_info": ("0x020a03b8", "0x02065e88", 460),
    "mg12_info": ("0x020a03b8", "0x02065e88", 460),
    "mg13_info": ("0x020a03b8", "0x02065e88", 460),
    "mg14_info": ("0x020a03b8", "0x02065e88", 460),
    "mg15_info": ("0x020a03b8", "0x02065e88", 460),
    "mg11_play": ("0x020a03b8", "0x02066210", 500),
    "mg12_play": ("0x020a03b8", "0x02066210", 500),
    "mg13_play": ("0x020a03b8", "0x02066210", 500),
    "mg14_play": ("0x020a03b8", "0x02066210", 500),
    "mg15_play": ("0x020a03b8", "0x02066210", 500),
    "adv_hud_01": ("0x020a03b8", "0x0206490c", 480),
    "adv_hud_02": ("0x020a03b8", "0x0206490c", 480),
    "adv_hud_03": ("0x020a03b8", "0x0206490c", 480),
    "adv_hud_04": ("0x020a03b8", "0x0206490c", 480),
    "adv_hud_05": ("0x020a03b8", "0x0206490c", 480),
    "adv_hud_06": ("0x020a03b8", "0x0206490c", 480),
}


def load_scene_flags() -> dict[str, tuple[str, str, int]]:
    out = dict(EXTRA_FLAGS)
    for raw in SCENES_TSV.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        cols = s.split("\t")
        name = cols[0]
        addr, val = cols[1].split("=", 1)
        frames = int(cols[2]) if len(cols) > 2 else 460
        out[name] = (addr, val, frames)
    return out


SCENE_FLAGS = load_scene_flags()


def _rom_key(rom: Path, group: str) -> str:
    st = rom.stat()
    h = hashlib.sha1(f"{rom.resolve()}|{st.st_size}|{st.st_mtime_ns}|{group}|v3".encode()).hexdigest()
    return h[:16]


def _run_emu(cmd: list[str], log_path: Path, timeout: int = 240) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    return pool.run_cmd(cmd, log_path, timeout)


def _warp_run(
    rom: Path,
    run_dir: Path,
    scene: str,
    actions: str,
    *,
    frames_extra: int = 360,
    extra_scripts: list[str] | None = None,
    extra_vars: list[str] | None = None,
    sav: Path | None = None,
    debugger: bool = False,
) -> int:
    run_dir.mkdir(parents=True, exist_ok=True)
    addr, val, base_frames = SCENE_FLAGS[scene]
    cmd = [
        sys.executable, "-X", "utf8", EMU_PY, str(rom),
        "--out", str(run_dir),
        "--script", WARP_LUA,
        "--script", POST_LUA,
    ]
    for sc in extra_scripts or []:
        cmd.extend(["--script", sc])
    cmd.extend([
        "--var", f"SCENE={scene!r}",
        "--var", f"SCENE_FLAG={addr}",
        "--var", f"SCENE_VAL={val}",
        "--var", f"ACTIONS={actions!r}",
        "--frames", str(base_frames + frames_extra),
        "--smoke",
    ])
    for v in extra_vars or []:
        cmd.extend(["--var", v])
    if sav:
        cmd.extend(["--sav", str(sav)])
    if debugger:
        cmd.append("--debugger")
    return _run_emu(cmd, run_dir / "runner.log")


def _make_sheet(
    images: list[Path],
    out_png: Path,
    *,
    cols: int = 3,
    div: int = 1,
    zoom: int = 1,
    crop: str | None = None,
) -> int:
    missing = [p for p in images if not p.exists()]
    if missing:
        print(f"sheet missing {len(missing)} image(s) for {out_png}: {missing[0]}", file=sys.stderr)
        return 1
    cmd = [
        sys.executable, "-X", "utf8", SHEET_PY, *[str(p) for p in images],
        "--out", str(out_png),
        "--cols", str(cols),
        "--div", str(div),
        "--zoom", str(zoom),
        "--max", "100",
    ]
    if crop:
        cmd.extend(["--crop", crop])
    return subprocess.run(cmd, cwd=ROOT).returncode


def _gfx_feed_run(rom: Path, run_dir: Path, feed_entries: list[dict], frames: int, *, keep_hud: bool = False) -> int:
    run_dir.mkdir(parents=True, exist_ok=True)
    feed = run_dir / "_feed.lua"
    lines = ["return {"]
    for e in feed_entries:
        parts = [f"shot = {e['shot']!r}"]
        if "theme" in e:
            parts.append(f"theme = {e['theme']}")
            parts.append(f"step = {e['step']}")
        else:
            parts.append(f"top = {e['top']}")
            parts.append(f"bot = {e['bot']}")
        lines.append("  { " + ", ".join(parts) + " },")
    lines.append("}")
    feed.write_text("\n".join(lines) + "\n", encoding="utf-8")
    feed_lua = str(feed.resolve()).replace("\\", "/")
    cmd = [
        sys.executable, "-X", "utf8", EMU_PY, str(rom),
        "--out", str(run_dir),
        "--script", GFX_TOUR_LUA,
        "--var", f"FEED={feed_lua!r}",
        "--frames", str(frames),
        "--smoke",
    ]
    if keep_hud:
        cmd.extend(["--var", "KEEP_HUD=1"])
    return _run_emu(cmd, run_dir / "runner.log", timeout=300)


def _select_widest_ids() -> tuple[list[str], list[str]]:
    """Deterministic widest dialogue (24 entries incl. symbols) and choice (12 entries) IDs."""
    widths = export_boxes.load_patched_widths()
    entries = export_boxes.iter_all_entries()

    dlgs = []
    choices = []
    sym_dlgs = []
    for e in entries:
        if e.get("status") == "keep":
            continue
        en = e.get("en", "")
        if not en:
            continue
        rows = en.split("\\n")
        max_w = max(font_en.pixel_width(r, widths) for r in rows)
        if e["box"] == "dialogue":
            dlgs.append((max_w, len(rows), len(en), e["id"]))
            if any(ch in en for ch in ("♥", "♪", "★", "☆")):
                sym_dlgs.append((max_w, len(rows), e["id"]))
        elif e["box"] == "choice" and not e["id"].startswith("utl_"):
            choices.append((max_w, int(e["choice_count"]), e["id"]))

    # Pick top 16 widest unique-text dialogue lines + 4 widest 3-line + 4 symbol lines = 24
    dlgs.sort(reverse=True)
    picked_dlg: list[str] = []
    seen_text: set[str] = set()
    by_id = {e["id"]: e["en"] for e in entries}
    for _w, _r, _l, eid in dlgs:
        t = by_id[eid]
        if t in seen_text:
            continue
        seen_text.add(t)
        picked_dlg.append(eid)
        if len(picked_dlg) >= 20:
            break
    sym_dlgs.sort(reverse=True)
    for _w, _r, eid in sym_dlgs:
        if eid not in picked_dlg:
            picked_dlg.append(eid)
        if len(picked_dlg) >= 24:
            break

    # Pick top 12 widest choices (mix of 2-choice and 3-choice, deduplicated by text)
    choices.sort(reverse=True)
    picked_ch: list[str] = []
    seen_ch: set[str] = set()
    # First include top 4 widest 3-choice blocks
    for _w, cnt, eid in choices:
        if cnt >= 3 and by_id[eid] not in seen_ch:
            seen_ch.add(by_id[eid])
            picked_ch.append(eid)
            if len(picked_ch) >= 4:
                break
    for _w, _cnt, eid in choices:
        if eid not in picked_ch and by_id[eid] not in seen_ch:
            seen_ch.add(by_id[eid])
            picked_ch.append(eid)
            if len(picked_ch) >= 12:
                break
    return picked_dlg, picked_ch


def _clear_old_sheets(out: Path) -> None:
    for p in out.glob("*sheet*.png"):
        p.unlink()


# === Tour job definitions ===

def job_opening_bios(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    shots = []
    for name in ("opening_korone", "opening_maron", "opening_sango", "opening_doris", "opening_sariel", "opening_aira"):
        d = out / "_frames" / name
        if _warp_run(rom, d, name, "wait:50;shot:card;stop", frames_extra=120) != 0:
            return 1
        shots.append(d / "card.png")
    # Crop bottom screen (Name/Race/Bio) at 2x zoom so every red bio word is crisp
    if _make_sheet(shots[:3], out / "sheet_01.png", cols=2, zoom=2, crop="0,192,256,192") != 0:
        return 1
    return _make_sheet(shots[3:], out / "sheet_02.png", cols=2, zoom=2, crop="0,192,256,192")


def job_title_option(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d_t = out / "_frames" / "title"
    d_o = out / "_frames" / "option"
    if _warp_run(rom, d_t, "title", "wait:30;shot:title;stop", frames_extra=120) != 0:
        return 1
    if _warp_run(rom, d_o, "option", "wait:45;shot:opt0;press:down:6;wait:20;press:down:6;wait:20;press:right:6;wait:25;shot:opt1;stop", frames_extra=240) != 0:
        return 1
    return _make_sheet([d_t / "title.png", d_o / "opt0.png", d_o / "opt1.png"], out / "sheet.png", cols=2, zoom=2, crop="0,192,256,192")


def job_extras(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d_cg = out / "_frames" / "extra_cg"
    d_ma = out / "_frames" / "extra_minia"
    d_mb = out / "_frames" / "extra_minib"
    # Wait 105 frames so CG gallery is fully faded in, then press A to open CG #1 detail view on top screen
    if _warp_run(rom, d_cg, "extra_cg", "wait:105;shot:grid;press:a:6;wait:60;shot:detail;stop", frames_extra=280) != 0:
        return 1
    if _warp_run(rom, d_ma, "extra_minia", "wait:55;shot:minia;stop", frames_extra=180) != 0:
        return 1
    if _warp_run(rom, d_mb, "extra_minib", "wait:55;shot:minib;stop", frames_extra=180) != 0:
        return 1
    # Pair CG grid (bottom screen) with opened CG detail view (top screen) at crisp 2x zoom!
    from PIL import Image
    Image.open(d_cg / "grid.png").crop((0, 192, 256, 384)).save(d_cg / "grid_bot.png")
    Image.open(d_cg / "detail.png").crop((0, 0, 256, 192)).save(d_cg / "detail_top.png")
    if _make_sheet([d_cg / "grid_bot.png", d_cg / "detail_top.png"], out / "sheet_01.png", cols=2, zoom=2) != 0:
        return 1
    return _make_sheet([d_ma / "minia.png", d_mb / "minib.png"], out / "sheet_02.png", cols=2, zoom=2, crop="0,192,256,192")


def job_saveload(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    shots = []
    for sc in ("load_menu", "load_confirm", "allerace", "intr_load", "save_menu", "save_confirm"):
        d = out / "_frames" / sc
        if _warp_run(rom, d, sc, "wait:55;shot:view;stop", frames_extra=180) != 0:
            return 1
        shots.append(d / "view.png")
    if _make_sheet(shots[:4], out / "sheet_01.png", cols=2, zoom=2, crop="0,192,256,192") != 0:
        return 1
    return _make_sheet(shots[4:], out / "sheet_02.png", cols=2, zoom=2, crop="0,192,256,192")


def job_warnings(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    # 1. warning02 (write error)
    d_w2 = out / "_frames" / "warning02"
    if _warp_run(rom, d_w2, "warning_write", "wait:50;shot:w02;stop", frames_extra=180) != 0:
        return 1
    # 2. warning01 (read error via 1-line exec hook on Warning ctor)
    d_w1 = out / "_frames" / "warning01"
    if _warp_run(rom, d_w1, "warning_write", "wait:50;shot:w01;stop", frames_extra=180,
                 extra_scripts=[WARN_READ_LUA], debugger=True) != 0:
        return 1
    # 3. warning03 (corrupt save via 1-line exec hook on Warning ctor: Warning(0))
    d_w3 = out / "_frames" / "warning03"
    if _warp_run(rom, d_w3, "warning_write", "wait:50;shot:w03;stop", frames_extra=180,
                 extra_scripts=[WARN_CORRUPT_LUA], debugger=True) != 0:
        return 1
    # 4. intr_save (Board Config -> Quick-Save -> Yes -> intr_save notice)
    d_is = out / "_frames" / "intr_save"
    if _warp_run(rom, d_is, "board_config", "wait:40;press:a:6;wait:40;press:a:6;wait:90;shot:intr_save;stop", frames_extra=320) != 0:
        return 1
    return _make_sheet(
        [d_w1 / "w01.png", d_w2 / "w02.png", d_w3 / "w03.png", d_is / "intr_save.png"],
        out / "sheet.png", cols=2, zoom=2, crop="0,192,256,192",
    )


def job_board_menus(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d_b = out / "_frames" / "board"
    d_c1 = out / "_frames" / "cfg_qsave"
    d_c2 = out / "_frames" / "cfg_title"
    if _warp_run(rom, d_b, "board_pt1", "wait:60;shot:b0;press:r:6;wait:40;shot:b1;stop", frames_extra=240) != 0:
        return 1
    if _warp_run(rom, d_c1, "board_config", "wait:40;shot:cfg;press:a:6;wait:40;shot:qsave_cfm;stop", frames_extra=220) != 0:
        return 1
    if _warp_run(rom, d_c2, "board_config", "wait:40;press:down:6;wait:20;press:down:6;wait:20;press:a:6;wait:40;shot:title_cfm;stop", frames_extra=260) != 0:
        return 1
    # sheet_01: board top status HUD (2x) + board bottom Menu tab (2x)
    if _make_sheet([d_b / "b0.png", d_b / "b1.png"], out / "sheet_01.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
        return 1
    # sheet_02: board bottom screen (Menu tab) + Game Config + Quick-Save? + Return to Title? (all 2x!)
    return _make_sheet(
        [d_b / "b0.png", d_c1 / "cfg.png", d_c1 / "qsave_cfm.png", d_c2 / "title_cfm.png"],
        out / "sheet_02.png", cols=2, zoom=2, crop="0,192,256,192",
    )


def job_select_screens(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    shots = []
    for sc in ("select_course", "select_char", "select_movie"):
        d = out / "_frames" / sc
        if _warp_run(rom, d, sc, "wait:55;shot:view;stop", frames_extra=180) != 0:
            return 1
        shots.append(d / "view.png")
    return _make_sheet(shots, out / "sheet.png", cols=2, zoom=2, crop="0,192,256,192")


def job_adv_hud_flow(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d_p = out / "_frames" / "adv_prologue"
    d_cg = out / "_frames" / "adv_cg_korone"
    d_mv = out / "_frames" / "adv_movie"
    acts = (
        "wait:35;shot:l0;"
        "press:t26,12:6;wait:35;shot:menu_open;"
        "press:b:6;wait:25;"
        "press:a:6;wait:45;shot:l1;"
        "press:a:6;wait:45;shot:l2;"
        "press:up:6;wait:40;shot:backlog;stop"
    )
    if _warp_run(rom, d_p, "adv_prologue", acts, frames_extra=420, extra_vars=["FAST=1"]) != 0:
        return 1
    if _warp_run(rom, d_cg, "adv_cg_korone", "wait:50;shot:cg;stop", frames_extra=160, extra_vars=["FAST=1"]) != 0:
        return 1
    if _warp_run(rom, d_mv, "adv_movie", "wait:50;shot:mv;stop", frames_extra=160, extra_vars=["FAST=1"]) != 0:
        return 1
    # sheet_hud: zoomed 2x expanded ADV Menu toolbar (Menu / Back / Next / Skip / Window) + top HUD
    if _make_sheet([d_p / "l0.png", d_p / "menu_open.png"], out / "sheet_hud.png", cols=2, zoom=2, crop="0,192,256,64") != 0:
        return 1
    crop_imgs = [d_p / "l0.png", d_p / "l1.png", d_p / "l2.png", d_p / "backlog.png", d_cg / "cg.png", d_mv / "mv.png"]
    return _make_sheet(crop_imgs, out / "sheet_crop.png", cols=2, zoom=2, crop="0,304,256,80")


def job_adv_choices(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d2 = out / "_frames" / "adv_choice2"
    d3 = out / "_frames" / "adv_choice3"
    if _warp_run(rom, d2, "adv_choice2", "wait:45;shot:c2;stop", frames_extra=180, extra_vars=["FAST=1"]) != 0:
        return 1
    if _warp_run(rom, d3, "adv_choice3", "wait:45;shot:c3;stop", frames_extra=180, extra_vars=["FAST=1"]) != 0:
        return 1
    return _make_sheet([d2 / "c2.png", d3 / "c3.png"], out / "sheet_crop.png", cols=2, zoom=2, crop="0,192,256,192")


def job_adv_endings(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    crops = []
    for sc in ("end_korone", "end_maron", "end_sango", "end_doris", "end_sariel", "end_aira"):
        d = out / "_frames" / sc
        if _warp_run(rom, d, sc, "wait:55;shot:l0;press:a:6;wait:55;shot:l1;stop", frames_extra=260, extra_vars=["FAST=1"]) != 0:
            return 1
        crops.extend([d / "l0.png", d / "l1.png"])
    return _make_sheet(crops, out / "sheet_crop.png", cols=2, zoom=2, crop="0,304,256,80")


def job_adv_hud_themes(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    # 7 real ADV top-screen themes (00cmn + 01kbs..06ojm) across all 4 times of day (steps 0, 3, 6, 9)
    specs = [
        ("adv_prologue", 0, "00cmn_morn"),
        ("adv_hud_01", 3, "01kbs_aftn"),
        ("adv_hud_02", 6, "02gul_even"),
        ("adv_hud_03", 9, "03bbg_late"),
        ("adv_hud_04", 0, "04pet_morn"),
        ("adv_hud_05", 3, "05tns_aftn"),
        ("adv_hud_06", 6, "06ojm_even"),
    ]
    shots = []
    for sc, step, nm in specs:
        d = out / "_frames" / nm
        if _warp_run(rom, d, sc, "wait:85;shot:hud;stop", frames_extra=220, extra_vars=["FAST=1", f"FORCE_STEP={step}"]) != 0:
            return 1
        shots.append(d / "hud.png")
    return _make_sheet(shots, out / "sheet.png", cols=2, zoom=2, crop="0,0,256,96")


def _make_mg_job(idx: int, pages: int):
    def _run(rom: Path, out: Path) -> int:
        _clear_old_sheets(out)
        info_sc = f"mg{idx:02d}_info"
        play_sc = f"mg{idx:02d}_play"
        d_i = out / "_frames" / info_sc
        d_p = out / "_frames" / play_sc
        acts = ["wait:55;shot:p0"]
        for p in range(1, pages):
            acts.append(f"press:right:6;wait:45;shot:p{p}")
        acts.append("stop")
        if _warp_run(rom, d_i, info_sc, ";".join(acts), frames_extra=120 + 60 * pages) != 0:
            return 1
        if _warp_run(rom, d_p, play_sc, "wait:45;shot:play0;wait:110;shot:play1;stop", frames_extra=260) != 0:
            return 1
        # sheet_info: all tutorial top screens at crisp 2x zoom
        info_top = [d_i / f"p{p}.png" for p in range(pages)]
        if _make_sheet(info_top, out / "sheet_info.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
            return 1
        # sheet_play: info00 bottom screen (How to Play/Start) + gameplay top screen + gameplay bottom screen at 2x!
        if _make_sheet([d_p / "play0.png", d_p / "play1.png"], out / "sheet_play_top.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
            return 1
        return _make_sheet([d_i / "p0.png", d_p / "play1.png"], out / "sheet_play_bot.png", cols=2, zoom=2, crop="0,192,256,192")
    return _run


def job_mg_spanking_info(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d10 = out / "_frames" / "mg10_info"
    if _warp_run(rom, d10, "mg10_info", "wait:55;shot:p0;press:right:6;wait:45;shot:p1;press:right:6;wait:45;shot:p2;stop", frames_extra=280) != 0:
        return 1
    shots = [d10 / "p0.png", d10 / "p1.png", d10 / "p2.png"]
    for i in range(11, 16):
        di = out / "_frames" / f"mg{i}_info"
        if _warp_run(rom, di, f"mg{i}_info", "wait:55;shot:p0;stop", frames_extra=160) != 0:
            return 1
        shots.append(di / "p0.png")
    if _make_sheet(shots[:4], out / "sheet_01.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
        return 1
    return _make_sheet(shots[4:], out / "sheet_02.png", cols=2, zoom=2, crop="0,0,256,192")


def job_mg_spanking_play(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    shots = []
    for i in range(10, 16):
        dp = out / "_frames" / f"mg{i}_play"
        if _warp_run(rom, dp, f"mg{i}_play", "wait:55;shot:play0;wait:90;shot:play1;stop", frames_extra=240) != 0:
            return 1
        shots.append(dp / ("play0.png" if i % 2 == 0 else "play1.png"))
    if _make_sheet(shots[:4], out / "sheet_top.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
        return 1
    return _make_sheet(shots[4:] + [shots[0], shots[1]], out / "sheet_bot.png", cols=2, zoom=2, crop="0,192,256,192")


def job_gfx_cgs(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    cg_list = [(0x83 + i, f"adv_cg_{31 + i:02d}") for i in range(18)] + [(0xA0, "adv_cg_60"), (0x2B, "adv_bg_43")]
    feed = [{"shot": nm, "top": bg_id, "bot": bg_id} for bg_id, nm in cg_list]
    d = out / "_frames" / "cgs"
    if _gfx_feed_run(rom, d, feed, frames=1600) != 0:
        return 1
    imgs = [d / f"{nm}.png" for _, nm in cg_list]
    if _make_sheet(imgs[:10], out / "sheet_01.png", cols=2, zoom=2, crop="0,0,256,192") != 0:
        return 1
    return _make_sheet(imgs[10:], out / "sheet_02.png", cols=2, zoom=2, crop="0,0,256,192")


def job_credits_all(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    stf_list = [(0xCB + i, f"stf_{i:02d}") for i in range(31)]
    feed = [{"shot": nm, "top": bg_id, "bot": bg_id} for bg_id, nm in stf_list]
    d = out / "_frames" / "stf"
    if _gfx_feed_run(rom, d, feed, frames=2200) != 0:
        return 1
    d_live = out / "_frames" / "credits_1_live"
    if _warp_run(rom, d_live, "credits_1", "wait:90;shot:live;stop", frames_extra=200) != 0:
        return 1
    imgs = [d / f"{nm}.png" for _, nm in stf_list]
    if _make_sheet(imgs[:12], out / "sheet_01.png", cols=3, zoom=2, crop="0,0,256,192") != 0:
        return 1
    if _make_sheet(imgs[12:24], out / "sheet_02.png", cols=3, zoom=2, crop="0,0,256,192") != 0:
        return 1
    return _make_sheet(imgs[24:] + [d_live / "live.png"], out / "sheet_03.png", cols=3, zoom=2, crop="0,0,256,192")


def job_stress_saves(rom: Path, out: Path) -> int:
    _clear_old_sheets(out)
    d1 = out / "_frames" / "stress_maxtime"
    d1.mkdir(parents=True, exist_ok=True)
    cmd1 = [
        sys.executable, "-X", "utf8", EMU_PY, str(rom),
        "--out", str(d1),
        "--sav", str(ROOT / "work" / "saves" / "stress_maxtime.dsv"),
        "--route-str", "2350 -;6 down;30 -;6 a;90 -;6 a;70 -;6 a;220 -",
        "--shots", "2470,2530,2750",
        "--smoke",
    ]
    if _run_emu(cmd1, d1 / "runner.log") != 0:
        return 1
    d2 = out / "_frames" / "stress_quicksave"
    d2.mkdir(parents=True, exist_ok=True)
    cmd2 = [
        sys.executable, "-X", "utf8", EMU_PY, str(rom),
        "--out", str(d2),
        "--sav", str(ROOT / "work" / "saves" / "stress_quicksave.dsv"),
        "--route-str", "2350 -;6 down;30 -;6 a;90 -;6 a;90 -",
        "--shots", "2470,2550",
        "--smoke",
    ]
    if _run_emu(cmd2, d2 / "runner.log") != 0:
        return 1
    # Zoomed 2x crops of Save/Load cards (bottom screen) + loaded Board screen (top+bottom)
    crop_imgs = [d1 / "f002470.png", d1 / "f002530.png", d2 / "f002470.png", d2 / "f002550.png"]
    if _make_sheet(crop_imgs, out / "sheet_crop.png", cols=2, zoom=2, crop="0,192,256,192") != 0:
        return 1
    return _make_sheet([d1 / "f002750.png"], out / "sheet_board.png", cols=1, zoom=2, crop="0,0,256,384")


def job_viewer_speakers(rom: Path, out: Path) -> int:
    d = out / "_frames" / "speakers"
    cmd = [
        sys.executable, "-X", "utf8", RUN_VIEWER_PY,
        "--rom", str(rom),
        "--out", str(d),
        "--speakers",
    ]
    if _run_emu(cmd, d / "runner.log", timeout=300) != 0:
        return 1
    imgs = sorted(d.glob("v*.png"))
    if len(imgs) < 45:
        print(f"viewer_speakers: expected 45 shots, got {len(imgs)}", file=sys.stderr)
        return 1
    if _make_sheet(imgs[:24], out / "sheet_01.png", cols=3, zoom=2, crop="0,304,256,80") != 0:
        return 1
    return _make_sheet(imgs[24:], out / "sheet_02.png", cols=3, zoom=2, crop="0,304,256,80")


def job_viewer_widest_dlg(rom: Path, out: Path) -> int:
    dlg_ids, _ = _select_widest_ids()
    d = out / "_frames" / "widest_dlg"
    d.mkdir(parents=True, exist_ok=True)
    id_file = d / "ids.txt"
    id_file.write_text("\n".join(dlg_ids) + "\n", encoding="utf-8")
    cmd = [
        sys.executable, "-X", "utf8", RUN_VIEWER_PY,
        "--rom", str(rom),
        "--out", str(d),
        "--ids-file", str(id_file),
    ]
    if _run_emu(cmd, d / "runner.log", timeout=300) != 0:
        return 1
    imgs = sorted(d.glob("v*.png"))
    if _make_sheet(imgs[:12], out / "sheet_01.png", cols=2, zoom=2, crop="0,304,256,80") != 0:
        return 1
    return _make_sheet(imgs[12:], out / "sheet_02.png", cols=2, zoom=2, crop="0,304,256,80")


def job_viewer_widest_choices(rom: Path, out: Path) -> int:
    _, ch_ids = _select_widest_ids()
    d = out / "_frames" / "widest_choices"
    if d.exists():
        shutil.rmtree(d)
    for old_s in out.glob("*sheet*.png"):
        old_s.unlink()
    d.mkdir(parents=True, exist_ok=True)
    id_file = d / "ids.txt"
    id_file.write_text("\n".join(ch_ids) + "\n", encoding="utf-8")
    cmd = [
        sys.executable, "-X", "utf8", RUN_VIEWER_PY,
        "--rom", str(rom),
        "--out", str(d),
        "--ids-file", str(id_file),
    ]
    if _run_emu(cmd, d / "runner.log", timeout=300) != 0:
        return 1
    imgs = sorted(d.glob("v*.png"))
    if _make_sheet(imgs[:6], out / "sheet_01.png", cols=2, zoom=2, crop="0,192,256,192") != 0:
        return 1
    return _make_sheet(imgs[6:], out / "sheet_02.png", cols=2, zoom=2, crop="0,192,256,192")


JOBS = {
    "opening_bios": job_opening_bios,
    "title_option": job_title_option,
    "extras": job_extras,
    "saveload": job_saveload,
    "warnings": job_warnings,
    "board_menus": job_board_menus,
    "select_screens": job_select_screens,
    "adv_hud_flow": job_adv_hud_flow,
    "adv_choices": job_adv_choices,
    "adv_endings": job_adv_endings,
    "adv_hud_themes": job_adv_hud_themes,
    "mg00_korone": _make_mg_job(0, 3),
    "mg01_maron": _make_mg_job(1, 4),
    "mg02_sango": _make_mg_job(2, 3),
    "mg03_doris": _make_mg_job(3, 3),
    "mg04_sariel": _make_mg_job(4, 3),
    "mg05_aira": _make_mg_job(5, 3),
    "mg_spanking_info": job_mg_spanking_info,
    "mg_spanking_play": job_mg_spanking_play,
    "gfx_cgs": job_gfx_cgs,
    "credits_all": job_credits_all,
    "stress_saves": job_stress_saves,
    "viewer_speakers": job_viewer_speakers,
    "viewer_widest_dlg": job_viewer_widest_dlg,
    "viewer_widest_choices": job_viewer_widest_choices,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=ROOT / "build" / "kimokawae_en.nds")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "qa" / "tour")
    ap.add_argument("--jobs", type=int, default=4, help="parallel tour groups (default: 4)")
    ap.add_argument("--only", nargs="+", help="run only these tour groups")
    ap.add_argument("--force", action="store_true", help="ignore skip markers")
    a = ap.parse_args(argv)

    if not a.rom.exists():
        sys.exit(f"ROM not found: {a.rom}")

    names = list(JOBS.keys())
    if a.only:
        unknown = [n for n in a.only if n not in JOBS]
        if unknown:
            sys.exit(f"unknown tour group(s): {', '.join(unknown)}\navailable: {', '.join(names)}")
        names = a.only

    print(f"tour: ROM={a.rom} -> {a.out} ({len(names)} groups, jobs={a.jobs})", flush=True)
    a.out.mkdir(parents=True, exist_ok=True)

    def run_group(name: str) -> int:
        gdir = a.out / name
        gdir.mkdir(parents=True, exist_ok=True)
        return JOBS[name](a.rom, gdir)

    res = pool.run_pool(
        names,
        run_group,
        workers=a.jobs,
        key=None if a.force else (lambda n: _rom_key(a.rom, n)),
        marker=None if a.force else (lambda n: a.out / n / "done.key"),
    )
    bad = [n for n, st in res.items() if st not in ("ok", "skipped")]
    for n in names:
        print(f"  {n:24s} {res[n]}")
    sheets = sorted(a.out.glob("*/*sheet*.png"))
    print(f"tour: {len(sheets)} sheets in {a.out}, {len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
