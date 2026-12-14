---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 10 Quality Requirements

> Up: [index.md](index.md) · Previous: [09 Architecture decisions](09_architecture_decisions.md) · Next: [11 Risks and technical debt](11_risks_and_technical_debt.md)

## Quality goals

| # | Goal | Measure |
|---|---|---|
| Q1 | 预览即编译结果 | GUI 预览与 TTF/OTF 轮廓逐像素一致（「聲」规整用例差异 0） |
| Q2 | 产物可安装、可被 Word 采用 | TTF/OTF 通过 GDI 私有注册；PDF 探针只嵌入 JianziPu |
| Q3 | 数据单一真实来源、自包含 | `.raw/`/`styles/` 零写入；编译输入仅一个库文件；入库后部件齐备可合成 |
| Q4 | 确定性可复现 | 同库重复编译结果一致；全量连字/简繁/前缀/安装门禁可脚本重跑 |
| Q5 | 零系统级依赖 | 仅 uv venv 内 Python 依赖；无 Inkscape/FontForge |

## Quality scenarios

| ID | Stimulus | Expected response | Measure |
|---|---|---|---|
| QS1 | 编译出的 TTF/OTF 被 Windows 安装 | GDI 接受；字体出现在列表 | `AddFontResourceEx(FR_PRIVATE)` 成功；OS/2 度量非零、nameID 3 存在 |
| QS2 | 在 Word 现代格式文档输入「大九挑七」 | `liga` 触发，渲染为减字 | PDF 中该 run 为 1 个字形、嵌入 JianziPu |
| QS3 | 在 Word 兼容模式 11/12 输入同一编码 | 不触发连字（已知前提），提示转换文档 | 对照探针：4 个空白字形（ADR 0012） |
| QS4 | 打开缺部件的旧自定义库 | 自动补齐并可编译 | 实测 40 条目/0 构件 → 补齐 39 个后编译成功 |
| QS5 | 输入 `〇勾` 与直打「勾」 | 前者出减字，后者空白不劫持正文 | 发布门禁对全部单字编码做双向校验 |
| QS6 | 简繁混输（如 `〇换`/`〇換`） | 归并为同一字形，告警先到先得 | 等价类校验通过；114 库模拟转换 0 冲突 |
| QS7 | 预览含镜像重复/方向混合的部件 | 去副本、统一朝向后实心渲染 | 全库方向不一致字 0 个；「聲」6→3 轮廓 |

## Metrics

| Group | Metric | Source | Desired direction |
|---|---|---|---|
| 测试 | 通过用例数 | `uv run pytest`（基数见 Spec `## Behavior baseline`） | 全绿（环境依赖的数据测试除外） |
| 测试 | 模块覆盖 | `tests/` 18 个测试文件 | 新增规则先有 RED 断言 |
| 发布门禁 | 连字/简繁/前缀/GDI 四项 | `tools/make_test_page.py` | 全绿，任一失败即拦截 |
| 数据 | 风格库数 / 共享部件数 | `styles/`（114 库 / 258 部件） | 自包含且 StrokeID 稳定 |
| 几何 | 全库规整耗时 | ADR 0005：3212 字约 32.5–34.9s | 不退化 |
| 数据 | 自定义库简体转换冲突 | ADR 0006：34617 条中 0 冲突 | 0 |
| 宿主 | 936 位与空白字形轮廓 | `tests/test_compile.py` | cp1=0x40001；numberOfContours==1 |

## K5 NFR coverage

PRD `features.md` 的 NFR-1–NFR-7 加上架构维度全量 sweep；每项为 rule、deferred 或 open，无静默遗漏。

| 维度 | 来源 | 结论 |
|---|---|---|
| 性能 | PRD NFR-4（GUI 交互时延 TBD）；ADR 0005 规整耗时基线 | rule：拖动期间零 DB 写、不调 core（仅预览偏移），松开一次单事务落盘（AD-6/§3.3）；轮廓规整复用既有实现，不引入第二条耗时路径。交互时延具体目标 **deferred**（PRD 标 TBD，待客户定标） |
| 可靠性/可用性 | —（Spec 数据边界） | rule：DB 写入单事务，失败不留半截、内存行集与撤销栈不变（TRD §3.1）；崩溃丢弃临时副本，磁盘原文件完好（CustomSession 设计）；关闭/切换三选兜底未保存更改 |
| 安全/隐私 | PRD NFR-2 | rule：`.raw/`、`styles/`、自定义库磁盘原文件只读（AD-3）；撤销历史不写文件（AD-8）；无网络、无遥测、无账号 |
| 可观测性 | — | **deferred**：单机桌面应用，现状无结构化日志设施；用户可见反馈走状态栏（Spec「状态栏」节）。若引入日志另立决定，不在 K5 范围 |
| 部署/环境 | PRD NFR-5 | rule：Windows 优先、uv 管理、Python ≥ 3.12、PySide6；GDI 校验仅 Windows（8.5）；无安装器/服务变更 |
| 维护性 | — | rule：node 写入单一接缝（AD-6），调用方与测试跨同一接缝；新增规则先有 RED 断言（8.7）；六个承重设计固定不改（TRD §2） |
| 可访问性/i18n | PRD NFR-6 | rule：F8 键盘可达、焦点可见、禁用原因可见、层数可读（Spec「无障碍底线」）；界面文字中文；缺轮廓与选中用线型区分 |
| 合规 | PRD NFR-7 / Q2 裁决 | rule：暂不分发原库、风格库及由其编译的字体；产物与库文件不含遥测数据；LICENSE 待权利人书面许可 |
| 成本 | — | **deferred**：单机应用，无运行时云资源；成本为开发与人工验收（含客户 Word 核对） |
| 可扩展性 | — | **deferred**：单用户单库；数据规模以真实库为准（114 库 / 258 部件量级），无水平扩展需求 |

## Release evidence

- `uv run pytest` 全绿（含 Windows GDI 私有注册用例）。
- `uv run python tools/make_test_page.py --ttf <font> --mapping <char_to_unicode.json> --out-dir <dir>` 四项门禁全绿。
- `python scripts/osp_sad_check.py` 与 `python scripts/osp_docs_index.py rebuild/check`。
- `python scripts/osp_watchdog.py check --strict`（若该 OSP 环境可用）。
- 人工复核测试页/样张与 Word 现代格式文档输入（用户侧验证，非代码验收项）。
