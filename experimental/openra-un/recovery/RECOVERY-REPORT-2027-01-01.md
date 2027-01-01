# UN 综合性阵营恢复检查点（2027-01-01）

## 发现

此前 1.10 构建器只复制了 `rules/`、`scripts/`、`weapons/`，没有把 `mod.content.yaml`、`mod.yaml` 的 UN 注册项、UN 序列、UN 本地化和 UN Chrome UI 接入正式 CA 1.10 manifest。结果是：源码里有大量 `un.*` actor，但运行时规则/序列/界面没有完整注册，用户看到的综合性 UN 阵营会像“消失”。

另一个问题是，旧的 1.08.2 manifest 不能直接覆盖 CA 1.10 manifest；它会引入旧版本路径和不存在的 `mig-napalm.yaml`。本检查点改为“保留 CA 1.10 原始 manifest，只增加 UN 必需条目”。

## 本次修复

- `apply_overlay.py`：增量注册 `rules/un.yaml`、`sequences/un.yaml`、`weapons/un.yaml`、`fluent/un-peace.ftl`。
- 保留 CA 1.10 的 `mod.yaml` / `mod.content.yaml`，只插入 UN 条目。
- 将历史 1.08.2 Chrome UI 定义作为追加块合并，不覆盖 1.10 Chrome。
- 恢复 UN faction 本地化、UN atlas 别名和必要的单位序列。
- 增加 `un.airborne.base` 的历史兼容别名：不可建造、不被 AI 使用，旧地图/存档引用不会再直接丢失。
- 保留旧 1.08.2 manifest 于 `historical-overlay-1.08.2/`，仅作恢复参考，禁止直接用于 1.10。
- 构建验证不再调用不存在/不可靠的 `--resolved-rules` actor 命令，改为规则定义、manifest 注册和 Utility 地图检查的明确验证。

## 实际验证

- 官方 CA 1.10 AppImage SHA256：`6f1bf42950d07cb210bf31a90374abf18388db010968cc4965a67a35bc933ea3`
- AppRun SHA256 保持：`5046ba2cec9e386485d13cbe0be91ddd73fa21a6ce58bad15334cd708226ee78`
- AirfieldMerge builder：5/5 stages，exit 0。
- `Tournament Island` Utility 规则检查：PASS。
- 检查了 `un.battledrone`、`un.mammoth`、`un.interceptor`、`un.airfield`、`un.airborne.base`、`un.minelayer`、`un.orca` 及空投订单定义。
- 将历史 `implementation.json` 的 105 个 actor 与恢复后的 1.10 规则逐项比对：105/105 存在，缺失 0。
- 检查了 manifest 中三类 UN 输入和 `faction-un-peace` 本地化注册。

这仍不是 GUI/遭遇战/AI/存读档/多人/长局验收。它是“综合性阵营重新接回 1.10 正式加载链”的构建修复检查点，不能冒充最终验收。
