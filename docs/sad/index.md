---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# Software Architecture Document — JIANZI · 减字

- 状态：living（就地更新，不建日期副本）
- 适用产品：jianzipu 0.1.0 · JIANZI · 减字
- 作者：architect（唯一写入者）
- 决策记录：[ADR 0002 三段数据库](../adr/0002-three-tier-database.md)；决策全集见 [09 Architecture decisions](09_architecture_decisions.md)

## In one sentence

JIANZI 是一条数据库驱动的流水线：从只读的广陵神器原始库抽取按作者自包含的风格库，在桌面 GUI 中挑选减字生成自包含的自定义库，再在内存中把部件轮廓编译为带 OpenType GSUB 连字的 TTF/OTF 字体，使制谱者在 Word/Dorico 中按「大九挑七」这类编码直接打出减字。

## Reading paths

### 系统由什么组成

1. [01 Introduction and goals](01_introduction_and_goals.md)
2. [03 Context and scope](03_context_and_scope.md)
3. [05 Building block view](05_building_block_view.md)
4. [08 Crosscutting concepts](08_crosscutting_concepts.md)
5. [12 Glossary](12_glossary.md)

### 一次改动如何流动

1. [04 Solution strategy](04_solution_strategy.md)
2. [06 Runtime view](06_runtime_view.md)
3. [views/data-and-state.md](views/data-and-state.md)
4. [09 Architecture decisions](09_architecture_decisions.md)
5. [change-TRD：K5 部件编辑](../trd/2026-12-08-component-editing.md)（模块/接缝与接口契约）

### 门禁在哪里

1. [06 Runtime view](06_runtime_view.md) §发布校验
2. [04 Solution strategy](04_solution_strategy.md) §S4
3. [10 Quality requirements](10_quality_requirements.md)
4. [11 Risks and technical debt](11_risks_and_technical_debt.md)

## View map

| View | 问题 |
|---|---|
| 01 Introduction and goals | 系统为何存在、怎样算成功 |
| 02 Architecture constraints | 哪些约束不可违反 |
| 03 Context and scope | 边界内是什么、只和外部对话什么 |
| 04 Solution strategy | 让设计成立的少数几个主意 |
| 05 Building block view | 有哪些部件、如何拼装 |
| 06 Runtime view | 数据如何流动，抽取/编辑/编译/输入如何发生 |
| 07 Deployment view | 如何安装、版本化、升级、运行 |
| 08 Crosscutting concepts | 哪些规则到处适用 |
| 09 Architecture decisions | 当前哪些决策有效、冲突如何裁决 |
| 10 Quality requirements | 怎样知道系统足够好 |
| 11 Risks and technical debt | 什么会出错、我们 carry 什么 |
| 12 Glossary | 架构术语是什么意思 |
| views/data-and-state.md | 真相存在哪里、谁写入、如何重建 |

## Document hierarchy

SAD（当前架构）→ ADR（最新决策，`docs/adr/0001`–`0013`）→ change TRD（`docs/trd/`，K5）→ Spec（验收，`docs/spec/`）→ PRD（产品，`docs/prd/`）/ AGENTS.md（仓库政策）。领域术语表在 [docs/CONTEXT.md](../CONTEXT.md)。

## Conflict rule

最新被接受的架构决策胜出。SAD 是综合，不是决策源；单纯改 SAD 文本不能覆盖 ADR 或决策日志。`supersedes` 解析到链尾（例：ADR 0011 细化并取代 ADR 0004 的空白字形细节）。

## Update and release

架构变更先写 ADR，再在同一工作项里改受影响的 SAD 视图和决策日志。发版时把 `version` 与 `applies_to` 一起随产品版本推进，并运行 `python scripts/osp_sad_check.py`，输出应为 `sad: OK`。琐碎改动记「无架构变更」，不改 SAD。

## Revision history

| Version | Date | Change summary | Source |
|---|---|---|---|
| 0.1.0 | 2026-12-07 | bootstrap：基于现有代码、README、`docs/adr/0001`–`0012`、`docs/spec/` 三篇建立 living SAD | K3 文档补齐工作项 |
| 0.1.0 | 2026-12-08 | K5 部件编辑整合：core.editing 条目编辑器与内存行身份（ADR 0013 proposed）、撤销历史属主与四种清栈事件、逐部件同源渲染、组件图与 NFR sweep；change-TRD 并入 | K5 工作项 |
