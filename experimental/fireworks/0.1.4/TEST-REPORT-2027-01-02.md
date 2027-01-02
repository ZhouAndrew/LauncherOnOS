# Fireworks 0.1.4 follow-up verification — 2027-01-02

## Executed

- Native Lua 5.1 mock timeline: PASS 8/8, including bitmap-unit map-bound checks.
- Python syntax compile for glyph installer/generator: PASS.
- Script-installed glyph path regression: fixed. `tests/install-glyph-library.sh` now targets the package's actual `fireworks.lua` instead of the nonexistent `fireworks-showcase/fireworks.lua`.
- Offline/local-font installer run with `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`, face index 2 and text `新年快乐！`: PASS, generated 65 glyphs and restored the source after the check.

## Still not verified

This remains source/mock/Utility evidence. It does not prove a real CA GUI event. Transport trajectory, actual barrel ignition visuals, rocket projectile rendering/impact, audio, bitmap unit positions, Chinese glyph appearance, and cleanup still require a complete CA runtime with GUI and MIX content.
