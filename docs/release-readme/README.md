# Kimo Kawa E! — English Fan Translation v{VERSION}

Unofficial English fan translation of **Kimo Kawa E!** (キモかわE!, Nintendo DS, 5pb. / Genterprise, 2009).

This release contains only an xdelta3 patch and this README. No copyrighted game data is included; you must supply your own clean dump of the Japanese Nintendo DS cartridge.

## ROM Hashes

- **Base ROM (No-Intro):** `Kimo Kawa E (Japan).nds`
  - {BASE}
- **Patched ROM:**
  - {PATCHED}

## How to Patch

1. Obtain a clean dump of **Kimo Kawa E! (Japan)** matching the base ROM CRC32 / SHA-1 above.
2. Apply `KimoKawaE_EN_v{VERSION}.xdelta` using [xdelta UI](https://www.romhacking.net/utilities/598/), [Delta Patcher](https://www.romhacking.net/utilities/704/), or `xdelta3`:
   ```sh
   xdelta3 -d -s "Kimo Kawa E (Japan).nds" KimoKawaE_EN_v{VERSION}.xdelta kimokawae_en.nds
   ```
3. Verify the patched ROM's CRC32 / SHA-1 matches the **Patched ROM** hash above.

**Cold-boot note:** Always start the patched ROM from a cold boot (do not load savestates created on the Japanese ROM or an earlier patch version; in-game `.sav`/`.dsv` battery saves are compatible).

## Translation Status

| Part | Status |
|---|---|
| Story dialogue, choices & speaker names (9,863 lines across 310 scripts + 45 speakers) | Translated (custom proportional VWF font) |
| Menus, options, save/load, board HUD, warnings & system screens | Translated |
| Opening character bios, minigame tutorials & HUDs, speech-bubble/story CGs | Translated |
| Staff & voice cast credits (28 slides) | Translated |
| Title logo (`キモかわE!`), scenic background art signs, voiced audio & vocal songs | Kept in Japanese |

## Tested In

- **DeSmuME** (QA fork `qa-5` / 0.9.13+, default settings)

## Known Issues

None known. If you find untranslated text, typos, overflow, or crashes, please report them on the GitHub issue tracker with a screenshot and save/savestate.

## Credits & Disclosure

- Original game: **Kimo Kawa E!** (c) 2008 5pb. Inc. / Dingo Inc. / Genterprise. This is an unofficial fan translation and is not affiliated with the copyright holders. Do not share pre-patched ROMs.
- Tools and English translation: MIT Licence (see repository `docs/fonts.md` for OFL/MIT font licences).
- This translation was made with extensive AI assistance (Claude by Anthropic and Gemini by Google). Corrections and playtest feedback are welcome.
