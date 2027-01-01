#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
RULES="$ROOT/overlay/rules/un.yaml"
SCRIPT="$ROOT/overlay/scripts/ca-automation.lua"
APPDIR="${1:-}"
for marker in 'OrderName: un-tactical-airlift-pickup' 'OrderName: un-tactical-airlift-drop' 'CameraActor: un.tactical.airlift.pickup' 'CameraActor: un.tactical.airlift.drop' 'un.tactical.airlift.pickup:' 'un.tactical.airlift.drop:' 'DropRange: 6c0' 'SquadOffset: 0,1536,0'; do grep -Fq "$marker" "$RULES" || { echo "missing source marker: $marker" >&2; exit 1; }; done
grep -Fq 'local unTacticalRent=300' "$SCRIPT"
grep -Fq 'PickupCarryable' "$SCRIPT"
grep -Fq 'no additional fee or compensation' "$SCRIPT"
grep -Fq 'state.entry' "$SCRIPT"
if [[ -n "$APPDIR" ]]; then
  OUT="$APPDIR/usr/lib/openra/mods/ca/rules/un.yaml"
  [[ -f "$OUT" ]] || exit 2
  for marker in 'OrderName: un-tactical-airlift-pickup' 'OrderName: un-tactical-airlift-drop' 'un.tactical.airlift.pickup:' 'un.tactical.airlift.drop:' 'DropRange: 6c0'; do grep -Fq "$marker" "$OUT" || { echo "missing built marker: $marker" >&2; exit 1; }; done
fi
printf 'UN tactical airlift audit: PASS (rule/static only)\n'
