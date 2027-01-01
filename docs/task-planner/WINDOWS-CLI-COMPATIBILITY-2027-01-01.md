# Task Planner 0.1.52 Windows CLI wrapper continuation

Date: 2027-01-01

Added to the formal source tree:
- `tools/cli.cmd`
- `tools/cli.ps1`
- `tools/conflicts.cmd`
- `tools/conflicts.ps1`
- `WINDOWS-CLI-COMPATIBILITY.md`
- `tests/windows-cli-wrapper.mjs`

These wrappers locate Node.js and forward arguments to the existing shared `.mjs` entry points. They do not bypass tokens, explicit confirmation, history protection, write locks, or manual conflict choice.

Automated evidence:
- `node --test tests/*.mjs`: 89 tests, 87 passed, 0 failed, 2 skipped.
- Node syntax checks and `node tools/cli.mjs --help`: passed.
- `python3 build.py`: passed.
- XPI SHA-256: `d8ebd8aba00add857145e020eabb59b790e827da748ea863e39ff4f4f65a3064`.

This does not claim a real Windows host, real Thunderbird 153.1.0 GUI, mobile client, outage/peer, or live Radicale acceptance.