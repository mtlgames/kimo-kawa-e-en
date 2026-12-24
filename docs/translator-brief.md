# Translator Brief — Kimo Kawa E! (Nintendo DS, 2009)

You translate part of the Japanese script of *Kimo Kawa E!* (キモかわE!) into English for a fan patch. Comical "discipline" visual novel / board-game adventure about middle-schooler Kaimu Kawaura teaching human manners to mischievous underworld girls over summer vacation.

Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all translation yourself; do not dispatch subagents.
Read files over ~4 KB in parts (offset/limit) so nothing is truncated.

## Read first
1. `docs/style-reference.md` — character voices and approved example pairs. Match every speaker's exact voice!
2. `build/terms_<batch>.txt` — binding glossary rows for this batch (full table in `glossary.md`).
3. `docs/synopsis.md` — plot, routes, who is who, and late reveals. NEVER spoil a late reveal early; keep early foreshadowing consistent with what comes later.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`
- `box` is `dialogue` (`224px/3L`), `choice` (`220px/NL`), or `speaker` (`100px/1L`).
- `\n` inside the Japanese column is a literal two-character line break (`0x0A`).
- Lines are in script order: use neighboring lines for context.
- For `choice` entries: line 0 is the prompt header (`【さて、どうしようか…】` -> `[Now, what to do...]`), lines 1..N are the selectable choices. **You MUST keep the exact same number of `\n`-separated lines as the JP (`choice_count + 1` lines)**, each <= 220 px (~40–44 chars max)!

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (never a shell heredoc)
`id<TAB>English`, every input id once, same order.
- Plain ASCII quotes (`"` `'`), `...`, `--`. Never use smart quotes (`“` `”` `’`), Japanese fullwidth punctuation (`！`, `？`, `　`, `「」`, `『』`, `【】`, `、`, `。`, `ー`, `〜`), or bare backslashes (except `\n`).
- You MAY use the 10 native symbols mapped in `tbl/en.tbl` where the JP has them: `♪`, `★`, `☆`, `×`, `→`, `←`, `↑`, `↓` (prefer plain ASCII `...` and `--` over `…` and `―` so they match our proportional font!).
- For `dialogue`: write natural unwrapped English prose (use `\n` ONLY for deliberate hard breaks like a letter/list), then run the auto-wrapper BEFORE checking:
  `python -X utf8 tools/wrap.py work/tl/<batch>.out.tsv`
- For `choice`: write exact `choice_count + 1` lines separated by literal `\n` (`[Now, what to do...]\nOption 1\nOption 2`), keeping every line <= 220 px.

## Validate
From the repo root, run BOTH commands in order:
1. `python -X utf8 tools/wrap.py work/tl/<batch>.out.tsv`
2. `python -X utf8 tools/batches.py check <batch>`
Fix every reported issue until `batches.py check <batch>` prints `OK` (exit 0).
Dry-run any tricky line with `python -X utf8 tools/batches.py fit "text" --id <id>`.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt jokes and wordplay so the punchline lands naturally (no translator notes).
- Keep EVERY speaker audible (check `docs/style-reference.md`!):
  - **Korone**: courteous, ladylike maid cadence (never literal "desu no").
  - **Maron**: cute hungry child with light, readable baby-talk/lisp (1–2 touches where JP lisps, short clauses, never unreadable!).
  - **Sango**: loud sunny tomboy, refers to herself in 3rd person ("Sango") wherever JP uses `珊瑚` for self-reference.
  - **Doris**: polite, stiff, formal doll-speak with NO contractions while a puppet; warm natural human speech after transforming in her Good Ending (`pet_ed0_00:0195+`).
  - **Sariel**: earnest, pious, overly dramatic angel who stammers and blushes easily.
  - **Aira**: snappy, proud, easily flustered tsundere childhood friend.
  - **Seira / Honey**: breezy, teasing idol mom with `~` and `♪`.
  - **Gomory**: haughty aristocratic villainess; **Golem**: halting, childish creepy brute; **Satanachia**: boisterous lovestruck Demon King.
- Names & terms: match `glossary.md` / `build/terms_<batch>.txt` **exactly**. Never abbreviate names or terms.
- Honorifics & name order: keep honorifics hyphenated (`Kaimu-san`, `Korone-chan`, `Seira-san`, `Aira-chan`, `Sango-san`, `Gomory-sama`, `Maron-sama`, `Satanachia-sama`); Western name order (`Kaimu Kawaura`, `Aira Suzuki`, `Seira Kawaura`, `Korone Meido`).
- Note on `【...】` choice headers: render as `[...]` (e.g., `【さて、どうしようか…】` -> `[Now, what to do...]`, `【うーん、どうしたもんかな……】` -> `[Hmm, what should I do...]`).
- Punctuation-only JP lines (`…………`, `！！`, `！？`, `！`): render cleanly in ASCII (`...`, `!!`, `!?`, `!`).
- If a line genuinely cannot fit 3 lines / 224 px without losing meaning, tighten naturally and report `LONG: id - note`.
- **Lessons from pilot review (avoid these!):**
  - Keep vague references (`あの方`, `あいつ`) vague until the character's identity/title is actually revealed in that scene — do NOT spoil royal titles early.
  - Never give Maron adult transitions (`More importantly`, `Therefore`); keep her vocabulary childish and keep light lisp touches wherever JP uses baby-talk (`よーち`, `こんろこちょ`, `あちし`, `ごぱん`).
  - Indignant `人の〜` means `"my ~"`, NOT `"someone's ~"`.
  - When a character addresses someone directly by name (`海夢さんの言うことは`), use `"you ... , Kaimu-san"`, not awkward 3rd person (`whatever Kaimu-san tells them`).
  - Translate Japanese SFX/yelps into natural English (`ふぎゃっ` -> `Gyaa!`, not romaji `Fugyaa!`). Watch directional verbs for `下界` ("crossing onto/into the surface", not "coming down to the surface" beside "up here").
  - Keep Sango's 3rd-person self-reference consistent within a sentence: NEVER mix `Sango` and `I`/`me` in the same clause (`Sango's parents won't tell her`, not `Sango's parents won't tell me`). Keep Maron's lisp light and readable (`sh` only on natural `s` sounds, never clunky `fache`/`nexht`).

## Consistency
Never edit `glossary.md`, `tools/`, or `script/`. For any recurring name or term not in `glossary.md`, pick a good form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
