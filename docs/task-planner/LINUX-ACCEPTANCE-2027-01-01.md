# Task Planner Linux acceptance pass

Date: 2027-01-01

## Passed

- Linux Node.js v24.24.0.
- Full automated suite: 89 tests, 87 passed, 0 failed, 2 skipped.
- `python3 build.py`: passed.
- Fresh XPI generated: `thunderbird-task-planner-0.1.52-20270101T125751Z-4cff7794565f4d53a3c1b911b90110f5.xpi`.
- XPI `unzip -t`: passed with no archive errors.
- Linux CLI `node tools/cli.mjs --help`: passed.
- Linux conflict CLI with a fresh SQLite file: `list --json` returned `[]`.
- Disposable loopback Radicale 3.9.4 fixture: **29 tests, 28 passed, 0 failed, 1 skipped**; real VTODO/VEVENT write, readback, shelving, explicit start and completion round trip passed.
- Invalid conflict choice is rejected with explicit `Choose local or remote`.
- Windows wrapper safety test is included in the 89-test suite.

## Blocked

- Thunderbird executable is not installed, so native Thunderbird 153.1.0 GUI/XPI installation cannot run here.
- The system Radicale executable/module is unavailable; the pass used a disposable venv-installed Radicale 3.9.4 fixture. This is real loopback acceptance, not the user's production Radicale instance.
- Chromium wrapper exists but its real binary is missing; Playwright has no browser binary, so real HTML DOM interaction is skipped.
- No real Windows host is available.

This is real Linux command-line, SQLite, disposable Radicale loopback, build and archive-integrity evidence. It is not Thunderbird GUI, production Radicale, browser DOM, Windows, mobile, or long-duration acceptance.