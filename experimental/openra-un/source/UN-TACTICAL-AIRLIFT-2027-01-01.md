# UN 1.10 tactical airlift continuation

Date: 2027-01-01

## Implemented in the AirfieldMerge overlay

- Added two explicit UN Airfield support orders: `un-tactical-airlift-pickup` and `un-tactical-airlift-drop`.
- First target selects a friendly staging area. The script automatically selects up to eight nearby existing friendly Carryable infantry/vehicles, in nearest-first order, and loads them through the native `PickupCarryable` activity. It does not clone or purchase the units.
- Second target selects the destination. The rented Carryall unloads there and returns toward the same pickup anchor.
- Rent is deliberately low and fixed at 300 credits in the current prototype.
- A destroyed rented transport ends the order without a replacement charge, penalty, or compensation claim.
- New-unit purchase airlift formations now use a denser drop arrangement (`SquadOffset` 1536 instead of 3072); Galaxy drop range is 6 cells instead of 12.
- Added a static audit script: `builder/validation/tactical-airlift-audit.sh`.

## Evidence in this pass

- AirfieldMerge clean build from the official CA 1.10 AppImage: PASS, 5/5 stages.
- `tactical-airlift-audit.sh`: PASS (rule/static only).
- Utility/resolved-rules checks for the modified Airfield and tactical marker actors: PASS.
- Original AppRun preserved byte-for-byte.

## Not claimed yet

This is not real gameplay acceptance. A GUI/encounter test still must verify selecting both regions, loading infantry and vehicles, Carryall unload behavior, same-anchor return visuals, transport destruction, no extra charge, and dense purchased-airdrop spacing. Carryall infantry compatibility remains explicitly pending real match evidence.
