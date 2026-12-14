---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 01 Introduction and Goals

> Up: [index.md](index.md) · Next: [02 Architecture constraints](02_architecture_constraints.md)

## Requirements overview

JIANZI 为古琴减字谱提供一条从数据到可用字体的完整链路：把广陵神器的原始减字数据抽取成按作者区分的风格库，让用户在桌面 GUI 中挑选、组装成自己的自定义库，最后编译成 TTF/OTF；编译产物通过 OpenType `liga` 把输入编码（如「大九挑七」）替换为减字字形，可在任何支持 OpenType 的编辑器中使用。四个使用面是 `jianzi-extract`、桌面 GUI、`jianzi-compile`、`tools/make_test_page.py`（发布校验）。

0.1.0 的事实边界：挑选—保存—编译管线可用；**部件编辑已实现**（K5/D11，[ADR 0013–0015](../adr/)）：自定义库版本与风格库版本都可对部件拖动、缩放、旋转、新增、删除与四种层级调整，全部支持撤销/重做。自定义库版本的编辑落工作副本；风格库版本经**会话级临时库**编辑——风格库文件与 `.raw` 始终只读、一个字节不改，临时数据点「挑选」才进入自定义库，关闭应用即丢弃。

## Quality goals

| # | Quality goal | 实际可观察含义 |
|---|---|---|
| Q1 | 预览即编译结果 | GUI 预览与字体编译共用 `core.synthesis.normalize_contours` 与 nonzero winding；同一录入在两处轮廓逐像素一致（ADR 0005） |
| Q2 | 产物可用且可安装 | TTF/OTF 通过 Windows GDI 私有注册；Word 中可同时设为西文/中文槽位并按编码触发连字（ADR 0008–0012） |
| Q3 | 单一真实来源与自包含 | `.raw/` 与 `styles/` 只读；风格库/自定义库含部件轮廓快照，编译不依赖原始库在场（ADR 0001–0003） |
| Q4 | 确定性、可复现 | 轮廓规整、连字规则按长度降序、简繁归并先到先得且告警；发布门禁可脚本化重跑 |
| Q5 | 零系统级依赖 | 纯 Python：fontTools + svgpathtools + PySide6 + zhconv；EMF+ 自实现解析，无需 Inkscape/FontForge（ADR 0001） |

## Stakeholders

| Role / name | Contact | Expectations |
|---|---|---|
| 琴人 / 制谱者 | 产品用户 | 不懂字体工程也能组装符合个人/谱本风格的字体，在 Word/Dorico 中按编码出减字 |
| 风格库维护者 | 项目维护者 | 从原始库可复现地抽取风格库；发布前门禁全绿 |
| 宿主软件（Word/Dorico/OS） | 外部系统 | 字体可安装、嵌入、按现代格式排版执行 `liga`；兼容模式不执行属已知前提 |
| 部件美术 / 风格包作者 | 未来角色 | StrokeID 全局稳定，未来可按 ID 整体替换部件轮廓（ADR 0003） |

## Success criteria

- 发布门禁 `tools/make_test_page.py` 全绿：全量连字塑形、简繁等价、单字〇前缀双向校验、Windows GDI 可安装。
- 测试套件全绿（当前基数见 Spec `## Behavior baseline` 与 `## Propagation`；环境依赖的数据测试除外）；TTF 与 OTF 均通过 `AddFontResourceEx(FR_PRIVATE)`。
- 编译输入只有一个自包含库文件；114 个风格库共享 258 个部件、StrokeID 稳定。
- Word 现代格式文档中输入编码得到减字；旧格式需用户转换一次（ADR 0012）。

## Scope

**Covered:** 抽取、浏览/对比、挑选入库、单构件减字、自定义库生命周期、**部件编辑（拖动/缩放/旋转/新增/删除/层级/撤销重做，含风格库版本的临时库编辑，Q5 已落定）**、字体编译、发布校验、Windows/Word 兼容决策。

**Not covered:** 风格包整体替换（M5）、减字谱输入法与输入面板（M6）、安装包与字体下载（M3）、macOS/Linux 等价验证（Q4）、云端协作。

## What "done" means

代码层：测试全绿 + 发布门禁全绿 + 对应 ADR 已记录平台行为。产品层：用户能用现代格式 Word 文档按编码出减字。未决范围问题先记入 [PRD 开放问题](../prd/index.md)，不以 SAD 文本私自扩大范围。
