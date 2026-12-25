-- Post-warp action sequencer for Kimo Kawa E! (NDS) QA tours.
-- Loaded after tools/debug/warp.lua with --var "ACTIONS='wait:40;shot:s0;press:right:6;wait:40;shot:s1;stop'"
-- Starts running once _G.WARP_SCENE_OK (if SCENE_FLAG is set) or _G.WARP_DONE becomes true. Lua 5.1 safe.

local steps = {}
for tok in string.gmatch(ACTIONS or "", "[^;]+") do
  tok = tok:match("^%s*(.-)%s*$")
  if tok ~= "" then
    local cmd, a1, a2 = tok:match("^([^:]+):?([^:]*):?(.*)$")
    steps[#steps + 1] = { cmd = cmd, a1 = a1, a2 = a2 }
  end
end

local started = false
local idx = 1
local wait_left = 0

L.on_frame(function(n)
  if #steps == 0 then return end
  if not started then
    local ready = SCENE_FLAG and _G.WARP_SCENE_OK or (not SCENE_FLAG and _G.WARP_DONE)
    if not ready then return end
    started = true
    L.log("POST_START frame=" .. n)
  end

  if wait_left > 0 then
    wait_left = wait_left - 1
    return
  end

  while idx <= #steps do
    local s = steps[idx]
    idx = idx + 1
    if s.cmd == "wait" then
      wait_left = tonumber(s.a1) or 1
      return
    elseif s.cmd == "shot" then
      L.log("POST_SHOT " .. s.a1 .. " frame=" .. n)
      L.shot(s.a1 .. ".png")
    elseif s.cmd == "press" then
      local hold = tonumber(s.a2) or 6
      L.press(s.a1, hold)
      wait_left = hold
      return
    elseif s.cmd == "stop" then
      L.log("POST_STOP frame=" .. n)
      L.stop()
      return
    else
      error("post_actions.lua: unknown step " .. tostring(s.cmd))
    end
  end
end)
