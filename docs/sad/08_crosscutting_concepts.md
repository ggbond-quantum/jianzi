---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 08 Crosscutting Concepts

> Up: [index.md](index.md) · Previous: [07 Deployment view](07_deployment_view.md) · Next: [09 Architecture decisions](09_architecture_decisions.md)

跨文档、跨模块、跨库生效的规则。

## 8.1 单一真实来源与自包含快照

`.raw/x.jdb` 是唯一原始来源，永不被改写；风格库按作者抽取为自包含快照，自定义库由用户组装为自包含工作库，二者同 schema 且都含部件轮廓（ADR 0002、0003）。编译只读一个库文件，不需要原始库在场。`core.schema.SCHEMA` 是三段库 schema 的唯一定义，`extract` 与 `core.library` 都从这里取。

## 8.2 写入侧简体与输入侧等价

自定义库以简体为统一编码形式：创建/另存时全库批量转简体，之后所有录入逐条转换；不变量为每条 InputText 满足 `zh-hans(ch) == ch`（ADR 0006）。风格库与原始库保持原样。检索侧用 `equivalence_key` 做简繁等价匹配（ADR 0006 的读取侧必需能力）；编译侧 `canonical_char` 把等价写法归并到同一空白字形、同一 PUA 码位，先到先得并告警。注意「存储原样保留」与「自定义库统一简体」并不矛盾：前者指风格库/原始库，后者指用户工作库。

## 8.3 轮廓规整与"预览 = 编译"

`core.synthesis.normalize_contours` 逐部件执行：切分轮廓 → 去完全重复 → 去镜像重复（IoU ≥ 0.5 粗筛 + 对称平均曲线距离 ≤ 包围盒对角线 5% 精判）→ `orient_contours` 以最大面积轮廓为基准统一朝向（ADR 0005）。编译 `compile.builder` 与 GUI `gui.preview.to_painter_path` 共用该实现，填充规则一律 nonzero winding，因此预览与编译结果逐像素一致。任何 even-odd 渲染都会产生「空心」假象，不是数据问题。

## 8.4 输入编码与连字规则

每个 InputText 分配 PUA 码位；`liga` 中多字规则按编码长度降序排列解决前缀嵌套（实测 809 处）；单字编码只在 `〇` 前缀下触发，单字直打保持 advance 0 的空白（ADR 0004、0007）。单构件减字由部件浏览器入库，默认编码自带 `〇 + 部件名（去尾部数字）`，走普通多字连字路径（ADR 0009）。`〇` 不在 CJK 统一表意区内，与现有编码零冲突。

## 8.5 宿主适配（Windows / Word）

字体产物显式写入：OS/2 垂直度量（sTypo 880/-120/0、winAscent/Descent 1000/200）、`fsSelection=REGULAR`、`fsType=0`、nameID 3、`ulCodePageRange1` 的 936 位；空白 CJK 字形带 1 单位退化三角而 advance 保持 0（ADR 0008、0010、0011）。Word 需双槽位设置与现代格式文档；兼容模式不应用 `liga`（ADR 0012）。这些是平台宿主行为，不改变字体以外的产品逻辑。

## 8.6 依赖方向

`gui` → `core`，`compile` → `core`，`extract` → `core.schema` + `extract.emf`，`tools` → 编译产物。无反向依赖；`core` 不含 GUI 依赖。数据依赖单向：原库 → 风格库 → 自定义库 → 字体。

## 8.7 Determinism and testability

- 轮廓规整、入库补齐、连字排序、简繁归并均为纯函数或确定性流程；同一输入库重复编译得到同一字体。
- `tests/` 共 18 个测试文件，覆盖 compile/extract/core/gui 全部模块与 K5/D11 的编辑面（editing、session_binding、preview_editing、preview_transforms、main_window_editing、temp_session、temp_editing、full_chain、tr_fixes 等）；当前基数见 Spec `## Behavior baseline`；新增规则需先有 RED 断言。
- 发布门禁以真实宿主行为为准：uharfbuzz 全量塑形、Pillow 渲染覆盖率对账、Windows GDI 私有注册逐用例验证。
- 预览与编译一致性用逐像素 diff 回归（「聲」6→3 轮廓、差异 0）与 WindingFill 填充断言锁定。

## 8.8 部件编辑的横切规则（K5/D11，ADR 0013–0015）

- **GUI 零 SQL**：node 行的写入只经 `core.editing.EntryEditor`（SAD 05 AD-6）；`src/jianzipu/gui/` 内不出现 SQL 字符串。绑定编辑期间，该条目 node 行的唯一写方是编辑器；`component` 表只按「已存在则跳过」插入，`jianzi` 表从不被编辑触碰。
- **临时库边界（D11，AD-12/AD-13）**：风格库版本的编辑只落会话级临时库（懒创建、关闭即弃）；物化方向只有 style→temp（`copy_entry`），数据出口只有 temp→custom（`pick_entry` 挑选）；六种修改性操作经主窗口唯一解析点 `_editing_target`，首次修改提示一次、取消零副作用；撤销/重做在 armed 风格版本上解析为 None，不触发提示。
- **取整唯一约定**：全仓取整只有 `fit_component_placement`（`core/library.py:239-241`）与新增部件的同一公式——宽高用 Python `round()`（乘积小数部分恰为 `.5` 时舍入到偶数），居中用 `(350 - 宽) // 2`、`(350 - 高) // 2`（余数归右、归下）。Spec `ceec0b1` 的验收按此逐位复算；新代码不得引入第二种取整。
- **撤销快照不落盘**：撤销历史是条目行集的内存快照（AD-8）；任何路径不得把它写入文件。撤销/重做写工作副本会重新标脏；标脏语义见词表「标脏」——它是「保存之后写过工作副本」，不等于「与磁盘不同」。
- **等价类条目身份**：跨库「同一条目」按 `equivalence_key` 判定（ADR 0006 的读取侧机制），不做输入编码的字面比较（Spec `ceec0b1` 实现注意事项；词表「条目」「等价匹配」）。
- **每条路径显式 WindingFill**：8.3 的规则对逐部件路径同样生效——K5 的单行 `QPainterPath` 与合并累加器都必须显式设置（AGENTS.md 陷阱清单）。
