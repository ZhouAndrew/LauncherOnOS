# New Year Fireworks Showcase 0.1.4

Continuation of Dot's 0.1.3 map. Standalone non-combat Combined Arms event: no starting army, economy, enemies, combat balance or victory conditions. The original map.bin and map.png are retained.

## How to run

Place the supplied ORAMAP in your existing OpenRA user maps directory for CA's exact version. Make sure the normal game content is installed, start CA, select **New Year Fireworks Showcase 0.1.4** in the lobby, and start the event. Do not overwrite the old 0.1.3 map. The map does not include or require a duplicate AppDir.

## Timeline

- 0s: greeting and camera.
- 2s: actual C17-derived native ParaDrop order (six one-HP show barrels; after landing, map-local fuses ignite them; transport orders a same-entry return).
- 32s/34s/36s: three real SCUD-style visual projectiles aimed only at special one-HP show targets; impact triggers decorative sparks.
- 48s: the Chinese bitmap sequence begins (three seconds per entry). One character and at most one associated punctuation mark are shown at a time; each row gets camera focus; long messages paginate.
- After text: full 2027 bitmap, decorative finale, cleanup and closing message.

Only special prop tags `ShowBarrel` and `ShowRocketTarget` are eligible for the two map-local 1-HP warheads. Normal actor damage is not part of this design. Existing base actors/weapon files outside this map are not edited.

## Change text and pixel style

At the top of `fireworks.lua` change `SHOW_TEXT` and optionally set `TEXT_PIXEL_STYLE` to `flare` for particle-style text. The default is `unit`, a harmless static V2-shaped actor, so the text bitmap is formed by units by default. Unknown glyphs show a question-box fallback.

## Script-installed glyph library

The map does not ship a full font or AppDir. Before packing the ORAMAP, run:

```bash
bash tests/install-glyph-library.sh --text '新年快乐，世界和平！'
```

The installer uses a cached Noto CJK font under `~/.cache/openra-fireworks/fonts/`; when absent it downloads the Noto CJK font from the official Noto CJK GitHub source, then calls `generate-glyphs.py` to embed 16×16 glyph rows in `fireworks.lua`. Use `--font /path/to/font.otf --offline` when the machine has no network. Runtime map execution does not download anything; unknown characters use fallback.

Repack only map.yaml, map.bin, map.png, rules.yaml, weapons.yaml, fireworks.lua at ZIP root to create an ORAMAP.

## Status

Utility and Lua mock checks are recorded in the handoff. This is not in-game rendering/physics acceptance; complete CA MIX content and a GUI environment are still required.
