# Task Planner unified development claims and assembly demos

Date: 2027-01-01

## Single development line

All continuing work uses the existing branch:

`archive/home-extension/task-planner-0.1.51-2026-12-27`

No UI/CLI/data/compatibility/demo/assembly long-lived branch is used. The earlier temporary demo branch was not used for implementation and is not the project mainline.

## Claims

| Module | Owner | Scope | Status | Dependencies |
|---|---|---|---|---|
| All Task Planner modules and final integration | dot | data core, SQLite, sync, conflict, UI, CLI, platform adapters, build and archives | dot is fully responsible; ongoing; 86 tests, 84 pass, 0 fail, 2 skip | Native/SQLite/Radicale/peer replaceable |
| UI/HTML/CLI compatibility | dot | existing contract/text/conflicts plus source-tree Demo A | ongoing | shared business contract |
| Component assembly | dot | formal `src/assembly/assembler.mjs` plus source-tree Demo B | integrated prototype, included in XPI build | manifests, safety gate, platform capabilities |
| Codex | optional user-invoked tool | temporary miscellaneous work, focused sprints or special investigations | not a prerequisite; no work waits for Codex | dot checks and integrates any returned work |

## Demo artifacts

- Source-tree path: `task-planner/src/demos/assembly`
- Integrated assembly module: `task-planner/src/src/assembly/assembler.mjs`
- Latest Library checkpoint: `libfile_98f3460d39b48191a311575658114d41`
- Latest XPI: `libfile_c0bd583c51008191b12f23819008ce80`
- Latest Handoff: `libfile_4021f96ce3908191b268fcaa7bc45ae9`

Demo A uses the existing command vocabulary and state model. Demo B adds a declarative Manifest/registry/resolver prototype with topological dependency resolution, cycle detection, platform/capability checks, optional degradation and a mandatory non-replaceable safety gate. Radicale and Thunderbird are optional components, not global dependencies.

## Evidence boundary

- Full suite: 86 total, 84 passed, 0 failed, 2 skipped.
- Demo tests: 6 passed, 0 failed.
- Linux/Windows CLI modes: simulated compatibility modes using the shared command vocabulary.
- Assembly plan and diagnostics generated.
- HTML screenshot was not produced because the environment's Chromium wrapper points to a missing binary. No screenshot or Thunderbird GUI acceptance is claimed.
- This is an integration prototype; it does not replace real Thunderbird 153.1.0, Radicale, SQLite or physical peer tests.

## Next step

Continue integrating and hardening the resolver in the formal source with small commits and remote-state checks. Dot remains responsible for testing, fixes, build, documentation, archives and final delivery. Preserve confirmation, history protection, write locks and explicit conflict choice in every fallback.
