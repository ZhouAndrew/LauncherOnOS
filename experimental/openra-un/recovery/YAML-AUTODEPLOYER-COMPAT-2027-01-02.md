# YAML-only AutoDeployer compatibility checkpoint

Date: 2027-01-02

The old AutoDeployer@UNSupportBot reference was replaced with CA 1.10's existing YAML IssueOrderToBot mechanism. No C# source or DLL was changed.

The compatibility overlay preserves the intended bot behavior:

- Periodically trigger with 825 tick interval.
- Damage trigger with 825 tick interval.
- 100% order chance.
- Existing native GrantConditionOnDeploy order.
- Radar/EMP/warp conditions.
- UN Hornet, Vulkan, Galaxy and Airfield YAML compatibility aliases required by the 1.10 overlay.

Verification on the official CA 1.10 AppImage:

- Builder stages: 5/5 passed.
- Tournament Island Utility check: passed.
- Output: UN-yamlcompat2 AppDir built successfully.
- C# changes: none.
- Real GUI/skirmish/AI acceptance: still pending.

- AppRun startup log reached `Loading mod: ca` and `Loading mod: ca-content` without the old missing-type/file/YAML-truncation errors; GUI interaction remains unverified in the dummy display environment.
