# Save data layout (`Kimo Kawa E!`, NDS)

All offsets and formulas below are **verified** from ARM9 (`0x0202c370..0x0202c780`, `0x020467b0..0x02047c6c`, `0x0204cd5c..0x0204d0a0`, `0x0205114c`) and confirmed byte-for-byte against a DeSmuME game-written `.dsv` (`work/saves/base.dsv`).

## Cartridge backup & DeSmuME `.dsv` container

- **Backup type:** `0x00000901` (`CARD_BACKUP_TYPE_EEPROM_4KBITS`, **512 bytes** raw EEPROM).
- **DeSmuME `.dsv` file (634 bytes):**
  - `0x000 .. 0x1FF` (512 bytes): raw EEPROM image
  - `0x200 .. 0x279` (122 bytes): DeSmuME footer (`|<--Snip above here...`)

## EEPROM header & payload (`0x000 .. 0x0FF`, 256 bytes)

Bytes `0x100 .. 0x1FF` are unused (`0xFF`).

| Offset | Size | Field | Details |
|---|---|---|---|
| `0x000` | `0x10` | `magic` | `"KmKwE"` NUL-padded to 16 bytes |
| `0x010` | `4` | `crc32` | Little-endian `u32`: `crc32(crc32(0xFFFFFFFF, magic[0:16]), payload[0:0xE8])` (MSB-first poly `0x04C11DB7`, each call returns `~crc`) |
| `0x014` | `4` | `payload_size` | `0x000000E8` (232 bytes) |
| `0x018` | `0xC4` | `save_data` | Mirrors RAM `0x020a02f4 .. 0x020a03b7` |
| `0x0DC` | `0x24` | `padding` | Zero-padded to `0xE8` payload bytes |

## `save_data` layout (RAM `0x020a02f4`, file offset `0x018`, `0xC4` = 196 bytes)

| RAM addr | File off | Size | Section |
|---|---|---|---|
| `0x020a02f4` | `0x018` | `0x2C` | Slot 0 (Save Slot 1) |
| `0x020a0320` | `0x044` | `0x2C` | Slot 1 (Save Slot 2) |
| `0x020a034c` | `0x070` | `0x2C` | Slot 2 (Save Slot 3) |
| `0x020a0378` | `0x09C` | `0x2C` | Slot 3 (Quick-save / Interrupt `中断データ`) |
| `0x020a03a4` | `0x0C8` | `0x14` | System options & CG/Minigame unlock flags |

### Per-slot struct (`0x2C` = 44 bytes)

| Slot off | Type | Field | Details |
|---|---|---|---|
| `+0x00` | `u8` | `valid` | `0` = empty, `1` = occupied |
| `+0x01` | `u8` | `loop_count` | Playthrough count (`周目`) |
| `+0x02` | `u8` | `part` | Story part (`0` -> starts `map_pt1_01`, `1` -> `com_ido_01`, `2` -> `com_idg_00`, `3` -> New Game; for Slot 3 quick-save: `1..3` selects `map_pt{part}_{chapter:02d}`) |
| `+0x03` | `u8` | `chapter` | Sub-chapter (`1..6` for quick-save `map_pt{part}_{chapter:02d}`) |
| `+0x04` | `u8[6]` | `route_flags` | Cleared on new game (`0x0202c43c`) |
| `+0x0A` | `s16` | `time_step` | Time-of-day & day counter: hour = `((time_step + 3) % 12) * 2` (`6..11`=morning, `12..17`=afternoon, `18..23`=night, `0..5`=late night); day = `time_step // 12 + 1` |
| `+0x0C` | `u32` | `play_frames` | Total play time in 60 Hz frames (`0x0204cfc0`: formatted as `HH：MM`) |
| `+0x10` | `u16` | `flags` | General flags |
| `+0x12` | `u8[24]` | `heroines[6]` | 6 × 4-byte blocks (Korone, Maron, Sango, Doris, Sariel, Aira): `+0` (`s8`) affection/emotion, `+1` (`s8`) discipline, `+2` unk, `+3` flags |
| `+0x2A` | `u16` | `pad` | Unused |

### System struct (`0x14` = 20 bytes, RAM `0x020a03a4`, file offset `0x0C8`)

| Sys off | Type | Field | Details |
|---|---|---|---|
| `+0x00..+0x0F` | `u8[16]` | `unlock_bits` | 128-bit bitfield: bit `0` = Help ON/OFF (default `1`); bits `1..99` = CG gallery unlocks (`0x0204a520`); bits `100..111` (`0x64 + id`) = Minigame unlocks (`0x02026fd0`) |
| `+0x10` | `u8` | `voice_vol` | Default `0x18` |
| `+0x11` | `u8` | `bgm_vol` | Default `0x7F` |
| `+0x12` | `u8` | `se_vol` | Default `0x7F` |
| `+0x13` | `u8` | `text_speed` | Default `0x07` (`0` = fastest/instant) |
