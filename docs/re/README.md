# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [rom-and-code.md](rom-and-code.md) | Prior work, cartridge header, NitroFS (3,070 files, 0 compression, 0 archives), ARM9 layout, autoload/arena free space | verified |
| [text.md](text.md) | Script bytecode (`script/*.bin`, 352 files, 85 opcodes), encoding (Shift-JIS), control codes (`\n` only), relative jumps (`pos + int32`), backlog buffer limit, ARM9 speaker table & save-time digits | verified |
| [font.md](font.md) | `LC12.NFTR` layout, native Shift-JIS ASCII & VWF renderer disassembly, canvas dimensions, `hSpace`/speaker-centering patches | verified |
| [graphics.md](graphics.md) | Full graphics-text survey across all 337 screens and 116 non-character sprite sheets (UI, minigames, opening bios, speech-bubble CGs, credits, duplicates, unused assets) | verified |
