# Engine/CA patch snapshot

The CA source changes were compiled into the construction AppImage. Engine changes were applied by the deterministic `patch_fire_reservation.py` included in the Library checkpoint because the fetched engine is an ignored dependency tree rather than a tracked submodule.

Key CA changes:
- BulletCA and MissileCA wrap impact in WithUNFireParent.
- CarrierMaster handles the unified `un.airfield` target lifecycle.
- MissileSpawnerMaster reserves/release UN fire for `un.aurora`.
- SpawnedExplodes propagates fire-parent context.
- FireClusterCAWarhead inherits fire reservation onto spawned projectiles.
- OpenRA.Mods.CA.csproj explicitly includes CA sources and links the official Cnc assembly.

Engine patch source of truth: `airfield-builder/UN-CA-1.10-AppDir-Builder-AirfieldMerge/engine-source-uncompiled/patch_fire_reservation.py` in the checkpoint archive.