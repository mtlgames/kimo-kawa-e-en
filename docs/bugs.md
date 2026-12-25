# Playtest log & bugs

Release-candidate playtesting performed turn-by-turn with `$SKILL/scripts/play.py` on `build/kimokawae_en.nds` (SHA-1 `2220104e17863ebfd450099bd6d313c7fa0b9289`) across all 11 chapters, menus, save/load, board gameplay, minigames, extras, and credits.

## 2026-12-25 — Release Candidate Playtest (build `2220104e17863ebfd450099bd6d313c7fa0b9289`)

### Chapters & Systems Covered

| Chapter / Area | Session | Start | Result |
|---|---|---|---|
| Ch 01: Prologue, Title, Options, ADV Menu & Backlog | `work/playtest/ch01_prologue` | Cold boot (`--wait 2250`) | Pass — Title menu, Options sliders/Help toggle, New Game, Prologue dialogue, Honey's handwritten note (`adv_bg_43`), ADV Menu (`Back`/`Next`/`Skip`/`Window`), and red-text Backlog scroll all verified |
| Ch 02 & Ch 04: Continue/Load, Sugoroku Board, Board Config & Live Quarrel | `work/playtest/ch02_board_sav` | Cold boot + `--sav work/saves/test_full_maxtime.dsv` | Pass — Continue -> Slot 1 (`10 Run`, `Late Night`, `99 : 59`), Board (`14 Day`), `Game Config` (`Quick-Save`/`Options`/`To Title`/`Back`), die roll -> live Heroine Quarrel event (`com_kka_*`) |
| Ch 02 & Ch 03: Course Select, Character Select, Movie Select & Movie Date | `work/playtest/sel_course`, `sel_movie`, `ch03_movie` | Fresh RC states | Pass — `Character Select`, `Course Select`, and CineTown 6 movie listings (`The Magic Bubble`, `Sea of Love`, `Bio Danger`) all clean |
| Ch 05: Hidden Pair 3-Choice Event (`com_ksc_00`) & Speech-Bubble CG (`com_ssg_00`) | `work/playtest/ch04_choice3`, `ch05_cg` | Fresh RC states | Pass — Selected `Cheer for Korone` and verified matching branch dialogue; Sango's Mountain Camp wild-veggie scene clean |
| Ch 06: Korone Route Ending & `Dash & Catch` Minigame | `work/playtest/ch06_korone`, `mg_korone` | Fresh RC states | Pass — Ending dialogue, tutorial (`1/3`), and gameplay (`Dodge the puddles and make her run!`, `Near`/`Far`, `Here we go!`, `Dash`/`Jump`/`Dash`) clean |
| Ch 07: Maron Route Ending & `Tebasaki in Peril` Minigame | `work/playtest/ch07_maron`, `mg_maron` | Fresh RC states | Pass — Ending dialogue, tutorial (`1/4`), and gameplay (`Protect him!`, `Wait up!!`, `Prefers meat!`, `Chomp`) clean |
| Ch 08: Sango Route Ending & `The Worth of Money...` Minigame | `work/playtest/ch08_sango`, `mg_sango` | Fresh RC states | Pass — Ending dialogue, tutorial (`1/3`), and gameplay (`Money to Collect`, `Pick Up`/`Drop`, `Start`/`Goal`) clean |
| Ch 09: Doris Route Ending & `Cast-Off` Minigame | `work/playtest/ch09_doris`, `mg_doris` | Fresh RC states | Pass — Ending dialogue (doll speech preserved), tutorial (`1/3`), and gameplay (`90 sec`) clean |
| Ch 10: Sariel Route Ending & `Quick Treatment!` Minigame | `work/playtest/ch10_sariel`, `mg_sariel` | Fresh RC states | Pass — Ending dialogue, tutorial (`1/3`), and gameplay (`Cut`/`Bruise`, `60 sec`, `OK`) clean |
| Ch 11: Aira Route Ending, `Stretching Exercises`, `Spanking!`, Extras & Credits | `work/playtest/ch11_aira`, `mg_aira`, `mg_spanking`, `ext_cg`, `ext_minia`, `ch12_credits` | Fresh RC states | Pass — Ending dialogue (with `♪`), `Stretching Exercises` (`10 sec`), `Spanking!` (`Left: 3`, `Power`, `Touch`), Extras CG viewer (`Wolfsbane` full-res speech bubble), Extras Minigames list, and Credits roll (`Masaki Mori`, `Amimi`, `□SPRITE□`, `Aoi Takashiro`, etc.) all clean |

### Issues

- [x] (fixed in `95c7b50fc03640260cf81357540373a849412c3b`) 2-pass visual QA on RC re-tour — graphics — `mg_spanking_play/sheet_top` (`10..15pen_bg_up`): `_clear_bubble_text` leaked past the lower-left speech-bubble border and painted white over the miniature orange `Touch` icon above the `!` button. Fixed via flood-fill containment in `tools/gfx_mg_pen.py`, rebuilt `gfx/out/mg_pen/`, re-toured all 51 sheets, and passed 2-pass `vqa.py` (`6/6` verdicts, `0` issues).
- [x] (ruled non-bug) `stf_01` credits `□SPRITE□`: verified against original JP `gfx/credits.tsv` (`□ＳＰＲＩＴＥ□`) — intentional hollow-square artist name, not a missing glyph.
