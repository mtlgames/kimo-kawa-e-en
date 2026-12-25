# Visual-QA reviewer brief - Kimo Kawa E! (NDS)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text.
- When something looks wrong, compare with the right-hand original Japanese twin when paired. If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Check every Yes/No prompt, selection box, menu row, name plate, minigame tutorial/HUD, credits card, and speech bubble closely.

## Judge
An `issue` is any of:
- Japanese still visible (outside the explicitly waived standing non-bugs below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a nameplate, a speech bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout defects: a cursor or icon covering a letter; two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge; Japanese pixels left beside English;
- a list whose entries open a detail view (CG gallery, minigame tutorials) with no opened entry on the sheet (`issue`: "detail view not toured");
- a name or term that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- the game's title logo (`キモかわE!`, on Title screen and Credits finale `stf_29`) is intentionally kept Japanese (Decision D5: no official English logo exists);
- environmental background art signage that is part of scenic illustrations (`風間駅` station sign, `不法投棄禁止` wall sign, `シネタウン6` cinema marquee, `魔界` gate sign, `おもちゃ` toy shop banner, `ころね` dog bowl) is intentionally kept as world art;
- the faint diagonal decorative repeating Japanese wallpaper texture behind the `warning01..03` error boxes is part of the original background wallpaper (only the readable error message inside the box is translated);
- miniature ~32x24 px CG gallery thumbnails on the `extra_cg` grid are too tiny for readable speech bubbles (all 20 full-size story CGs are reviewed separately at full resolution);
- on `extra_cg` / `extra_minia` / `extra_minib` / `option` / `save_menu` / `load_menu` / `board_pt1`, NDS dual-screen frames stack the 256x192 top screen above the 256x192 bottom touch screen (256x384 per frame);
- empty narration speaker slot `speaker:44` intentionally draws no speaker name in the nameplate box (matches JP);
- on `credits_2` (`stf_21`), the SuperSweep corporate logo is a company trademark kept alongside the translated composer credits;
- on the board and ADV top-screen HUDs, the engine draws the dynamic day digit in the circle to the left of the static `日目` -> `Day` tile (`0 Day`, `14 Day`), matching the original Japanese layout;
- minigames listed in `Extras -> Minigames` (`extra_minia`, `extra_minib`) have their full tutorials and gameplay toured in dedicated `mg00..mg05` and `mg_spanking_*` sheets;
- on Korone's `Dash & Catch` minigame, the three orange round buttons feature cartoon running/jumping stick-figure icons above the English `Dash`/`Jump`/`Dash` labels (not kanji).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
