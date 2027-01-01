# Task Planner unified development claims and assembly demos

Date: 2027-01-01

## Single development line

All continuing work uses the existing branch:

`archive/home-extension/task-planner-0.1.51-2026-12-27`

No UI/CLI/data/compatibility/demo/assembly long-lived branch is used. The earlier temporary demo branch was not used for implementation and is not the project mainline.

## Claims

| Module | Owner | Scope | Status | Dependencies |
|---|---|---|---|---|
| All Task Planner modules and final integration | dot | data core, SQLite, sync, conflict, UI, CLI, platform adapters, build and archives | dot is fully responsible; ongoing; 85 tests, 83 pass, 0 fail, 2 skip | Native/SQLite/Radicale/peer replaceable |
| UI/HTML/CLI compatibility | dot | existing contract/text/conflicts plus source-tree Demo A | ongoing | shared business contract |
| Component assembly | dot | source-tree `src/demos/assembly/demo-b` prototype | prototype running | manifests, safety gate, platform capabilities |
| Codex | optional user-invoked tool | temporary miscellaneous work, focused sprints or special investigations | not a prerequisite; no work waits for Codex | dot checks and integrates any returned work |

## Demo artifacts

- Source-tree path: `task-planner/src/demos/assembly`
- Library ZIP: `libfile_01ca64aa669881918df3dc0b2da9b317`
- ZIP SHA256: `4c091b993711eaabec6c2cea9c6668b8c45c98dbc9a2dfb4a633b701acc1c387`
- Handoff: `libfile_5523f9afa25c8191a1fc1a1715e73a42`
- Tests: `libfile_7656decb981c8191831fbc6f78f8a53f`
- Assembly output: `libfile_45ef5d33a0f88191a9ddb875e3cebabe`

Demo A uses the existing command vocabulary and state model. Demo B adds a declarative Manifest/registry/resolver prototype with topological dependency resolution, cycle detection, platform/capability checks, optional degradation and a mandatory non-replaceable safety gate. Radicale and Thunderbird are optional components, not global dependencies.

## Evidence boundary

- Demo tests: 6 passed, 0 failed.
- Linux/Windows CLI modes: simulated compatibility modes using the shared command vocabulary.
- Assembly plan and diagnostics generated.
- HTML screenshot was not produced because the environment's Chromium wrapper points to a missing binary. No screenshot or Thunderbird GUI acceptance is claimed.
- This is an integration prototype; it does not replace real Thunderbird 153.1.0, Radicale, SQLite or physical peer tests.

## Next step

Continue integrating the resolver into the formal source after interface review, with small commits and remote-state checks. Dot remains responsible for testing, fixes, build, documentation, archives and final delivery. Preserve confirmation, history protection, write locks and explicit conflict choice in every fallback.
