# Task Planner Plus Codex inspection handoff

Date: 2027-01-02 (Asia/Singapore)
Repository: `ZhouAndrew/LauncherOnOS`
Branch: `archive/home-extension/task-planner-0.1.51-2026-12-27`
Latest source baseline before this handoff: `d3cb1af4514a71057bcf1f9b488f4e139f803db2`

## What is synchronized

The directory `home-extension/task-planner-0.1.53/` is the cumulative source and test tree. It includes the Thunderbird compatibility layer, HTML/CLI adapters, SQLite storage, Radicale adapter, peer bridge, replication/conflict handling, daily workflow module, UI, tests, build script, and prior evidence.

The old Task Planner line is preserved. This branch is not main and is not a formal release branch.

## Verification performed for this handoff

These commands were run from `home-extension/task-planner-0.1.53/` on the attached Linux environment:

```bash
node --test tests/*.mjs
node shift-test.mjs
node shift-drift-test.mjs
python3 build.py
```

Results:

- Node suite: **89 tests, 87 passed, 0 failed, 2 skipped**.
- Shift tests: both reported `PASS`.
- XPI build: passed.
- XPI generated in `dist/` with SHA-256 recorded in `evidence/xpi-sha256-2027-01-02.txt`.
- Full output is preserved in `evidence/node24-test-2027-01-02.log`.

## Acceptance boundaries for Codex

The above is automated/Linux source and build evidence. It is **not** evidence of all real-environment acceptance. Codex should separately verify, without treating the automated count as completion:

- Thunderbird 153.1.0 real install, UI entry points, persistence and readback.
- Windows host CLI wrappers.
- Live Radicale incremental sync.
- Offline peer exchange, explicit lock transfer and expired-lock rejection.
- Real conflict comparison and user selection.
- Long-running stability, save/load and any remaining Plus product workflow gaps.

Do not mark a feature complete when it exists only as an isolated module, mock, static demo or build artifact. Record each layer as: source existence, formal workflow integration, user UI entry, persistence/readback, and real-environment test.

## Reproduce

```bash
cd home-extension/task-planner-0.1.53
node --test tests/*.mjs
node shift-test.mjs
node shift-drift-test.mjs
python3 build.py
```
