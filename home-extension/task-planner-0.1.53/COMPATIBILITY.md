# Task Planner 0.1.51 — compatibility development checkpoint

2026-12-27. Development candidate, not a release. Thunderbird remains the first and authoritative running platform.

## Provenance
Repository ZhouAndrew/caldav_assistant_skeleton, branch dev/task-planner-0.1.48-confirmed-execution, commit 0f49a9193becc204a025465f7478a68f117e58d6. Recovered independent_thunderbird_task_planner/ complete baseline, overlaid newer root src/ and tests (0.1.50). Previous daily-workflow framework restored unchanged into src/application/daily-workflow.mjs and tests/daily-workflow.mjs; design notes in DAILY-WORKFLOW-ORIGINAL.md. No remote Git push. No real profile or server changed.

## Design
Native TB shared HTML/CSS/JS => plannerClient => native runtime message => original background queue.
External HTML or Linux/Windows CLI => same plannerClient => authenticated localhost gateway => TB outbound bridge => same original background dispatch.
Background => grouped Task/Event/Calendar/Settings/protection port with compatibility facade => existing Thunderbird Experiment API and browser.storage.local.
No new database and no independent synchronization, scheduling algorithm, or alternate CalDAV implementation. Existing profile identity, settings schema, native API and calendar revision checks remain in use. Two independent random tokens, no listener on non-loopback interfaces; tokens never persisted in profile by the new components. Bridge must be explicitly enabled, read-only by default; externally accessible actions allowlisted. External clients cannot force-edit/delete or release protection, access credentials, or reconfigure the bridge. Native UI retains original protection and editing features. Opening a task or event in another client invokes native TB dialog when write permission was explicitly granted.

## Run (Node.js 24 or newer on Linux/Windows)
1. Use a disposable Thunderbird 153.1.0 test profile, install the candidate XPI in dist. Keep production backups; do not overwrite production profiles until actual validation.
2. From archive directory: `node tools/gateway.mjs`. Keep console private; it prints two separate 64-character tokens.
3. Open Task Planner in Thunderbird. Expand 跨界面连接; paste **Thunderbird bridge token**. Enable external write access only if desired, click connect. Gateway running alone cannot access a profile.
4. HTML: open http://127.0.0.1:17315/ and paste **HTML / CLI client token**. Original Task Planner HTML/CSS/JS, preview resizing, agenda, task sorting, confirmation dialog etc. are shared. Context menu is a limited HTML fallback; native item editing opens Thunderbird. Native WordPress credential forms are not supported externally.
5. CLI: `node tools/cli.mjs tasks`; paste client token, not bridge token. Or set TASK_PLANNER_TOKEN as a temporary environment variable (avoid shell history). Commands: tasks, calendar, calendars, history, current, starts, settings, set-settings FILE, review, open-task N, open-event N, start N, stop, complete, cancel, shelve N, unshelve N, order N VALUE. Add --json for task/calendar/history/settings data. To edit settings export settings --json, edit complete JSON, then run set-settings FILE; current and proposed values shown before confirmation. Calendar writes separately require a reviewed token. Node command syntax identical for both operating systems; Windows has not been tested on a real machine.
6. Disconnect bridge from native panel before stopping gateway (Ctrl+C). If the gateway reports an unknown result, inspect Thunderbird before retry; do not replay a write. A stuck dispatched request must be reconciled before restarting gateway.

## Data interface / rendering vocabulary
src/compat/data.mjs: tasks.list/get/setOrder/command/open; events.list/get/write/remove/closeSlot/clearAlarms/open/release; calendars.list/clock/offline/refresh/refreshTasks/links; settings.get/set; protection.setManaged. Internal calls use original semantics, not a public raw CRUD endpoint. Methods that a backend doesn't implement explicitly fail. The legacy facade retains existing business call sites.
src/compat/contract.mjs: request(action,values), subscribe, component registry calendar/taskList/taskForm/eventForm/schedulePreview/currentWork/history/settings.
src/compat/transport.mjs: native runtime or localhost HTTP. src/compat/bridge.mjs + tools/gateway.mjs: explicit opt-in, serial gateway jobs, non-replay.
src/ui/: same single native/HTML renderer; src/compat/text.mjs and tools/cli.mjs: text rendering and operational commands. CLI task/event form uses native editor rather than duplicating the form. No new raw write bypass.

## Test
`node --test tests/*.mjs`, `python3 build.py`.
The gateway end-to-end test exercises actual existing background message handlers through the production bridge with fixture Calendar API; order change creates no event writes before review, confirm writes expected planned slots, old token cannot repeat. CLI process reads same task model. HTML assets served from same source and existing render/helper regressions run. Gateway security/timeout tests cover role isolation, foreign origin, forbidden calls, no ambiguous-write replay. Requires port 17315 free.

Optional real Chrome/Chromium DOM smoke test: set TP_BROWSER_TEST=1 and CHROMIUM_PATH to actual Chromium executable with Playwright installed. Current environment's /usr/bin/chromium is only a wrapper, executable missing. Actual Thunderbird and configured Radicale absent; two integration cases skipped. See COMPAT-TESTS.log. No claims about real Thunderbird 153.1.0 host compatibility or Windows runtime yet.

## 2026-12-27 continuation round

Implemented and tested in the source tree:

- `src/storage/sqlite.mjs`: durable SQLite state, WAL mode, device/lease
  locks, explicit force transfer, append-only change log, sync cursor state,
  and conflict records that preserve both payloads.
- `src/sync/replicator.mjs`: incremental push/apply operations with stale
  base-version detection and no automatic overwrite.
- `src/sync/radicale.mjs`: CalDAV sync-collection REPORT, ETag-guarded PUT /
  DELETE, safe PROPFIND fallback, and explicit 412 conflict results.
- `src/sync/peer.mjs`: opt-in token-authenticated peer bridge for incremental
  pull/push and explicit lock acquire/release when Radicale is unavailable.
- `tests/sqlite-backend.mjs` and `tests/sync-protocol.mjs`: restart
  persistence, lock transfer, conflict preservation, peer protocol and
  Radicale ETag behavior.

The full Node suite is now **79 passed, 2 skipped, 0 failed**. The two skips
remain the real Radicale fixture and real Chromium DOM smoke test. The newly
built candidate XPI is in `dist/`; it includes the new source modules but is
still a development artifact, not a release.

## Remaining
- Start and validate native Thunderbird 153.1.0 in a disposable profile, native forms, alarm/attention, complete protection and real Radicale round trip, followed by real HTML and Windows CLI tests.
- Existing daily workflow helper retained, not yet wired into live morning wizard or new state-changing flows. Do not migrate live data yet.
- The two-calendar Plan/History model, shelf-until timestamp, waste/completed history pairing and confirmed data schema are future migration work; this checkpoint deliberately preserves 0.1.50 data layout. No Radicale calendar creation or direct CalDAV backend yet. All external interfaces depend on running Thunderbird.
- HTML uses same Task Planner components, not Thunderbird's entire XUL/Gecko editor in a browser; CLI opens native editors through bridge, no independent forms or native drag-and-drop on text terminals. Browser/CLI capability parity is not complete.
