# Thunderbird 153.1.0esr startup smoke blocker

Date: 2027-01-01

- Binary version check passed: Mozilla Thunderbird 153.1.0esr.
- Isolated headless addon startup using the current XPI timed out after 12 seconds (exit 124).
- Output included `RenderCompositorSWGL failed mapping default framebuffer, no dt`.
- XDG cache was writable and `MOZ_WEBRENDER=0` was attempted; no install/readback assertion was reached.

This is an environment/runtime smoke blocker, not evidence that the XPI is broken. No GUI or addon installation acceptance is claimed. Continue with a real Xvfb/GUI host or local Codex host when available.

Library evidence:
- Log: `libfile_b9cffa2057888191aec8abd2bc43612b`
- Report: `libfile_b697ee0f031c81918a405aa4e31e30a0`
