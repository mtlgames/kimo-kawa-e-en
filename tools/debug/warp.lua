-- Debug warp for Kimo Kawa E! (NDS): cold boot -> fast-skip logos/opening -> land on any scene, menu, minigame,
-- ending, or credits by name. Pure RAM pokes (no --debugger required; runs at full desmume-headless speed).
--
--   python -X utf8 "$SKILL/scripts/emu.py" build/kimokawae_en.nds --out work/qa/warp --script tools/debug/warp.lua \
--     --var "SCENE='board_pt1'" --frames 360 --sheet
--   options: --var FAST=1 (instant text), --var GOD=1 (unlock all + fast text)
--   scene_states.py regen passes SCENE_FLAG / SCENE_VAL: logs SCENE_OK / SCENE_FAIL on every flip.
-- Lua 5.1 safe (DeSmuME).

local function peek(a) return memory.readbyte(a) end
local function peek32(a) return memory.readdword(a) end
local function poke(a, v) memory.writebyte(a, v) end
local function poke16(a, v) memory.writeword(a, v) end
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

local function read_cstr(addr, maxlen)
  if not valid_ptr(addr) then return "" end
  local t = {}
  for i = 0, (maxlen or 64) - 1 do
    local b = peek(addr + i)
    if b == 0 then break end
    t[#t + 1] = string.char(b)
  end
  return table.concat(t)
end

local function write_bytes(addr, s)
  for i = 1, #s do
    poke(addr + i - 1, string.byte(s, i))
  end
end

-- Core game RAM pointers (verified from ARM9)
local PTR_SCENE   = 0x020a03b8  -- [0] active Scene*, [4] active ScriptVM Task*
local PTR_VM      = 0x020a03bc
local PTR_GAMEMGR = 0x020a02dc  -- [0] GameMgr*: [+0] active slot*, [+0x10] system*, [+0x14] TextWindow*
local ADDR_SAVED  = 0x020a02f4  -- 0xC4 save buffer in RAM (4 * 0x2C slots + 0x14 system)
local ADDR_BKINIT = 0x020a0400  -- BackupMgr initialized flag (u8)

-- Scene vtables (verified from ARM9)
local VT_TITLE   = 0x02066c94
local VT_OPENING = 0x020685e0
local VT_ADV     = 0x0206490c
local VT_BOARD   = 0x020651d0
local VT_CONFIG  = 0x0206814c
local VT_SAVEMEN = 0x02067d64
local VT_SAVECFM = 0x02067aa4
local VT_OPTION  = 0x02067d98
local VT_EXT_CG  = 0x0206776c
local VT_EXT_MG  = 0x02067f8c
local VT_MG_INFO = 0x02065e88
local VT_MG00    = 0x02066a24
local VT_MG01    = 0x020662c4
local VT_MG02    = 0x02066744
local VT_MG03    = 0x020665d4
local VT_MG04    = 0x02066938
local VT_MG05    = 0x02066468
local VT_MG_PEN  = 0x02066210
local VT_SEL_CRS = 0x02067c30
local VT_SEL_CHR = 0x02067bd0
local VT_SEL_EIG = 0x02067b74
local VT_WARNING = 0x020686fc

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
  local buf = peek32(strm + 0x50)
  local cur = peek32(strm + 0x54)
  return strm, buf, cur, vmctx
end

local function unlock_all_in_ram(help_on)
  local gm = peek32(PTR_GAMEMGR)
  if not valid_ptr(gm) then return end
  local sys = peek32(gm + 0x10)
  if valid_ptr(sys) then
    for i = 0, 15 do poke(sys + i, 0xff) end
    if help_on == 0 then poke(sys, 0xfe) end
  end
  for i = 0, 15 do poke(ADDR_SAVED + 0xb0 + i, 0xff) end
  if help_on == 0 then poke(ADDR_SAVED + 0xb0, 0xfe) end
end

local function seed_save_slots(with_quicksave)
  -- Populate Slot 0 (12:34, day 2 afternoon, loop 2) and optionally Slot 3 (quick-save) in RAM
  for s = 0, 3 do
    local base = ADDR_SAVED + s * 0x2c
    for i = 0, 0x2b do poke(base + i, 0) end
  end
  local s0 = ADDR_SAVED
  poke(s0 + 0x00, 1)  -- valid
  poke(s0 + 0x01, 2)  -- loop 2
  poke(s0 + 0x02, 0)  -- part 0
  poke(s0 + 0x03, 1)  -- chapter 1
  poke16(s0 + 0x0a, 15) -- day 2 afternoon
  poke32(s0 + 0x0c, (12 * 3600 + 34 * 60) * 60) -- 12:34
  if with_quicksave then
    local s3 = ADDR_SAVED + 3 * 0x2c
    poke(s3 + 0x00, 1)
    poke(s3 + 0x01, 1)
    poke(s3 + 0x02, 1)
    poke(s3 + 0x03, 1)
    poke16(s3 + 0x0a, 3)
    poke32(s3 + 0x0c, 3600 * 60)
  end
end

-- Build a script bytecode packet at addr (byte-by-byte: DeSmuME writedword/writeword align addresses!)
local function write_op_load_script(addr, name)
  local sz = 6 + 1 + #name + 1
  put_u16(addr, 0x003f)
  put_u32(addr + 2, sz)
  poke(addr + 6, #name)
  write_bytes(addr + 7, name)
  poke(addr + 7 + #name, 0)
  return sz
end

local function write_op_u32(addr, op, arg)
  put_u16(addr, op)
  put_u32(addr + 2, 10)
  put_u32(addr + 6, arg)
  return 10
end

local function write_op_none(addr, op)
  put_u16(addr, op)
  put_u32(addr + 2, 6)
  return 6
end

-- PROJECT 2: Scene table
local SCENES = {
  -- Opening attract-reel character bio cards (0..5)
  opening_korone = { kind = "opening", idx = 0 },
  opening_maron  = { kind = "opening", idx = 1 },
  opening_sango  = { kind = "opening", idx = 2 },
  opening_doris  = { kind = "opening", idx = 3 },
  opening_sariel = { kind = "opening", idx = 4 },
  opening_aira   = { kind = "opening", idx = 5 },

  -- Title & top-level menus
  title         = { kind = "title" },
  option        = { kind = "title_btn", btn = 3 },
  extra_cg      = { kind = "title_btn", btn = 2, unlock = true },
  load_menu     = { kind = "title_btn", btn = 1, seed_slots = true },
  load_confirm  = { kind = "savemen_sub", btn = 1, seed_slots = true, sub_btn = 1, want_sub = 1 },
  allerace      = { kind = "savemen_sub", btn = 1, seed_slots = true, sub_btn = 5, want_sub = 6 },
  intr_load     = { kind = "savemen_sub", btn = 1, seed_slots = true, quicksave = true, sub_btn = 1, want_sub = 5 },
  warning_write = { kind = "warning_write" },

  -- Save menu / confirm (from ADV VM op 0x0017)
  save_menu    = { kind = "vm_op", op = 0x0017, seed_slots = true },
  save_confirm = { kind = "vm_save_cfm", seed_slots = true, want_sub = 0 },

  -- Extras minigame selectors (from ADV VM op 0x0018)
  extra_minia  = { kind = "vm_op", op = 0x0018, arg = 0, unlock = true },
  extra_minib  = { kind = "vm_op", op = 0x0018, arg = 1, unlock = true },

  -- Board / Map & Board pause config
  board_pt1    = { kind = "board" },
  board_config = { kind = "board_config" },

  -- Selection screens (from ADV VM op 0x0016)
  select_course = { kind = "vm_op", op = 0x0016, arg = 0 },
  select_char   = { kind = "vm_op", op = 0x0016, arg = 1 },
  select_movie  = { kind = "vm_op", op = 0x0016, arg = 2 },

  -- ADV story, choices, speech-bubble CG, endings, credits
  adv_prologue  = { kind = "adv_first" },
  adv_hud_01    = { kind = "vm_script", script = "kbs_st0_00" },
  adv_hud_02    = { kind = "vm_script", script = "gul_st0_00" },
  adv_hud_03    = { kind = "vm_script", script = "bbg_st0_00" },
  adv_hud_04    = { kind = "vm_script", script = "pet_st0_00" },
  adv_hud_05    = { kind = "vm_script", script = "tns_st0_00" },
  adv_hud_06    = { kind = "vm_script", script = "ojm_st0_00" },
  adv_choice2   = { kind = "vm_script", script = "gul_st0_00", advance = 3 },
  adv_choice3   = { kind = "vm_script", script = "com_ksc_00", advance = 7 },
  adv_cg_korone = { kind = "vm_script", script = "com_ssg_00" },
  adv_movie     = { kind = "vm_script", script = "com_eig_00" },
  end_korone    = { kind = "vm_script", script = "kbs_ed0_00" },
  end_maron     = { kind = "vm_script", script = "gul_ed0_00" },
  end_sango     = { kind = "vm_script", script = "bbg_ed0_00" },
  end_doris     = { kind = "vm_script", script = "pet_ed0_00" },
  end_sariel    = { kind = "vm_script", script = "tns_ed0_00" },
  end_aira      = { kind = "vm_script", script = "ojm_ed0_00" },
  credits_1     = { kind = "vm_script", script = "com_stf_00" },
  credits_2     = { kind = "vm_script", script = "com_stf_01" },
  credits_3     = { kind = "vm_script", script = "com_stf_02" },

  -- All 6 character minigames + spanking minigame (info tutorial + direct gameplay)
  mg00_info = { kind = "vm_mg", mg_id = 0, help = 1 },
  mg00_play = { kind = "vm_mg", mg_id = 0, help = 0 },
  mg01_info = { kind = "vm_mg", mg_id = 1, help = 1 },
  mg01_play = { kind = "vm_mg", mg_id = 1, help = 0 },
  mg02_info = { kind = "vm_mg", mg_id = 2, help = 1 },
  mg02_play = { kind = "vm_mg", mg_id = 2, help = 0 },
  mg03_info = { kind = "vm_mg", mg_id = 3, help = 1 },
  mg03_play = { kind = "vm_mg", mg_id = 3, help = 0 },
  mg04_info = { kind = "vm_mg", mg_id = 4, help = 1 },
  mg04_play = { kind = "vm_mg", mg_id = 4, help = 0 },
  mg05_info = { kind = "vm_mg", mg_id = 5, help = 1 },
  mg05_play = { kind = "vm_mg", mg_id = 5, help = 0 },
  mg10_info = { kind = "vm_mg", mg_id = 6, help = 1 },
  mg10_play = { kind = "vm_mg", mg_id = 6, help = 0 },
  mg11_info = { kind = "vm_mg", mg_id = 7, help = 1 },
  mg11_play = { kind = "vm_mg", mg_id = 7, help = 0 },
  mg12_info = { kind = "vm_mg", mg_id = 8, help = 1 },
  mg12_play = { kind = "vm_mg", mg_id = 8, help = 0 },
  mg13_info = { kind = "vm_mg", mg_id = 9, help = 1 },
  mg13_play = { kind = "vm_mg", mg_id = 9, help = 0 },
  mg14_info = { kind = "vm_mg", mg_id = 10, help = 1 },
  mg14_play = { kind = "vm_mg", mg_id = 10, help = 0 },
  mg15_info = { kind = "vm_mg", mg_id = 11, help = 1 },
  mg15_play = { kind = "vm_mg", mg_id = 11, help = 0 },
}

-- PROJECT 4: Opt-in cheats
local function cheats()
  if FAST or GOD then
    local gm = peek32(PTR_GAMEMGR)
    if valid_ptr(gm) then
      local sys = peek32(gm + 0x10)
      if valid_ptr(sys) then poke(sys + 0x13, 0) end -- instant text
    end
  end
  if GOD then
    unlock_all_in_ram(nil)
  end
end

local cfg = (SCENE and SCENE ~= "") and SCENES[SCENE] or nil
if SCENE and SCENE ~= "" and not cfg then
  error("warp.lua: no scene " .. tostring(SCENE))
end

local warped = (cfg == nil)
local phase = 0
local savemen_frames = 0
local adv_presses = 0
local last_press_frame = 0
local last_ok = nil

local function scene_reached()
  if not warped then return false end
  if not SCENE_FLAG then return false end
  local sc, vt = cur_scene()
  local flag_ok
  if SCENE_FLAG == PTR_SCENE then
    flag_ok = (vt == SCENE_VAL)
  else
    flag_ok = (peek(SCENE_FLAG) == SCENE_VAL)
  end
  if not flag_ok then return false end
  if not cfg then return true end

  -- Extra verification per scene kind so sub-modes and scripts are genuinely proven
  if cfg.kind == "opening" then
    return valid_ptr(sc) and peek32(sc + 0xbc) == cfg.idx
  elseif cfg.kind == "title" then
    return valid_ptr(sc) and peek32(sc + 0xdc) == 1
  elseif cfg.kind == "savemen_sub" or cfg.kind == "vm_save_cfm" then
    return valid_ptr(sc) and peek32(sc + 0x230) == cfg.want_sub
  elseif cfg.kind == "vm_script" then
    local strm, buf = cur_vm_stream()
    if strm == 0 then return false end
    local fname = read_cstr(strm + 4, 48)
    if not string.find(fname, cfg.script, 1, true) then return false end
    if cfg.advance then
      -- Confirm choice box is displayed ([TextWindow + 0x58] points into script buffer, not 0x02066c60 sentinel)
      local gm = peek32(PTR_GAMEMGR)
      if not valid_ptr(gm) then return false end
      local tw = peek32(gm + 0x14)
      local chp = valid_ptr(tw) and peek32(tw + 0x58) or 0
      return valid_ptr(buf) and chp >= buf and chp < buf + 0x20000
    end
    return true
  end
  return true
end

L.on_frame(function(n)
  cheats()

  if cfg then
    local sc, vt = cur_scene()
    if cfg.unlock and vt ~= 0 then unlock_all_in_ram(1) end

    -- Step 1: Fast-skip Splash logos (Title mode 0) once Splash init & fade-in have started
    if vt == VT_TITLE and peek32(sc + 0xdc) == 0 and peek32(sc + 0xf0) == 0 then
      local t = peek32(sc + 0xe0)
      if t >= 35 and t < 0xb3 then
        poke32(sc + 0xe0, 0xb3)
      end
    end

    -- Step 2: Opening reel handling (wait for Opening fade-in [sc+0xc0]>=40 so SceneSwitcher is idle)
    if vt == VT_OPENING and peek(sc + 0xb8) == 0 then
      local t = peek32(sc + 0xc0)
      if cfg.kind == "opening" then
        local idx = peek32(sc + 0xbc)
        if idx < cfg.idx then
          if t >= 40 then
            poke32(sc + 0xbc, cfg.idx - 1)
            poke32(sc + 0xc0, 0x12d)
          end
        elseif not warped and idx == cfg.idx and t >= 40 then
          warped = true
          L.log("WARP " .. SCENE .. " frame " .. n)
        end
      else
        if t >= 40 then
          poke32(sc + 0xbc, 5)
          poke32(sc + 0xc0, 0x12d)
        end
      end
    end

    -- Step 3: Title Menu (Title mode 1; wait for init+fade: [sc+0xf0]==0 and [sc+0xe0]>=30)
    if vt == VT_TITLE and peek32(sc + 0xdc) == 1 and peek32(sc + 0xf0) == 0 and peek32(sc + 0xe0) >= 30 then
      if cfg.kind == "title" then
        if not warped then
          warped = true
          L.log("WARP " .. SCENE .. " frame " .. n)
        end
      elseif cfg.kind == "title_btn" or cfg.kind == "savemen_sub" then
        if phase == 0 then
          if cfg.unlock then unlock_all_in_ram(1) end
          if cfg.seed_slots then seed_save_slots(cfg.quicksave) end
          poke32(sc + 0xe4, cfg.btn)
          L.press("a", 4)
          phase = 1
          if cfg.kind == "title_btn" then
            warped = true
            L.log("WARP " .. SCENE .. " frame " .. n)
          end
        end
      elseif cfg.kind == "warning_write" then
        if phase == 0 then
          poke(ADDR_BKINIT, 0) -- force save write failure -> Warning(1) = warning02
          poke32(sc + 0xe4, 0)
          L.press("a", 4)
          phase = 1
          warped = true
          L.log("WARP " .. SCENE .. " frame " .. n)
        end
      else
        -- All VM-driven scenes start via New Game (btn = 0)
        if phase == 0 then
          if cfg.unlock then unlock_all_in_ram(1) end
          if cfg.seed_slots then seed_save_slots(cfg.quicksave) end
          if cfg.kind == "vm_mg" then unlock_all_in_ram(cfg.help) end
          -- Make text instant during warp-advance so choices/lines appear quickly
          if cfg.advance then
            local gm = peek32(PTR_GAMEMGR)
            if valid_ptr(gm) then
              local sys = peek32(gm + 0x10)
              if valid_ptr(sys) then poke(sys + 0x13, 0) end
            end
          end
          poke32(sc + 0xe4, 0)
          L.press("a", 4)
          phase = 1
        end
      end
    end

    -- Step 4: Save/Load menu sub-screen trigger (wait 80 frames for SaveLoadMenu init+fade-in to finish)
    if (cfg.kind == "savemen_sub" or cfg.kind == "vm_save_cfm") and vt == VT_SAVEMEN and phase == 1 then
      savemen_frames = savemen_frames + 1
      if savemen_frames >= 80 and peek32(sc + 0x138) == 0 then
        if cfg.seed_slots then seed_save_slots(cfg.quicksave) end
        local sub_btn = cfg.sub_btn or 1
        poke32(sc + 0x124, sub_btn)
        poke32(sc + 0x130, 1)
        poke32(sc + 0x120, 0x0f)
        phase = 2
        warped = true
        L.log("WARP " .. SCENE .. " frame " .. n)
      end
    end
    if (cfg.kind == "savemen_sub" or cfg.kind == "vm_save_cfm") and vt == VT_SAVEMEN and phase == 2 then
      if cfg.seed_slots then seed_save_slots(cfg.quicksave) end
      if peek32(sc + 0x134) == 1 and peek32(sc + 0x120) < 0x0f then
        poke32(sc + 0x120, 0x0f)
      end
    end

    -- Step 5: ADV Script VM injection (wait until com_prg_00 draws its first dialogue line and parks at 0x0035)
    if vt == VT_ADV and phase == 1 and (
         cfg.kind == "adv_first" or cfg.kind == "vm_script" or cfg.kind == "vm_op"
         or cfg.kind == "vm_mg" or cfg.kind == "vm_save_cfm" or cfg.kind == "board" or cfg.kind == "board_config"
       ) then
      local strm, buf, cur, vmctx = cur_vm_stream()
      local gm = peek32(PTR_GAMEMGR)
      local tw = valid_ptr(gm) and peek32(gm + 0x14) or 0
      local dlg_p = valid_ptr(tw) and peek32(tw + 0x18) or 0
      if valid_ptr(buf) and valid_ptr(cur) and cur >= buf + 0xda
         and dlg_p >= buf and dlg_p < buf + 0x200 and peek32(tw + 0x20) == 1 then
        if cfg.kind == "adv_first" then
          phase = 2
          warped = true
          L.log("WARP " .. SCENE .. " frame " .. n)
        else
          if cfg.seed_slots then seed_save_slots(cfg.quicksave) end
          if cfg.unlock then unlock_all_in_ram(1) end
          if FORCE_STEP ~= nil then
            local gm2 = peek32(PTR_GAMEMGR)
            local s0 = valid_ptr(gm2) and peek32(gm2) or 0
            if valid_ptr(s0) then put_u16(s0 + 0x0a, FORCE_STEP) end
          end
          if cfg.kind == "vm_mg" then
            unlock_all_in_ram(cfg.help)
            write_op_u32(cur, 0x0012, cfg.mg_id)
          elseif cfg.kind == "vm_script" then
            write_op_load_script(cur, cfg.script)
          elseif cfg.kind == "board" or cfg.kind == "board_config" then
            write_op_load_script(cur, "map_pt1_01")
          elseif cfg.kind == "vm_save_cfm" then
            write_op_none(cur, 0x0017)
          elseif cfg.kind == "vm_op" then
            if cfg.arg ~= nil then
              write_op_u32(cur, cfg.op, cfg.arg)
            else
              write_op_none(cur, cfg.op)
            end
          end
          poke32(vmctx + 0x14, 0) -- force VM state -> RUNNING so it executes injected op immediately
          if cfg.kind == "vm_save_cfm" or cfg.kind == "board_config" then
            phase = 1 -- stay in phase 1 until target scene appears (handled above/below)
            if cfg.kind == "board_config" then phase = 3 end
          else
            phase = 2
            warped = true
            L.log("WARP " .. SCENE .. " frame " .. n)
          end
        end
      end
    end

    -- Step 5b: Advance N dialogue lines in target ADV script to reach a choice box
    if cfg.kind == "vm_script" and cfg.advance and phase == 2 and vt == VT_ADV then
      local strm, buf, _, vmctx = cur_vm_stream()
      local fname = strm ~= 0 and read_cstr(strm + 4, 48) or ""
      if string.find(fname, cfg.script, 1, true) and valid_ptr(buf) then
        local gm = peek32(PTR_GAMEMGR)
        local tw = valid_ptr(gm) and peek32(gm + 0x14) or 0
        local chp = valid_ptr(tw) and peek32(tw + 0x58) or 0
        local choice_active = (chp >= buf and chp < buf + 0x20000)
        if valid_ptr(tw) and not choice_active and adv_presses < cfg.advance + 10 then
          if peek32(vmctx + 0x14) == 2 and (n - last_press_frame) >= 8 then
            poke32(vmctx + 0x14, 0)
            adv_presses = adv_presses + 1
            last_press_frame = n
          end
        end
      end
    end

    -- Step 6: Board -> Board Config menu (press X once board state == 2)
    if cfg.kind == "board_config" and vt == VT_BOARD and phase == 3 then
      if peek32(sc + 0xdc) == 2 then
        L.press("x", 4)
        phase = 4
        warped = true
        L.log("WARP " .. SCENE .. " frame " .. n)
      end
    end
  end

  if SCENE_FLAG then
    local ok = scene_reached()
    _G.WARP_SCENE_OK = ok
    if ok ~= last_ok then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last_ok = ok
    end
  end
  _G.WARP_DONE = warped
end)
