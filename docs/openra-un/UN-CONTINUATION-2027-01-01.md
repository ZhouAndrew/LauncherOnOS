# OpenRA Combined Arms UN 1.10 continuation checkpoint

Date: 2027-01-01
Base: official Combined Arms 1.10 AppImage (`6f1bf42950d07cb210bf31a90374abf18388db010968cc4965a67a35bc933ea3`)

## Source-of-truth synchronization

The previous built AppDir already contained the later AWACS / interception / production changes, but the cumulative builder overlay and its checksum still pointed at the earlier `un.yaml`. A clean rebuild from the official AppImage could therefore omit those changes. This checkpoint synchronizes the cumulative source with the built implementation:

- `un.airfield` inherits the paid `^InterceptorsPower` support.
- `un.awacs` launches `un.awacs.hornet` escorts through `CarrierMaster`, with group rearm/respawn and `SlaveDisposalOnKill: DoNothing`.
- `un.awacs.hornet` is explicitly defined and returns to the AWACS while the mother survives; its description records independent control after mother loss.
- `un.lightfactory.base` is the shared production base for `un.airstrip` and `un.forwardfactory`.
- `builder/overlay.sha256` covers the synchronized `rules/un.yaml`.
- Reproducible `builder/validation/airfield-merge-source-sync.sh` checks source/build byte identity and required markers.

No old 1.08.2 overlay was layered on top.

## Evidence

- Clean AirfieldMerge builder run from the official AppImage: **PASS**, all five stages.
- Builder Tournament Island Utility validation: **PASS** (`Testing map: Tournament Island`).
- Rebuilt AppDir resolved-rules checks for `un.airfield`, `un.awacs`, `un.awacs.hornet`, `un.lightfactory.base`, `un.minelayer`, `un.orca`, and `un.shortsword`: **PASS**.
- Original AppRun hash remained `5046ba2c...` (byte-for-byte preserved).
- Source overlay and rebuilt `rules/un.yaml` are byte-identical.
- Previously compiled patched assemblies were retained in the rebuilt AppDir.

## Not claimed

This remains a construction checkpoint. No new claim is made for visual GUI play, a real skirmish, AWACS combat return/rearm/loss behavior, fire-reservation combat behavior, multiplayer sync, save/load, or long-duration performance. Complete MIX/original-content availability and a working GUI test harness remain required.

## Library artifacts

- `OpenRA-UN-1.10-continuation-checkpoint-2027-01-01(1).zip`
- `CombinedArms-UN-1.10-rules-sync-AppDir.zip`
- `UN-CONTINUATION-2027-01-01(1).md`
