# Thunderbird Task Planner — 每日工作流程代码框架

2026-12-27 · 设计验证版，非 XPI、非发行版。

目标：将计划记忆外包，早晨通知、逐页确认、进行时记录、时间变化时协助重排；保留用户选择权。框架不改现有任务、事件或计时记录，不直接调用 Calendar API，不新增后台服务、不新增数据库、不新增独立插件。

## 1. 已核查的源码基线

仓库：ZhouAndrew/caldav_assistant_skeleton
分支：dev/task-planner-0.1.48-confirmed-execution
提交：0f49a9193becc204a025465f7478a68f117e58d6

链接：https://github.com/ZhouAndrew/caldav_assistant_skeleton/tree/0f49a9193becc204a025465f7478a68f117e58d6

注意：该提交中同时存在 independent_thunderbird_task_planner/src（0.1.48 基底）和仓库根 src（0.1.50 的已更新文件，根 manifest 显示 0.1.50）。根 src 并非完整的独立构建树。测试使用该提交根 src/application/reconcile.mjs（0.1.50 修改版）与基底中的 execution.mjs、event-revision.mjs、settings.mjs 和 generated/planner.js。审阅了根 0.1.50 的 background.mjs、view.mjs，及基底的 Experiment API schema/implementation。没有使用 LauncherOnOS main 中旧的 0.1.40 XPI 当基底。正式开发时先用完整 0.1.50 XPI 或已核对的源码合并树确认版本及文件一致性。

已有开发报告称 0.1.50 做过真实 Radicale 集成，仍未完成 Thunderbird 原生端到端验收；本次没有重新执行该测试。库中报告：Thunderbird-Task-Planner-0.1.50-20261220-report.md。TaskFix 独立仓库及 LauncherOnOS main 已定位；本框架不改它们。

## 2. 代码尽量简单

仅新增一个业务辅助文件（约 150 行）、一个测试文件：
- src/application/daily-workflow.mjs：无副作用的简报页面生成、可用时间分析、恢复搁置任务预览、实际任务切换意图校验。
- tests/daily-workflow.mjs：18 条 Node 测试，直接调用基线已有模块；不需要 npm 安装。

正式接入时，继续使用 Task Planner 自己的 UI 与后台：

```mermaid
flowchart TD
  A[现有启动／分钟维护／日历变更监听] --> B[原 run 串行队列／readInputs]
  B --> C[已有 model 与新增 daily-workflow]
  C --> D[原 UI：每日向导／开始结束提醒／用户主动操作]
  D --> E{用户决定}
  E -->|暂不处理| B
  E -->|实际任务开始／切换／结束| F[现有 executionWrite 和 execution]
  E -->|新的时间安排| G[现有 reviewPlan／reviewQueue 确认流程]
  G --> H{令牌／版本／时段再次验证}
  H -->|失效或取消| C
  H -->|用户确认且合法| I[现有 reconcile／writeUserSlots]
  F --> J[现有 scheduleUpdate／日志]
  I --> J
  J --> B
```

没有必要引入：DecisionManager 类、复杂状态机框架、全新的通知队列、独立数据库、另一个排程算法、第二个 CalDAV 客户端、AI 或额外网络依赖。普通 JS 函数、已存在的消息 switch/case 和唯一串行队列足够。

## 3. 现有功能如何继续复用

| 已存在的位置（以独立插件 src 相对路径计） | 现有函数或数据 | 扩展方式 |
|---|---|---|
| application/background.mjs | run(), scheduleUpdate(), updatePlan(), scheduleSlotEnd(), onChanged | 继续作为唯一调度入口；不创建第二个刷新线程 |
| application/background.mjs | readInputs(), model(), attentionFor(), startRequests() | 向 UI 增加简报数据，复用现有日历筛选、任务列表、历史、决策 |
| application/background.mjs | openPlanner(), presentSlotDecisions() | 复用同一 tab、去重合并；简报未结束时展示非阻塞提醒入口 |
| generated/planner.js | freeIntervals(), makeSchedule(), assignOrder() | 原算法不重写、不手工改排序 |
| application/reconcile.mjs | busyEvents(), availabilityWindows(), scheduleFor(), lockedSegments(), reservedFor(), reviewChanges() | 时间供需分析、恢复任务及预览继续使用同一规则 |
| application/background.mjs | buildReview(), buildQueueReview(), buildContinueReview(), pendingReview / confirmPlan | 增加一种 restore 意图；不增加第二套确认框/令牌 |
| application/reconcile.mjs | writeUserSlots(), finishExtensions(), reconcile(), protectedKeys() | 只在确认后写入真实计划时段，沿用恢复日志及保护 |
| application/execution.mjs | currentWorkId、workRecords、currentWork(), startWork(), stopWork(), setShelved(), observeLifecycle() | 普通槽位开始逻辑保持；提取内部 session 开始函数以支持主动选择其他任务 |
| application/background.mjs | executionWrite(), syncTracked() | 继续提供本地存储回滚、原生回读与状态协调 |
| ui/view.mjs | openReview(), renderExecution(), renderSlotDecisions(), createReadCoordinator() | 向原页面增加分页向导与选择框，复用表格、预览日历、读取协调器 |
| api/TaskPlanner/implementation.js | getTask(), rowMenuCommand(), openItem(), writeEvent() | 原生 VTODO、VEVENT、修订确认、只读保护继续使用 |
| application/diary-templates.mjs, wordpress.mjs | 日志模板、outbox、重试 | 实际记录最终沿原流程归档；不增加第二份日志 |

必须区分：readInputs 并不是严格纯函数，它会同步观察现有生命周期并保存 firstSeen；现有 buildReview 也有维护操作。新增纯函数本身无写入。维护旧的已批准事件与创建新安排的授权必须区分，不能把预览当作新增写入许可。

## 4. 每日简报：单个向导，页面数据动态生成

复用原有 model()，在读到 inputs、activeInputs、attention 和当日 clock 后调用 briefingPages。今日事件、实际执行/未处理反馈、逾期、今日任务、其他待排程任务、续排、搁置、今日新增安排、可用时间、排程确认，按实际有无动态省略。搁置列表来自 state.shelved，而非将搁置误作 VTODO 状态。

只需要在现有 state 中添加一个小对象：

```js
state.briefing ??= { day: "", status: "open", page: "events", snoozeUntil: null };
// 用户明确点完成／仅今日跳过才改变为 done/skipped。
// day 与时间区间使用 api.clock，不使用 Date.toISOString() 猜日期。
```

接入点：
- 现有维护 alarm 以及后台首次启动后调用 briefingDue；设置开启时、日期符合且未完成才主动提示。
- 一天只主动展示一次；“稍后”按 snoozeUntil 再提醒，关闭 tab 不等同于完成或跳过。需要内存标识防同一 tab 重复抢焦点；重启后可以恢复未完成向导。旧日期不逐个补弹。
- 使用现有 ui/index.html 与 view.mjs，增加一个容器和原生按钮；通过稳定 page ID 向前、向后、退出、重开。页面变化时保留草稿，刷新后重算数据，若当前页被省略则进入下一有效页。
- 用户可以直接进入原任务列表、打开 Thunderbird 的新建任务/事件编辑器。现有 Experiment schema **没有**通用 createTask API；优先使用 Thunderbird 原生新建窗口及保存确认。需要从向导直接打开时，只增加 openNewTask/openNewEvent 两个薄入口，不在扩展里复制整个编辑器。
- 不必自动解析自然语言；任务填写、原生事件、可用窗口、预计耗时字段足够。
- 用户未确认完整日历预览时不写入新计划；原生新建/编辑任务自身的保存是独立且明确的操作，不因取消排程而删除用户已手工保存的任务。
- 简报完成不开始任何任务，不设置 currentWorkId。

可用时间：dayCapacity 使用已有 busyEvents/freeIntervals 计算今日剩余合规时段，排除过去时间、实际日历占用、现有任务预约；合并重叠窗口；尊重白名单、避忙、startNext。实际进行中尚不确定何时结束、离线使用缓存等场景应标记为“预计”；不虚构免费时间。可用来源失败显示未知而非 0。有多个不连续空闲段时列表给出开始、结束、最长连续时间，由原 makeSchedule 决定是否满足 10min 最短分段等规则。

## 5. 恢复搁置：最少改动的三条路径

1. **只是解除搁置**：原 setShelved(false)，恢复排程资格，不自动写日历。
2. **恢复并安排**：previewRestore 生成只安排该项任务的候选时段，不移动其他任务。可选搜索范围或 exact 指定一个具体时间段。没有时间就保持搁置；只容纳部分时列出剩余秒数，用户明确同意才部分安排。若用户想移动其他任务争取时间，改用全局 reviewPlan 并加入恢复草稿；保留原始搁置直到确认。
3. **现在就开始**：使用下述实际执行确认；开始时明确解除搁置、计时，不要求先产生假计划事件。是否重排后续任务另外确认。

previewRestore 输入：
- 新鲜 readInputs、经 api.getTask(ref, true) 回读的任务、现有已确认 plan、用户确认的剩余预计秒数、最早开始时间、可选 scope。
- 若没有已确认计划，转入普通计划预览；若任务不属于当前筛选，提示调整筛选或用户清楚授权调整计划范围，不偷偷改变全局筛选。
- 现有 makeSchedule 主要应用最早开始时间，未直接把任务 due 作为硬截止。预览明确输出 afterDueSeconds，标示超期时段；用户必须看到警告后才可选择接受、调整时段或更改截止日期。全局排程的截止日期风险也应在原 reviewPlan 增加同样的诊断，而不是宣称现有引擎已经实现。
- 现有搁置事件须已释放，否则先处理原恢复日志，避免重复预约。
- 复用 scheduleFor，不另写算法。输出签名、具体 segments、未安排秒数、诊断和是否可确认。
- 该试验用针对单项任务的复用路径遵循原 buildQueueReview 的 avoidBusy=true；不额外绕开既有白名单设置。
- 有正在计时的其他任务时，显示 provisional，用户自行决定即将执行多久。不能把预计结束当作已经完成。

后台伪代码（接入说明，不是现在可以直接运行的完整补丁）：

```js
case "reviewRestore": {
  // handler 已经位于 run() 内，不能再次调用 run() 等待自己。
  const earliest = /* 与 reviewQueue 相同的向上取整 */;
  const token = crypto.randomUUID();
  const review = await buildRestoreReview(message, earliest);
  // buildRestoreReview 回读日历、任务、设置，调用 previewRestore，
  // 检查目标可写性、已有恢复日志，并构造与 openReview 相同的 changes。
  pendingReview = { token, earliest, restore: request, signature: review.signature };
  return /* 与 reviewPlan 一样的 UI 结构 */;
}
case "confirmPlan": {
  // 复用已有令牌、签名、修订号、过期校验。
  // restore 请求要再次以原 scope/seconds/earliest 生成，签名不符即拒绝。
  // 只有明确确认且有时段（包括用户明确接受部分安排）才调用已有写入路径。
  // 其他旧分支保持不变。
}
```

确认时沿用 writeUserSlots + finishExtensions。现有 writeUserSlots 已先建立 binding.extension、persist 后再进行实际写入；小幅改动此函数，允许调用者在原 journal 准备阶段一并保存解除搁置及 continuation 元数据。首次新建的 binding.uid 可作 continuation.anchor，after 采用第一个新时段的开始秒数，seconds 为本次用户确认的总剩余时间；这样原 queuedTasks 可识别未订足的部分，原 makeSchedule 不会再扣除旧的工作预算。旧调用保持原返回值和默认行为。所有 state/bindings 的本地准备与持久化必须有失败回滚（保持 history 对象引用、现有 outbox）；本地存储成功后远端写失败则保留已获授权的待恢复日志和清晰错误，不得用回滚假装远端没有写入。用户取消/令牌过期/冲突时不解除搁置、不写入任何新的计划。零时段不允许组合操作确认，仍可单独明确解除搁置。

全局调整复用原 buildReview：在 readInputs 分离“真实搁置”与“本次预览允许这一个任务”的投影，不直接改 state.shelved，不向另外的任务数据表复制任务。confirmPlan 重新回读、重新投影，核对差异，确认后再置 state.shelved 与既有 pendingOrderReview/写入恢复标记。该分支须另测，当前代码只实现单任务不移动其他任务的预览。

## 6. 实际开始、结束和切换

现有 startWork 的 start/end 必须在已确认 VEVENT 时段中；当前 Work ID 是任务 key，而 session 以 binding.uid 为键。这是现有的明确安全限制。不能仅从 UI 使用现有 startWork(id) 直接启动任何未排程任务。

最小可行改造（后续实际接入）：
- 在 execution.mjs 把当前 startWork 中设置 workRecords/session/currentWorkId 部分提取成一个内部 beginSession；旧 startWork 先保留原生时段、版本及当前任务校验，再调用内部函数。
- 新增 startAdHocWork 的窄入口，用真实 VTODO ref，实际开始时间由用户确认，记录 id 为独立 UUID；plannedStart/plannedEnd 为 null（不能伪造 VEVENT），沿用 workRecords/sessions/currentWorkId。不要用计划结束时间判断真实任务完成。
- UI 只发送一次 switchWork 意图，而不是从前端并行发送 stopWork、setShelved、startWork。
- switchIntent 只做决策校验，不能写状态。后台 run 内回读旧/新任务，检查原任务 disposition、新任务有效性、复核用户开始结束时间，以及剩余耗时。选继续原任务不需要第二个 session；选休息只在用户确认后停止原任务，不需要创建虚假工作任务。
- 用户选择上一项暂停、搁置、完成、取消中的一个；必要时使用原 rowMenuCommand 和权威回读写入原生任务进度/结束。选择“继续”不停止计时。未知进度/剩余耗时可保留 null。当前 native progressChoices 为 [0,25,50,75,100]，第一版沿用；100 仅在明确完成决定时提交。若未来要求任意整数百分比，再最小修改原验证分支，而非另建进度字段。
- 再通过一个 executionWrite 做旧记录 stop、若明确搁置则 setShelved、必要时解除新任务搁置并 beginSession。native 提交失败不得启动新任务；native 已成功但本地失败，保留明确的恢复提示、使用 syncTracked 回读裁定，不能盲目撤销远端。
- 日志不能只依赖 VEVENT：对 ad hoc session，停止时形成明确标记 actualOnly 的历史记录，实际 start/end/duration 来自真实 session；计划字段为空，适配现有 diaryText/WordPress 模板和 history 排序显示，必须不误把未确认的 session 上传。先核查 diary archive schema、UI 对 null plannedEnd 的所有引用和 outbox 协议。保持原有计划槽位记录格式不变。
- 用户开始、结束时间有误可走显式补录确认；检查与已记录 closed sessions 重叠、系统时钟异常、时区、休眠/重启。不能仅根据计时器耗时推算百分比。
- 提醒与决定分离：复用 presentSlotDecisions + startRequests 的去重与同一标签页。到达时点只询问；若任务未确认开始且时段已结束，提供“没做／已做但未计时，需要补录／转做其他事项”，不得自动标完成。
- 当一个任务开始提醒与另一个结束提醒同时产生，将它们显示在同一决策页：先决定旧任务是否继续，再决定新任务。未回应保持状态，不弹多个竞争窗口。
- 计划调整与实际记录分别提交。用户可以确认真实任务切换而拒绝全局重排，系统仍必须记录真实变化，仅提醒计划偏差。

## 7. 时间变化、后台和持久化

| 变化 | 最小处理 |
|---|---|
| 实际提前完成 | 原 stop/complete 路径释放预约，用 scheduleUpdate 重算；建议追加任务仍走确认 |
| 当前任务超时 | 主动询问是否继续、切换或停止；剩余时间显示预计；不可自动延长日历 |
| 临时休息、临时外出 | 手动设置今日可用时段或新固定事件；重新计算，原计划差异需确认 |
| 用户指定执行顺序 | 复用现有交换序列号和 order review |
| 新增事件/删除事件 | 现有 onChanged -> scheduleUpdate()，不并发重排 |
| 用户修改预计耗时 | 原任务编辑或续排秒数；需要重排时重新确认 |
| 搁置任务状态从外部变活跃、完成、取消 | 原 observeLifecycle 清除搁置，不自动启动计时 |
| 外部日历修改、用户过久未确认 | 原令牌+before.revision+重新生成签名；过期需刷新 |
| 离线/可用时段来源不可读 | 保留已有缓存与待处理记录；无新写入授权；显示来源错误 |
| 所有工作完成/不想再工作 | 用户可结束当天可用时间或跳过建议，不强行安排 |
| 休眠、崩溃、时钟跳跃 | 现有分钟维护/状态持久化；恢复后核对执行、合并错过提醒；不自动结束 open session |
| 跨午夜 | 保留当前执行，次日简报与统计分开；当前基线日志按 slot 日归档，跨日实际记录分拆需验收时单独处理 |

不要保存推导出来的完整 daily task list 或可用时间表；只保存 briefing 的已完成日期/状态、用户明确的计划设定、原有真实执行记录，以及原有事务恢复信息。这样不会出现两份日历或任务状态不同步的问题。

## 8. 开发和验收计划

第一阶段：新增纯函数与逐页向导，用现有 model + openReview；原有后端写入保持不变。
第二阶段：将恢复搁置预览接入原 review/confirm；复用已有 writeUserSlots + extension journal，完成部分恢复和失败恢复。
第三阶段：提取执行会话开始函数，接入明确的开始/结束/切换及 ad hoc 日志。做好未确认写入、旧实际时间记录及重启恢复。
第四阶段：真实 Thunderbird 153.1.0 + 隔离 Radicale 验收；测试 TaskFix 共存、保护与刷新重入、WordPress 实际日志。

必须补齐的复合测试（并非本次已运行）：
- A 正在做 → B 紧急插入 → 暂停 A → B 等回复搁置 → 恢复 C，45min 可用但剩余90min → 用户选择分段 → 固定事件变更令预览失效 → 重新确认。
- 搁置任务指定今天/明天/立即开始；取消预览保持原状态；部分安排后剩余工作进入原续排；无足够时间、零碎时间、源不可用不虚构时段。
- 按时、提前、迟到、过期未开始、已做忘计时；同时到达开始和结束；无回复不执行。
- 完成或取消原生写入失败、确认很久后日历变化、部分 Calendar 写入、程序重启恢复；恰好在开始时段边界；重复提交同一令牌。
- 向导中途退出/重启/跨日，资料加载失败，当前任务在筛选外仍可确认。
- 外部 VTODO 取代/删除/完成或修改重复事件；未知读失败不能视为删除。
- 一项任务多日多段、休眠与恢复、时钟与时区变化、日记上传失败与重试。
- 真实 UI 持续运行一天，确认不会反复打开窗口，不产生额外后台刷新线程。

## 9. 本次代码验证

已在 Node v24.24.0 中运行新增的 18 项测试：18 通过，0 失败。只验证纯函数及所复用的生产排程/执行模块，未进行实际 Thunderbird 或 CalDAV/WordPress 写入，没有变更用户服务器、GitHub 分支、原 XPI 或系统扩展管理器。

使用方式：将本包的两个代码文件放到**完整、隔离的 0.1.50 插件源码树**对应目录（不要直接复制到 Thunderbird 运行配置文件；不要使用只有几个覆盖文件的仓库根 src），在该源码树运行：

```sh
node --test tests/daily-workflow.mjs
```

此包不是一个可独立运行的插件，故意不重复已有执行、排程、日历 API 或 UI。需要先完成上文接入步骤，再进行真实环境测试和 XPI 构建，不能将 18 个纯函数测试等同于完整发行验收。
