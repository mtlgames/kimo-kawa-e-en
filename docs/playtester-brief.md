# Playtester brief - Kimo Kawa E! (NDS)

You play a translated build turn by turn and report what a player would trip over. Play only: no edits to the
repo, no git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, so it survives if your run stops early; then return the whole report
as your final message. If the write is refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM (`build/kimokawae_en.nds`), a session dir of your own (`work/playtest/<chapter>`), and a goal. Optional:
  `--sav` (a stage save; preferred, it survives rebuilds) or `--state` (a fresh state made on the same build). A
  savestate from an older build can show stale or garbled text: when the first screens of a `--state` start look wrong,
  say so instead of filing them.
- Turn budget (default 80 calls). Stop at the goal or the budget, whichever comes first.
- Genre notes from this file's last section, and `glossary.md` for names.
- `docs/bugs.md` if it exists: known bugs. Don't report an open one again; do report a ticked one that is back.

## The loop
```
python -X utf8 "$SKILL/scripts/play.py" SESSION --rom build/kimokawae_en.nds --wait 2250   # cold boot to title
python -X utf8 "$SKILL/scripts/play.py" SESSION a                                          # press A, wait 60 frames
python -X utf8 "$SKILL/scripts/play.py" SESSION a a a --gap 180 --every 60                 # dialogue pages
python -X utf8 "$SKILL/scripts/play.py" SESSION --back 2                                   # undo 2 steps
```
Each call prints one PNG path (512x768 upscaled x2: top screen y=0..383, bottom touch screen y=384..767). Read that
PNG, then decide the next press. Never read a PNG in the same batch of tool calls as the command that makes it.
- NDS touch: tap with `T<X>,<Y>`, straight off the 512x768 shot (bottom screen is y=384..767); hold with `"T80,724*30"`.
- One to four presses per call. Batch presses only on a screen you understand; on a new screen, press once and look.
- Typed text: if a box is still filling, call again with `--wait 60`. A press while text types completes the page
  instead of advancing; check the next shot before pressing again.
- Long dialogue and cutscenes: batch A presses with a `--gap` long enough for a page to type out, plus `--every`
  so no page goes unread (sheets of 12 frames each; read all of them).
- `--back` then a replay reuses the step numbers and overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row after different inputs): try B, tap bottom screen, then `--back` and take
  another path. Note it in the report if a real player would get stuck too.

## Watch for (each shot)
- Japanese left on screen (note standing non-bugs below); garbage or missing glyphs; text clipped by or spilling out
  of its box; a line cut mid-word, a page ending mid-sentence, an empty box where text belongs.
- English that reads wrong: typos, a name that differs from `glossary.md`, a menu label that doesn't say what the
  option does (check by choosing it), a choice whose answer doesn't match the question.
- Freezes, black screens, a cursor that doesn't move, input that does nothing.

## Genre notes (Kimo Kawa E! — NDS visual novel + sugoroku board + touch minigames)
- **Cold boot & Title:** Logos + character intro reel play until ~frame 2200 (Start does not skip the intro reel).
  Title menu takes D-pad Up/Down + A (or touch) — Start is ignored.
- **Title menu items:** New Game, Continue, Extras (CG Gallery & Minigames), Options (text speed, BGM/SE/Voice, Help).
- **ADV dialogue controls:**
  - `A` (or tap bottom screen): finish typing / advance to next dialogue box.
  - `Y` or bottom-right HUD `Menu` button: open ADV menu (Text Log / Skip / Auto / Window Off / Options / Save / Title).
  - `L` or bottom-left HUD button: open Backlog (Text Log); `Up`/`Down` scrolls, `B` closes.
  - Choices: D-pad `Up`/`Down` + `A` (or tap the choice bar on the bottom screen).
- **Board (Map) controls:**
  - Tap the die / press `A` to roll the sugoroku die and move across Kazama Town; choose branch arrows with D-pad + `A`
    (or touch).
  - Tap bottom-right `Menu` button (or `Start`/`X`) to open Board Config (Quick-Save, Options, Status, Title).
- **Minigames:** Touch-driven tutorials (`Tap / A` to advance through tutorial pages) and stylus-driven gameplay
  (dragging, tapping, rubbing on the bottom screen).
- **Standing non-bugs (do not file):**
  - Title logo `キモかわE!` on Title screen and final credits card is intentionally kept Japanese (Decision D5).
  - Scenic background art signs (`風間駅`, `不法投棄禁止`, `シネタウン6`, `魔界`, `おもちゃ`, `ころね` dog bowl) and
    SuperSweep trademark logo in credits are kept as original artwork.
  - Dynamic day number sits in the HUD circle left of static `Day` (`0 Day`, `14 Day`), matching the JP layout.

## Report
### Route
What you reached, steps used, last step number (so the controller can resume from `SESSION/NNNN.<state>`).
### Issues
Most severe first, one checklist line each (the controller files them with `play.py --export`):
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`. Cite the step whose shot shows it
(`step 0038-0050` for a range). Severity: blocker (freeze, can't progress), text (Japanese, overflow, garbage,
wrong name), wording (reads badly, misleading).
### Notes
Controls and screens learned (which button confirms, how to end a turn), for the next playtester.
