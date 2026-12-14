---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 12 Glossary

> Up: [index.md](index.md) · Previous: [11 Risks and technical debt](11_risks_and_technical_debt.md)

领域术语（减字、部件、输入编码、风格库、自定义库、简繁别名等）以 [docs/CONTEXT.md](../CONTEXT.md) 为准。本表只收跨模块使用的架构术语。

| Term | Definition |
|---|---|
| **三段数据库** | 原始库 → 风格库 → 自定义库的固定数据流；三段同 schema，后两段自包含。 |
| **自包含快照** | 物理复制数据行（含部件轮廓）的库文件；编译与预览不依赖原始库在场。 |
| **工作副本** | `CustomSession` 持有的临时自定义库；编辑只写副本，「保存」才刷回磁盘。**标脏**是其上的单向布尔标志：任何写入（含部件编辑的撤销、重做，以及挑选、重命名、删除条目、补齐轮廓）都置位，仅保存/另存为清除；它不表示「副本与磁盘不同」，也不表示有可撤销的步骤。 |
| **bbox-fit** | 把部件路径自身包围盒独立缩放 x/y 以铺满 node 的 Dist 矩形的归一化方式；`OrgWidth/OrgHeight` 不参与渲染。 |
| **轮廓规整** | `normalize_contours`：逐部件切分 → 去完全重复 → 去镜像重复 → 统一朝向；编译与预览共用。 |
| **镜像重复** | EMF 中 FillPath 与 StrokePath 各写一份、环绕相反、曲线重合的轮廓；nonzero winding 下互相抵消成空心。 |
| **退化三角** | 空白 CJK 字形上的 1 单位三角轮廓（`BLANK_MARKER_POINTS`）；使 Word 不判为缺字，advance 仍为 0。 |
| **非零环绕（nonzero winding）** | TrueType 规范填充规则；GUI 的 `QPainterPath` 必须显式 `setFillRule(WindingFill)`，否则重复走线画成空心。 |
| **PUA 码位** | Unicode 私有使用区码位（起点 `0xE000`）；每个 InputText 一个，作为连字替换目标。 |
| **等价类 / 归并** | 编译期把简繁/异体写法映射到同一字形与码位；先到先得并告警。 |
| **`liga` 规则** | GSUB 连字：多字编码按长度降序匹配；单字编码用 `〇` 前缀触发。 |
| **发布门禁** | `tools/make_test_page.py` 的四项校验：全量塑形、简繁等价、单字前缀双向、GDI 可安装。 |
| **StrokeID** | 部件的稳定标识；一个 ID 永远指代同一部件含义，是风格包机制的基础。 |
| **node / qnode** | 减字中一个部件的摆放记录（StrokeID + DistX/Y/Width/Height + `Rotation`），按 `Seq` 排序。`Rotation` 是可选列（整数度 0–359，屏幕顺时针，默认 0，ADR 0014）：旧库无列按 0° 读，只有自定义库工作副本打开时补列、保存才落盘。`Seq` 只是排序键：条目内互不相同（主键 `(InputText, Seq)`），不要求连续或为正，层级命令会改写它。因此主键不是一行 `node` 在编辑期间的身份；选中和撤销步指向行本身。 |
| **条目 / 版本** | 「条目」的跨库同一性按简繁等价类判定（与各库 `find()` 的等价匹配一致，领域定义见 CONTEXT.md）；同组各版本的 InputText 写法可以不同。代码里的 `entry`（`JianziEntry`、`pick_entry`、`rename_entry`、`delete_entry`）是单个库内的记录，即一个**版本**（`VersionItem` = `entry` + `library` + `is_custom` + `is_temp`）。版本有三态：自定义库版本（`is_custom`）、临时编辑（未挑选）版本（`is_temp`，ADR 0015）、风格库原版（两者皆非——已有临时版本时是只读**对照视图**，否则是可编辑的 **armed** 版本，首次修改物化进临时库）。中栏版本列表由 `_show_entry` 按各库 `find()` 归组（临时编辑在前），条目存在临时版本时默认显示临时版本；`MainWindow._current_text` 是点击来源的写法。 |
| **层级** | 条目内 `node` 行按 `Seq` 的逻辑先后（最小为最底层）。预览与编译都把全部轮廓并成一条非零环绕路径，重叠处的填充与层级无关；层级只影响命中优先级、「选择部件」列表顺序和状态栏层数。 |
| **撤销历史** | 当前条目的撤销步序列，仅在内存、不写入文件。与 `gui/history.py` 的**浏览历史**（返回/前进/历史列表，记录 (编码, 来源库)）是两个东西。 |
| **component 表** | 风格库/自定义库中的部件轮廓表（`PathData` + 原始尺寸），是自包含的关键。 |
| **`〇` 前缀** | 单字编码与单构件减字的显式触发符（U+3007）；被规则消费、advance 0、单独输入不可见。 |
