-- Force Warning(0) = warning03 (corrupt save error) via 1 exec hook on Warning ctor (0x02055f8c).
-- Used with --debugger alongside tools/debug/warp.lua --var "SCENE='warning_write'".
L.on_exec(0x02055f8c, function()
  memory.setregister("arm9.r1", 0)
end)
