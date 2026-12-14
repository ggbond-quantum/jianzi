---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 02 Architecture Constraints

> Up: [index.md](index.md) · Previous: [01 Introduction and goals](01_introduction_and_goals.md) · Next: [03 Context and scope](03_context_and_scope.md)

约束不是偏好。违反约束的改动必须先有被接受的 ADR，再更新 SAD。

| # | Constraint | Consequence | Source |
|---|---|---|---|
| C1 | `.raw/` 与 `styles/` 只读；原始库永不被改写 | 抽取只能读原库，写风格库；用户编辑只落自定义库工作副本或会话级临时库（风格库版本的编辑经临时库，挑选是临时数据进入自定义库的唯一出口，关闭即丢弃） | AGENTS.md；ADR 0002、0015 |
| C2 | 风格库与自定义库同 schema、自包含（含部件轮廓） | 编译器只有一个输入文件，不需要原始库在场；任何写入必须同时复制部件轮廓 | ADR 0002、0003 |
| C3 | 自定义库是编译的唯一输入 | GUI/CLI 不绕过库直接合成字体；不存在「按作者内置全部部件」的隐式路径 | ADR 0002、0009 |
| C4 | 自定义库 InputText 统一简体 | 写入时逐字转简体；主键精确判重即覆盖简繁等价；风格库与原库不转换 | ADR 0006 |
| C5 | 单字编码不自动连字；多字编码才生成 `liga` | 避免劫持正文；单字与单构件减字必须经 `〇` 前缀显式触发 | ADR 0004、0007、0009 |
| C6 | 预览与编译共用轮廓规整（nonzero winding） | GUI 不得重实现合成；`QPainterPath` 必须显式 `setFillRule(WindingFill)` | ADR 0005 |
| C7 | 产物必须通过 Windows 安装与 Word 识别 | OS/2 垂直度量非零、nameID 3、936 码页位、空白字形带不可见退化三角 | ADR 0008、0010、0011 |
| C8 | Word 支持以现代格式文档为前提 | 兼容模式（11/12）不应用 `liga`；通过用户转换文档解决，不改编译器 | ADR 0012 |
| C9 | 编译全程在内存完成，整字 SVG 不落盘 | 仅 `--dump-svg` 调试例外；OTF 写 CFF，TTF 经 cu2qu 写 glyf | ADR 0001 |
| C10 | StrokeID 全局稳定 | 部件轮廓可按 ID 整体替换，位置参数原样保留；风格包是未来机制 | ADR 0003 |

## Technology constraints

- Python ≥3.12，uv 管理依赖；运行入口 `jianzi-extract` / `jianzi-compile` / `jianzi-gui`。
- 依赖 fontTools（字体构建与 feaLib）、svgpathtools（轮廓几何）、PySide6（GUI）、zhconv（简繁）；dev 依赖 pytest、pillow、uharfbuzz。
- SQLite 作为三段库的统一存储；三处 schema 只定义一次于 `core/schema.py`。
- 字体输入侧限定 CJK 编码 U+4E00–U+9FFF；`〇`（U+3007）仅作转义前缀，不出现在编码中。
- EMF+ 部件解析自实现于 `extract/emf.py`；不引入 Inkscape/FontForge 等系统依赖。
- GDI 可安装性校验仅 Windows 有效，其他平台跳过；发布门禁不承诺 macOS/Linux 等价。

## Documentation constraints

- SAD 为 living 目录，front-matter 仅 `type` / `version` / `applies_to`；更新追加一行 Revision history。
- ADR 一事一决、被接受后不改正文；`docs/adr/` 与 `docs/spec/` 只引用不重命名（本次工作约束）。
- 领域术语以 `docs/CONTEXT.md` 为准，使用规范词而非 Avoid 列表中的别名。
- 决策冲突时解析 `supersedes` 到链尾；SAD 文本编辑不能覆盖已接受的 ADR。

## Security and privacy constraints

- 原始库与风格库是只读数据资产；用户风格与自定义库由用户自持，不引入云端或账号。
- 自定义库冲突不静默覆盖（判重、未保存三选提示）。
- 字体 `fsType=0` 允许安装/嵌入；字体名前缀 `JianziPu-` 降低误选为正文的风险（ADR 0008、0010）。
- 仓库尚无 LICENSE，数据与字体再分发许可待客户决定（PRD Q2）。
