# UN 1.10 tactical airlift continuation

Date: 2027-01-01

## Implemented

- Added two explicit UN Airfield support orders: `un-tactical-airlift-pickup` and `un-tactical-airlift-drop`.
- First target selects a friendly staging area. The script automatically selects up to eight nearby existing friendly Carryable infantry/vehicles, nearest first, and loads them through native `PickupCarryable`; it does not clone or purchase units.
- Second target selects the destination. The rented Carryall unloads there and returns toward the same pickup anchor.
- Rent is fixed at 300 credits in this prototype.
- A destroyed rented transport ends the order without replacement charge, penalty, or compensation claim.
- New-unit purchase formations use denser drops (`SquadOffset` 1536 vs. 3072); Galaxy drop range is 6 cells vs. 12.
- Added reproducible `builder/validation/tactical-airlift-audit.sh`.

## Evidence

- Clean AirfieldMerge build from the official CA 1.10 AppImage: **PASS**, 5/5 stages.
- Tactical airlift static audit: **PASS**.
- Utility/resolved-rules checks for modified Airfield and marker actors: **PASS**.
- Original AppRun preserved byte-for-byte.

## Not claimed

This is not real gameplay acceptance. GUI/encounter testing remains required for two-region selection, infantry and vehicle Carryall compatibility, unload behavior, same-anchor return visuals, transport destruction, no-extra-charge behavior, and purchased-airdrop spacing.