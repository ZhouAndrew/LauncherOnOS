# UN 1.10 AI 试运行报告（2027-01-02）

## 已完成

- 使用官方 `CombinedArms-1.10-x86_64.AppImage` 构建恢复后的 UN AppDir，builder 5/5 stages PASS。
- `Tournament Island` Utility 检查 PASS。
- 现有 `rules/ai.yaml` 已确认包含 CA ModularBot（easy/normal/hard/vhard/brutal/naval）以及 UN 的生产、采矿、占领、维修、防御、空投和机场类型列表。
- 新增可审计测试地图生成器：从官方 Tournament Island 生成 `UN-AI-Skirmish-Test.oramap`，把 Multi0/1/2 设为 UN 阵营，并把 Multi1/Multi2 分别设为 `normal`/`hard` Bot。
- 真实 CA 客户端以 `Launch.Map=UN-AI-Skirmish-Test.oramap` 启动；使用 Xorg dummy + llvmpipe 运行了 120 秒，日志记录 `Game started.`。
- 真实 GUI 进入了 CA Skirmish lobby，并实际操作了地图/阵营下拉列表。
- CA 内置 Quick Install 真正运行成功，安装了原版 MIX/音频内容到本地 Content/ca，包括 base、expand、desert 等文件。这个步骤不是模拟测试。
- 已提交多轮运行时注册修复尝试：World/base World 双重 faction 注册、ca-content 注册、独立 `un-faction.yaml`、以及旧 Hammerhead 规则兼容化。

## 当前阻塞与未完成

- 实际 Skirmish lobby 的阵营列表已经滚动到 Allies/Soviet/GDI/Nod/Scrin 的末端，仍未看到 UN。说明运行时仍没有把 UN faction 提供给 lobby，不能把当前结果算作综合阵营恢复完成。
- 本轮真实 `Launch.Map` 直接启动的是本地单人地图，只有人类玩家；它没有自动添加 Bot。没有把这个过程算作 AI 作战。
- 因此仍没有真实的 UN Bot 建造、采矿、移动、攻击、胜负、保存/读档、多人同步或长局证据。
- 这轮确实完成了真实内容补全、真实 GUI/lobby、真实游戏进程启动；AI 参与作战仍未完成。

## 下一步

1. 继续追踪 CA 1.10 实际 faction registration，直到 UN 在真实 lobby 下拉列表出现。
2. 在真实 lobby 把一方设为 UN、另一方设为 normal/hard Bot，发出 `Start Game`。
3. 保存 AI 建造、资源、移动、攻击、结束原因和 replay/sync 日志。
4. 再做保存/读档、多人同步、长时间和性能验收。
