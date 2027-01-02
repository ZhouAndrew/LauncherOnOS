# UN 1.10 runtime fixes

This overlay records fixes applied while running the experimental CA 1.10 AppDir.

- Add `un.yaml` and `weapons/un.yaml` to `mod.content.yaml` so UN actors and weapons are loaded.
- Map the UN faction flag to the Allied flag region in `chrome.yaml`.
- Reuse Allied player UI artwork through `player-ui-un` and `player-ui-bits-un`.
- Add a `un.oilr` sequence alias inheriting the existing `oilr` sequences.
- Keep the fireworks source outside the map scan directory until a valid `map.bin` is supplied.

These are construction fixes. GUI, skirmish, and fireworks gameplay acceptance remain separate.
