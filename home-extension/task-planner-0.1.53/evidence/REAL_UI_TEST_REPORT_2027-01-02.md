# Real UI and local remote-desktop test report

Date: 2027-01-02

## Automated baseline

- `node --test tests/*.mjs`: 89 tests, 87 passed, 0 failed, 2 skipped.
- `node shift-test.mjs`: PASS.
- `node shift-drift-test.mjs`: PASS.
- XPI build: PASS.

## HTML browser acceptance

The test harness now accepts `BROWSER=firefox` and `FIREFOX_PATH`, while retaining Chromium support through `CHROMIUM_PATH`. The accepted run used the Playwright-managed Chromium executable at `~/.cache/ms-playwright/chromium-1260/chrome-linux64/chrome`, with Playwright 1.57.0.

Command:

```bash
NODE_PATH=/usr/lib/chatgpt/resources/cua_node/lib/node_modules \
TP_BROWSER_TEST=1 \
CHROMIUM_PATH="$HOME/.cache/ms-playwright/chromium-1260/chrome-linux64/chrome" \
node --test tests/order-attention.mjs
```

Result: 27 passed, 0 failed, 1 skipped. The skipped case is the real Radicale integration test. The HTML browser interaction passed, including token entry, task rendering, preview expansion and page navigation. Screenshot: `browser-test.png`.

## User-level noVNC path

- noVNC source cloned into `user-novnc/`.
- `websockify 0.13.0` installed in project-local `.venv-vnc/`.
- `Xvfb :99`, `x11vnc` and websockify were started without sudo.
- websockify was explicitly bound to `127.0.0.1:6080` and proxied to `localhost:5901`.
- Playwright-managed Chromium loaded `/vnc.html` successfully. Screenshot: `novnc-page.png`.

The temporary services are intentionally cleaned up after the verification command. No public interface was opened.

## Thunderbird investigation

Thunderbird 153.1.0esr is installed. A disposable profile was used under `/tmp`. Launching under Xvfb reproduced an immediate segmentation fault. The following independent variants were tried and all reproduced the crash:

- baseline Xvfb
- `MOZ_X11_EGL=0`, `MOZ_WEBRENDER=0`
- software rendering variables
- content/RDD/GMP sandbox disable variables
- `dbus-run-session` (the test bus itself could not bind under the execution sandbox)

No formal Thunderbird profile was modified. This remains an environment-level launch failure. Real XPI installation and native Thunderbird UI acceptance are still pending a host session where Thunderbird can start.

## Additional Thunderbird crash investigation

A batch gdb run under Xvfb was able to complete Thunderbird initialization and keep the process alive, while direct launches outside gdb reproducibly segfaulted. This points to an execution-sandbox or child-process timing interaction rather than a missing shared library or a profile migration problem. The gdb process did not provide a useful native backtrace because the process remained alive during the observation window.

The direct launch variants and gdb observation were performed only with disposable profiles under `/tmp`. The formal Thunderbird profile was not opened or changed.

## gdb-held native Thunderbird UI and XPI load

A fixed `DISPLAY=:99` Xvfb session was started with `-ac`, then Thunderbird 153.1.0esr was launched under gdb with `/tmp/tb-live-ui` as the disposable profile. This session remained alive while x11vnc and the user-level websockify/noVNC gateway were attached.

The current 0.1.53 XPI was installed into the disposable profile at:

```text
/tmp/tb-live-ui/extensions/independent-task-planner@zhouandrew.addons.thunderbird.net.xpi
```

Thunderbird's menu displayed `Thunderbird Task Planner added to Thunderbird`, and the profile `extensions.json` listed `independent-task-planner@zhouandrew.addons.thunderbird.net`. The native Tasks space opened successfully. Its current warning says all calendars are disabled, so a CalDAV calendar must be configured before real server readback can be exercised.

Evidence screenshots:

- `thunderbird-xpi-installed.png`
- `thunderbird-native-ui2.png`
- `thunderbird-menu.png`
- `thunderbird-tasks-view.png`

## Local Radicale CalDAV round trip

A user-level Radicale 3.9.4 service was configured in `.venv-caldav` on `127.0.0.1:5233`, using only `/tmp/radicale-tp` data and a temporary `test` account. Thunderbird discovered two test collections, and `Task Planner Test` was enabled in the native Calendar view.

Using the Thunderbird native Tasks editor, the task `CalDAV UI Roundtrip Test` was created with description `Thunderbird native UI and Radicale readback test`, start and due time `2027-01-02 15:00` Asia/Singapore, and a generated `VALARM` with `ACTION:DISPLAY` and `TRIGGER:PT0S`.

Radicale `REPORT` readback returned HTTP 207 and the corresponding VTODO:

- UID `b3a5a560-56fc-4602-9ac6-497534b9383f`
- `SUMMARY:CalDAV UI Roundtrip Test`
- `DTSTART` and `DUE` at `20270102T150000` Asia/Singapore
- description preserved
- `VALARM` present with `ACTION:DISPLAY`

Raw response: `radicale-vtodo-readback.txt`. Native UI evidence: `thunderbird-caldav-found-calendar.png`, `thunderbird-new-task-dialog.png`, and `thunderbird-task-saved.png`.
