---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 09 Architecture Decisions

> Up: [index.md](index.md) · Previous: [08 Crosscutting concepts](08_crosscutting_concepts.md) · Next: [10 Quality requirements](10_quality_requirements.md)

## Conflict rule

最新被接受的架构决策胜出。SAD 是综合，不是决策源；SAD 文本编辑不能覆盖 ADR。`supersedes` 解析到链尾。

## Decision log

> ADR 以序号命名（0001–0015），多数未记录确切日期；可考者：0010–0012 的变更说明日期为 2026-10-30，0004/0005/0006/0007 有 2026-10 修订，0013 于 2026-12-08 随 K5 提出、2026-12-14 经客户集成验收确认接受（Orca item 23，event e360），0014 于 2026-12-14 随 K5 的 D9 扩展（T-large）提出并于同日经客户目标决定接受（Orca item 10，event e240），0015 于 2026-12-14 随 K5 的 D11 扩展（风格库版本临时库编辑）提出并于同日经客户目标决定接受（Orca item 19，event e330）。0001–0015 现全部 accepted。Date 列记 ADR 序号，与文件名对齐。

| Date | Decision | Record | Status | Supersedes |
|---|---|---|---|---|
| 0001 | 内存直构字体，整字 SVG 不落盘；EMF+ 自解析、零系统依赖 | `docs/adr/0001-in-memory-font-build.md` | accepted | — |
| 0002 | 三段数据库：原始库 → 风格库 → 自定义库；写入必须复制部件轮廓 | `docs/adr/0002-three-tier-database.md` | accepted | — |
| 0003 | 部件轮廓入库，StrokeID 全局稳定 | `docs/adr/0003-component-outlines-in-db.md` | accepted | — |
| 0004 | 基础汉字用空白字形；单字编码不生成连字 | `docs/adr/0004-blank-hanzi-glyphs.md` | accepted（细节被 0007/0011 修订） | — |
| 0005 | bbox-fit 归一化；OrgWidth/OrgHeight 不参与渲染；nonzero winding；轮廓规整统一到 core.synthesis | `docs/adr/0005-bbox-fit-normalization.md` | accepted | — |
| 0006 | 自定义库统一简体：另存时批量转换 + 录入一律转简体 | `docs/adr/0006-code-normalization-on-entry.md` | accepted | — |
| 0007 | 单字编码用 `〇` 前缀显式触发连字 | `docs/adr/0007-single-char-prefix-trigger.md` | accepted | 0004 的「单字无连字」配套规则 |
| 0008 | 构建产物必须通过 Windows 字体校验（OS/2 度量 + nameID 3） | `docs/adr/0008-windows-font-validation.md` | accepted | — |
| 0009 | 单构件减字：部件浏览器入库，编码自带 `〇` 前缀 | `docs/adr/0009-single-component-jianzi.md` | accepted | — |
| 0010 | 声明 936（GB2312）码页位，让 Word 把字体当作中文字体 | `docs/adr/0010-declare-chinese-codepage.md` | accepted | 0008 元数据部分的补充 |
| 0011 | 空白汉字字形必须带不可见轮廓（Word 把空轮廓当缺字） | `docs/adr/0011-empty-glyph-font-substitution.md` | accepted | 0004 的空白字形细节 |
| 0012 | Word 兼容模式不应用 OpenType 连字；只支持现代格式文档 | `docs/adr/0012-word-compatibility-mode-ligatures.md` | accepted | — |
| 0013 | 部件行身份与撤销快照位于 core.editing：内存 row_id 不入库、整条目快照撤销、GUI 零 SQL | `docs/adr/0013-entry-editor-identity.md` | accepted（2026-12-14 客户集成验收，Orca item 23 event e360） | — |
| 0014 | node 新增可选 `Rotation` 列（默认 0，读取端永久双兼容，工作副本打开时升级、保存才落盘）；旋转在 `core.synthesis.place_components` 单点应用，预览 = 编译 | `docs/adr/0014-node-rotation-column.md` | accepted（2026-12-14 客户目标决定，Orca item 10 event e240；D9-T3 取值确认在先） | — |
| 0015 | 风格库版本经会话级临时库编辑：真实 SQLite 懒创建、首次编辑单接缝物化（同 row_id 重放）、挑选（`pick_entry`）是临时数据唯一出口、关闭应用即丢弃 | `docs/adr/0015-temp-library-style-editing.md` | accepted（2026-12-14 客户目标决定，Orca item 19 event e330；D11 模型确认在先） | — |

## ADR index

| ADR | Status |
|---|---|
| 0001 内存直构字体、不落盘 SVG — `docs/adr/0001-in-memory-font-build.md` | accepted |
| 0002 三段数据库架构 — `docs/adr/0002-three-tier-database.md` | accepted |
| 0003 部件轮廓入库、StrokeID 稳定 — `docs/adr/0003-component-outlines-in-db.md` | accepted |
| 0004 空白汉字字形 — `docs/adr/0004-blank-hanzi-glyphs.md` | accepted（细节修订） |
| 0005 bbox-fit 与轮廓规整 — `docs/adr/0005-bbox-fit-normalization.md` | accepted |
| 0006 录入即转简体 — `docs/adr/0006-code-normalization-on-entry.md` | accepted |
| 0007 `〇` 前缀触发单字 — `docs/adr/0007-single-char-prefix-trigger.md` | accepted |
| 0008 Windows 字体校验 — `docs/adr/0008-windows-font-validation.md` | accepted |
| 0009 单构件减字 — `docs/adr/0009-single-component-jianzi.md` | accepted |
| 0010 声明 936 码页位 — `docs/adr/0010-declare-chinese-codepage.md` | accepted |
| 0011 空白字形带不可见轮廓 — `docs/adr/0011-empty-glyph-font-substitution.md` | accepted |
| 0012 Word 兼容模式与连字 — `docs/adr/0012-word-compatibility-mode-ligatures.md` | accepted |
| 0013 条目编辑器与内存行身份 — `docs/adr/0013-entry-editor-identity.md` | accepted |
| 0014 node.Rotation 可选列与单点旋转 — `docs/adr/0014-node-rotation-column.md` | accepted |
| 0015 风格库版本的临时库编辑 — `docs/adr/0015-temp-library-style-editing.md` | accepted |

## How to add a decision

1. 先写 ADR：Context、Decision、Alternatives considered、Consequences；一句话给客户看的普通语言摘要。
2. 取得人工接受，置 `status: accepted`。
3. 在同一工作项内更新受影响的 SAD 视图与本日志；`supersedes` 指向被取代决策。
4. 重建 docs 索引；版本变动时运行 SAD 校验。

相关 Spec：[GUI 拆分](../spec/2026-10-20-gui-split.md)、[空白字形替换](../spec/2026-10-30-word-empty-glyph-substitution.md)、[936 码页](../spec/2026-10-30-word-font-substitution.md)、[部件编辑（K5/D9/D11，ADR 0013–0015）](../spec/2026-12-08-component-editing.md)、[评审遗留发现](../spec/2026-12-08-deferred-review-findings.md)。
