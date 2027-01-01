# New-Year Fireworks Showcase 0.1.3 handoff

Date: 2027-01-01

## Added demo

The editable map script now exposes ShowTextSequence(text, anchor, options). Edit SHOW_TEXT in fireworks.lua to enter UTF-8 Chinese text. The script parses characters, attaches at most one following punctuation mark to its preceding character, displays one glyph plus punctuation at a time, clears it, and advances to the next vertical row around the central bitmap anchor. Built-in glyphs cover 新、年、快、乐、你、好、！、。、，、？; unknown glyphs use a visible fallback box.

## Library artifacts

- ZIP: libfile_8beb989191408191ae72320f250ea357 (version 1)
- ORAMAP: libfile_02e96f28c4d481919c2fddbac37adeb8 (version 1)
- ZIP SHA256: c56cdd5da667b3b2b16d321d6855949db7f3dea3385efd46bfa2e704c60b3e48
- ORAMAP SHA256: 2b8746bdf58babc1bf93dd1e568514505c67de19fbb06f88e8a41cf301cdb520

## Test boundary

Static Lua delimiter/UTF-8 layout checks and ORAMAP ZIP integrity passed. The prior stock Combined Arms Utility check for 0.1.2 is retained. No fresh CA AppImage Utility run or GUI/visual in-match run was available for 0.1.3; do not mark this increment as real gameplay acceptance.

This is an independent archive document only; it does not merge main.
