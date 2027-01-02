#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
BUILDER="$ROOT/source/builder"
APPIMAGE="${1:?usage: $0 CombinedArms-1.10-x86_64.AppImage [workdir] [seconds]}"
WORK="$(realpath -m "${2:-$ROOT/../../un-recovery/un-ai-dedicated-run}")"
DURATION="${3:-20}"
PORT="${UN_AI_PORT:-1234}"
rm -rf "$WORK"
mkdir -p "$WORK/home/.config" "$WORK/generated"
bash "$BUILDER/build.sh" "$APPIMAGE" "$WORK/AppDir" --no-launch >"$WORK/build.log" 2>&1
python3 "$ROOT/ai-test/generate-un-ai-server-map.py" \
  "$WORK/AppDir/usr/lib/openra/mods/ca/maps/tournament-island.oramap" \
  "$WORK/generated/UN-AI-AllBots.oramap"
install -m 0644 "$WORK/generated/UN-AI-AllBots.oramap" "$WORK/AppDir/usr/lib/openra/mods/ca/maps/"
export HOME="$WORK/home"
export XDG_CONFIG_HOME="$HOME/.config"
export SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1
set +e
timeout "$DURATION" "$WORK/AppDir/usr/bin/openra-ca-server" \
  Game.Mod=ca Server.Map=UN-AI-AllBots.oramap \
  Server.EnableSingleplayer=true Server.ListenPort="$PORT" \
  Server.RecordReplays=true Server.EnableSyncReports=true \
  >"$WORK/server.log" 2>&1 &
server_pid=$!
sleep 2
if kill -0 "$server_pid" 2>/dev/null; then server_alive=PASS; else server_alive=FAIL; fi
if python3 - "$PORT" <<'PY'
import socket, sys
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(1)
try:
    s.connect(('127.0.0.1', int(sys.argv[1])))
    s.send(b'')
except OSError:
    raise SystemExit(1)
PY
then udp=PASS; else udp=FAIL; fi
wait "$server_pid"; rc=$?
set -e
printf 'server_exit=%s\nserver_alive=%s\nudp_listener=%s\n' "$rc" "$server_alive" "$udp" | tee "$WORK/result.txt"
if grep -q 'Starting dedicated server for mod: ca' "$WORK/server.log"; then echo 'server_start=PASS' | tee -a "$WORK/result.txt"; else echo 'server_start=FAIL' | tee -a "$WORK/result.txt"; fi
cat >"$WORK/HANDOFF.md" <<'EOF'
# UN 1.10 dedicated AI fixture

This run uses the official CA 1.10 AppImage, the recovered UN YAML, and a generated map with four `normal` UN bot slots. The dedicated server is real and is started with `Server.Map`, `Server.EnableSingleplayer`, replay recording, and sync-report settings. `Launch.Connect` is the client parameter for a later GUI client connection.

This script proves server startup and UDP listener only. It does not claim AI combat: OpenRA 1.10 still requires a client/lobby admin to issue `startgame`; `EnableSingleplayer` does not auto-start a bot-only lobby.
EOF
exit 0
