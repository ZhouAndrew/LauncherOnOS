#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
APPIMAGE="${1:?usage: $0 CombinedArms-1.10-x86_64.AppImage CONTENT_HOME WORKDIR [seconds]}"
CONTENT_HOME="${2:?usage: $0 CombinedArms-1.10-x86_64.AppImage CONTENT_HOME WORKDIR [seconds]}"
WORK="$(realpath -m "${3:?usage: $0 CombinedArms-1.10-x86_64.AppImage CONTENT_HOME WORKDIR [seconds]}")"
DURATION="${4:-120}"
: "${DISPLAY:?set DISPLAY to an X11 display}"
BUILDER="$ROOT/source/builder"
rm -rf "$WORK"; mkdir -p "$WORK/home/.config/openra" "$WORK/generated"
bash "$BUILDER/build.sh" "$APPIMAGE" "$WORK/AppDir" --no-launch >"$WORK/build.log" 2>&1
python3 "$ROOT/ai-test/generate-un-ai-server-map.py" \
  "$WORK/AppDir/usr/lib/openra/mods/ca/maps/tournament-island.oramap" \
  "$WORK/generated/UN-AI-AllBots.oramap"
install -m 0644 "$WORK/generated/UN-AI-AllBots.oramap" "$WORK/AppDir/usr/lib/openra/mods/ca/maps/"
if [[ -d "$CONTENT_HOME/.config/openra/Content" ]]; then
  cp -a "$CONTENT_HOME/.config/openra/Content" "$WORK/home/.config/openra/"
elif [[ -d "$CONTENT_HOME/Content" ]]; then
  cp -a "$CONTENT_HOME/Content" "$WORK/home/.config/openra/"
else
  echo "Content directory not found: $CONTENT_HOME" >&2; exit 2
fi
export HOME="$WORK/home"
export XDG_CONFIG_HOME="$HOME/.config"
export SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1
set +e
timeout "$DURATION" "$WORK/AppDir/AppRun" Launch.Map=UN-AI-AllBots.oramap Launch.Benchmark=un-ai >"$WORK/client.log" 2>&1
rc=$?; set -e
printf 'client_exit=%s\n' "$rc" | tee "$WORK/result.txt"
grep -q 'Game started\.' "$WORK/client.log" && echo 'game_started=PASS' | tee -a "$WORK/result.txt" || echo 'game_started=FAIL' | tee -a "$WORK/result.txt"
if grep -Eiq 'Exception|Fatal|Missing Type|File not found|Junk value' "$WORK/client.log" "$WORK/home/.config/openra/Logs"/*.log 2>/dev/null; then echo 'runtime_errors=FOUND' | tee -a "$WORK/result.txt"; else echo 'runtime_errors=NONE_OBSERVED' | tee -a "$WORK/result.txt"; fi
find "$WORK/home/.config/openra/Replays" -type f -name '*.orarep' -printf 'replay=%p\n' 2>/dev/null | tee -a "$WORK/result.txt" || true
exit 0
