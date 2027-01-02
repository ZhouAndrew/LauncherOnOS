# UN 1.10 Dedicated AI 自战试运行报告（2027-01-02）

## 本轮实际执行

- 基础：官方 `CombinedArms-1.10-x86_64.AppImage`。
- AppImage SHA-256：`6f1bf42950d07cb210bf31a90374abf18388db010968cc4965a67a35bc933ea3`。
- 使用当前唯一开发分支的 UN YAML 兼容层；本轮未修改 C#。
- Builder 五阶段全部通过，随后用真实 `openra-ca-server` 启动 Dedicated Server。
- 生成测试地图 `UN-AI-AllBots.oramap`，四个战斗槽位均为 `Bot: normal`、`Faction: un`。
- 服务器参数包含 `Server.Map`、`Server.EnableSingleplayer=true`、`Server.RecordReplays=true`、`Server.EnableSyncReports=true`。
- 30 秒真实服务器进程保持运行：`server_alive=PASS`、`udp_listener=PASS`、`server_start=PASS`；超时退出码 124 是测试脚本主动结束，不是游戏崩溃。
- 服务器日志无 `Missing Type`、`File not found`、YAML 解析错误或异常。

## 重要边界

这已经是“真实 Dedicated Server + 真实 UN Bot 地图”的运行验证，但还不是 AI 交战验收。OpenRA 1.10 的 `Server.EnableSingleplayer` 只允许单人主持，不会自动发出 `startgame`；仍需要一个客户端用 `Launch.Connect=127.0.0.1:1234` 接入，由大厅管理员开始游戏。CA Quick Install 已真实完成并下载内容；但 `Launch.Connect` 的 Dedicated Server GUI 接入仍停在客户端启动画面，服务器未记录客户端接入，因此尚未把 Dedicated Server GUI 开战算作完成。随后使用同一 AppDir 的 `Launch.Map` all-bot 模式完成了真实模拟启动，但尚未声称 Bot 建造、移动、攻击、胜负、保存/读档或长局稳定通过。

## 下一步

1. 在可完成 CA 内容安装的真实客户端环境中，用 `Launch.Connect` 接入该服务器。
2. 由大厅管理员发出 `startgame`，记录两名或多名 Normal UN Bot 的建造、采矿、移动、攻击及胜负。
3. 将 replay、sync report、客户端/服务器日志归档；再进行保存/读档及 30–60 分钟长局测试。

## 客户端真实模拟补充验收

在完成 CA Quick Install 内容下载后，使用同一份 AppDir 和 all-bot 地图启动真实客户端：

```text
Launch.Map=UN-AI-AllBots.oramap Launch.Benchmark=un-ai
```

真实日志证据：

- `Game started.`
- server log：`Initial mod: ca`、地图 UID、`Client 0: Accepted connection`、`Commander ... has joined the game`、`Player ... is Ready`。
- perf log：`UN-AI-AllBots.oramap`、`SpawnMapActors.WorldLoaded`、`PathFinder.WorldLoaded`、`SpawnStartingUnits.WorldLoaded`、四次 `HarvesterBotModuleCA.WorldLoaded`。
- 真实客户端运行约 150 秒，无 `Exception`、`Fatal`、`Missing Type`、`File not found` 或 `Junk value`。
- 生成了真实 `.orarep` 回放文件；由于测试超时主动终止，未将其当作完整可回放/正常结局证据。

因此当前可以标记为：**四个 Normal UN Bot 已进入真实 CA 模拟循环，150 秒无崩溃通过**。仍不能标记“已观察到互相攻击、单位生产、胜负或完整长局”，这些需要正常结束的对战或 GUI 观察/回放复验。

## 自然胜负长局补充

- all-bot 生成器已更新为四个 UN Normal Bot 互为敌对，不再只把 `Creeps` 设为敌人。
- 60 秒实测：`Game started=PASS`、`runtime_errors=NONE_OBSERVED`，生成回放；未自然结束。
- 随后启动 600 秒自然结束观察。客户端日志仍只确认 `Game started`，回放持续增长，未发现异常；云端显示层在运行中退出/停留在 CA splash，未得到自然胜负或攻击画面，因此没有把该长局标记为完成。
- 当前结论仍是“真实 AI 对战循环无崩溃、自然胜负未验收”，不是“战斗已结束”。
