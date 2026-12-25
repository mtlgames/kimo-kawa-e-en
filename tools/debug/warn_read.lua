-- Force Warning(2) = warning01 (save read error) via 1 exec hook on Warning ctor (0x02055f8c).
-- Used with --debugger alongside tools/debug/warp.lua --var "SCENE='warning_write'".
L.on_exec(0x02055f8c, function()
  memory.setregister("arm9.r1", 2)
end)
