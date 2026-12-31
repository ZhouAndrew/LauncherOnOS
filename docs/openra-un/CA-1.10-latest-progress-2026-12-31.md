# OpenRA UN 1.10 latest progress (2026-12-31)

The archive branch now includes rule-level progress beyond the initial construction checkpoint:

- Shared `un.lightfactory.base` centralizes VehicleSQ, VehicleMQ, ParadropVehicle and UNLight queues for `un.airstrip` and `un.forwardfactory`.
- `un.airfield` actively inherits the existing paid `^InterceptorsPower`.
- `un.awacs` now has a dedicated `un.awacs.hornet` escort group, group rearm/respawn and `SlaveDisposalOnKill: DoNothing`.
- .NET 6.0.428 compilation and Utility checks pass; the rebuilt AppImage was re-extracted and rechecked.
- These are rule-level checks only. Real skirmish, multiplayer, save/load, long-duration and performance acceptance remain open because complete MIX/content and GUI match testing are unavailable in the current environment.

Latest artifact hashes:
- AppImage `f87969b1621ae82eeb6416b0df74502f19c82489e21ad8f3b35ffd9526154e73`
- AppDir ZIP `929aede7fdc2cace56cd2862f1f2472c7ce6efd527f8d09e135e5840564b9d9c`
- Checkpoint `3087299e76ee123a05ea0e92fa0ebd844e8cfa6979f83d2f1dc9b5fd1892baaf`

Library IDs are recorded in the root handoff and user-visible Library links. This remains an archive branch and is not merged into main.
