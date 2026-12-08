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
| **工作副本** | `CustomSession` 持有的临时自定义库；编辑只写副本，「保存」才刷回磁盘。 |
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
| **node / qnode** | 减字中一个部件的摆放记录（StrokeID + DistX/Y/Width/Height），按 `Seq` 排序。 |
| **component 表** | 风格库/自定义库中的部件轮廓表（`PathData` + 原始尺寸），是自包含的关键。 |
| **`〇` 前缀** | 单字编码与单构件减字的显式触发符（U+3007）；被规则消费、advance 0、单独输入不可见。 |
