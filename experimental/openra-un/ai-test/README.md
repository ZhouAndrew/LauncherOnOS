# UN 1.10 AI skirmish test fixture

This fixture restores an auditable path for AI participation without replacing the production AI rules. The recovered `rules/ai.yaml` already contains the CA ModularBot personalities and UN production/actor lists. `generate-un-ai-map.py` derives a test map from the shipped Tournament Island map and assigns `normal` and `hard` bot slots to UN players.

Run from a checkout of `ZhouAndrew/LauncherOnOS`:

```bash
bash experimental/openra-un/ai-test/run-un-ai-skirmish.sh /path/to/CombinedArms-1.10-x86_64.AppImage /tmp/un-ai-run
```

The script builds the official CA 1.10-based UN AppDir, injects the generated map, and starts the real client with `Launch.Map`. It records mod/map loading. It does **not** claim combat acceptance: the current stock launcher enters the local lobby, but an unattended `startgame` hook is not present in the shipped engine. The result therefore separates real client loading from actual AI combat.
