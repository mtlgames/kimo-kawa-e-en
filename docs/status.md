# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (not started). Last build: phase 0 setup commit (2026-12-24), no edits applied.
- **Done:** Phase 0, setup. DeSmuME QA fork qa-5 passes `--selfcheck --frames 2600 --mash-key a` on the original dump;
  its GUI takes keyboard input (X = A started a new game); guard hook blocks the canary in-session.
- **Next:** Phase 1 recon: earlier patches, file system, compression, encoding, pointers, control codes, graphics-text survey.
- **Known so far:**
  - Header title `KIMOKAWAE!`, code `CKWJ`, 256 MiB, used size 0xE0D9224. キモかわE!, 5pb. / Dingo, published by
    Genterprise, 2009-03-05 according to a fan wiki (the title screen says 2008).
  - `tools/build.py` output is already byte-identical to the dump (ndspy + `ndsrom.save`); phase 3 still has to make
    that a test and cover the nested archives.
  - Boot: logos, character reel, title menu from about frame 2200 (New Game, Continue, Extras, Options; all drawn as
    graphics). `tools/routes/boot.txt` ends on the first dialogue box, speaker 海夢（かいむ）.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
