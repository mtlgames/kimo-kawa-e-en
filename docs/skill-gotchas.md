# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `setup.md` (selfcheck): the default `--selfcheck` (Start at frame 900) fails on a game with an unskippable intro and a title menu that ignores Start; use `--frames <title menu> --mash-key a`.
- `setup.md` (GUI keyboard check): it can be scripted on Windows: DeSmuME `--lua` fast-forwards and logs `joypad.get(1)`, `keybd_event` types once the window is in front. `PrintWindow` returns a blank client area; copy the window's rectangle from the screen instead.
- `emulator-qa.md` (DeSmuME Lua input & shots): `desmume_lib.lua` clears buttons in `emu.registerbefore` after `L.on_frame` (`registerafter`), overwriting any `joypad.set` called inside `L.on_frame`; use `L.press(spec, frames)` or `L.on_before(fn)` instead, and include `.png` in `L.shot("name.png")`.
- `emulator-qa.md` (DeSmuME Lua memory writes): `memory.writedword` and `memory.writeword` silently align unaligned addresses down to 4/2-byte boundaries (`addr & ~3`); write unaligned multi-byte integers byte-by-byte with `memory.writebyte`.
- `platform-nds.md` (resident autoload block & BSS): `crt0` runs `do_autoload` before zeroing static BSS `[mp[3]..mp[4])`, so a 3rd autoload block at `mp[4]` must leave `mp[4]` unchanged and raise only `OS_GetInitArenaLo`'s literal pool (raising `mp[4]` causes `crt0` to zero the appended block).
