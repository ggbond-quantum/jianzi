---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 11 Risks and Technical Debt

> Up: [index.md](index.md) · Previous: [10 Quality requirements](10_quality_requirements.md) · Next: [12 Glossary](12_glossary.md)

## Risks

| # | Risk | Impact | Likelihood | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Word/Dorico 宿主排版行为变化使连字或字体采用失效 | 高：字体在目标软件不可用 | 中 | 每项宿主行为有受控探针 + ADR + 测试断言；发布门禁做真机行为验证 | 维护者 |
| R2 | 打字中间态不可见（基础汉字为空白字形） | 中：纯字体工作流体验受限 | 高（设计使然） | `〇` 前缀显式触发；未来输入法替代输入面板（M6） | 产品 |
| R3 | 单字简繁转换对多音/多义字取错值（如 著/着） | 低：个别编码不符语境 | 低 | 自定义库可编辑人工修正；全库实测 0 无法单字转换字符 | 用户/维护者 |
| R4 | 自定义库写入路径漏复制部件轮廓，重演「有 node 无 component」 | 高：预览与编译 KeyError | 中 | 写操作共用 `_insert_components` + core 测试断言；打开时 `fill_missing_components()` 兜底 | core.library |
| R5 | 发布门禁仅 Windows 有效，非 Windows 产生虚假信心 | 中：跨平台误发布 | 中 | 明确记录跳过；macOS/Linux 等价验证列入 Q4，未纳入门禁 | 维护者 |
| R6 | 用户误把字体设为正文中文字体，看到一片空白 | 低：困惑 | 中（936 位副作用） | `JianziPu-` 命名前缀 + 发布说明提示（ADR 0010） | 产品/文档 |
| R7 | 用户仍用旧 .doc / 兼容模式 .docx，看不到减字 | 中：以为字体坏了 | 中 | ADR 0012 与用户文档说明转换步骤；不改编译器 | 产品/文档 |

## Technical debt

| # | Debt | Why it exists | Control / exit |
|---|---|---|---|
| D1 | `docs/adr/CONTEXT.md` 与新建 `docs/CONTEXT.md` 词汇表并存 | 前者是历史领域术语表，后者按 OSP 模板新建；本次约束不移动/不改名既有文档 | 由客户决定是否归档旧表并在新表中加 redirect；在决定前两者内容保持一致 |
| D2 | 历史 `docs/spec/`（五篇单文件）与 OSP `docs/specs/` 命名不同 | 项目既有约定，本次约束不改目录名 | 在 `READMEs/README.md` 中明确实际路径；未来迁移需客户批准 |
| D3 | ~~仓库根无 `VERSION`，`osp_sad_check.py` 回退到插件版本 0.3.2~~ | 产品版本原只在 `pyproject.toml` | 已解决：仓库根新增 `VERSION=0.1.0`，与 `pyproject.toml` 一致 |
| D4 | ~~PRD 六件套缺 `id` 与 `## Revision history`，不满足 OSP PRD 契约~~ | 既有 PRD 按项目约定写成 | 已解决：Product Manager 已补齐 `id` 与 Revision history |
| D5 | ~~`.osp/docs/index.jsonl` 未收录本次新增 SAD/CONTEXT~~ | 受「不动 .osp 受管文件」约束 | 已解决：索引已重建（当前 37 条，check OK；`docs/spec/` 五篇因 D2 的目录命名差不入索引，维持既有约定） |
| D6 | ~~GUI 部件摆放/缩放编辑未实现（Q5）~~ | 0.1.0 初期只做挑选与单构件入库 | 已解决：K5/D11 于 2026-12-14 实施完成——部件拖动/缩放/旋转/增删/层级/撤销重做，自定义版本经工作副本、风格库版本经会话级临时库（ADR 0013–0015；批 1–8 与评审记录见 Spec `## Behavior baseline` / `## Code review`） |
| D7 | 无安装包与字体下载（M3/Q6）；LICENSE 缺失（Q2） | 分发方案未定 | 首次对外分发前由客户决策 |

## Controls

- 决策日志（本目录 09）与 ADR `supersedes` 链；任何违反 C1–C10 的改动先有 ADR。
- SAD 校验：`python scripts/osp_sad_check.py`；docs 索引 `rebuild` / `check`；`osp_watchdog.py check`。（这些脚本位于 OSP 插件根目录的 `scripts/`，不在仓库内；从仓库根以插件路径调用。）
- 测试套件与发布门禁作为代码层硬约束；预览/编译一致性回归锁定几何规则。

## Open questions

1. 是否把 `docs/adr/CONTEXT.md` 归档为 `docs/CONTEXT.md` 的旧版并加重定向？（D1）
2. PRD 未决开放问题（尤其 Q2 许可、Q7 风格包/输入法）何时落定？Q5（编辑范围）已于 2026-12-14 经 K5/D11 落定并实施。其余见 `docs/prd/index.md`。
3. ~~ADR 0013（条目行身份与撤销快照）仍为 proposed~~ 已解决：客户于 2026-12-14 集成验收确认 accepted（Orca item 23，event e360）；ADR 0001–0015 全部 accepted，无待确认决定。
