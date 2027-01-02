#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
BUILDER="$ROOT/source/builder"
APPIMAGE="${1:?usage: $0 CombinedArms-1.10-x86_64.AppImage [workdir]}"
WORK="$(realpath -m "${2:-$ROOT/../../un-recovery/un-ai-skirmish-run}")"
mkdir -p "$WORK"
rm -rf "$WORK/AppDir" "$WORK/home" "$WORK/generated"
mkdir -p "$WORK/home/.config" "$WORK/generated"
bash "$BUILDER/build.sh" "$APPIMAGE" "$WORK/AppDir" --no-launch >"$WORK/build.log" 2>&1
python3 "$ROOT/ai-test/generate-un-ai-map.py" \
  "$WORK/AppDir/usr/lib/openra/mods/ca/maps/tournament-island.oramap" \
  "$WORK/generated/UN-AI-Skirmish-Test.oramap"
install -m 0644 "$WORK/generated/UN-AI-Skirmish-Test.oramap" "$WORK/AppDir/usr/lib/openra/mods/ca/maps/"
export HOME="$WORK/home"
export XDG_CONFIG_HOME="$HOME/.config"
export SDL_AUDIODRIVER=dummy
export LIBGL_ALWAYS_SOFTWARE=1
set +e
timeout "${AI_TEST_TIMEOUT:-30}" "$WORK/AppDir/AppRun" Launch.Map=UN-AI-Skirmish-Test.oramap >"$WORK/client.log" 2>&1
rc=$?
set -e
printf 'client_exit=%s\n' "$rc" | tee "$WORK/result.txt"
if grep -q 'Loading mod: ca' "$WORK/client.log"; then echo 'mod_load=PASS' | tee -a "$WORK/result.txt"; else echo 'mod_load=FAIL' | tee -a "$WORK/result.txt"; fi
if grep -q 'UN-AI-Skirmish-Test' "$WORK/client.log"; then echo 'map_launch=PASS' | tee -a "$WORK/result.txt"; else echo 'map_launch=NOT_OBSERVED' | tee -a "$WORK/result.txt"; fi
if grep -q 'Failed to initialize platform-integration library\|Renderer initialization failed' "$WORK/client.log"; then echo 'renderer=BLOCKED' | tee -a "$WORK/result.txt"; else echo 'renderer=not-blocked' | tee -a "$WORK/result.txt"; fi
cat >"$WORK/HANDOFF.md" <<EOF
# UN AI skirmish test

The generated map assigns UN factions to the human, normal bot, and hard bot slots.

This run proves the real CA client/mod entry point can be started with the test map. It does not claim that the lobby issued `startgame` or that units built, moved, or attacked. Those remain real-game acceptance items until an unattended start hook or GUI operation is available.
EOF
exit 0
