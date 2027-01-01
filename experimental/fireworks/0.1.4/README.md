# New Year Fireworks Showcase 0.1.4

Continuation of Dot's 0.1.3 map. Standalone non-combat Combined Arms event: no starting army, economy, enemies, combat balance or victory conditions. The original map.bin and map.png are retained.

## How to run

Place the supplied ORAMAP in your existing OpenRA user maps directory for CA's exact version (typically `~/.config/openra/maps/ca/1.08.2-navalfix/` or `~/.config/openra/maps/ca/1.10/` on Linux, possibly `~/.openra/maps/ca/...` for an older support directory). Make sure the normal game content is installed, start CA, select **New Year Fireworks Showcase 0.1.4** in the lobby, and start the event. Do not overwrite the old 0.1.3 map.

## Timeline

- 0s: greeting and camera.
- 2s: actual C17-derived native ParaDrop order (six one-HP show barrels; after landing, map-local fuses ignite them; transport orders a same-entry return).
- 32s/34s/36s: three real SCUD-style visual projectiles aimed only at special one-HP show targets; impact triggers decorative sparks.
- 48s: the Chinese bitmap sequence begins (three seconds per entry). One character and at most one associated punctuation mark are shown at a time; each row gets camera focus; long messages paginate.
- After text: full 2027 bitmap, decorative finale, cleanup and closing message.

Only special prop tags `ShowBarrel` and `ShowRocketTarget` are eligible for the two map-local 1-HP warheads. Normal actor damage is not part of this design. Existing base actors/weapon files outside this map are not edited.

## Change text and pixel style

At the top of `fireworks.lua` change `SHOW_TEXT` and optionally `TEXT_PIXEL_STYLE` from "flare" to "unit" (a harmless static V2-shaped actor). 65 generated glyphs cover common Chinese words, punctuation, digits and uppercase Latin. Unknown glyphs show a question-box fallback.

For more characters, use the included generator (Pillow + Noto Sans CJK SC or a specified local font):

```bash
python3 tests/generate-glyphs.py fireworks-showcase/fireworks.lua --text '新年快乐，世界和平！'
```

Repack **only** map.yaml, map.bin, map.png, rules.yaml, weapons.yaml, fireworks.lua at ZIP root to create an ORAMAP.

## Status

Fresh CA 1.08.2-navalfix and the current UN 1.10 AppDir engine Utility rules validation both exited 0. UN emits ten inherited UN condition warnings, not new show-map warnings. Native Lua 5.1 mock-timeline tests passed 7/7. This is not in-game rendering/physics acceptance: both supplied runtime archives lack the required MIX game content.
