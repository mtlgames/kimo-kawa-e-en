# Kimo Kawa E! English translation

Unofficial English fan translation of **Kimo Kawa E!** (キモかわE!, Nintendo DS, 5pb. / Genterprise, 2009): the source
text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue, choices & speaker names (9,863 entries across 310 scripts + 45 speakers) | Translated (custom proportional VWF font) |
| Menus, options, save/load, board HUD, warnings & system screens | Translated |
| Opening character bios, minigame tutorials & HUDs, speech-bubble/story CGs | Translated |
| Staff & voice cast credits (28 slides) | Translated |
| Title logo (`キモかわE!`), scenic background art signs, voiced audio & songs | Kept in Japanese |

Known issues: none known — see [Issues](../../issues) to report bugs.

## Base ROM

- **No-Intro name:** `Kimo Kawa E (Japan).nds`
- **Size:** 268,435,456 bytes (256 MiB)
- **CRC32:** `2B57D624`
- **MD5:** `cd2953a36e7f391aa60890b508c1685b`
- **SHA-1:** `9a91a8c046136cf0a6caf179b6c5b6a47861cbca`

Tested in **DeSmuME** (`qa-5` / 0.9.13+). Always cold-boot after applying the patch (do not load Japanese savestates; battery saves work normally).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/kimo-kawa-e-en
cd kimo-kawa-e-en
pip install ndspy pillow numpy pytest
# copy your dump to: rom/Kimo Kawa E (Japan).nds
#   (268435456 bytes, SHA-1 9a91a8c046136cf0a6caf179b6c5b6a47861cbca; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py                          # -> build/kimokawae_en.nds
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is 5pb.'s and is included only so
the translation can be checked against it. Kimo Kawa E! is (c) 2008 5pb. Inc.; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
