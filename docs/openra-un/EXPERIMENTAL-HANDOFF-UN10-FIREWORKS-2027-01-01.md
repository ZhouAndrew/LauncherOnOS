# OpenRA UN 1.10 + New-Year Fireworks experimental handoff

Date: 2027-01-01

This commit records the experimental artifacts for Codex continuation. The large binary packages remain in ChatGPT Library and are referenced by stable Library IDs; this avoids duplicating large AppDir/ORAMAP binaries in Git history.

## UN 1.10

Repository: `ZhouAndrew/LauncherOnOS`
Branch: `archive/openra-un/ca-1.10-development-2026-12-31`

Library artifacts:
- Full experimental handoff: `libfile_63f2e4f7645081919669094e695df800`
- README index: `libfile_5b33be0dc48881919f8eff30f088368e`
- Tactical-airlift checkpoint: `libfile_0ea1d5cea3348191b892e4b31291af57`
- Tactical AppDir ZIP: `libfile_a8c017113bf481919d89d2eb65a356a7`
- Tactical-airlift report: `libfile_7b3f12e0f8988191955f398028f2f069`

Recorded branch work:
- AirfieldMerge unified `un.airfield`
- shared `un.lightfactory.base`
- paid air intercept support
- AWACS escort lifecycle rule wiring
- compiled fire-reservation assemblies from the construction checkpoint
- two-stage regional Carryall tactical-airlift prototype
- denser purchased-airdrop spacing

Evidence:
- clean build 5/5
- Tournament Island Utility: PASS
- tactical-airlift static audit: PASS
- dedicated CA server smoke: alive 20 seconds, intentional timeout

Still experimental:
- no real GUI/skirmish acceptance for tactical airlift, AWACS, Short Sword, AI, save/load, multiplayer or long-duration performance
- complete MIX/content and GUI environment remain required

## New-Year Fireworks Showcase 0.1.4

Library artifacts:
- ORAMAP: `libfile_b90eec64213c8191b9084f3714058b03`
- ZIP: `libfile_ea17a819c3c081918f14022c35154362`
- HANDOFF: `libfile_a5b83b94e6b08191a0f245695f5bcf83`

Features:
- peaceful showcase map
- reused airlift/barrel/fire/rocket/flare/Lua timeline mechanisms
- `SHOW_TEXT` UTF-8 text, one character per line, optional punctuation
- flare pixel glyphs and unknown-glyph fallback

Still experimental:
- new 0.1.4 live GUI/visual, ignition, rocket, text and bitmap-unit formation acceptance remains pending

## Continuation rules

Do not merge main. Treat the Library binaries as experimental construction artifacts. Keep static, automated, Utility, server-smoke, GUI, skirmish, multiplayer and long-run evidence separate. Save subsequent checkpoints and logs to this branch and Library.