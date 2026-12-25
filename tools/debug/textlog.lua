-- Live text hook for human QA (humanqa.py --hook): names the dialogue line or choice block on screen while someone
-- plays. Read-only polling, no debugger needed. Logs raw events for tools/textcov.py:convert:
--   BOX <offset of the text in its script file, hex> <text bytes, hex>
-- Pointers are the ones tools/debug/viewer.lua uses. Menus, minigames and graphics text are not covered.

local PTR_SCENE, PTR_VM, PTR_GAMEMGR, VT_ADV = 0x020a03b8, 0x020a03bc, 0x020a02dc, 0x0206490c
local EVERY = 4 -- frames between polls

local function r32(a) return memory.readdword(a) end
local function ok(p) return p ~= nil and p >= 0x02000000 and p < 0x02400000 end

local function script_base()
  local p = r32(PTR_VM)
  for _, off in ipairs({0xc0, 0x10, 0x50}) do
    if not ok(p) then return nil end
    p = r32(p + off)
  end
  return ok(p) and p or nil
end

local once = {}
local function emit(s)
  if L.event then L.event(s) elseif not once[s] then once[s] = true; L.log(s) end
end

local function note(p, base)
  if not ok(p) or p < base + 11 or p >= base + 0x40000 then return end
  local len = memory.readbyte(p - 1) -- u8 length sits before the text, a NUL after it
  if len == 0 or memory.readbyte(p + len) ~= 0 then return end
  local hex = {}
  for i = 0, len - 1 do hex[#hex + 1] = string.format("%02x", memory.readbyte(p + i)) end
  emit(string.format("BOX %x %s", p - base, table.concat(hex)))
end

L.on_frame(function(n)
  if n % EVERY ~= 0 then return end
  local sc = r32(PTR_SCENE)
  if not ok(sc) or r32(sc) ~= VT_ADV then return end
  local gm, base = r32(PTR_GAMEMGR), script_base()
  if not ok(gm) or not base then return end
  local tw = r32(gm + 0x14)
  if not ok(tw) then return end
  note(r32(tw + 0x18), base) -- dialogue
  note(r32(tw + 0x58), base) -- choices
end)
