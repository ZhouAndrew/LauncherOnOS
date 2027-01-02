# UN 1.10 AI skirmish test fixture

This fixture restores an auditable path for AI participation without replacing the production AI rules. The recovered `rules/ai.yaml` already contains the CA ModularBot personalities and UN production/actor lists. `generate-un-ai-map.py` derives a test map from the shipped Tournament Island map and assigns `normal` and `hard` bot slots to UN players.

Run from a checkout of `ZhouAndrew/LauncherOnOS`:

```bash
bash experimental/openra-un/ai-test/run-un-ai-skirmish.sh /path/to/CombinedArms-1.10-x86_64.AppImage /tmp/un-ai-run
```

The script builds the official CA 1.10-based UN AppDir, injects the generated map, and starts the real client with `Launch.Map`. It records mod/map loading. It does **not** claim combat acceptance: the current stock launcher enters the local lobby, but an unattended `startgame` hook is not present in the shipped engine. The result therefore separates real client loading from actual AI combat.

## Dedicated Server mode

For a real server smoke test with four Normal UN bots:

```bash
bash experimental/openra-un/ai-test/run-un-ai-dedicated.sh /path/to/CombinedArms-1.10-x86_64.AppImage /tmp/un-ai-dedicated 30
```

The script uses `Server.Map=UN-AI-AllBots.oramap`, `Server.EnableSingleplayer=true`, replay recording, and sync reports. It proves the real server starts and listens. A client connects with `Launch.Connect=127.0.0.1:1234`; the server itself does not issue `startgame` automatically.

The all-bot map generator is:

```bash
python3 experimental/openra-un/ai-test/generate-un-ai-server-map.py BASE.oramap OUT.oramap
```

## Acceptance boundary

A real client run with the all-bot map has reached `Game started.` and initialized `PathFinder`, `SpawnStartingUnits`, and four `HarvesterBotModuleCA` instances for approximately 150 seconds without game exceptions. This is a **real game-start/no-crash smoke test**, not proof of attacks, victory, complete replay, or long-duration stability. Those require a normally ended game or GUI/replay observation.
