# OpenRA UN 1.10 + New-Year Fireworks experimental handoff

Date: 2027-01-01

This commit records the experimental artifacts for Codex continuation. The core text source files are published in this branch. Large AppDir/ORAMAP binaries remain in Library because they are too large for ordinary GitHub contents commits.

## GitHub source tree

- `experimental/openra-un/source/builder/overlay/rules/un.yaml`
- `experimental/openra-un/source/builder/overlay/rules/ai.yaml`
- `experimental/openra-un/source/builder/overlay/scripts/ca-automation.lua`
- `experimental/openra-un/source/builder/overlay/weapons/un.yaml`
- `experimental/openra-un/source/builder/build.sh`
- `experimental/openra-un/source/builder/validation/tactical-airlift-audit.sh`
- `experimental/openra-un/source/patched-source/...` includes fire-reservation and CarrierMaster C# sources.
- `experimental/fireworks/0.1.4/...` includes Lua, map YAML, rules, weapons, tests and glyph installation scripts.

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

GitHub source tree:
- `experimental/fireworks/0.1.4/fireworks.lua`
- `experimental/fireworks/0.1.4/map.yaml`
- `experimental/fireworks/0.1.4/rules.yaml`
- `experimental/fireworks/0.1.4/weapons.yaml`
- `experimental/fireworks/0.1.4/tests/install-glyph-library.py`
- `experimental/fireworks/0.1.4/tests/install-glyph-library.sh`

The map does not use an AppDir delivery. Run the glyph installer before packing:
`bash tests/install-glyph-library.sh --text '新年快乐，世界和平！'`
It uses a cached or downloaded Noto CJK font to generate embedded glyph rows. Runtime map execution does not download; offline font mode and fallback are supported.

Library artifacts:
- ORAMAP: `libfile_b90eec64213c8191b9084f3714058b03`
- Original ZIP: `libfile_ea17a819c3c081918f14022c35154362`
- Script-glyph source ZIP: `libfile_cf5b613608888191be3242dc15b9deff`
- HANDOFF: `libfile_a5b83b94e6b08191a0f245695f5bcf83`

Still experimental:
- new 0.1.4 live GUI/visual, ignition, rocket, text and bitmap-unit formation acceptance remains pending

## Continuation rules

Do not merge main. Treat Library binaries as experimental construction artifacts and GitHub as the reviewable source mirror. Keep static, automated, Utility, server-smoke, GUI, skirmish, multiplayer and long-run evidence separate. Save subsequent checkpoints and logs to this branch and Library.