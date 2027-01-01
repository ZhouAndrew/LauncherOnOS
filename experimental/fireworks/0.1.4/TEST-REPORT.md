# 0.1.4 test report — 2027-01-01

| Check | Result | Evidence |
|---|---|---|
| CA 1.08.2-navalfix map Utility --check-yaml | PASS, exit 0 | logs/stock-check.log |
| UN 1.10 tactical-airlift AppDir Utility --check-yaml | PASS, exit 0, ten existing UN warnings | logs/un-check.log |
| Native OpenRA Lua 5.1 full mock timeline | PASS 7/7 | logs/lua51-timeline.log |
| Preview terrain audit (drop zone and launch cells) | PASS 116 cells | logs/terrain-preview.log |
| ORAMAP ZIP integrity | PASS | unzip -t |
| Runtime GUI, actual aircraft trajectory, targeting, projectile effects, visual bitmap and audio | NOT VERIFIED | Required original MIX files absent from both supplied runtime archives |

The mock runs the actual map Lua through the exact Lua 5.1 shared library from the supplied stock CA archive, but replaces OpenRA world/actor/trigger operations with deterministic test actors. It verifies call order and timeouts, not actual physics, targeting acceptance or rendering.

No global mod or game assets were changed. The map.bin and map.png were taken unchanged from Dot's 0.1.3. The new 16x16 glyph data was generated from locally installed Noto Sans CJK SC. The 0.1.3 package is preserved. GUI verification remains an explicit release gate.
