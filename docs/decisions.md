# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 are the owner's standing answers, given in the run's instructions rather than per question.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-24 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western name order (given name first) |
| D2 | 2026-12-24 | Romanization source for names | official, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-24 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-24 | Abbreviations | engine work first (default), abbreviate | Skill default, not ruled on by the owner: engine work first, abbreviate only as a flagged last resort |
| D5 | 2026-12-24 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version |
| D6 | 2026-12-24 | Specs and plans | need approval, pre-approved | Pre-approved: go through every checkpoint without asking. No release is created and the repo stays private; the run ends at a verified release zip |
| D7 | 2026-12-24 | Saves or savestates from the user | - | None provided; the debug tool is built as usual |
| D8 | 2026-12-24 | Review agent | claude, codex, opencode, antigravity | `antigravity:gemini-4-neon-high` through the skill's `review_agent.py` / `vqa.py`; a harness prompt that names another wins |
| D9 | 2026-12-25 | Publish v1.0 | - | Owner played the build, said "all good", and asked to publish: repo public, GitHub release v1.0. Replaces the "stays private" part of D6 |
