# Dot — 烟花秀 0.1.4 冲刺交接 (2027-01-01)

基线：Dot 0.1.3 的原 ZIP。

成果：独立 ORAMAP 0.1.4，Library libfile_b90eec64213c8191b9084f3714058b03，SHA-256 07fad1df335c6c6dfc6a1149850d2805a7677fef78177778287183aa84522942。

- 保留原地图地形及预览；选择地图预览可确认的清空区域作伞降和火箭演出。
- 改用真实引擎 ParaDrop、落地等待、同入口返航。只对演出道具使用一生命值特定目标类型。
- 三次火箭弹真实发射指令，命中演出目标后生成火花；清理继承的死亡伤害，禁止常规目标伤害。
- 修复 SHOW_TEXT 局部变量作用域问题，16×16 可生成字库，逐字/滚动分页、标点、未知字回退，摄像机自动跟随，烟花粒子/静态单位位图可切换。
- 完整 2027 数字位图、结尾和清场。
- 新增 `tests/install-glyph-library.py` 与 `tests/install-glyph-library.sh`：不再把 AppDir 或完整字体作为地图交付物；脚本从缓存或 Noto CJK 官方源准备字体，生成所需 16×16 字库并嵌入 `fireworks.lua`。运行时不联网，支持离线字体和 fallback。
- 原生 Lua 5.1 模拟时间线 7/7，Utility 证据保留；没有完整 MIX/GUI 实机环境，不能宣称视觉实机通过。

下一步：使用用户本地完整 CA 素材环境，实际观察运输机、引火、火箭、文字、2027 和清场；timeout 不算通过。

## Packaging boundary (2027-01-02)

The GitHub source mirror contains the editable YAML/Lua/scripts and tests. It does not contain `map.bin` or `map.png`; those unchanged binary map assets remain in the Library ORAMAP/ZIP artifact. GitHub source alone is therefore not a complete runnable map package. Real GUI visual acceptance is still pending.
