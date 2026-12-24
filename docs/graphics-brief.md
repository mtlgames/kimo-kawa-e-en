# Graphics Brief — Kimo Kawa E! (Nintendo DS)

You redraw Japanese text drawn as graphics (menus, tutorials, banners, character bios, speech-bubble CGs, credits) in English for the *Kimo Kawa E!* fan translation.
Work ONLY on the group(s) named in your dispatch, one at a time in order. Do all drawing yourself; do not dispatch subagents.

## Read first
1. `work/gfx/<group>.txt` — your group's exact asset stems, original PNG paths (`work/gfx/orig/<group>/...`), sizes, cell counts, and notes.
2. Pilot example: `gfx/adv_hud.tsv` and `tools/gfx_adv_hud.py`, plus the shared library `tools/gfx.py` (READ `tools/gfx.py` carefully so you use its exact helpers!).
3. `glossary.md` and `docs/fonts.md` — match glossary names/terms **exactly** (including Western name order, hyphenated honorifics, full words with NO abbreviations unless impossible to fit), and use **ONLY** the open-licence fonts in `fonts/` exposed via `tools/gfx.py` (`sans`, `sans-b`, `narrow`, `narrow-b`, `round`, `display`, `display-eb`, `impact`, `hand`, and `draw_pixel_text` for <=11px sprite labels!). Never use `C:/Windows/Fonts`.

## You may write ONLY
- `gfx/<group>.tsv` (the Japanese -> English translation table for your group)
- `tools/gfx_<group>.py` (must define `def build() -> int:` which generates every output PNG via `gfx.save_out_bg` / `gfx.save_out_cell`!)
- `gfx/out/<group>/...` (output RGBA PNGs matching the exact original filenames and pixel dimensions!)
- Temporary inspection sheets under `work/gfx/check_<group>_*.png` (so you can visually inspect your own work!).
**NEVER** edit `tools/gfx.py`, `tools/nitro_gfx.py`, `tools/build.py`, `glossary.md`, `script/`, or another group's files. Do not run the emulator or git commit.

## Workflow per group
1. **Inspect EVERY original asset at 1:1 / 2x zoom BEFORE writing code!**
   - For BG screens (`work/gfx/orig/<group>/*.png`): make a contact sheet or read the PNGs directly so you see every single Japanese label, its exact pixel coordinates, text color, outline color, and background (flat vs gradient vs artwork).
   - For Sprite sheets (`work/gfx/orig/<group>/<stem>/cNN.png`): check EVERY cell `c00..cNN` (make a labeled contact sheet!) — skip cells that have NO Japanese text (icons, frames, arrows, numbers, already-English labels like `BGM`/`SE`/`OK`), and redraw ONLY cells that contain Japanese text! Save ONLY the cells you actually modified (or all cells if needed, keeping unmodified cells pixel-identical to original; `tools/gfx.py` imports every `cNN.png` present in `gfx/out/<group>/<stem>/`).
   - Also check `docs/re/graphics.md` for your group's row notes (note: always trust the actual zoomed original PNG over summary text in `graphics.md` — e.g. `adv_menu` `c02` says `すすむ`, not `バックログ`!).
2. **Choose consistent styling per label class:**
   - Match the original's color, outline/shadow, weight, and placement.
   - Use `gfx.clear_rect(..., mode="solid"|"vgrad"|"hgrad"|"transparent")` on flat/gradient pills & buttons; use `gfx.inpaint_mask(...)` when Japanese text sits over artwork, clouds, or gradients so zero strokes remain and zero artwork is destroyed!
   - For tiny labels (<=11 px tall), use `gfx.draw_pixel_text` (our crisp 11px pixel bitmap font) OR `gfx.draw_ttf_text(..., aa=False, alpha_thresh=90)` so small letters stay razor-sharp in 8bpp NDS palettes!
   - Keep full words (`narrow-b` / `xscale=0.85..0.95` before ever abbreviating).
   - **Transparent sprites (`cNN.png`):** keep background alpha = 0 (`(0,0,0,0)`) everywhere outside the sprite art; never introduce opaque halos around transparent cells!
   - **Fixed-palette check:** `nitro_gfx.import_bg` / `import_cells` maps edited pixels to the nearest color in the original `.NCLR` palette! After generating your outputs, verify that your colors survive quantization cleanly by running a dry-run roundtrip check via `nitro_gfx` (print any errors or test re-rendering the quantized image!).
3. **Verify offline (REQUIRED):**
   - Run `python -X utf8 tools/gfx.py --group <group>` and confirm exit 0.
   - Verify EVERY generated PNG imports cleanly into the original ROM via `nitro_gfx.import_bg` / `import_cells` AND render a side-by-side `ORIG | QUANTIZED_EN` compare sheet (using the quantized re-rendered result so you see EXACTLY what the Nintendo DS will display!) and visually inspect it with `read_file`!
   - Confirm: zero Japanese text left behind, zero clipped letters, zero unreadable mush, zero damaged art outside text areas!

## Report (your final message)
Per group: files/cells generated, any skipped cells (no JP text), any quantization/fit notes, and any `NEW TERM: jp -> en` lines.
