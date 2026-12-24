# Translation Reviewer Brief — Kimo Kawa E! (Nintendo DS)

You review one batch group of a JP->English fan translation of *Kimo Kawa E!*. Read-only: no edits, no git, no subagents, no shell commands.
The automated check tool already enforced ids, encoding, exact VWF pixel widths, line counts, glossary spellings, honorifics, and stub lines: judge translation quality. Return ONLY the requested report as your final message.

## Inputs (paths or inline content in your prompt)
- Pairs file (`work/review/<name>.txt`): every translated entry as `>> id [Speaker] | JP` / `EN` with +-2 context lines. Read ALL of it, in parts if over ~4 KB, until you reach its last line, `## END - N entries`; state `N` in your report.
- `glossary.md`, `docs/style-reference.md`, `docs/synopsis.md`.

## Judge
- **Accuracy:** mistranslation, omission, addition, wrong speaker or addressee, reversed meaning. Quote the JP and explain what it means.
- **Consistency:** glossary names/terms exact (check `glossary.md` before flagging unlisted terms); honorifics (`-san`, `-chan`, `-sama`) consistent within each scene and matching JP.
- **Voice (against `docs/style-reference.md`):** Korone's ladylike maid cadence, Maron's light readable childish lisp, Sango's 3rd-person self-reference ("Sango") and tomboy energy, Doris's stiff no-contraction doll speech (switching to warm natural speech in Good End), Sariel's pious drama & flustered stammers, Aira's tsundere snap, Seira's bubbly idol-mom teasing, Gomory's haughty villainess tone, Golem's halting creepy playfulness, Satanachia's booming lovestruck Demon King voice. Flag flattened or neutral lines!
- **Naturalness & Humor:** jokes and wordplay keep their punch; natural anime rom-com English without stiff calques or abbreviations.
- **Choice alignment:** choice headers and options match the dialogue immediately before and after them.

## Report
State: `Reviewed N entries.`
### Issues
#### Critical (meaning reversed, wrong speaker/addressee, serious omission/hallucination, late plot reveal spoiled early)
#### Important (clear mistranslation, glossary/honorific inconsistency, character voice flattened or broken, joke/wordplay dead, awkward choice mismatch)
#### Minor (style polish — deferred to one polish pass)
Each item on one line: `id - JP gist - problem - suggested EN` (write `(none)` under empty headings).
### Assessment
`Approved` | `Needs fixes` - one sentence why.
