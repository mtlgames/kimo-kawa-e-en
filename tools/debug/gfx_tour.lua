-- Graphics BG showcase tour for Kimo Kawa E! (NDS): cold boot into ADV mode, then inject
-- 0x001E (SetBG top_id, bot_id) + 0x0011 (Apply) + 0x0035 (Wait) for each entry in FEED.
-- Captures every speech-bubble CG (adv_cg_31..48, adv_cg_60, adv_bg_43) and credits slide
-- (stf_00..30) live inside the game's own ADV renderer at full desmume-headless speed. Lua 5.1 safe.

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
  error("gfx_tour.lua: --var FEED=<path to lua table> is required")
end
local entries = dofile(FEED)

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

local function write_bg_packet(scratch, e)
  local p = scratch
  if e.theme ~= nil then
    -- 0x001C: Set ADV top-screen theme (0..6 -> adv_bg_up_00cmn..06ojm)
    -- Also set active save slot time-of-day step ([GameMgr+0]+0x0a)
    if e.step ~= nil then
      local gm = peek32(PTR_GAMEMGR)
      local slot0 = valid_ptr(gm) and peek32(gm) or 0
      if valid_ptr(slot0) then
        put_u16(slot0 + 0x0a, e.step)
      end
    end
    put_u16(p, 0x001c); put_u32(p + 2, 10); put_u32(p + 6, e.theme); p = p + 10
  else
    -- 0x001E: SetBG(top_id, bot_id)
    put_u16(p, 0x001e); put_u32(p + 2, 14); put_u32(p + 6, e.top); put_u32(p + 10, e.bot); p = p + 14
  end
  -- 0x0011: Apply/commit BG transition
  put_u16(p, 0x0011); put_u32(p + 2, 6); p = p + 6
  -- 0x0037: Wait 120 frames (we interrupt earlier once settled)
  put_u16(p, 0x0037); put_u32(p + 2, 10); put_u32(p + 6, 120); p = p + 10
  put_u16(p, 0x0035); put_u32(p + 2, 6)
end

local state = "boot"
local idx = 1
local wait_frames = 0
local buf_base = 0
local title_clicked = false

L.on_frame(function(n)
  local gm = peek32(PTR_GAMEMGR)
  local tw = valid_ptr(gm) and peek32(gm + 0x14) or 0
  local sys = valid_ptr(gm) and peek32(gm + 0x10) or 0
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
      local strm, buf, cur, vmctx = cur_vm_stream()
      local dlg_p = valid_ptr(tw) and peek32(tw + 0x18) or 0
      if valid_ptr(buf) and valid_ptr(cur) and cur >= buf + 0xda
         and dlg_p >= buf and dlg_p < buf + 0x200 and peek32(tw + 0x20) == 1 then
        buf_base = buf
        -- Clear sprites and optionally switch text box off so CGs / credits are unobstructed
        local p = buf_base + 0x180
        for slot = 0, 2 do
          put_u16(p, 0x0020); put_u32(p + 2, 14); put_u32(p + 6, slot); put_u32(p + 10, 0); p = p + 14
        end
        if not KEEP_HUD then
          put_u16(p, 0x0019); put_u32(p + 2, 18); put_u32(p + 6, 0); put_u32(p + 10, 1); put_u32(p + 14, 1); p = p + 18
        end
        put_u16(p, 0x0037); put_u32(p + 2, 10); put_u32(p + 6, 60); p = p + 10
        poke32(strm + 0x54, buf_base + 0x180)
        poke32(vmctx + 0x14, 0)
        wait_frames = 0
        state = "prep"
        L.log("GFX_TOUR_READY frame=" .. n .. " count=" .. #entries)
      end
    end
    return
  end

  if state == "prep" then
    wait_frames = wait_frames + 1
    if wait_frames >= 20 then
      state = "inject"
    end
    return
  end

  if state == "inject" then
    if idx > #entries then
      L.log("GFX_TOUR_DONE count=" .. #entries .. " frame=" .. n)
      state = "done"
      L.stop()
      return
    end
    local strm, _, _, vmctx = cur_vm_stream()
    local e = entries[idx]
    local slot = buf_base + ((idx % 2 == 1) and 0x240 or 0x340)
    write_bg_packet(slot, e)
    poke32(strm + 0x54, slot)
    poke32(vmctx + 0x14, 0)
    wait_frames = 0
    state = "settle"
    return
  end

  if state == "settle" then
    wait_frames = wait_frames + 1
    if wait_frames >= 45 then
      local e = entries[idx]
      L.log("GFX_SHOT " .. e.shot)
      L.shot(e.shot .. ".png")
      idx = idx + 1
      state = "inject"
    end
    return
  end
end)
