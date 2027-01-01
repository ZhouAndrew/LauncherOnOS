# UN 1.0.0 累积工作区说明（未达到完整发布验收）
**这是继续开发的源码，不是可交付的正式安装包。** 版本号保持原来1.0.0。以下原README中的各RC记录仅为历史。当前实际证据以 CURRENT-VALIDATION.json、CONTINUE.md 和 DEVELOPMENT-STATUS.md 为准。原始 AppImage、规则 ZIP 和用户提供的 MIX 资源保持原样；测试专用缩短生产时间的副本不发布。

当前改造：Short Sword 原版核弹实际释放和12个同时独立载荷原生验证；民兵原版按钮对受指令的中立单位做局部保护和移动；平民中立所有权不变化实际进入避难所；高级工厂真实生产、105个玩家单位真实构建；真实GUI同架Galaxy用原价买两次16辆库存、装载、投放32辆及两次返航。原版一次性AI Paradrop会移除飞机，改用和人类相同的CA可复用投放条件；最新16项回归已通过，最终AI实机及新版全图检查仍在进行。上一源码版551图全量lint通过。舰载纳米场真实验证了自身/范围内友舰修复和范围外不修复，战列舰界面命令实际攻击有效；特定Hammerhead飞行及航母仍需检查。不可把以上证据理解为全部单位已完成实战验收。

---

# 内部开发工作树 — 禁止作为安装包发布
当前状态与发布阻塞见 [DEVELOPMENT-STATUS.md](DEVELOPMENT-STATUS.md)。以下 README 为原 1.0.0 基线历史内容，不是当前验收声明。

# UN 1.0.0 — 遭遇战交付版
**版本号 1.0.0，停止逐轮 RC/预览发包。** 本包累计 RC1–RC6 全部实现和本轮新增规则；不是已经完成真实对局验收的稳定性认证。完整已知限制见 RELEASE-ACCEPTANCE.md。
仅支持遭遇战，不覆盖用户的原版 AppImage 或原始 ZIP。包内是原创生成规则、脚本及测试，不分发原版游戏/资源。需本地拥有原版资源。

## 安装与运行
解压后进入本目录，按自身实际路径替换下面两个原版文件路径；输出目录必须不存在。Linux Mint x86_64 无须 sudo。
```bash
python3 build_un.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0/AppRun"
```
使用已具备完整原版 MIX 内容的游戏环境。如果原版资源安装界面出现，按原版方式安装合法资源；本包不提供这些资源。原生游戏的战役不作兼容保证。

## 验证
```bash
python3 validate_release.py "$HOME/CA-UN-1.0.0" "/path/to/2026 12 18 .zip" --log-dir "$HOME/UN-1.0.0-validation"
```
可选 --all-maps，可能耗时较长。validate_release.py 使用真实 OpenRA Utility 合并规则、地图规则检查，独立运行 Lua mock；不将 mock 当作真实游戏。已保留历史日志与新测试。

## 1.0.0 追加功能
- Short Sword 仍无进攻EMP支援权与普通单位攻击能力。战略目标由 Black Sky、活动中的 Rift 以及弹药未发射的 Helios 专用支援轰炸机组成；不拦普通 Galaxy、已投弹 Helios、RiftMinor、普通火炮/导弹、盟友或非战斗拥有者。沿用24格、5tick检查、100tick独立冷却和重复消费保护。Rift 只能在生成后消除，可能已经造成首段伤害；若 Helios 已放出弹药则不拦截。尚未实现真实发射EMP弹体及所有非 actor 超武（Atom Bomb、Cluster Missile、Chemical Missile、天气风暴、Ion Cannon等）。
- 为自定义遭遇战引入明确身份的 un.local.militia，非可生产单位，不计作必须消灭目标。需地图作者明确设置名为 Militia 的非战斗拥有者和命名演员。Spy、Commissar 6格内提供25%减伤保护，多个不叠加，条件离开后撤销；双方专用步枪/手枪排除彼此目标。保留原版武器与普通敌军，无自动招募和所有权转换，非全阵营外交。原版图未添加新民兵，不重写原版地图。MAP-MILITIA.md 说明配置与限制。
- 地图角色、6格、25%减伤、目标分类和独立冷却均为自主确定的初始参数；可依据实战反馈调整。
- 原 RC6 空运、海军、工厂、纳米维修、避难等完整累积保留。
- 已知实际验证缺口：缺少原版 MIX 不能完成真实遭遇战，尤其空运 native AutoFire、返航，Hammerhead 飞行及全超武处理等均须实机确认。不得把本包解释为所有设计项已经达成。

---

以下为历史记录。不要使用其中的旧版本安装命令。

# UN 1.0.0 RC6 — AI 付费空运闭环
基于 RC5 累积包，仅支持遭遇战。本包为原创增量生成器、Lua、验证工具及说明；使用自己的原版 AppImage 与12月18日资源 ZIP 进行本地构建。

安装（解压进入本目录，替换路径，目标目录必须不存在）：
```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0-rc6" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0-rc6/AppRun"
```

统一验证：
```bash
python3 validate_release.py "$HOME/CA-UN-1.0.0-rc6" "/path/to/2026 12 18 .zip" --log-dir "$HOME/UN-RC6-validation"
```

## RC6 变更
- 五种原生 AI 基地方案加入 UN 空降基地：建造比例1、上限1、延迟6375ticks；普通攻击编队及单位生产表仍排除运输机与特殊空运订单。
- 新增专用 AI Lua：使用原版付费 Build/IsProducing（经典全局或多队列单厂）购买 Galaxy 和原价货物订单；不调用免费 Produce、不直接扣款或免费生成飞机。等待真实付费订单的 stock actor 出现，沿用原装载判断与 Cargo.LoadPassenger，消耗一次库存后才生成已付费的货物。
- 自动优先订购16辆 Grizzly（标价17600）；资金较少时尝试一辆已付费混编 Vulcan。AI 预算保留6000，Galaxy标价3500；购买判定使用标价，原生折扣仍由原队列决定。
- 以本阵营现存、距离基地至少8格且位于 Clear/Road 的友方地面作战单位为投放锚点；不查询敌方信息。原生 Paradrop 和 ReturnToBase 负责下达命令；空机落地、货舱空、有效基地范围内才允许再次装载。同一 AI 追踪一架 Galaxy，扫描75ticks，开始于250ticks，订单冷却4500ticks并检查队列忙碌。
- 增加共享 token 消耗保护；同一票据即使延迟销毁也不能二次发货。AI 飞行命令受 EMP、时空扭曲、投放及返航条件约束。普通玩家原有空运操作不变。
- 自主试行决定：预算、锚点清单/距离、上述队列限制、只用 Galaxy 而非 C17、只自动选择 Grizzly 或混编 Vulcan；不代表最终平衡，也不要求玩家按此购买。
- 新增实际生成 Lua 的模拟用例，覆盖两种队列、无敌方信息前沿选点、余额不足、基地不可用、重复订单保护、16辆装载、EMP暂停、模拟投放返航、再次装载。模拟 API 不等于原生实际对局；尚未验证 native ProduceActorPowerCA AutoFire 对 bot 的实际库存生成、原生 Paradrop 路径与完整落地时序。有待真实资源环境验收。
- RC5 的全部历史实现及验证保留。Short Sword 仍非全超武防御、民兵地图身份未解决、真实长局未验证，不能标为正式稳定版。

详见 RELEASE-ACCEPTANCE.md 与 tests/rc6-validation/。

---

以下历史安装命令不适用于当前版本。

# UN 1.0.0 RC5 — 原生遭遇战 AI 与统一验证工具
从已保存 RC4 累积 ZIP 继续。仅包含原创增量生成器、脚本、测试和说明，需要用户自己的 AppImage 和 12月18日完整资源 ZIP，不覆盖源游戏。

安装（解压后进入本目录；替换路径）：

```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0-rc5" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0-rc5/AppRun"
```

统一验证（同一目录；目标日志目录须不存在，保留原版不变）：

```bash
python3 validate_release.py "$HOME/CA-UN-1.0.0-rc5" "/path/to/2026 12 18 .zip" --log-dir "$HOME/UN-RC5-validation"
```

可加 --all-maps 执行完整引擎全局规则检查（可能需要很多分钟），或显式 --skip-lua 跳过本机缺少 Lua5.4 共享库时的 Lua mock。日志 summary.json 明确区别 PASS/FAIL/SKIPPED，不将规则验证标为真实对局。

## RC5 实现
- 五种基地建造 profile 均识别 UN ARC 研究中心、资金站、Short Sword、通信中心、油井、民用油精炼厂；沿用本阵营的真实科技、资金和生产队列要求。新增 AI 限量：ARC研究1、资金站1、Short Sword1、通信中心2、油井2、油精炼厂1、空运投送工厂1。高级工程设施、研究解锁延迟与比率属于自主保守试值，非人类玩家限制。
- MCV 管理只把 UN 重型车厂识别为合法 MCV 生产厂，排除轻型厂/空运投送工厂。空运投送工厂仍为普通低级生产设施。
- 五种编队 profile 明确识别 EMP 拦截机、航母，拦截机仅 Aircraft 目标装甲角色，并在有空优列表的 profile 接入空对空选项。所有五种 UnitBuilder 加入试行生产数量约束：拦截机2、Hover MLRS6、医疗IFV2、维修IFV2、移动雷达1、政委1、医务兵3、维修兵3、特种兵3。低比例接入 baseline/海军自定义生产。UN EMP 机武器仍无新增伤害。
- 排除不具备成熟专用 AI 流程的空运平台、预警机、侦察机、运输专用 APC/登陆艇、附挂无人机、支援弹体等普通攻击编队和自动战斗生产。移动雷达可以生产但不进入攻击编队。没有让 AI 购买免费/自费空运代理订单，不新增免费单位，不假装 AI 会操作运输机。普通玩家原有功能不变。
- 原版 AI 规则中非 UN 条目及条件值保持原样；自动审计验证五种基地建造与五种编队配置、合法可生产单位、原始规则保留及无重复键。注意：全部是原生 AI 配置与静态审核，尚未观察真实 bot 的生产选择、布局、支援顺序和攻防实战。
- RC4 的 Hammerhead、舰艇、批量空运、避难、Short Sword 等均保留，并由统一验证工具重跑相关测试。Short Sword 仍只对 Black Sky actor；民兵地图身份、真实全超武防御及实际游戏验收未完成。

本版本仍为 RC5，不能视为通过完整实战验收的 1.0.0 正式版。见 RELEASE-ACCEPTANCE.md 和 tests/rc5-validation/。

---

以下为历史记录，安装以本节命令为准。

# UN 1.0.0 RC4 — Hammerhead 在途侦察及避难可靠性
基于已保存的 RC3 累积包。仅生成器、原创规则修改脚本、测试及说明，不分发原游戏。解压后在本目录运行（替换原始文件路径，目标必须是新目录）：

```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0-rc4" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0-rc4/AppRun"
```

## 本轮改动
- 舰载 Hammerhead：原普通 MissileCA 改为原生 CA.ReconMissile 衍生实体 actor；发射触发武器独立、无伤害战头，命中才调用原 UN.NavalHammerhead 战头配置。保留9格攻击射程、3格最小射程、130ticks装填、2发、12ticks间隔、250速度和原860伤害/倍率，原命中揭示3格/100ticks。实体 actor 在 airborne 条件下提供3格地面投影视野，不揭开人工生成的遮蔽。击落时仅使用视觉爆炸战头（保留原实体 debris 继承）。巡航高度5格、最大跟踪目标移动10格、原侦察弹3200HP及 Tomahawk 本地外观、100ticks预备弹重生均为试行。原 Projectile 的 RangeLimit、转向、散布、点防类型与实际实体飞行机制不同，不能声称完全等效；实体改为 ICBM Targetable 类，原仅打 Missile projectile 的点防可能不再适用。真实发射两枚、命中伤害、拦截、返舰残留与视野时序仍须实战检查。保留其它六系统不变。
- 中立避难：原版 EnterTransport 常有阵营限制。Neutral 明确非战斗拥有者且白名单中的平民先使用原生 Move 接近避难所，在2格范围并空闲时才使用文档中的 Cargo.LoadPassenger 接口，始终不改所有权，不创建复制品。自有平民继续使用原生 EnterTransport。容量16、10格搜索、25ticks扫描，跨扫描预留最长10秒。离开避难所后10秒不自动分配，防止立即再入仓。对实际外部 Actor.LoadPassenger 的所有权、进仓、疏散及 native timing 未实战验证；本轮 mock 只能证明路线与条件正确。
- Short Sword 仍限 Black Sky 独立战略 actor；不拦普通武器，包含新 Hammerhead。其它超级武器、真实EMP弹体与效果仍未实现。
- 民兵仍无明确地图角色标记支持；不擅自转换通用敌军。高级工厂覆盖与其余系统保留。
- 本轮不是完整正式版：真实运行仍需用户的原版资源和对局。详见 RELEASE-ACCEPTANCE.md 和 tests/rc4-*。

---

以下为历史版本文档；安装以前面的 RC4 命令为准。

# UN 1.0.0 RC3 — 遭遇战发布候选
本包基于已保存的 RC2 完整 ZIP 累积修改。仅包含原创新增生成器、Lua、回归测试和说明；需要用户自己的 AppImage 与 12月18日完整规则 ZIP，不覆盖原文件，也不包含完整原游戏资源。

安装（解压后在本目录执行，替换两个原始文件路径）：

```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0-rc3" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0-rc3/AppRun"
```

## RC3 增量及暂定参数
- Short Sword（un.shortsword）：PATR 本地建筑平台，原价1500、原100000 HP、耗电200，解锁为 GDI 研究，高科技，数量不限。清除原版进攻 EMP 支援技能和武器。仅对原版 Black Sky (bsky) 独立战略 actor 使用脚本 Destroy（不是 Kill，以避免触发死亡爆炸）；24格半径、每5 ticks扫描、每座100 ticks装填。以上范围和冷却试行。不拦普通 TH、ICBM 等非白名单武器，不对盟友/中立/己方目标开火；建设中、停电、EMP、时空扭曲时停用。当前并非真实 EMP 弹体发射，Destroy 为引擎排队行为，实际是否能在落地前处理及不触发战头仍必须实战验证。核弹、离子炮、即时超武不在覆盖范围，不冒充全部超武拦截。
- 避难：既有 UN 自有平民及地图 Neutral 非战斗玩家的 C1–C10/TECN；10格、25 ticks扫描，仅空闲、容量16，无所有权变更。跨轮预留槽位最长10秒，失效释放；禁止向不完工/停电/EMP/时空扭曲/非UN设施分配。进入使用原版 EnterTransport；原生中立跨所有权登载尚未实战确认，可能被原版关系限制拒绝。核井新增原版 active 动画在 cargo loading 条件下播放；不保证实际井盖打开、闭合帧序与原版资产的效果。无核武器。
- 民兵：检查489张地图的 map.yaml，均有 Neutral，未找到明确 Militia 字样。未人为把中立玩家或普通步兵等同民兵，不改变整体外交。仍待地图特定身份及关系接口。
- Hammerhead 保留命中揭示3格/100ticks。未找到可核实 MissileCA 在途视野原生字段，不将目标预开图冒充飞行轨迹，也不擅自替换弹道。
- 高级工厂：设计档明确是生产选项覆盖而不是强制拆建筑；原生重型厂双队列 UNLight+UNHeavy、提供 un.lightfactory，保留现有轻厂的 UNLight；高阶建成后禁止新建下级、失去后重新允许。本轮增加实际合并规则断言与下级设施说明，不执行拆除或传送。
- 其他系统继承 RC2，见 tests/rc3-*、RELEASE-ACCEPTANCE.md。真实有完整资源的对局仍未验收。发布版本 RC3，不称作稳定正式版。

---

以下为既有历史，仅供参考；安装使用本文开头指令。

# UN 1.0.0-rc1 — 正式版发布候选（仅遭遇战）

基于 Library 中完整的 0.8.5 累积生成器继续实现。不覆盖原版，不发布原游戏资源。此版**不是已经通过全部实战验收的 1.0.0 正式版**。

## 安装
解压后在本文件所在目录打开终端；将下面两个输入文件路径改为本机实际路径。目标必须是尚不存在的目录：

```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-1.0.0-rc1" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-1.0.0-rc1/AppRun"
```

## 本次新增
- Aurora 由四发普通弹体改为可被原版 ICBM 类防空攻击的原生 CruiseMissile actor。1 发追踪、3 发不追踪，各有独立弹药池及原生导弹生成器。发射不附加旧 MOAB 伤害，击落时不触发地雷圈。原炮弹速度345保留，弧顶5格、载弹50 ticks重新生成、散布中心3×3为试行值。两池均接入 UN Airfield 补弹和返航条件。原始 Tomahawk 本地外观/生命值沿用；真实空中释放、触地及二次锁定行为未验收。
- 每枚落地载荷使用16个单格 FireClusterCA 战头，每格数量1，7×7固定圈，消除同一战头16次随机选格的重叠风险。保留原先改造 ATMine 伤害、建筑目标和立即爆炸。地图边界、落水和实战伤害仍须测试。
- 纳米维修厂10格内受损且落地的飞机给基地发需求条件，基地发忙碌条件给地面车辆，暂停其**维修厂**维修而优先服务飞机；原有离开厂区的维修资格锁存和满血解除保留。其他独立纳米场或无人机不受该条件管制；没有逐一排队、数量上限或严格跨基地调度。重叠基地可能保守地暂停地面维修；实战时序未验证。
- AI：仅将明确授权UN建筑、经济、采矿和作战平台添加到现有机器人的角色列表及造价/比例/延迟/兵种配置表；保留原阵营配置。运输机、预警机、侦察无人机排除出攻击编队。没有让AI自动使用批量空运按钮，专用拦截机及支持单位尚缺完整独立战术，未证明AI能够完成整局。
- 保留 0.8.5 七武器战列舰及 0.8.4 复用运输机、自费批量空运规则，价格等试值不擅改。

## 发布闸门
详见 RELEASE-ACCEPTANCE.md 和 tests/v100rc1-*。主要未完成：Short Sword 所有超武拦截（原版多个超武不是可拦截 actor）；中立平民自动入庇护所（当前手动）；地图定义的地方民兵关系；高阶建筑自动物理覆盖；实际战斗/运输/AI/多人测试。没有假造全超武拦截或更改普通敌军关系。正式版必须在真实含完整资源的环境验收后再发布。

---

## 0.8.5 及更早历史（冲突处以前文为准）

# UN 累积预览 0.8.5（仅遭遇战，海军完整化增量）
本版接续 0.8.4，实际改造 UN 战列舰并修正船厂维修关联。仅交付原创生成器与测试，引用用户自己的游戏数据，不分发完整原版规则、美术、地图、声音或引擎。

解压进入 UN-patch-v85 文件夹，用实际路径替换源文件：
```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-Preview-0.8.5" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-Preview-0.8.5/AppRun"
```
目标目录必须不存在；原版、0.8.4 与源 ZIP 保持不变。

## 七套武器实际规则
以用户最新量化配置为基础；以下为实际规则（正常速度25 ticks/秒），不是实战命中率或持续DPS。

| UN 武器 | 参考源 | 射程/格 | 冷却/ticks | 连发 | 间隔/ticks | 弹速 | 基础伤害 |
|---|---|---:|---:|---:|---:|---:|---|
| TOW | TOW + Stinger节奏 | 9 | 60 | 2 | 6 | 180 | 12500 |
| Hammerhead | 227mm.Hammerhead | 9 | 130 | 2 | 12 | 250 | 860（中心倍率10，重甲25%） |
| Katyusha | KatyushaRockets | 8.75 | 180 | 3 | 12 | 200 | 4000 |
| HonestJohn | HonestJohn | 16（试行） | 130 | 2 | 50 | 210 | 600×中心倍率5×4段 |
| 常规防空 | StingerAA | 9 | 40 | 2 | 6 | 255 | 3375 |
| 超视距 EMP | CA.WidowAA + EMP | 13 | 80 | 2 | 4 | 1200 | 2600 + EMP 40 ticks |
| Hornet ASW | CA.HornetASW | 12（试行） | 50 | 2 | 5 | 330 | 6500 |

- 舰体 CA，80000 HP / Heavy / 速度29 / 转向16 / 基础视野7格，拆除两门8Inch炮及炮管图层。旧APTusk、V2反舰与旧防空占位被替换；现为7套有独立装填间隔的武器。理论合计15枚是所有武器各打一轮的数量，不代表能对一个目标同时打完。原生AttackTurreted仍按目标选兼容武器，不承诺独立多目标齐射。
- TOW 扩展至 Ship 目标但排除 Submarine/Underwater；原反甲伤害与 TankBuster 等保留。两套防空暂不增加对地伤害（未确认参数）；ASW保留仅Underwater，不计入对普通地面或水面目标齐射。切勿把跨目标种类的56,100 HP合计当作单目标实战伤害。
- HonestJohn射程16为自主试值（原12），未指定新的弹速，保留原210；Hornet 12格攻击、16格最大飞行，战列舰13格声呐。常规声呐与雷达不自动解开全部战争迷雾，实际能否在边缘攻击取决于原生可见性。
- 舰载超视距反空武器保留原2600伤害和1200速度，并加航空目标EMP 40ticks/0.75格。仅对敌方非EmpImmune有效；不修改其他阵营飞机或原版武器，不承诺所有目标坠落。
- Hammerhead碰撞/爆炸处增加原生RevealShroud，试行半径3格、100ticks；飞行途中的持续开图未实现（未找到可验证的原生导弹YAML字段）。
- 24格移动雷达、10格隐形探测、12格友军Bino支援，雷达目标额外纳入Ship（水面舰艇；是本轮自主扩展）；声呐单独检测Underwater，基础视野仍7格。
- 舰载纳米场以原版4.5格范围为试值，给自己和友方符合原版nrepair条件的单位施加同一个持续条件（包括可接收该条件的舰船、陆军车辆及部分UN飞机；未单独限制舰艇）。原版ChangesHealth每25ticks回复5%，受伤冷却0，满血停止。场在EMP/时空扭曲时禁用。同类场/支援能力共用一个ChangesHealth，不按场数倍乘。原版Mini Drone独立1000 HP/秒、受伤后4秒等待、满血停止，理论自身两种修复同时满足时5000 HP/秒，实际叠加和生效时间仍待实战检查。原版一次性纳米维修支援限10个目标；原生ProximityExternalCondition不带数量字段，本次舰载持续场暂不设目标数上限，不伪称为10目标。最终上限待确认。
- 船厂维修：UN战列舰、护卫舰、航母、登陆艇的RepairableNear指向UN三个专属船厂。护卫舰移除原研究限制的重复点防武器入口，保留专用原生激光点防、原轨道炮、深水炸弹和常规防空。舰载Hornet接入nrepair；原3架无人机、8弹共享池、对地/空/潜武器及原生回收机制保留。其他专业舰艇的8格声呐、原价及既有机制不擅改。
- 价格仍暂为6725（原2000＋早期改造预算4500＋无人机225），没有将七种武器按整车价叠加，也未声称最终定价完成。UN无进攻超武，原版CA不改动。

## 验收边界
结构断言、引擎最终合并数值断言、空运Lua回归、三个遭遇战地图的规则检查。具体日志见 tests/v085-*。测试环境缺原版MIX资源，不能验证用户拥有资源的真实对局；需要实际检验舰艇武器攻击/拦截、反潜探测与追击、舰载场随舰移动及离开范围、EMP失效、复合修复、无人机飞行/返航、多人同步/存档、平衡。仅完成参数与原生规则，不把它称为海战实战完成。

---
历史版本（以下安装命令及冲突参数已被本版覆盖）

# UN 累积预览 0.8.4（仅遭遇战，空运可靠性修订）

本版接续 0.8.3，未改战列舰、武器性能、价格、编组、原版引擎或战役。只交付原创生成器与测试；用户自己的原始 AppImage 和 12 月完整 ZIP 为必要输入。

解压后进入 UN-patch-v84 文件夹，用实际路径替换源文件：
```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-Preview-0.8.4" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-Preview-0.8.4/AppRun"
```
输出目录必须不存在。

## 本轮实际修改
- 使用引擎本身的 trait 文档核对 ParaDrop 与 ParachuteCargoOnCondition：默认均为5 ticks。两者改成2 ticks，统一投放半径（Galaxy 12格/C-17 7格）。Galaxy 16载重的有效条件窗口52 ticks，C-17 10载重40 ticks；名义连续投放需至多32/20 ticks（间距受地形、飞行与引擎判断影响）。仍由引擎原生投放和 ReturnToBase=true 处理，不人为生成落地车辆或飞机。
- 投放期间暂停再次发射；投放条件撤销后允许弹药重新加载，即使飞机已清空货舱；飞行且非 EMP 才可投放，返航/投放过程不能再接受付费装填。保留原先空载、落地、非 EMP 与己方完工基地10格要求。
- 基地失效时，Lua 在实际消费前再次核对完工/非 EMP/未被扭曲的基地 Targetable 条件与归属；防止靠盟友基地或已经失效基地装载。
- 同一生产代理重复通知时，只安排一次装填回调；原生一次性付费订单和原版 GTNK.squad / ProduceActorPowerCA 仍保留；购买和装填按钮显式配置 StartFullyCharged。无额外飞机、无退款现金、无免费货物。
- 自主试行数值：投放间隔由5改2 ticks，窗口按容量乘2加20，弹药延迟仍为60 ticks。此为数值修订，不声称已证明16辆实际全投成功。

## 验证结果
- 使用原始 AppImage + 2026-12-18完整ZIP 独立构建通过；Frostblight、Tib Split、Quadramatic的引擎规则检查通过。
- 已有规则结构断言及新增投放间隔、半径、返航状态、装填资格、充能和生存条件断言通过。
- 引擎 --resolved-rules 证实两种运输机的最终合并配置；Lua 模拟测试验证同机重复装填、各批次、不合格飞机、失效基地、订单恢复、重复事件保护。
- 此环境没有合法原版 MIX，无法进行真实对局；Lua 模拟和 YAML 检查不是实战验收。16辆逐辆实际落地、真实返航、嵌套乘员的空投生存、保存/多人同步、AI等仍待测试。真实操作清单见 tests/v084-live-acceptance.md。不要将 0.8.4 当作稳定正式版。
- 海军、Short Sword、民兵、避难、Aurora 完整升级及其余设计仍待后续版。

以下为过往版本历史说明；安装命令与本轮修改以上述内容为准。

---

# UN 独立阵营累积预览 0.8.3（仅遭遇战）

本次以 Library 中的 0.8.2 为起点，新增付费批量空运订单，保留 0.8.2 纳米维修、前期装备及经济机制。以下记录优先于旧版本历史段落。此 ZIP 是生成器补丁，需要自己的原版游戏与 2026-12-18 ZIP，不分发任何原版资源。

## 安装与使用
解压后进入 UN-patch-v83 文件夹，用实际路径替换源文件：
```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-Preview-0.8.3" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-Preview-0.8.3/AppRun"
```
目标必须是不存在的新目录；不会覆盖原版或旧版预览。购买并保留空降基地与自己的运输机。空军生产菜单购买一份货物订单后，得到一次性的装填支援按钮；在空降基地十格内选择己方已经落地、空载且非 EMP 的飞机进行装载；重装批次仅 Galaxy 可用，Vulkan 亦可用 C-17。订单完成后按 0.8.2 的飞机强制攻击地面投放操作，机体仍是原来的飞机，可重复使用。若选择后飞机状态不满足装填条件，脚本退还一份已付费货物订单，不退现金，不额外生成飞机。飞机实际坠毁则已装货物不返还。

| 一键采购订单 | 货物 | 基准价（不含飞机） |
| --- | --- | ---: |
| Grizzly | 16辆 | 17600 |
| Battle Drone | 16辆 | 13200 |
| Chrono Tank | 16辆 | 27600 |
| 综合支援 | 2雷达、4纳米、4 Vulkan、2医疗IFV、2维修IFV、2 Chrono | 20600 |
| 工程师 Vulkan | 4工兵+1医疗特种兵 | 3625 |
| 火箭 Vulkan | 5火箭兵 | 2525 |
| 步枪/火箭/医疗 Vulkan | 2步枪+2火箭+1医务 | 2025 |
| 兵团 Vulkan | 步枪、火箭、掷弹、医务、工兵各1 | 2185 |
| 精锐 Vulkan | 5医疗特种兵 | 6025 |

各货物必须满足对应单位原有科技、研究及生产设施要求，且必须有空降基地与GDI授权。价格从现有单位价计算，原 Mini Drone 与满载乘员成本包含在内，无重复飞机费用。飞机单次购置沿用0.8.2。第一座 Communication Center 对灰熊整批生效、第二座对所有订单生效；混合订单未按每一辆计算第一阶段优惠。五种 Vulkan 也保留原来单车生产入口。

## 实际实现与边界
- 复用 GTNK.squad 的原版付费生产和 ProduceActorPowerCA 的原版原生代理、自动完成/一次使用/多份订单机制。新的装填代理选择现存飞机上的独立生产通道。Lua 只装载已付款货物，调用引擎 Cargo.LoadPassenger，保留原 ParachuteCargoOnCondition。
- 原版 ParatroopersPowerCA 的飞越支援每次生成飞机，不适于常驻机队；仅保留盟军/苏军免费赠送所用的原版 ParatroopersPowerCA，不用于自费批量单。未修改原版引擎 DLL。
- 自主决定：混合队伍16辆采用此前建议，Vulkan 批购一次一辆满载；订单走空军生产菜单；基地十格装填、必须落地且空载；首次通信中心折扣仅灰熊整单；支援按钮为装填而非直接远程落地。
- 真实测试：从原AppImage与12月18日完整ZIP独立构建成功；三个地图的 OpenRA.Utility --check-yaml 返回0；既有结构测试及新增订单、价格、容量、研究、机队通道和 Lua 逻辑断言通过；Lua 5.4 模拟引擎接口测试通过，检验装填16辆、五种编组、飞机复用、无效状态与退单。模拟不是真实引擎对局。全局 lint 执行35秒后主动终止（124），默认 actor 和环境序列已检查，已输出部分遭遇战地图及未使用条件警告，没有宣称全地图通过。
- 未完成实战验收：支援按钮实际能否选移动飞机、飞机生产通道是否可生成代理、逐辆空投/投放完返航、多人同步/存档和 AI。当前环境缺原版 MIX（前版离屏启动停在内容安装器），不能声称已经完成真实对局。还保留0.8.2未解决事项：短剑全超武自动拦截、民兵保护/平民自动避难、严格维修优先调度、真正逐格地雷圈、物理建筑覆盖等。详见历史和测试日志。
- 全部原始输入 SHA256 校验一致。当前索引103项（不含18个内部装填代理），不是103种战斗单位。

---

# UN independent faction — cumulative implementation preview 0.8.0
这是从 0.4.0 继续推进 0.5–0.8 的累积预览，不是完整最终成品。仅打包原创 UN 补丁生成器、设计文档、测试与索引，不分发原版游戏、图像、声音、完整规则或地图。所有原平台从用户自己的 CA 继承；原始 AppImage、ZIP 和日常 CA 目录不改写。

## Linux Mint：一次命令生成独立运行目录
解压 ZIP，进入 UN-patch-v8 文件夹。将两个源文件路径替换为实际位置；目标目录必须不存在。
```bash
python3 build_preview.py "/path/to/CombinedArms-1.08.2-navalfix-x86_64.AppImage" "$HOME/CA-UN-Preview-0.8" --latest "/path/to/2026 12 18 .zip" && "$HOME/CA-UN-Preview-0.8/AppRun"
```
生成程序执行结构断言和指定遭遇战地图引擎检查；失败即停止，不覆盖输出或旧版安装。本版必须带 --latest 及项目中的 2026-12-18 完整 CA ZIP；原始 AppImage 缺独立 YF23、CA.HornetASW 等后期规则，11月22日 rules-only 与 AppImage 的武器不匹配（mirageheatra2 缺失）。安装器会拒绝不兼容源，不能把缺失武器静默替换为其他原型。原生游戏配置/资产缓存可能与原版共享，预览不保证保存档或联网兼容。
已有 CA 解包目录时：
```bash
python3 install_un.py "/path/to/existing/ca" "/path/to/new/ca-un"
```
输出新目录，使用复制的 CA 引擎，不覆盖原版。请仅以遭遇战测试。

## 0.5–0.8 本轮交付及验收状态（以本段为准）
共94个 UN actor（含9个研发和部分不可购买/衍生 actor），较0.4新增9个，所有原版源文件保留，仅遭遇战。没有添加战役。

| 阶段 | 已落实到规则 | 尚未落实或实战未验收 |
|---|---|---|
| 0.5 空军 | EMP截击机、无武器预警机、Aurora四发高抛、无人侦察机、Eagle加力、纳米维修 | EMP实际击落/超视距命中，真实四架巡飞弹实体和逐格地雷，全部飞机载具挂Mini Drone |
| 0.6 海军 | 导弹战列舰、护卫舰、无人航母、三架防空/反潜Hornet、全点防与专属船厂 | 海战数值、舰载机出击/返航、声纳及拦截实战，原版有人航母改造（不属于UN） |
| 0.7 独有 | 步兵200%经验获取倍率（原等级和加成），无核弹井手动避难，早期车厂新建菜单覆盖，GDI资金站扩展强化 | 自动避难/保护地方民兵、Short Sword全超武阻挡、严格空军维修优先、一键自费16辆空运、物理建筑覆盖 |
| 0.8 审计 | 完整ZIP独立构建、结构断言、三张遭遇战规则检查、全局分段lint、原文件哈希 | 实际战斗、AI完整建造链、单/多队列运行、存档/多人同步、价格校准、全地图lint |

### 新装备与实施参数
- YF23：基价1800+试行改造800=2600。独立 UN.AirEMP 无原版空空导弹，采用原版13格超视距、GDI航空火箭570速度、步兵EMP的0c768/40 ticks。双发间隔暂2 ticks（原火箭4）、装填40 ticks（原80），6发弹药继续继承。只对敌空气目标赋EMP，无常规伤害；固定翼原版 cruising+empdisable 死亡机制相结合。不能据此保证对免EMP机、所有VTOL或特殊飞行器坠落。
- A10：2500（基价2000+500改装暂价），去除所有主动武器、侦察导弹发射、旧变身和弹药池。24格视野、40格预警为自主扩大参数，源A10为16/24格，未改变原HP与基础速度。
- Aurora：3500（基价2300+1200暂价），移除原装MOAB，4发弹药，1枚精确高抛+3枚散布（原8Inch 0c156逐格精度，345速度，高抛62度来自SCUD），无二次跟踪。每发半径3格的衰减爆炸（ATMine伤害37000作参考，0/1/2/3格按100/75/40/0%试行），直接影响建筑。这里是四弹体/爆炸模拟，不是真实4架可独立追踪巡飞弹与逐格地雷圈；不将占位算成完整功能。
- GDI UAV：原无人侦察支援机转成可购买的无武装侦察机，原HP/飞行速度/侦测继承，暂价900。可用原版已有图标，不提供额外新美术。
- Eagle 加力沿用攻击加速170%、受伤90%、最后40 ticks速度135%。无武装的预警机/侦察机/运输机用Move作为加力触发（自主决定），非无条件全程提速；全空军接收纳米维修。攻击型舰载无人机仍采用原 CarrierSlave 机动机制，不强设无法验证的攻击订单加力。
- CA Missile Battleship：价6725（原2000+4500改装+225 Mini Drone）。从原CA拆掉两门炮及炮塔图层；APTusk反甲、Hammerhead、21c768追踪V2反舰（原SCUD 12格，速度190，保留装填，重/轻甲倍率100%）、13格防空、反潜导弹、DD2雷达与声纳。声纳暂8格，雷达24格；全激光/点防护盾。舰体仍使用原平台外观，并不分发原版美术。
- DD2 Frigate：3425（原1000+2200改装+225）；继承原炮、深弹、防空并再加完整PDS和8格声纳。CV Drone Carrier：5725（原2000+3500改装+225），原CarrierMaster三机、回收75 ticks/重生500 ticks、舰载机8发共享池，原Hornet对地/对空/反潜武器及声纳；新增舰体声纳与PDS。未将不属于军舰的水面坦克加入专业点防。登陆艇继承原运输，没有额外火力。
- 海军生产：修正不能跨船厂生产的潜在漏洞，UNAlliedNaval（战列舰、登陆艇）与UNGdiNaval（护卫舰、航母）分别明确 BuildAtProductionType，苏军船厂保留独立UNSovietNaval但目前没有确认的苏式自建舰艇。战列舰要求三方授权，GDI舰要求GDI和苏声纳授权；Communication Center仍能提供研究但不能代替相应船厂。
- 资金站独立研发展到已授权GDI航空/舰艇/舰载机/运输机；沿用原9项强化倍率。所有可获得经验的UN步兵含Spy、Commissar、Tanya、SEAL等采用200%经验倍率（自主试行，未改原精锐等级加成，不一出厂即三星）。
- 旧核井（MSLO）删除NukePower、支援界面和核攻击；暂保留原价2500、电耗200、HP100000，解除限造，增加16人手动Cargo与研究后全点防。当前只能作为普通步兵手动庇护所，未实现自动平民、盖子动画或跨所有者登舱。原版核弹井并无支持平民自动避难的专用trait。
- Short Sword 明确不做假实现：原 EMPMissileLauncher 是 BulletCA 进攻性武器，NukePower 等存在非可拦截弹体及即时超武。不能用普通AA或PointDefense伪装成全超武防御，也不能误伤普通敌机。需引擎扩展或按世界级支援技能拦截实现，目前没有生成Short Sword占位建筑。Spy/Commissar地方民兵关系也须按地图中民兵身份/专门机制，不用全局外交修改替代。
- 低级车厂新建入口在拥有高级车厂时隐藏；高级厂保留轻/重双线，已有基础厂不拆除或禁产；损失高级厂后恢复低级新建入口。未实施物理原地建筑覆盖或升级动画。

### 测试记录
详见 tests/v8-*.log 和 v8-audit.md。启动离屏图形测试确实使用 OpenGL 4.5 软件渲染，但当前缺原版 MIX 资源文件，进入 ca-content 安装器后25秒中止，未开局。不以启动或规则检查冒充实战。

## 0.4.0 空运、付费编组、赠送装备与遭遇战范围
本版累计85个UN actor（含9研发项目），新增11个；30座建筑研究后获得全套点防，另CRAM自带。
- 仅遭遇战：生成的独立预览移除主战役和合作战役地图搜索路径，清空该预览的战役目录索引（missions.yaml）。没有给UN添加战役、剧情或战役任务；原始AppImage、ZIP和游戏目录的战役完整保留，运行原版即可玩原战役。预览的战役入口可能仍存在但没有战役列表；没有测试GUI。全局lint不再扫描原战役，避免0.3.0原战役对公用actor的覆盖冲突。
- 新空降基地采用GDI AFLD.GDI（原价500，耗电20），专用UNTransport生产类型，普通航空设施不产运输机。T2雷达+GDI授权，适用单、多生产队列。
- C-17（原C17，10载重）和Galaxy（原GALX，用户明确重装16批次故提高载重至16）改成可操纵、可降落、可重复载运的飞机，不继承离地图销毁行为。基于原版Cargo、ParachuteCargoOnCondition、DropDummy，落地装载付费乘员/车辆，强制攻击地面触发空投，空投完按原生返回基地/降落机制处理。空机无需再次购买；坠毁不返还乘客/货物。没有凭空产生付费货物的支援技能。飞机单次购置暂价2000/3500（原型没有可购买价格）；图标借用原本地运输机图标，原HP/飞行速度不改。因原版为一次性一次飞越运输机，长投放航段、投放范围（C17 7格、GALX 12格）、触发持续时长系自主实施参数。单次16辆全部落地、回基地、再次装载及嵌套运输（飞机载Vulcan载步兵）尚未在GUI实战验证。
- Vulkan原版VULC货舱为5名步兵，不是前期草案的10名。以下每辆都满载，价格为原UN车体800 + Mini Drone225 + 对应原型5名乘员成本，继承Vulcan现有快速点防、可运输与射击能力，不将飞机价计入。购买后用运输机装载。
  | 型号 | 满员组 | 价格（未折扣） |
  | --- | --- | ---: |
  | Engineer Vulcan | 4工兵+1医疗特种兵 | 3625 |
  | Rocket Vulcan | 5火箭兵 | 2525 |
  | Rifle-Rocket-Medic | 2步枪+2火箭+1医疗 | 2025 |
  | Independent Infantry Vulcan | 1步枪+1火箭+1掷弹+1医疗+1工兵 | 2185 |
  | Elite Vulcan | 5医疗特种兵 | 6025 |
- 可重复制造的UN Navy SEAL保留原版1000造价、原HP与武器，增加原版Heal医疗武器与友军目标自动治疗；Tanya同获Heal，但保持同场一名，不通过精锐Vulcan复制Tanya。原5座位车的预载编组是自主调整，兵团保留反甲、防空、反步兵、医疗、占领功能。未改动步兵升星速度，本阶段未完成精锐体系。
- 装甲空运：Galaxy可装载16个默认1载重的灰熊/Battle Drone/Chrono Tank，普通生产价格分别1100/825/1725，16辆基准总价17600/13200/27600（含原已付Mini Drone、未折扣，不含飞机重复成本）。修复0.3及以前Grizzly继承原版支援专用GrizzlyTank队列而不能进普通车厂的问题，改为VehicleSQ/MQ并走UNLight。当前需分别生产、落地手动装载；未实现一键采购16辆或自动满载调度。支援空运可混装移动雷达、纳米支援车、医疗/维修IFV及Vulcan等，建议2雷达+4纳米支援+4Vulcan+2医疗IFV+2维修IFV+2Chrono共16辆；非固定预载订单。未测试所有重量/地形条件。
- 免费外国赠送：空降基地的两个独立赠送支援，调用原版ParatroopersPowerCA；盟军4辆原版两栖Light Tank（不配专业军舰PDS、不额外收费、不能自行生产）；苏军1辆OVLD，删除步兵鼓舞、附近医疗/维修增强和原子弹药攻击，保留原本战斗炮、生命/自修等。非工厂制造不装Mini Drone。赠送数量与冷却（原版两种空降冷却7500/13500 ticks）是暂定，分别300/540秒，免费赠送的外国运输机不是UN自身可复用机队，不混同自费空运。
- 仍未完成：自费一键批量采购/装载及实战落地检验、空军改装、海军、短剑、平民避难、民兵统战、严格维修优先及快速精锐、价格全面平衡、建筑覆盖置换、AI。此前经济与纳米体系保持。
- 测试：原AppImage及12月ZIP各做独立构建；Frostblight、Tib Split、Quadramatic规则检查通过；结构断言含5人满载与价款、两运输容量、赠送不生产、Tanya与特种医疗、战役地图排除。全局检查只跑遭遇战地图，45秒中止，未承诺全地图验证；见tests。当前无显示服务器，未进行实际运输及战斗测试。
以下保留0.3.0及0.2.0历史进度，冲突处以本版为准。

## 0.3.0 历史进展

74 个 UN actor 定义（含9个独立研发项目、20个既有 Mini Drone 平台），不等同于74种作战单位。
- Communications Center：原版中立 MISS 外观、60000 HP、12格视野与6格 Gap 内视野，最多同时两座，每座+100电。T3入口为雷达、重型车厂及高科技模式。每座完工设施提供四个授权研究中心前置条件，实际生产设施仍须存在；不提供任何 donor faction/战略/Superweapon 标志。原版 CA UpdatesCount / ProvidesPrerequisitesOnCount 两级里程碑 PermanentWhenReached: true；同时拥有两座才取得第2级。摧毁不取消已达到的经济整合；重建不额外叠加。军事技术访问来自存活通信中心或原研究中心。
- 产业整合强度继承原版 ^OilRefCostReduction 90%价格倍率。第一阶段仅明确合作、低改造复杂度的设备与设施（名单见生成器 cooperation 集合），第二阶段全体可生产UN actor额外90%（第1级对象相乘81%，其余90%，未计算整数舍入/其他叠加）。组合装备如 Chrono Tank、Battle Drone 等暂归第二阶段。第一阶段名单是自主实施分类。新通信中心暂价1800。
- Einstein：原版 EINSTEIN 平民/无武装平台，T2军营+雷达可招募，原版速度与生命值不改；暂价1000。BuildLimit=1 且玩家永久历史计数达到1后不可再次训练；活着才提供提前研究权限。失去他后可由资金站继续研发；已获得研发不回退。可在重型车厂前提前建对应研究中心，不解锁重型生产线，不绕过研究/生产/船厂要求。Tanya仍继承同场只许一名（与Einstein不复训不同）。
- Funding Station：原版 GDI UPGC 供应投放平台，原版造价1800/耗电100、允许建多座，原版 OCAR.POD 空运 TRUK.DROP 收入1250，1500 ticks补给周期（25 tick/s时60秒，不含飞行/落地时间）。保留原版投送机制。不保留 Firestorm、Advanced Radar Scan、原版主动纳米盾支援技能，基地仍获得UN点防。无需选择战略。
- 资金站解锁三组各三级独立研发：Firepower（每级103%火力、97%装填间隔）、Protection（95%承伤）、Mobility（105%速度与射程），沿用原版 GDI ^GDIStrategyBuffs 数值和各原型升级成本（750、750、1000）。Einstein可提前支付研发，但必须存在完工资金站才激活单位强化；若所有资金站被毁加成停止，已研发不丢失。三级与断站规则是自主决定。仅已授权GDI平台Guardian/TOW、HMLRS、Battle Drone、Mini Drone、XO、Vulkan获得，不授予原版策略标志。未来新增GDI飞行/舰艇平台再逐一核准。
- 非中立所有权的中立设施：OILR Oil Refinery（原版10%单位价格优惠，不卸矿）、OILB Oil Derrick（原版125/375 ticks）、FCOM Forward Command（原版建造半径）、HOSP Hospital（原版9格治疗、每3000 ticks产UN医务兵2名）、MACS Machine Shop（原版9格维修、每4500 ticks产UN维修师2名）。保留原版中立外观和能力；删除直接建设后可能刷取的初次占领奖金，医疗/维修不再有初次快速免费出兵，正式周期不变。未开放BIO（会泄露未授权武器）。原版油井与油精炼厂缺建造图标，引用本地已有炼厂图标作为预览。临时造价OILR1500、OILB1200、FCOM1000、HOSP1200、MACS1200。
- 开局可卸矿PROC仍为资源精炼厂占位；OILR提供独立工业优惠，不等价于矿石卸矿点。
- 新增7座建筑获得GDI点防（累计29座研究条件点防建筑，另CRAM自带）；设施均为独立UN actor，原资产只从本地原版读取。
- 仍未完成：全部自费空运/空降、完整海空军、平民避难、短剑、特种兵医疗、严格飞机优先维修、快速精锐、价格全面平衡、高级同类建筑实际覆盖置换、AI等。尚无GUI匹配局/战斗验证，经济价格须实战验证，尤其资金站无限建造、永久计数遇到捕获/出售及多队列同时训练。

## 0.3.0 测试记录
见 tests/，两种构建、三个遭遇战规则检查、90余项结构断言通过；全局规则检查结果见 global-lint-partial.log。全局与战役不保证通过，规则检查并非实际战斗。原始文件哈希一致。下方保留0.2.0历史进度，仅供追溯（列出的旧缺项若与本版新增冲突，以本版为准）。

## 0.2.0 历史进展（旧版记录）
57 个 UN actor，20 个兼容平台在创建时附挂原版 Mini Drone。继承前版独立 UN、基本生产链、四研究中心、三船厂、基础步兵、最初装甲组合和无进攻超武原则。
- 两种固定 IFV：保留原版医疗/维修武器和医疗场；禁止任何普通乘客进入（专用匹配类型 UNFixedCrewOnly，游戏不存在该类乘客），固定对应车组条件，从规则中删除其他 armament。价格 1175/1375（原型 750 + 原版医务兵200/维修师400 + Mini Drone225；PDS 改装费还没有核算）。原版条件声明为避免未知条件错误仍保留，非授权武器已删除。
- 纳米支援车：MEMP 去除 EMP 爆炸、自动攻击触发部署和旧弹药池；保留原始部署充能450 ticks，部署375 ticks 内固定在原地并施放6格盟友纳米盾。独立友方修复武器 Range 4c512、场半径4c512、625 ticks，继承接收方5%/25 ticks修理速度，修至满血；不攻击敌军。原 EMP 的进攻性不保留。修复发射间隔25 ticks为试行，因为原版能力是支援技能而非车载武器，没有可继承的发射间隔。原EMP充能计时是否同时包含部署时间须实际验证。
- 固定盾发生器：GAP 去除 Gap 武器、遮蔽和关联自动攻击；继承原 GAP 8格范围、-60电力。部署扩大模式暂定12格、200%用电（-120电力），属于明确的临时设计决定；原版不包含这种模式。停电/EMP/建设未完成时不施放。GAP没有作为其他科技转移。
- 维修站保留原来的10格飞机修理范围及落地飞机原版维修，并增加同范围盟友纳米修复；Yak 接收原版纳米修复速率。原始飞机落地修理和纳米场可并行；严格飞机优先级调度仍未做实战验证。
- GDI研究后22个建筑开放全套点防（激光 + 瞬时防御盾），另外 CRAM 自带快速激光和防御盾。墙体不增加点防（独立墙段并非一般设施）。矿车、猛犸、移动雷达、Battle Drone、两种IFV、纳米支援车、Vulkan保留或增加全套点防。Vulkan和CRAM的试行快速激光为25 ticks（原激光125），受命中伤害充能比例5（原21）；护盾充能规则继承原MTNK。未核算额外套件价格，未验证战斗拦截效果。搭载点防和纳米盾是不同机制。
- Yak 作为确认的地面支援机，保留原版空/地武器，无额外强化。修理、补给、机组跳伞引用UN设施和人员。
- 修正所有生成单位原有维修/补给设施ID映射；Mini Drone使用UN轻型生产通道。移除矿车旧超时空变身条件与武器触发，避免继承意外解锁；登陆艇可识别UN MCV。
- 此次保留原版通用精锐参数，没有假造不存在的盟军专属经验倍率。严格快升星、实际生产进程、AI、超武防御等后续验收。
- 仍未完成：全部专业海军、赠送/自费空运与复用机队、YF23/A10/Aurora、资金站、永久通信中心折扣、Einstein终身唯一、民兵保护与核井避难、短剑、战略无进攻超武的全面权限验证。陆战水面轻坦不增加专业舰艇的全套点防。登陆艇原型不能附挂Mini Drone，保留该原机制；军舰点防计划随海军阶段完成。
- 仍有前版自主决定：资源精炼厂用可卸矿 PROC 占位（中立 OILR 只有单位降价，不能卸矿）；ARC研究建筑暂借GTEK，前线工厂暂借WEAP。无人猛犸无人化实际模型、维修站自动调度、快速精锐、经济成本未定。战役地图覆写冲突尚未解决。

## 测试
- 结构断言20+项，包括固定IFV、MEMP无EMP、纳米半径与时间、GAP去遮蔽、维修/补给引用、矿车禁超时空、PDS目标类型、快速激光。不是实战测试。
- 12月18日最新完整CA：Frostblight、Tib Split、Quadramatic 检查返回0。独立AppImage解包/12月ZIP构建成功，检查通过。
- 全局检查越过默认actor与七个环境序列，之后主动超时中止，仍有未使用条件警告，没有承诺所有地图。战役不适用这一预览。
- 未启动GUI：当前执行环境无显示服务器，未进行实际对局、平衡或AI验证。
- 原始项目文件SHA256校验一致。
详见 tests/，implementation.json为输出索引，不是最终价格表。

- 仅原始 AppImage（不使用12月ZIP）同样通过 Frostblight 5v5 引擎规则检查（返回0）。全局 lint 超时返回124。

本版全局检查：默认Actor与7种地形序列通过检查阶段，仅未使用条件警告；战役02 Displacement覆写ATEK原型，导致UN派生删除DummyGpsPower@NOFOG字段失败。全局检查45秒超时退出124；本版只供遭遇战。

全局lint默认Actor和七种地形序列后进入31张遭遇战地图检查，45秒超时（124），日志中未出现Error；原版战役未纳入本版检查。仅能证明已检查范围，无完整实战验收。

## 0.8.1 纳米修复厂增量
维修站改为独立纳米修复厂，10格内授予资格；飞机须落地且受损，地面车辆须受损。条件锁存设计为离开范围后持续，满血解除。继承每25 ticks 5% 修复；与原纳米修复不叠加。锁存的运行时行为尚未实战验证。原维修站其他功能保留。仅遭遇战。地雷圈和批量空投尚未改动。

## 0.8.2 — Aurora ring payload
Replaces the 0.8.0 radial blast with native FireClusterCA and a 7x7, 16-cell ring footprint (nominal radius 3 cells). Each selected cell receives an immediate-impact mine projectile derived from MineSpawner and ATMine, without spawning a persistent buried mine. Structure is explicitly included in the explosion targets. Original ATMine damage and spread are retained; the number of mines is a provisional design choice and aggregate damage needs balancing. Four parent projectiles retain the existing one accurate/three scattered arrangement; actual secondary target acquisition is not implemented. RandomClusterCount equal to footprint count is a structural request, not proof of unique runtime cell selection. Water behavior and actual damage are untested. Paid 16-vehicle batch and persistent fleet integration remain unchanged; do not substitute disposable support planes. Original files are not edited. Build and Frostblight rule validation passed; no live match was run.

### RC2
Adds conservative automatic shelter entry for idle UN-owned civilians only. See RELEASE-ACCEPTANCE.md and tests/rc2-*.log. Neutral civilians and live validation remain open.

## 最新内部开发状态（未发布，不是安装包）
阅读 DEVELOPMENT-STATUS.md 的最新章节和 CURRENT-VALIDATION.json，历史 RC/预览说明保留作为记录，不代表当前实现。已上传 ca.zip 提供真实引擎运行所需原版资源；最新完整生成成功。Hammerhead 直接复用不可拦截的原版巡飞弹 actor，无需 C# 改动。AWACS 翻倍 Mobile Sensor，维修站增加原生纳米支援技能，舰载无人机改武器/视野。统战是明确指令，保持中立所有权。全部105项原清单保留。正式安装包仅完整验收后生成，目前不得将此源码视为正式发布版本。
