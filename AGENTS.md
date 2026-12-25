# Kimo Kawa E! (Nintendo DS) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `<SKILL_DIR>/SKILL.md`). `python tools/skill.py` prints its directory. Read SKILL.md before ROM, text or QA work.

## Commands (run from repo root, in a POSIX shell: Git Bash on Windows)
- Build:    `python -X utf8 tools/build.py`  -> build/kimokawae_en.nds (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/kimokawae_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- States:   `python -X utf8 "$(python tools/skill.py)/scripts/scene_states.py" regen tools/debug/scenes.tsv --rom "rom/Kimo Kawa E (Japan).nds" --warp tools/debug/warp.lua --out work/states --jobs 4 --sav-cases "work/saves/test_*.dsv" --sav-route "2350 -;6 down;30 -;6 a;60 -;6 a;60 -;6 a;240 -" --sav-flag 0x020a03b8=0x020651d0`
- Viewer:   `python -X utf8 tools/debug/run_viewer.py --rom build/kimokawae_en.nds --out work/qa/viewer --ids 0:20 --sheet`
- Human QA: `python -X utf8 "$(python tools/skill.py)/scripts/humanqa.py" serve --orca --rom build/kimokawae_en.nds --play-arg=--strings=build/strings.tsv --play-arg=--hook=tools/debug/textlog.lua --play-arg=--text-convert=tools/textcov.py:convert` (reports name the dialogue or choice on screen; not menus or graphics text)
- Release:  `python -X utf8 tools/release.py --version X.Y`  (patch + verify; written in phase 9 from the skill's `assets/release.py`; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Setup check: `python -X utf8 tools/setup_check.py` (phase 0: doctor + guard + smoke)
- Fresh clone: `git config core.hooksPath tools/hooks`, `pip install ndspy pillow numpy capstone keystone-engine pytest`, then `fetch_emu.py desmume` from the skill's scripts.

## Paths
- Original ROM: `rom/Kimo Kawa E (Japan).nds` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`).
- Emulator: `tools/desmume/desmume-qa/` (DeSmuME QA fork, latest release, installed one in `tools/desmume/SOURCE.txt`, https://github.com/mtlgames/desmume/releases; gitignored). Default settings; copy of the ini in `tools/emu-config/`. GUI keys: X = A, Z = B.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`. Skill gotchas: `docs/skill-gotchas.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- The title menu takes input from about frame 2200 of a cold boot and ignores Start: press A (or touch). Start does not skip the intro reel.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
