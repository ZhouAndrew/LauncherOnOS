# UN 1.10 AI 试运行报告（2027-01-02）

## 已完成

- 使用官方 `CombinedArms-1.10-x86_64.AppImage` 构建恢复后的 UN AppDir，builder 5/5 stages PASS。
- `Tournament Island` Utility 检查 PASS。
- 现有 `rules/ai.yaml` 已确认包含 CA ModularBot（easy/normal/hard/vhard/brutal/naval）以及 UN 的生产、采矿、占领、维修、防御、空投和机场类型列表。
- 新增可审计测试地图生成器：从官方 Tournament Island 生成 `UN-AI-Skirmish-Test.oramap`，把 Multi0/1/2 设为 UN 阵营，并把 Multi1/Multi2 分别设为 `normal`/`hard` Bot。
- 实际 CA 客户端以 `Launch.Map=UN-AI-Skirmish-Test.oramap` 启动，真实客户端日志出现 `Loading mod: ca`，未出现 renderer 初始化失败。
- CA 1.10 的 `ca-content/mod.yaml` 已确认包含官方内容安装器的 ContentPackage 定义（base、aftermath、desert、音乐等），因此缺少原版 MIX 时应走游戏内内容安装/补全流程，而不是把空包标记为已完成。

## 尚未完成

- 没有把“客户端进入本地大厅”误报为“AI 已经作战”。当前 stock `Launch.Map` 会进入本地 lobby，但没有无人值守的 `startgame` 注入，因此本轮尚未得到真实单位建造、移动、攻击、胜负或长局日志。
- GUI/输入环境仍是阻塞：云环境无可复用的真实桌面，OpenGL 可用但没有可确认的实际大厅操作；原版 MIX 内容仍需通过官方内容安装器或用户合法内容补全。
- 因此本报告的真实层级是：真实 AppImage 构建、真实 Utility、真实客户端启动、未完成真实遭遇战。

## 下一步

1. 在带可操作 GUI 的环境启动同一脚本。
2. 通过 CA 内置内容安装器或用户提供的合法原版内容补齐 MIX，并记录安装结果。
3. 在大厅确认三个 UN 槽位和 normal/hard Bot 已加载，发出 `startgame`。
4. 记录 AI 建造、资源采集、部队移动、攻击、单位损失、结束原因和 replay/sync 日志。
5. 再做保存/读档、多人同步和长时间运行验收。
