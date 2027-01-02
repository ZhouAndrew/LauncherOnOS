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
