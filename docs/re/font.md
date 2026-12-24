# Font (`LC12.NFTR`) and text rendering engine

All findings below are **verified** from parsing `LC12.NFTR` and disassembling ARM9 font initialization (`0x0201F970`, `0x02021C70`, `0x02026C98`) and every text-drawing function (`0x02025CB4`, `0x02025F28`, `0x020481C0..0x020486A0`, `0x0204C4C0`, `0x0204C8E4`).

## `LC12.NFTR` format (`verified`)

| Property | Value |
|---|---|
| File | `LC12.NFTR` (NitroFS root, fid 0, 139,812 bytes) |
| Header | `RTFN`, BOM `0xFEFF`, version `0x0101`, 75 blocks |
| `FNIF` (FINF) | `type=0`, `linefeed=11`, `defchar=0`, `def=(l=0, w=11, adv=11)`, `encoding=2` (**Shift-JIS**) |
| `PLGC` (CGLP) | `11 × 11` px cells, `clen=16` bytes/glyph, `baseline=10`, `maxw=12`, `bpp=1`, `flags=0`, **6,953 glyphs** |
| `HDWC` (CWDH) | 1 block covering glyphs `0 .. 6952`. Every glyph currently has `advance = 12` (fixed width); `left` and `width` vary per glyph |
| `PAMC` (CMAP) | 72 linked blocks mapping 6,953 Shift-JIS codes (`0x8140 .. 0xEAA4`). **Single-byte ASCII (`0x20..0x7E`) is not mapped in the original font.** |

## Text rendering architecture (`verified`)

The game uses standard **NitroSystem G2D** (`NNSG2dFont`, `NNSG2dCharCanvas`, `NNSG2dTextCanvas`) wrapped in a custom `TextBox` class (`0x88` bytes, ctor `0x02025AFC`).

There are only **4** text draw call sites in the entire game:

| Call site VA | Function | Canvas size (tiles / px) | Screen position & purpose |
|---|---|---|---|
| `0x0204839C` | `DrawText1` (`0x02025CB4`, `speed=0`) | `14 × 2` (`112 × 16` px) | **Speaker name plate** (instant draw). X computed by `0x02048618`, Y = `0x78 - scroll_y`. |
| `0x0204841C` | `DrawText1` (`0x02025CB4`, `speed=0..N`) | `28 × 14` (`224 × 112` px) | **Dialogue body & backlog** (instant when `speed=0`, typewriter when `speed>0`). X = `0x0A` (10), Y = `0x91 - scroll_y`. |
| `0x02048494` | `DrawText2` (`0x02025F28`, `speed=0`) | `28 × 14` (`224 × 112` px) | **Choice menu** (instant draw). X = `0x11` (17), Y = `0x10` (16), `hSpace=0`, `vSpace=0x15` (21 -> 32 px row pitch). |
| `0x0204C924` | `DrawText1` (`0x02025CB4`, `speed=0`) | `10 × 2` (`80 × 16` px) | **Save/Load play time** (`HH：MM`, instant draw). X = `0x3E` (62), Y = `0x8B` (139). |

### Native VWF & single-byte ASCII support (`verified`)

1. **Instant path (`speed == 0`):** Calls `NNS_G2dTextCanvasDrawText` (`0x02021374`), which decodes characters via `NNSi_G2dFontGetCharCodeShiftJIS` (`0x020217B8`, bound at `0x0201F988` from `0x0205B318[2]`).
   - `0x020217B8` checks `0x81 <= b < 0xA0 || b >= 0xE0`: if true, reads 2 bytes (`(b0<<8)|b1`); otherwise reads **1 byte** (`0x00..0x80` or `0xA0..0xDF`) and advances pointer by 1.
   - Advances X by `HDWC.advance + hSpace`.
2. **Typewriter path (`speed > 0` in `DrawText1` `0x02025DDC..0x02025ED0` and `DrawText2` `0x02026050..0x0202614C`):**
   - Checks `0x0A` (`\n`): resets `cursor_x = 0`, adds `0x0E` (14 px) in `DrawText1` or `vSpace + 11` in `DrawText2` to `cursor_y`.
   - Checks Shift-JIS lead byte (`0x81..0x9F` or `0xE0..0xFC`) + trail byte (`0x40..0xFC`); otherwise passes single byte (`0x20..0x7E`) directly to `NNS_G2dCharCanvasDrawChar` (`0x02020B6C`).
   - `0x02020B6C` draws the glyph and **returns `HDWC.advance` in `r0`**.
   - `0x02025EB4..0x02025EBC` updates `cursor_x = cursor_x + r0 + 2` (`+ hSpace` in `DrawText2`).

### Engine quirks to patch in Phase 5 (`verified`)

1. **Extra `hSpace = 2` px in `DrawText1`:**
   - Instant path: `0x02025D18: mov r0, #2` (`str r0, [r7, #0x24]`)
   - Typewriter path: `0x02025EB8: add r0, r0, #2`
   - `DrawText2` (choices) already passes `hSpace = 0` (`0x02048468: mov r3, #0; str r3, [sp, #8]`).
   - Patching `0x02025D18` and `0x02025EB8` from `#2` to `#0` (or `#1`) makes all 3 text draw paths honor `HDWC.advance` directly (keep fullwidth `０..９`/`：` advance at 14 if save screen needs original spacing, or check save screen in Phase 5).
2. **Speaker name X-centering (`0x02048618`):**
   - Calls `0x020261F8` (`NNS_G2dTextCanvasGetTextWidth` wrapper) to get pixel width, divides by `12` (`0x2AAAAAAB`), and uses a 7-case switch returning `X = 49, 42, 35, 28, 21, 14, 7` (for 1..7 fullwidth glyphs in the 112 px canvas).
   - With proportional English VWF, dividing by 12 mis-centers names. Patch `0x02048618` to compute `max(0, (112 - width) // 2)` directly from `0x020261F8`'s pixel width!
   - Also check `0x02048624` (`0x020261F8` -> `0x0201FAE0`): verify whether `hSpace` is initialized on the name canvas before `0x02048618` runs (since `DrawText1` sets `[r7, #0x24]` inside `DrawText1`, after `0x02048618`!).
3. **No automatic line wrapping:** The engine only wraps on explicit `0x0A` (`\n`). English must be pre-wrapped using the exact pixel widths from our `LC12.NFTR` `HDWC` table against the measured box width in Phase 5.
4. **Line height:** `vSpace = 3`, `linefeed = 11` -> `14` px per line (`0x0E` in `0x02025E20`). Canvas height is `112` px (dialogue box visible area holds 3–4 lines; exact visible pixel width/height to be measured in-game during Phase 5 width gate).

## Recommended Phase 5 font & engine spike plan

1. Add a `PAMC` type-0 direct CMAP block for `0x0020 .. 0x007E` (95 ASCII glyphs, plus any needed accented/typographic symbols if desired) to `LC12.NFTR`, using an open-licence crisp 11 px pixel font (`docs/fonts.md`) with proportional `HDWC` `(left, width, advance)` values.
2. Patch `0x02025D18` (`mov r0, #0`) and `0x02025EB8` (`add r0, r0, #0`) for clean VWF kerning across instant + typewriter modes.
3. Patch `0x02048618` to center speaker names by exact pixel width `(112 - px) // 2`.
4. Patch `0x0202DAC0` (`mov r1, #0x100`) to double the backlog entry buffer from 114 to 256 bytes.
5. Verify all 4 text sites (speaker, dialogue typewriter + instant + backlog, choices, save-screen play time) in cold-boot DeSmuME shots.
