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
- Invalid conflict choice is rejected with explicit `Choose local or remote`.
- Windows wrapper safety test is included in the 89-test suite.

## Blocked

- Thunderbird executable is not installed, so native Thunderbird 153.1.0 GUI/XPI installation cannot run here.
- Radicale executable/Python module is unavailable, so a live Radicale round trip cannot run here.
- Chromium wrapper exists but its real binary is missing; Playwright has no browser binary, so real HTML DOM interaction is skipped.
- No real Windows host is available.

This is real Linux command-line, SQLite, build and archive-integrity evidence. It is not Thunderbird GUI, live Radicale, browser DOM, Windows, mobile, or long-duration acceptance.