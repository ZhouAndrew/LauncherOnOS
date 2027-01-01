# Task Planner artifact manifest

Archive branch: `archive/home-extension/task-planner-0.1.51-2026-12-27`

Library:
- XPI: `libfile_30dd218506888191ad982ba343b18c1d`
- Candidate checkpoint: `libfile_7fe4c4c182b88191bd0bb64ec675ef6e`
- Source/tests ZIP: `libfile_4f4b3fefa84c8191aa823c140e51d8e8`

The branch contains handoff and test report documents. Main is not merged. Candidate is not a final release while the alarm/UID reconfiguration real acceptance remains open.

## 0.1.53 development checkpoint — 2027-01-01 (UTC+8)

**Not a final release.** This checkpoint supersedes 0.1.52 for continued development without merging main.

- Full cumulative source/tests ZIP: Library `libfile_06c3264c580c81919cb208f79c22cb6a`
  - `task-planner-0.1.53-source-and-tests-2027-01-01.zip`
  - SHA-256: `2557be8da1e4c22634736fadc2a39c2ec60c92343d59b598e2c492e5b932f600`
- Candidate XPI: Library `libfile_6cab6d340bc08191b50d6872eb69cb3c`
  - `thunderbird-task-planner-0.1.53-20270101T061221Z-ba60f1b9f7264e2fa2fdf730670e317b.xpi`
  - SHA-256: `f039c2abd182614aebd45f9d27f25ae5793aaee0fd6a1c1e954c67862cabc44c`
- Reconstructable unified patch: Library `libfile_073d82db13d4819189149d102ecc62b4`
  - `task-planner-0.1.52-to-0.1.53.patch`
  - SHA-256: `6a61b6ae0cb6f31cd48f1b10b41cb16e270b92c0de8274fa3de403b1087b78ff`
  - GitHub path: `docs/task-planner/0.1.52-to-0.1.53.patch`
  - Verified using `patch -p1` against the SHA-pinned 0.1.52 source; nine runtime/test file outputs match byte-for-byte.
- Handoff: Library `libfile_b0400eaecfdc8191858f3630d1d4f7f8`, GitHub `docs/task-planner/0.1.53-HANDOFF-2027-01-01.md`
- Test report: Library `libfile_8b79ae29c2d481919c65f8bc6b2acd77`, GitHub `docs/task-planner/0.1.53-test-report-2027-01-01.md`
- Requirements status: Library `libfile_fdb00fb2471c8191bc6936b1febbb6b5`, GitHub `docs/task-planner/0.1.53-requirements-2027-01-01.md`

Actual 2027-01-01 Node suite: **89 entries, 87 passed, 0 failed, 2 skipped**; Thunderbird GUI and real Radicale were **not rerun** in this environment. Prior 2026-12-30 GUI evidence is historical only; alarm UID/reconfiguration still requires genuine GUI/provider re-acceptance. Do not interpret a successful XPI build, Node tests or code patch application as final acceptance.
