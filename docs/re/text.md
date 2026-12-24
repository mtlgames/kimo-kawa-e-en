# Text engine, scripts, encoding, pointers, and control codes

All findings below are **verified** by parsing all 352 `script/*.bin` files (0 parse errors) and disassembling the ARM9 script VM (`0x02026E88..0x0202EBAC`), opcode table (`0x0205B960`), and speaker/save tables.

## Encoding & control codes (`verified`)

- **Encoding:** Standard **Shift-JIS (CP932)** everywhere (scripts and ARM9).
  - All 9,662 dialogue strings and 156 choice blocks decode cleanly as CP932 with **0** decode failures.
  - Single-byte ASCII (`0x20..0x7E`) is natively supported by both the NitroSystem Shift-JIS decoder (`0x020217B8`) and the custom typewriter loop (`0x02025E3C..0x02025E90`) once mapped in `LC12.NFTR` (see `docs/re/font.md`).
  - Original JP scripts contain 5 stray single-byte ASCII characters (`!`: 2, `1`: 1, `?`: 2).
- **Control codes:** **Only `0x0A` (`\n`, line break)** (8,634 occurrences across scripts). There are no variable substitution codes, color tags, ruby tags, or wait codes embedded inside strings.

## Script bytecode format (`script/*.bin`, `verified`)

- **Location:** 352 files in `script/*.bin`, total 931,398 bytes, uncompressed.
- **Header:** 4-byte `u32` = `0x00000000` in all 352 files.
- **Command stream:** From byte offset `0x04` to EOF, consecutive variable-length records:
  - `u16 opcode` (`0x0010 .. 0x0078`; 85 unique opcodes used in ROM)
  - `u32 size` (total byte length of this record including the 6-byte header, `>= 6`)
  - `u8 payload[size - 6]`
- **Opcode dispatch table in ARM9:** `0x0205B960 .. 0x0205BB00` (105 `u32` function pointers indexed by `opcode - 0x10`, covering `0x0010 .. 0x0078`).

### String-bearing opcodes (`verified`)

Every caller to the VM string reader `0x0202EA14` (7 total callers in ARM9) was inspected:

| Opcode | Handler VA | Count | Payload format | Purpose / translatable? |
|---|---|---|---|---|
| `0x0033` | `0x02027904` | 269 | `u8 len`, `char[len]`, `0x00` | Scene title / comment. Handler reads and discards it — **never displayed** (`skip` / keep as-is). |
| `0x0034` | `0x02027918` | 9,662 | `u32 speaker_id`, `u8 len`, `char[len]`, `0x00` | **Dialogue box text** (max 98B, max 4 lines, max 20 fullwidth chars/line in JP). Displayed via `0x02048C50`/`0x02048C60` and pushed to backlog (`0x0202EB7C`). **Translate.** |
| `0x0035` | `0x020279BC` | 9,668 | (empty, size 6) | Wait for player input / end of dialogue box. |
| `0x0036` | `0x020279C4` | 156 | `u32 choice_count` (2 or 3), `u8 len`, `char[len]`, `0x00` | **Choice menu** (`\n`-separated: line 0 = header prompt e.g. `【さて、どうしようか…】`, lines 1..N = options; max 99B, max 4 lines in JP). Displayed via `0x02048D14` -> `0x02025F28`. **Translate.** |
| `0x003F` | `0x02027AC0` | 92 | `u8 len`, `char[len]`, `0x00` | Load & jump to another `script/<name>.bin` (`0x0202EAFC`). **Do not translate.** |
| `0x0041` | `0x02027B1C` | 0 | `u8 len`, `char[len]`, `0x00` | Push call state + load `script/<name>.bin` (unused in ROM). |
| `0x004D` | `0x02027E40` | 118 | `u8 len`, `char[len]`, `0x00` | Conditional load `script/<name>.bin`. **Do not translate.** |
| `0x0053` | `0x02027AC0` | 509 | `u8 len`, `char[len]`, `0x00` | Load `script/<name>.bin` (shares handler with `0x003F`). **Do not translate.** |
| `0x006C` | `0x02028598` | 0 | `u32 speaker_id`, `u32 se_id`, `u8 len`, `char[len]`, `0x00` | Dialogue + sound effect (0 occurrences in ROM). |

### Intra-script jump opcodes (`verified`)

Every caller to the VM stream seek function `0x0202EAB8` (3 total callers in ARM9) was inspected and verified across all 352 scripts:

| Opcode | Handler VA | Count | Payload format | Semantics |
|---|---|---|---|---|
| `0x003E` | `0x02027A90` | 327 | `int32 rel_offset` | Unconditional jump |
| `0x0040` | `0x02027AE4` | 0 | `int32 rel_offset` | Push state + jump (unused) |
| `0x004C` | `0x02027DFC` | 89 | `int32 rel_offset` | Conditional jump (`if state[0x40] != 0`) |
| `0x0052` | `0x02027A90` | 432 | `int32 rel_offset` | Unconditional jump (shares handler with `0x003E`) |

- **Jump target math:** `target_pos = cmd_start_pos + int32(rel_offset)`.
- **Verification:** **848 / 848 (100%)** jumps across all 352 scripts land on an exact command boundary (including 5 negative backward jumps; 0 misses).
- **Insertion requirement:** Whenever any string's byte length changes during re-insertion, every `0x003E`/`0x0040`/`0x004C`/`0x0052` relative offset in that script file **must** be recomputed from the new command positions (`new_target_pos - new_cmd_pos`).

### Length & buffer limits (`verified`)

1. **Per-string byte length:** Stored as `u8 len` (`0..255` bytes, excluding the trailing NUL). Dialogue (`0x0034`) and choice (`0x0036`) strings are returned by `0x0202EA14` as direct pointers into the loaded script buffer — no fixed copy buffer for the dialogue box itself.
2. **Backlog ring buffer (CRITICAL):** Initialized at `0x0202DAC0`:
   - `0x0202DAC0: mov r1, #0x72` (**114 bytes per slot**)
   - `0x0202DAC4: mov r2, #0x80` (128 slots = 14,592 bytes)
   - `0x0204657C` (`Backlog::push`) copies `speaker + NUL + dialogue` (`strlen(speaker) + 1 + strlen(dialogue)` bytes, truncated via `& 0xFF` per string, with NO bounds check against `0x72`!) directly into the 114-byte slot!
   - **Fix plan (Phase 5):** Patch `0x0202DAC0` from `mov r1, #0x72` to `mov r1, #0x100` (256 bytes/slot, 32 KiB total heap), eliminating any backlog overflow for English strings up to 255 bytes.

### Script reachability (`verified`)

- 40 script filenames are referenced directly as string literals in ARM9 (`map_blk_01..15`, `map_pt1_01`, `map_pt2_01..03`, `map_pt3_01..06`, `com_prg_00`, `com_ido_01`, `com_idg_00`, `min_com_00..05`, `min_chr_00..05`).
- BFS over `0x003F`/`0x004D`/`0x0053` transitions reaches **337 / 352** script files.
- Remaining 15 files:
  - `script/com_eig_00.bin` (9 lines, movie event — translate; verify trigger during Phase 2/8).
  - `script/map_pt3_00.bin` (0 text commands).
  - `script/utl_00.bin .. utl_12.bin` (13 developer debug/flag-setter utility scripts, e.g., `しつけ１００ 感情値１００にセットしました`, 69 entries total across dialogue and choices — extracted into `script/adv/utl_*.json` and tagged in `notes`; translate or list in `script/keep_jp.txt`).

## ARM9 text ranges & pointer tables (`verified`)

Full scan of `arm9.bin` (`0x02000000 .. 0x02068AD8`) and all callers of text-rendering functions (`0x02025CB4`, `0x02025F28`):

1. **Speaker name pointer table:** `0x0205B510 .. 0x0205B5C3` (**45 `u32` pointers**, indices `0 .. 44`; 41 used in scripts).
   - Referenced at `0x020279B8` (opcode `0x0034`) and `0x02028638` (opcode `0x006C`).
   - String pool: `0x02064E64 .. 0x02065013` (45 NUL-terminated Shift-JIS strings, 0..14 bytes each):
     - `0`: `コロネ`, `1`: `まろん`, `2`: `珊瑚（さんご）`, `3`: `ドリス`, `4`: `サリエル`, `5`: `姶良（あいら）`, `6`: `海夢（かいむ）`, `7`: `聖羅（せいら）`, `8`: `サタナキア`, `9`: `ゴモリー`, `10`: `テバサキ`, `11`: `ゴーレム`, `12`: `アナウンサー`, `13`: `生徒`, `14`: `男の子`, `15`: `女の子`, `16`: `男`, `17`: `女`, `18`: `ふたり`, `19`: `みんな`, `20`: `お地蔵様`, `21`: `アナウンス`, `22`: `担任`, `23`: `生徒`, `24..29`: `生徒Ａ..Ｆ`, `30`: `女子生徒Ａ`, `31`: `幼稚園児`, `32..33`: `幼稚園児Ａ..Ｂ`, `34`: `ウサギ`, `35`: `くま`, `36`: `いぬ`, `37`: `ねずみ`, `38`: `りす`, `39`: `あひる`, `40`: `ねこ`, `41`: `フランス人形`, `42`: `？`, `43`: `！`, `44`: `""`.
   - Many English speaker names will fit in-place in `0x02064E64..0x02065013` (especially once 1-byte ASCII is used, e.g. `Kaimu` = 6B vs `海夢（かいむ）` = 15B); if total pool exceeds the 432-byte original region, relocate to the appended autoload block at `0x020A0480` and update the 45 pointers at `0x0205B510`.
2. **Save/Load play-time formatter (`0x0204D008`):**
   - Fullwidth digits `０`..`９` at `0x0205C98C` (10 × 3-byte NUL-terminated entries) and `：` at `0x02067B68`.
   - Formats `HH：MM` into `[r4 + 0xF8]` and draws via `0x02025CB4` at `0x0204C924`. Keep native digits/colon (or use ASCII if spacing is verified on the save screen).
3. **No other Japanese strings exist in `arm9.bin` or `bin/*.bin`** (verified by unmasked Shift-JIS scans of ARM9 `.rodata`/`.data` and all 28 `bin/*.bin` files, plus CP932/UTF-16LE character-name searches across all of `arm9.bin` in `tests/test_extract.py`).
4. **NDS cartridge icon/banner (`iconBanner`):** All 6 UTF-16LE title slots (JP/EN/FR/DE/IT/ES at `0x240..0x83F`) contain `キモかわE!\nGenterprise` (non-script DS home-menu title; optional update in Phase 7).

## Extracted format & tables (`verified`)

- **Tables:** `tbl/jp.tbl` (all 6,953 `LC12.NFTR` Shift-JIS codes + `0A=\n` + ASCII `0x20..0x7E`, 100% bijective) and `tbl/en.tbl` (`0A=\n` + ASCII `0x20..0x7E` minus `\` + 10 native `LC12.NFTR` symbols: `…`, `―`, `♪`, `★`, `☆`, `×`, `→`, `←`, `↑`, `↓`), decoded/encoded via `tools/tbl.py`.
- **Extracted JSONs (`tools/extract.py`):** 311 files, 9,863 entries total (`script/speakers.json`: 45 speakers; `script/adv/<stem>.json`: 310 scripts holding 9,662 dialogue + 156 choice entries, with `0x0033` comments preserved as non-translatable file metadata). All 9,863 IDs (`speaker:00..44`, `<stem>:0000..`) match `tools/debug/run_viewer.py` and roundtrip byte-exact back to the original ROM binaries (`tests/test_extract.py`).
