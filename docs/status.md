# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build (not started). Last build: phase 0 setup commit (2026-12-24), no ROM edits applied yet.
- **Done:**
  - Phase 0, setup (`tools/setup_check.py` passes).
  - Phase 1, research and recon: full verified documentation in `docs/re/` (`rom-and-code.md`, `text.md`, `font.md`, `graphics.md`).
  - Phase 2, debug tool: `tools/debug/warp.lua` + `tools/debug/scenes.tsv` (51 cold-boot scenes covering all 6 opening bios, Title, Options, Extras CG/Minigames A & B, Save/Load/Confirm/Erase All/Quick-save Warning/Write Error, Board + Board Config, all 3 Select screens, ADV prologue/2-choice/3-choice/CG/movie/all 6 endings/all 3 credits scripts, all 6 character minigames + spanking tutorial & gameplay), `tools/debug/save.py` + `save_layout.md` (`work/saves/base.dsv` + `work/saves/test_*.dsv`, verified CRC-32 `0x04C11DB7`), and `tools/debug/viewer.lua` + `run_viewer.py` (in-game dialogue + choice string viewer logging `TEXT <id>` at full `desmume-headless` JIT speed). `scene_states.py regen` passed 53/53 (51 scenes + 2 edited save fixtures).
- **Next:** Phase 3 identity build: unpack and repack NitroFS/scripts/ARM9 with no edits and prove byte-identical output against `rom/Kimo Kawa E (Japan).nds` as a test in `tests/`.
- **Known so far:**
  - Header `KIMOKAWAE!`, code `CKWJ`, 256 MiB (`usedRomSize = 0xE0D9224`, ~31.15 MiB free padding), 0 overlays, 0 nested archives, 0 compression across all 3,070 NitroFS files and ARM9 (`0x02000000`, `0x68AD8` bytes, static BSS ends `0x020A0480`, arena-lo literal at `0x02004B14`).
  - Text: 352 `script/*.bin` uncompressed Shift-JIS bytecode files (`[u16 op][u32 size][payload]` from offset 4; 0 parse failures). 9,662 dialogue lines (`0x0034`), 156 choice blocks (`0x0036`), 269 discarded comments (`0x0033`), 848 relative jumps (`0x003E`/`0x004C`/`0x0052`, 100% `pos + int32`), only `\n` (`0x0A`) control code. ARM9 holds 45 speaker names (`0x0205B510` -> `0x02064E64..0x02065013`) and save play-time digits (`０..９`, `：`). Backlog ring buffer is 114 bytes/slot (`0x0202DAC0: mov r1, #0x72`) — expand to `0x100` in Phase 5.
  - Font & renderer: `LC12.NFTR` (11×11 1bpp, Shift-JIS, 6,953 glyphs, no ASCII yet). Both instant (`NNS_G2dTextCanvasDrawText`) and typewriter (`0x02025DDC`) paths natively support 1-byte ASCII + proportional `HDWC` advance widths once mapped in `LC12.NFTR` (patch `DrawText1` `hSpace` at `0x02025D18`/`0x02025EB8` from 2 to 0 and speaker centering at `0x02048618`).
  - Debug tool & save format: Active scene ptr at `0x020a03b8` (C++ vtable at `[sc]`), ScriptVM task at `0x020a03bc` (`vmctx = [vm+0xc0]`, wait state `[vmctx+0x14]`, `strm = [vmctx+0x10]`, `buf = [strm+0x50]`, `cur = [strm+0x54]`), GameMgr at `0x020a02dc` (`TextWindow = [gm+0x14]`, `sys = [gm+0x10]`), RAM save buffer at `0x020a02f4` (`0xC4` bytes: 4×`0x2C` slots + `0x14` system/unlocks). 512B EEPROM (`0x0901`, `KmKwE` header + chained CRC-32).
  - Graphics survey (`docs/re/graphics.md`): 100% of 337 screens + 116 non-character sprite sheets audited (OCR + visual contact sheets + 1:1 zooms). 82 in-scope rows across menus/UI, opening character bios, minigames (incl. `temp/02oka_obj` & `mg10..15` duplicates), 20 speech-bubble/story CGs (`adv_cg_31..48`, `adv_cg_60`, `adv_bg_43`), and 28 credits screens (`stf_00..27`). Title logo kept JP per D5.
  - Boot: logos, character reel, title menu from ~frame 2200 (A = New Game; Start ignored). `tools/routes/boot.txt` ends on the first dialogue box, speaker `海夢（かいむ）`.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
