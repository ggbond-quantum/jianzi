---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 04 Solution Strategy

> Up: [index.md](index.md) · Previous: [03 Context and scope](03_context_and_scope.md) · Next: [05 Building block view](05_building_block_view.md)

让设计成立的几个主意。与它们冲突的提案需要 ADR，而不是局部例外。

```mermaid
flowchart TB
    S1[S1 三段库 + 自包含快照] --> S2[S2 内存直构 + 预览编译同源]
    S2 --> S3[S3 编码 = PUA + GSUB 连字]
    S3 --> S4[S4 宿主适配 + 发布门禁]
```

## S1 — 三段库与自包含快照

`x.jdb`（只读）→ 按作者抽取的风格库（文件只读、自包含）→ 自定义库（编译唯一输入；编辑经工作副本，保存才落盘）。三段同 schema，风格库与自定义库都物理复制数据行（含部件轮廓）。任何写入自定义库的路径必须同时复制部件轮廓，`pick_entry` / `create_component_entry` / `create_custom_db` / `copy_entry` 共用 `_insert_components`；缺轮廓时用 `fill_missing_components()` 从任一风格库补齐（ADR 0002）。用户「自定义字体」就是一个库文件，没有项目管理概念。K5/D11 增补：风格库版本的部件编辑经**会话级临时库**（第四种存储形态，同 schema、懒创建、关闭即弃，`TempSession` 持有）；它不是第四段库——不进真相层级、不可保存、唯一出口是 `pick_entry` 挑选入自定义库（ADR 0015）。

## S2 — 内存直构与预览编译同源

编译器从自定义库读取部件轮廓与 node 摆放（含 `Rotation`），在内存中做仿射变换（bbox-fit 缩放 + 平移 + 绕摆放矩形中心旋转（0° 短路）+ Y 翻转）后用 fontTools pen 绘制；不经过「整字 SVG 落盘再导入」（ADR 0001、0014）。轮廓规整统一收归 `core.synthesis.normalize_contours`：切分 → 去完全重复 → 去镜像重复 → 逐部件统一朝向；编译与 GUI 预览共用（ADR 0005），因此预览即编译结果。部件到 Dist 矩形采用 bbox-fit，`OrgWidth/OrgHeight` 只作 GUI 拖入新部件的初始尺寸，不参与渲染。

## S3 — 输入编码 = PUA 码位 + GSUB 连字

每个 InputText 分配一个 PUA 码位；多字编码生成按长度降序的 `liga` 规则解决前缀嵌套；单字编码只在 `〇` 前缀下触发（`〇勾`），单字直打保持空白、不劫持正文（ADR 0004、0007）。简繁/异体写法在编译期归并为同一等价类，类内码位映射到同一空白字形；等价编码先到先得并告警（ADR 0006 的写入侧转换 + 输入侧变体归并）。自定义库统一简体，使主键精确判重即覆盖简繁等价。

## S4 — 宿主适配与发布门禁

字体元数据按 Windows/Word 行为显式写入：OS/2 垂直度量非零、nameID 3、`ulCodePageRange1` 的 936 位、空白 CJK 字形的 1 单位退化三角（ADR 0008、0010、0011）。`tools/make_test_page.py` 执行发布门禁：全量连字塑形、简繁等价、单字〇前缀双向校验、GDI 可安装性；任一失败即不可发布。Word 兼容模式不应用 `liga`，通过文档转换解决（ADR 0012）。

## S5 — core 与 GUI 的单向依赖

`core` 是纯逻辑、无 GUI 依赖；`gui` 渲染与写操作都经 core，不重实现合成或简繁规则。`compile` 复用 `core.synthesis` 保证与预览一致；`extract` 复用 `core.schema`。依赖方向单一，无反向引用。

## What the strategy deliberately rejects

- **整字 SVG 落盘再导入**：纯属浪费，且引入 FontForge 的 Windows 安装痛点（ADR 0001）。
- **Inkscape 转 EMF**：部件是 EMF+ 双格式，Inkscape 产出为空；改为纯 Python 解析器，系统级依赖为零（ADR 0001）。
- **独立部件数据库 / 编译时内置全部 258 个部件**：形成第二真实来源、规则重叠并绕过数据库（ADR 0003、0009）。
- **单字自动连字 / 重复打字转义 / 上下文触发**：劫持正文、与真实双字编码冲突、掩盖打字错误（ADR 0007）。
- **只转新条目、不转全库**：风格库写法混合，繁体字族会新旧并存；全量转换才能保持统一（ADR 0006）。
- **字体侧绕开 `liga` 兼容旧 Word 文档**：破坏「按编码输入」设计，且用户无法逐字输入（ADR 0012）。
