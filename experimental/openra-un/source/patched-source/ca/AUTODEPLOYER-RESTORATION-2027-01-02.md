# Historical AutoDeployer restoration checkpoint

Date: 2027-01-02

The historical UN rule using `AutoDeployer@UNSupportBot` is intentionally preserved. CA 1.10 currently fails Utility with:

`Missing Type: AutoDeployerInfo`

The missing CA-specific source has been restored under:

- `experimental/openra-un/source/patched-source/ca/Traits/AutoDeployer.cs`
- `experimental/openra-un/source/patched-source/ca/Traits/Player/AutoDeployManager.cs`

These sources preserve the historical YAML fields and behavior: periodic/damage triggers, deploy chance, deploy/undeploy timing, bot order batching, and existing deploy-order traits.

Status:

- Source recovery: complete.
- Exact CA 1.10 assembly integration/build: not yet complete.
- Utility, GUI and skirmish acceptance: blocked until the exact CA 1.10 engine build includes these traits.
- Do not remove the historical YAML as a workaround.
