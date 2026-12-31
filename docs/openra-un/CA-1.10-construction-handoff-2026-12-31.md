# OpenRA Combined Arms UN 1.10 construction handoff

Date: 2026-12-31

- Official upstream: Inq8/CAmod 1.10, commit `17aa8acf1843c3e37a4092e0691bfe2335cef90d`.
- Official AppImage SHA-256: `6f1bf42950d07cb210bf31a90374abf18388db010968cc4965a67a35bc933ea3`.
- Embedded runtime: .NET CLR 6.0.36. Workspace compiler: .NET SDK 6.0.428.
- Original AppRun preserved byte-for-byte: SHA-256 `5046ba2cec9e386485d13cbe0be91ddd73fa21a6ce58bad15334cd708226ee78`.
- Rebuilt artifacts: `CombinedArms-UN-1.10-AirfieldMerge-x86_64.AppImage` and `CombinedArms-UN-1.10-AirfieldMerge-AppDir.zip`.
- Compiled patched assemblies: OpenRA.Game, OpenRA.Mods.Common, OpenRA.Platforms.Default, OpenRA.Mods.CA.
- Patched AppDir Utility accepted Tournament Island and resolved 8 UN actors/orders. Re-extracted AppImage Utility accepted the map and 4 core actors.
- AirportMerge overlay currently provides unified fixed-wing airport identity, 34 paid airlift orders with duration handling, CarrierMaster and three Hornet variants, plus the existing UN overlay.
- This is a construction checkpoint, not a final release. Remaining work includes complete production/tech unification, reversible catalog hiding, escort/intercept lifecycle, fire-reservation runtime behavior, full amphibious/Orca/drone/airlift/grenade gameplay, numeric research checks, Short Sword, AI, save/load, multiplayer, long-duration performance, descriptions, and full real skirmish.
- Complete legal MIX/content and GUI test environment are unavailable here, so no real skirmish acceptance is claimed.
