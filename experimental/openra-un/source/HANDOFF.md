# OpenRA Combined Arms UN 1.10 construction handoff

Date: 2026-12-31

## Restored base

- Official upstream: Inq8/CAmod release `1.10`.
- Verified upstream commit: `17aa8acf1843c3e37a4092e0691bfe2335cef90d`.
- Official AppImage SHA-256: `6f1bf42950d07cb210bf31a90374abf18388db010968cc4965a67a35bc933ea3`.
- AppImage embedded runtime: .NET CLR 6.0.36.
- A local .NET SDK 6.0.428 was provisioned in the Codex workspace for compilation. It is not a claim that the user's host has this SDK.
- Original `AppRun` is preserved byte-for-byte in the generated AppDir: SHA-256 `5046ba2cec9e386485d13cbe0be91ddd73fa21a6ce58bad15334cd708226ee78`.

## Latest built artifacts

- `CombinedArms-UN-1.10-AirfieldMerge-Awacs-x86_64.AppImage`
- `CombinedArms-UN-1.10-AirfieldMerge-Awacs-AppDir.zip`
- Both were rebuilt from the official 1.10 AppImage after compiling the patched engine/CA assemblies. They contain the original AppRun, embedded .NET runtime, CA assets bundled by upstream, and the UN overlay.

## Compiled work in this checkpoint

- Applied the fire-reservation source patch to the 1.10 engine and CA sources.
- Compiled `OpenRA.Game.dll`, `OpenRA.Mods.Common.dll`, `OpenRA.Platforms.Default.dll`, and `OpenRA.Mods.CA.dll` with .NET SDK 6.0.428.
- Compiled CA source with an explicit build project because the upstream CA project references the unbuildable/empty Cnc project in this checkout; the resulting assembly is compiled from the complete CA source set and links against the official Cnc assembly.
- Replaced the corresponding assemblies in the AppDir, then rebuilt the AppImage and AppDir ZIP.

## Implemented rule-level increments

- Fixed-wing UN airports are merged into one `un.airfield` production identity.
- The 34 paid airlift orders remain distinct and have explicit build-duration handling.
- Added shared `un.lightfactory.base` production definition; `un.airstrip` and `un.forwardfactory` inherit common VehicleSQ/VehicleMQ/ParadropVehicle/UNLight queues while retaining their own visuals, prerequisites and descriptions.
- Enabled the existing paid `^InterceptorsPower` on `un.airfield`.
- Added AWACS escort rule wiring: dedicated `un.awacs.hornet`, `CarrierMaster`, group rearm/respawn, and `SlaveDisposalOnKill: DoNothing` so launched escorts are not forcibly killed when the mother AWACS dies.
- CarrierMaster and the existing autonomous Hornet variants remain present.

## Verified in this environment

- AirfieldMerge `build.sh`: exit code 0 after the latest overlay changes.
- AWACS/escort audit script: all six rule-level checks pass.
- Patched AppDir Utility: Tournament Island YAML check passed (`Testing map: Tournament Island`, exit 0).
- Patched AppDir resolved-rule checks passed for `un.awacs`, `un.awacs.hornet`, `un.airfield`, `un.lightfactory.base`, `un.airstrip`, `un.forwardfactory`, `un.interceptor`, and the existing UN airlift/core actors.
- The rebuilt AppImage was re-extracted and its embedded AppRun Utility again accepted Tournament Island and resolved the new AWACS/production/intercept actors.
- The AppDir/AppRun runtime was previously started successfully; current environment lacks Xvfb for a new GUI run, so this checkpoint does not upgrade that result to a fresh GUI test.

## Not yet acceptance-complete

This is a construction checkpoint, not a claim that every historical request is finished. The following still need implementation and/or real tests:

1. Universal unification of all equivalent production buildings and full technology-tree audit.
2. Reversible production-catalog hiding.
3. AWACS/five-gen escort lifecycle real behavior: paid replacement, mother-death independent control, reload and return in a real match.
4. Full fire-reservation engine runtime behavior test.
5. Full amphibious mine/sweep, Orca, airport-drone, airlift and grenade gameplay acceptance.
6. Numeric verification of every research upgrade.
7. Short Sword, AI, save/load, multiplayer synchronization and long-duration skirmish acceptance.
8. Stutter/repeated-calculation investigation under long real matches.
9. Complete in-game descriptions audit.
10. Complete original MIX/content test set is still unavailable in this environment, so no full visual/skirmish acceptance is claimed.

## Rule for continuation

Do not layer the old 1.08.2 migration overlay on top of this AirfieldMerge overlay. Treat the AirfieldMerge overlay as the current 1.10 source of truth, and use older checkpoints only as historical reference.
