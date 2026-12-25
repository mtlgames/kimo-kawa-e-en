-- String viewer for Kimo Kawa E! (NDS): cold boot into ADV mode, then feed any list of dialogue (0x0034)
-- and choice (0x0036) entries from FEED directly through the game's own script VM and dialogue/choice boxes.
-- Logs "TEXT <id>" for textcover.py and captures one screenshot per string via L.shot().
-- Pure RAM injection (no --debugger required; runs at full desmume-headless speed). Lua 5.1 safe.
--
-- Driven by tools/debug/run_viewer.py:
--   python -X utf8 tools/debug/run_viewer.py --rom build/kimokawae_en.nds --out work/qa/viewer --ids 0:20 --sheet

local function peek(a) return memory.readbyte(a) end
local function peek32(a) return memory.readdword(a) end
local function poke(a, v) memory.writebyte(a, v) end
local function poke32(a, v) memory.writedword(a, v) end
local function put_u16(a, v)
  poke(a, v % 256)
  poke(a + 1, math.floor(v / 256) % 256)
end
local function put_u32(a, v)
  poke(a, v % 256)
  poke(a + 1, math.floor(v / 256) % 256)
  poke(a + 2, math.floor(v / 65536) % 256)
  poke(a + 3, math.floor(v / 16777216) % 256)
end
local function valid_ptr(p) return p ~= nil and p >= 0x02000000 and p < 0x02400000 end

local PTR_SCENE   = 0x020a03b8
local PTR_VM      = 0x020a03bc
local PTR_GAMEMGR = 0x020a02dc
local VT_TITLE    = 0x02066c94
local VT_OPENING  = 0x020685e0
local VT_ADV      = 0x0206490c

if not FEED or FEED == "" then
  error("viewer.lua: --var FEED=<path to generated lua feed> is required")
end
local entries = dofile(FEED)
if type(entries) ~= "table" or #entries == 0 then
  error("viewer.lua: FEED returned empty table")
end

local function cur_scene()
  local sc = peek32(PTR_SCENE)
  if not valid_ptr(sc) then return 0, 0 end
  return sc, peek32(sc)
end

local function cur_vm_stream()
  local vm = peek32(PTR_VM)
  if not valid_ptr(vm) then return 0, 0, 0, 0 end
  local vmctx = peek32(vm + 0xc0)
  if not valid_ptr(vmctx) then return 0, 0, 0, 0 end
  local strm = peek32(vmctx + 0x10)
  if not valid_ptr(strm) then return 0, 0, 0, 0 end
  return strm, peek32(strm + 0x50), peek32(strm + 0x54), vmctx
end

local function cur_tw()
  local gm = peek32(PTR_GAMEMGR)
  if not valid_ptr(gm) then return 0, 0 end
  return peek32(gm + 0x14), peek32(gm + 0x10)
end

local function write_hex_bytes(addr, hex)
  local n = 0
  for h in string.gmatch(hex, "%x%x") do
    poke(addr + n, tonumber(h, 16))
    n = n + 1
  end
  return n
end

-- Write a single dialogue (0x0034 + 0x0035) or choice (0x0036 + 0x0035) packet at scratch
local function write_entry(scratch, e)
  local nbytes = math.floor(#e.hex / 2)
  if nbytes > 255 then nbytes = 255 end
  local op = (e.kind == "choice") and 0x0036 or 0x0034
  local sz = 6 + 4 + 1 + nbytes + 1
  put_u16(scratch, op)
  put_u32(scratch + 2, sz)
  put_u32(scratch + 6, e.arg or 0) -- speaker_id (dlg) or choice_count (choice)
  poke(scratch + 10, nbytes)
  write_hex_bytes(scratch + 11, e.hex)
  poke(scratch + 11 + nbytes, 0)
  -- Trailing 0x0035 wait
  local p2 = scratch + sz
  put_u16(p2, 0x0035)
  put_u32(p2 + 2, 6)
  -- Safety second 0x0035 wait
  put_u16(p2 + 6, 0x0035)
  put_u32(p2 + 8, 6)
end

local state = "boot"  -- boot -> inject -> wait_draw -> settle -> close_choice -> done
local idx = 1
local wait_frames = 0
local buf_base = 0
local active_slot = 0
local title_clicked = false

L.on_frame(function(n)
  -- Keep instant text speed active at all times
  local tw, sys = cur_tw()
  if valid_ptr(sys) then poke(sys + 0x13, 0) end

  if state == "boot" then
    local sc, vt = cur_scene()
    if vt == VT_TITLE and peek32(sc + 0xdc) == 0 and peek32(sc + 0xf0) == 0 then
      local t = peek32(sc + 0xe0)
      if t >= 35 and t < 0xb3 then poke32(sc + 0xe0, 0xb3) end
    elseif vt == VT_OPENING and peek(sc + 0xb8) == 0 then
      if peek32(sc + 0xc0) >= 40 then
        poke32(sc + 0xbc, 5)
        poke32(sc + 0xc0, 0x12d)
      end
    elseif vt == VT_TITLE and peek32(sc + 0xdc) == 1 and peek32(sc + 0xf0) == 0 and peek32(sc + 0xe0) >= 30 and not title_clicked then
      poke32(sc + 0xe4, 0)
      L.press("a", 4)
      title_clicked = true
    elseif vt == VT_ADV then
      local strm, buf, cur = cur_vm_stream()
      -- Wait until com_prg_00 has faded in, drawn its first 0x0034 line (0x00c4), and parked at 0x0035 (0x00da)
      local dlg_p = valid_ptr(tw) and peek32(tw + 0x18) or 0
      if valid_ptr(buf) and valid_ptr(cur) and cur >= buf + 0xda
         and dlg_p >= buf and dlg_p < buf + 0x200 and peek32(tw + 0x20) == 1 then
        buf_base = buf
        state = "inject"
        L.log(string.format("VIEWER_READY frame=%d buf=%08x cur=%08x count=%d", n, buf_base, cur, #entries))
      end
    end
    return
  end

  if state == "inject" then
    if idx > #entries then
      L.log("VIEWER_DONE count=" .. #entries .. " frame=" .. n)
      state = "done"
      L.stop()
      return
    end
    local strm, _, _, vmctx = cur_vm_stream()
    local e = entries[idx]
    -- Ping-pong between two scratch slots so [tw+0x18] / [tw+0x58] changes pointer on every single string
    active_slot = buf_base + ((idx % 2 == 1) and 0x200 or 0x400)
    write_entry(active_slot, e)
    poke32(strm + 0x54, active_slot)
    poke32(vmctx + 0x14, 0) -- force VM state -> RUNNING so it executes active_slot immediately!
    wait_frames = 0
    state = "wait_draw"
    return
  end

  if state == "wait_draw" then
    wait_frames = wait_frames + 1
    local e = entries[idx]
    local want_ptr = active_slot + 11
    local ready = false
    if e.kind == "choice" then
      ready = valid_ptr(tw) and peek32(tw + 0x58) == want_ptr
    else
      ready = valid_ptr(tw) and peek32(tw + 0x18) == want_ptr and peek32(tw + 0x20) == 1
    end
    if ready or wait_frames > 60 then
      wait_frames = 0
      state = "settle"
    end
    return
  end

  if state == "settle" then
    wait_frames = wait_frames + 1
    local need = (entries[idx].kind == "choice") and 32 or (NOSHOT and 2 or 4)
    if wait_frames >= need then
      local e = entries[idx]
      L.log("TEXT " .. (e.cov or e.id) .. " " .. e.id)
      if not NOSHOT then
        L.shot(e.shot .. ".png")
      end
      if e.kind == "choice" then
        L.press("a", 4)
        wait_frames = 0
        state = "close_choice"
      else
        idx = idx + 1
        state = "inject"
      end
    end
    return
  end

  if state == "close_choice" then
    wait_frames = wait_frames + 1
    if wait_frames >= 10 and (not valid_ptr(tw) or peek32(tw + 0x58) == 0 or wait_frames > 40) then
      idx = idx + 1
      state = "inject"
    end
    return
  end
end)
