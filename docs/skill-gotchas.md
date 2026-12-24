# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `setup.md` (selfcheck): the default `--selfcheck` (Start at frame 900) fails on a game with an unskippable intro and a title menu that ignores Start; use `--frames <title menu> --mash-key a`.
- `setup.md` (GUI keyboard check): it can be scripted on Windows: DeSmuME `--lua` fast-forwards and logs `joypad.get(1)`, `keybd_event` types once the window is in front. `PrintWindow` returns a blank client area; copy the window's rectangle from the screen instead.
