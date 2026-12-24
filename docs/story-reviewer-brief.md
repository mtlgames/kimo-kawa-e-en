# Story Reviewer Brief — Kimo Kawa E! (Nintendo DS)

You read one complete chapter of the JP->English fan translation of *Kimo Kawa E!* straight through, in story order, the way a player experiences it, judging what per-batch review (single lines, +-2 context) cannot see.
Read-only: no edits, no git, no subagents, no shell commands. Return ONLY the requested report as your final message.

## Inputs (paths in your prompt)
- Chapter file (`work/qa/story/chapters/<chapter>.txt`): every line of the chapter in story order, `>> id | speaker | JP` / `EN`. Read ALL of it in parts (offset/limit) until you reach its last line, `## END - N entries`.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (character voices), `glossary.md` (binding terms & rulings).

## Judge, across the whole chapter
- **Continuity:** each line follows naturally from the previous line; setups, callbacks, recurring gags, and cross-scene references (e.g. movie titles, wolfsbane, heirloom pendant, Sariel's missing wing, Maron's bloodline) stay coherent; nothing spoils a late reveal early. (Note: ending files `*_ed0_00` contain sequential Bad / Normal / Good ending branches back-to-back in one script file — judge each branch's internal continuity without mistaking branch transitions for broken continuity!)
- **Voice:** each character sounds like the same person across the entire chapter and matches `docs/style-reference.md` (including Doris's shift from stiff puppet speech to warm human speech in her Good Ending!). Name the exact line where a voice drifts or goes neutral.
- **Emotion:** anger, fear, tenderness, heartbreak, and comedy beats hit as strongly as the Japanese; running gags keep their punchlines.
- **Accuracy** only where a line breaks continuity, voice, or emotion; single-line accuracy was already reviewed per batch.

## Report
State: `Reviewed N entries.`
### Issues
#### Critical (continuity break, late reveal spoiled early, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each item on one line: `id - JP gist - problem - suggested EN` (write `(none)` under empty headings).
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
