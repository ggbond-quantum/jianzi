---
id: trd-2026-12-08-component-editing
type: trd
work_item: K5
status: integrated
supersedes: null
owner: architect
created: 2026-12-08
---

# K5 change-TRD：模块与接缝设计（供 architecture-design 合并）

- Date: 2026-12-08
- Work item: K5
- Status: draft（模块/接缝 delta；架构 spine、全局 invariants、NFR、组件边界图归 `osp-architecture-design`）
- Revised: 2026-12-08 — AM 初审修订：O-1/O-2 合并裁定为确认时解析目标 + 文案随目标/可编辑状态刷新（可逆 UX 细节，待 UX/r-analyst 同步 PRD/Spec 验收）；O-3 不扩展缺轮廓规则，退化包围盒记为已知边界/后续 Bug 候选；I2 改为「remove 不得删到少于 1 行，空条目合法」；调用方义务限定「仅当前绑定条目的重命名才触发绑定」；append 取整钉死为项目既有约定并附证据。
- Revised: 2026-12-08 — 架构整合（基线 `ceec0b1`）：O-1/O-2 已由 PRD `961467f` 与 Spec `ceec0b1` 同步（含新增的第三条禁用原因「中栏没有显示减字，请先选中一个减字」），移除「待同步 / 未同步前以本节为准」的临时优先级表述；O-3 以 Spec「留给下一阶段」的既有 Bug 候选条目为准；O-5 的取整语义已由 Spec 写成逐位复算验收；ADR 0013 已落 `docs/adr/0013-entry-editor-identity.md`（proposed）；SAD 05/08/09/10、views/data-and-state、index 已并入本 delta。PRD/Spec/词表与代码零改动。
- Inputs: 最终 Spec `docs/spec/2026-12-08-component-editing.md`（`ceec0b1`，125 条验收、14 组，全部未勾选）；framing（D2–D9）；PRD F8 与流程 D（`961467f`）；词表 `docs/CONTEXT.md`（`916d8fd`）；SAD 05/08、`views/data-and-state.md`；ADR 0002/0003/0005/0009/0011；定向扫描 `E:/Projects/jianzi/.osp/context/scans/K5-targeted.md`（基线 `cdda4476`）；`AGENTS.md`。
- 证据基线：`src/`、`tests/`、`pyproject.toml` 自扫描基线 `cdda4476` 至 HEAD `ceec0b1` 零改动（`git diff --stat cdda4476..ceec0b1 -- src tests pyproject.toml` 实测为空，exit 0），扫描的 file:line 证据全部仍然有效；本文引用记 `[E-n]` 时指向该扫描，直接引用记 file:line。
- 未重做全仓扫描；`extract/emf.py`、`compile/cli.py`、`tools/` 等扫描已排除的区域仍不在范围内。

## 1. 受影响模块现状（SAD 05 view delta 的「现状」部分）

| 模块 | 角色 | 关键事实 |
|---|---|---|
| `core/library.py` | 全部库读写 | 读路径 `placements()` 按 Seq 排序但 `Placement` 不含 Seq（`library.py:72-80`，E-95/E-96）；写函数全部整条目粒度，无 node 级写函数（E-20）；`_insert_components` INSERT OR IGNORE（`library.py:186-195`，E-115）；`fit_component_placement`（`library.py:235-241`，E-127）；`find()` 等价匹配（`library.py:99-102`）；`rename_entry` 级联 node.InputText（`library.py:362-363`）；`delete_entry` 连带删 node（`library.py:370-379`） |
| `core/synthesis.py` | 合成 | `place_components` 不规整、不钳制，缺 StrokeID 抛 `KeyError`（`:36`）、包围盒退化抛 `ValueError`（`:40-41`）（E-84/E-86/E-87/E-112）；`normalize_contours` 逐部件处理、分组语义保持（`synthesis.py:200-210`，E-92） |
| `core/schema.py` | 唯一 schema | `node` 主键 `(InputText, Seq)`（`schema.py:22`，E-97）；`DistX/DistY/DistWidth/DistHeight` 无 CHECK 的 INTEGER（E-201） |
| `gui/custom_session.py` | 工作副本会话 | `library/saved_path/_dirty/_work_dir`（`custom_session.py:30-33`，E-38）；标脏单向布尔（E-42/E-50）；`open/create_blank/close` 生命周期（`:59-88`）；除 QMessageBox 枚举外无 Qt 依赖 |
| `gui/app.py` | 主窗口 | `_show_entry` 无条件赋值 `_current_text` 并整幅重画（`app.py:320`，E-74），无「换了条目」钩子；版本列表按各库 `find()` 归组、每库取第一个命中（`app.py:328-337`）；重命名/删除条目不重画中栏（`app.py:493-519`）；`__all__` 固定 11 个名字（`app.py:59-71`，E-13） |
| `gui/preview.py` | 中栏 | `to_painter_path` 单一合并路径 + WindingFill（`preview.py:50-60`，E-90/E-98）；`paintEvent` 只画一次（E-99）；`_render_current` 每次重读库、只捕获 `KeyError`（`preview.py:313-336`，E-69/E-223）；单对拖动状态、move 不分按键（E-146/E-147） |
| `gui/component_browser.py` | 部件浏览器 | 自开只读连接（`:113`，E-77）；写入走 `create_component_entry(self._custom.path, …)`（`:146`，E-24）；`load_style_library`/`load_custom_library`（`:99-115`） |
| `gui/history.py` | 浏览历史 | (编码, 来源库路径) 栈，与撤销无关（`history.py:1-5`，E-144） |
| `compile/builder.py` | 编译 | `ORDER BY InputText, Seq`（`builder.py:172-178`，E-136）；`_to_font_units` 线性映射、无钳制（E-94/E-221）；K5 不改 |

依赖方向（E-1–E-10）：`gui → core`、`compile → core`、`core` 内部只依赖 `schema/scripts/synthesis`、`core` 不依赖 `gui/compile`。K5 新增代码必须保持不变。

## 2. 设计决定（load-bearing 选择、推荐与 trade-offs）

供 AM 向客户展示；每条都过了删除测试（见 §5）。

**D1 — 新增 `core.editing.EntryEditor`：node 行身份与编辑逻辑进 core。**
推荐。备选是 GUI 侧模型 + 细粒度 core 写函数：行身份、Seq 记账、快照、几何规则会散布在 `app.py`/`preview.py`/浏览器三处，且无 GUI 就测不了。代价：core 多一个模块、新增写路径接口（SAD 05 的写函数清单在合并时补一行）。这是扫描 E-206/E-207 提请裁决的问题，AM 已裁定走 core 接口、GUI 不得直接 SQL。

**D2 — 行身份 = 编辑器分配的内存 `row_id`，不入库。**
推荐。`Placement` 加字段、`node` 表加列、条目元数据都被 Spec 排除（Spec:207、交接约束）；`row_id` 只存在于编辑器与撤销快照中，从 `Seq` 顺序分配、单调递增，跨 Seq 改写/几何相同/增删/撤销重做保持不变。快照撤销天然表达「恢复全部 node 行的完整状态」（Spec:193），选中按 `row_id` 映射，无需内容比对。

**D3 — 撤销 = 整条目行集快照，不是命令对象。**
推荐。Spec:152/193 要求撤销恢复「各行是否存在、Seq 和位置、大小」的完整状态；快照直接满足，命令对象要为四种操作各写正逆命令，接口更大、更易漏。行集是几十个小元组，内存可忽略。

**D4 — 编辑器由 `CustomSession` 持有，经 `entry_editor(shown_text)` 绑定。**
推荐。四种清栈事件里「关闭自定义库」就是 session 生命周期，「切换/重命名/删除」都归结为一次等价类比较；放进 session 后 MainWindow 不自行管理历史生命周期。备选（MainWindow 持有）要把 4+ 个清理点散在窗口代码里。

**D5 — 逐部件渲染复用 `place_components`/`normalize_contours`/`to_painter_path`，不加核心渲染函数。**
推荐。按行构造 `Placement`、逐行调用同一合成函数再合并，与编译同源；像素等价性由「逐部件处理 ⇒ 拼接等于合并」保证（E-92）。备选（给 `Placement` 加 Seq/row_id 或新增 `placements_with_rows`）动公共读接口与 4 处构造点 + 7 处相等断言（E-209–E-213），被 Spec 排除。

**D6 — 「加入当前减字」的浏览器实例是纯选择器 + 一个回调，不持有工作副本连接。**
推荐。候选清单作为数据传入、写入经回调落到 `EntryEditor.append`，新路径不产生第二个连接，悬空连接问题（E-76–E-80、U7）不再扩大；工具栏用法保持现状不动。确认目标按 AM 裁定（可逆 UX 细节）：点击确认时以主窗口中栏当时显示的自定义库条目为准，写入前回调再次解析校验；按钮文案随目标条目与可编辑状态刷新（已同步：PRD `961467f`、Spec `ceec0b1`，见 §3.4）。

## 3. 接口与约定 delta（SAD 08 view delta，供合并）

### 3.1 `core/editing.py`（新增，core 包内，无新依赖）

```python
@dataclass(frozen=True)
class NodeRow:
    row_id: int        # 编辑器分配的稳定身份（1..，单调），不是 DB 列
    seq: int           # 当前 Seq 值（存储主键的一半），层级命令会改写
    stroke_id: int
    dist_x: int; dist_y: int; dist_width: int; dist_height: int

class EntryEditor:
    """一个条目 node 行的编辑器：行身份、四种操作、撤销重做、写工作副本。

    绑定期间，该条目的 node 行只经本编辑器写入。
    """
    def __init__(self, library_path: Path, entry_text: str,
                 on_write: Callable[[], None]) -> None
    @property
    def entry_text(self) -> str      # 当前自定义库 InputText（可被 rebind 改写）
    @property
    def entry_key(self) -> str       # equivalence_key(entry_text)
    def rebind(self, entry_text: str) -> None   # 仅会话绑定层调用；不改 DB
    def rows(self) -> list[NodeRow]  # 当前状态副本，按 Seq 升序（名次 = 下标+1）
    def move(self, row_id: int, dist_x: int, dist_y: int) -> None
    def append(self, stroke_id: int, *,
               outline_source: JianziLibrary | None = None) -> NodeRow
    def remove(self, row_id: int) -> None
    def shift(self, row_id: int, offset: int) -> None          # +1 上移 / -1 下移
    def move_to_edge(self, row_id: int, *, to_front: bool) -> None
    def can_undo(self) -> bool
    def can_redo(self) -> bool
    def undo(self) -> None
    def redo(self) -> None
```

**构造**：按 `ORDER BY Seq` 读入该条目全部 node 行（只读连接），按序分配 `row_id = 1..n`；`jianzi` 行不存在时抛 `ValueError`。构造后内存行集是绑定期的真值。

**不变量**
- I1 `rows()` 恒按 Seq 升序；条目内 Seq 互不相同（主键保证，`schema.py:22`）。
- I2 `remove` 不得把已有条目删到少于 1 行：条目只剩 1 行时 `remove` 抛 `ValueError`（Spec:134 下限；GUI 同时置灰）。空条目是合法的历史输入（Spec:119），只能经 `append` 改动；对空条目调用 `remove` 时任何 `row_id` 都不存在，按未知 id 抛 `KeyError`，无特例。
- I3 `move` 只写 `DistX/DistY`，不改宽高；不钳制（Spec:144/197）。
- I4 `append` 的 Seq = 现有最大值 + 1，空条目为 1（Spec:115/122）。
- I5 `shift` 与相邻名次行互换 Seq（Spec:185-186）；越界（已在顶/底）抛 `ValueError`，`offset` 非 ±1 抛 `ValueError`。`move_to_edge` 取 max+1 / min−1，允许 0 与负数（Spec:187-192）。
- I6 编辑器不写 `jianzi` 表；不更新/删除 `component` 行；仅在轮廓缺失时按「已存在则跳过」插入（复用 `_insert_components`，E-115，ADR 0002 写入侧约束）。
- I7 绑定期间该条目 node 行的唯一写方是本编辑器（其余写方只写别的条目或 component 表：挑选/单构件入库、补齐、浏览器工具栏用法）。

**顺序（每个变更操作）**：校验 → 快照当前行集 → 单事务写工作副本 → 提交成功后更新内存行集 → 压撤销栈、清重做栈 → 调 `on_write`。DB 失败时内存与栈不变、异常上抛、不调 `on_write`。`undo/redo` 同样单事务整写行集（按当前 `entry_text` DELETE+INSERT），但只切换栈顶、不产生新步骤；分支失效按 Spec:302（撤销后新操作丢弃重做栈）。

**append 细节**（Spec:115/122/198 的几何与轮廓规则进 core，GUI 不计算摆放）：
1. 轮廓：`outline_source` 给定则从中读 `ComponentEntry`，缺失时回落到工作副本自身；两处都缺抛 `KeyError(stroke_id)`。经 `_insert_components` 写入，已存在则跳过（E-115）。
2. 几何：条目非空时 W/H 取现有行宽高的中位数（偶数个取中间两值平均，可为带 .5 的值），缩放系数 = min(W/OrgWidth, H/OrgHeight)，宽高 = OrgWidth/OrgHeight 各乘系数后**取最近整数**，在 350 字身框内居中。取整钉死为项目既有约定：宽高用 Python `round()`（0.5 舍入到偶数），居中用整除 `(GRID_SIZE - w) // 2`、`(GRID_SIZE - h) // 2`（余数归右/下）——与全仓唯一取整点 `fit_component_placement`（`library.py:239-241`）逐式相同。Spec `ceec0b1` 已把该验收改写为逐位复算的 `round()` 最近整数语义（含 .5 边界判据），与本节逐式一致，公式不变。空条目时直接调用 `fit_component_placement`（E-127，Spec:122），与上述公式同源。
3. 落库 + 快照 + 步骤 + `on_write`，返回新 `NodeRow`。撤销该步只删 node 行，已复制的轮廓保留（Spec:198）。

**错误模式**：未知 `row_id` → `KeyError(row_id)`；I2/I5 违例 → `ValueError`（中文消息，与库内风格一致）；轮廓不可得 → `KeyError(stroke_id)`；sqlite3 错误原样上抛。GUI 的置灰规则（Spec:69-86）是第一道防线，这些异常是接缝上的不变量兜底，不是 UI 文案来源。

**副作用**：每个成功变更恰好一次 `on_write`（含 undo/redo 的写入——Spec:201「写入工作副本的撤销和重做」重新标脏）；此外无输出、无信号。

### 3.2 `CustomSession` 绑定契约（编辑状态与撤销历史的唯一属主）

```python
def entry_editor(self, shown_text: str | None) -> EntryEditor | None
```

- `shown_text` 是中栏当前显示的输入编码（可以是该条目任一版本的写法）。
- 解析：`library.find(shown_text)` 取自定义库版本的当前 InputText（`app.py:328-330` 同源），`entry_key = equivalence_key(它)`。
- 已绑定编辑器且 `entry_key` 相同 → 必要时 `rebind(新 InputText)`，原样返回（历史保留：覆盖同条目版本切换与同等价类重命名）。
- `entry_key` 不同或无绑定 → 新建 `EntryEditor(library.path, InputText, on_write=自带)` 并替换旧绑定（旧编辑器连同历史丢弃：覆盖切换条目、重命名到另一等价类）。
- `find` 无命中 → 清空绑定，返回 None（覆盖删除当前条目；风格库-only 条目属于另一等价类，同样清空）。
- `shown_text is None` → 返回 None，**不**清空绑定（Spec:150「除四种情况外没有其他清空」；空白视图不是清栈事件）。
- `open/create_blank/close` 一律清空绑定（覆盖「关闭自定义库」）。`on_write` 即 `self._dirty = True`（与 `app.py:152-155` 汇合同一标志）。

**调用方义务**（MainWindow）：每次 `_show_entry` 后调用；**仅当被重命名的是当前绑定的自定义库版本**（被改名的树项文本 == `editor.entry_text`）时，在重命名成功后以 `result.normalized_text` 调用（同等价类 → rebind 保留历史，另一等价类 → 重置）；**非当前条目的重命名不得触发绑定**，当前编辑器、选中与撤销历史一律不变（同等价类撞类的数据形态边界见 O-4）。删除当前条目成功后调用（`find` 无命中 → 清空，规则已限定当前条目，保持）。`_pick` 的既有刷新路径（`app.py:426-438`）经 `_show_entry` 覆盖。撤销/重做/变更一律通过返回的编辑器；返回 None 时编辑命令不可用（只读状态判定沿用 `panel.current_item().is_custom`，E-34）。

### 3.3 渲染、命中与拖动（复用核心合成，禁止第二套规则）

- 自定义库版本：对每个 `NodeRow` 构造 `Placement(stroke_id, dist_x, dist_y, dist_width, dist_height)`，逐行调用 `place_components([p], components)`（与编译同一函数，`builder.py:223`）→ `normalize_contours` 逐行 → 每行一个 `QPainterPath`（**每条路径显式 `setFillRule(WindingFill)`**，AGENTS.md:35）→ 合并进一条显示路径（累加器同样 WindingFill）。逐行结果拼接与今天的合并绘制逐像素等价（E-92 逐部件处理）。
- 风格库版本：渲染路径完全不变（`to_painter_path` 合并 + 整幅 `KeyError` 提示，`preview.py:313-336`）。
- 缺轮廓行：`place_components` 的 `KeyError` 按行捕获 → 该行以摆放矩形虚线框占位（Spec:176），条目其余行照常；不再整条目降级（降级只保留在风格库版本）。
- 包围盒退化的 `ValueError`（`synthesis.py:40-41`）：**不在 K5 扩展缺轮廓规则**——不新增虚线框占位、不新增捕获或产品行为，异常按现状上抛中止本次渲染（与今天 `preview.py:330-336` 只捕 `KeyError` 的整体表现一致）。记为已知边界、后续 Bug 候选（见 §8 O-3）。
- 命中：`gui/preview.py` 新增纯函数（不进 core）：`hit_row(rows: list[NodeRow], grid_point) -> int | None` —— 点落在摆放矩形内即命中（矩形即绘制包围盒，E-84/E-85），多个命中取 Seq 最大（按 `rows()` 逆序取第一个）；孔洞与虚线框内算命中（Spec:54）。
- 拖动：按下 → 命中 + 选中 + 记起点（不写）；移动 → 仅预览偏移（被拖行路径平移，不调 core、不写）；松开 → 整数位移非零才 `editor.move(row_id, dx, dy)` 并重渲染，零位移不动（Spec:93）。实现须区分平移/拖动两组状态并按按键分流（现有单对状态 + move 不分按键，E-146/E-147；左键不平移的既有断言 `tests/test_gui.py:349-358` 保持）。
- 越界计数：纯函数按 `rows()` 统计摆放矩形超出 0–350 的行数（Spec:144），不做任何钳制。
- 坐标变换沿用现有实现（视口/缩放/平移，E-102–E-111），网格↔像素换算仍是分数比例。

### 3.4 部件浏览器两种用法

- 同一窗口类、构造参数区分模式；不引入模式接口/子类（变化在按钮可见性与确认回调，一个类足够）。
- 工具栏用法（加入自定义库）：行为与界面完全不变（Spec:259）。
- 加入当前减字用法：标题「添加部件」；隐藏「加载风格库…」「打开自定义库…」「加入自定义库」与编码输入框；单选网格；唯一按钮「加入当前减字「<减字名称>」」；确认 → `on_add_to_entry(stroke_id)` 回调 MainWindow → `EntryEditor.append(stroke_id, outline_source=第一个已加载风格库或 None)` → 状态栏提示、中栏刷新。Esc/关闭不写（Spec:110）。
- **确认目标（已同步：PRD `961467f` F8「加入当前减字」的目标与可用性；Spec `ceec0b1` 同组验收与「禁用原因文字」表）**：确认时以主窗口中栏**当时显示**的自定义库条目为目标；中栏目标条目或可编辑状态变化时刷新按钮文案与可用性。目标切换为另一可编辑条目时窗口保留、文案必须更新。按钮不可用有三种情形，各用「禁用原因文字」表中的准确文字：中栏显示风格库版本（「风格库版本只读，部件编辑只适用于自定义库版本」）；没有打开自定义库（「未打开自定义库，无法编辑部件」）；自定义库还开着但中栏没有显示减字（「中栏没有显示减字，请先选中一个减字」，PRD `961467f` 新增，与「未打开自定义库」分开）。
- **回调写入前再次解析校验**：`on_add_to_entry` 的实现先经 `entry_editor(中栏当前显示文本)` 重新解析目标并校验可编辑，通过才 `append`；校验失败不产生任何 node/轮廓写入、撤销步或标脏；不存在「写旧目标」的路径。
- 候选清单在打开窗口时作为数据传入：主窗口已加载风格库时用其一（各风格库 component 表逐行一致，ADR 0002，「该风格库」单复数无实质差别，O-7）；否则用自定义库 `component_list()`（`library.py:85-92`）。两处皆空时入口置灰（Spec:84）。
- 该模式下的浏览器实例**不持有**任何库连接、不直接调用 core 写函数；工具栏用法维持现状（自开连接 + `create_component_entry`，E-24/E-77），其悬空连接风险（U7）是既有行为，不在本次范围。

### 3.5 选中与状态栏

- 选中是 `row_id`（词表「选中」：界面状态，不写入）。归属中栏面板（`PreviewPanel`），随行集重算：id 存在 → 保持；不存在 → 清空（覆盖撤销新增/重做删除）；重现的行不自动选中（Spec:152）。
- 版本切换不动面板持有的 id；风格库版本不画选中线框、不显示层数，切回自定义库版本按 id 恢复（Spec:151）。
- 层数、名次、越界、缺轮廓、只读原因等状态栏段落全部从 `rows()`/`is_custom` 派生，不进 core。

### 3.6 边界（不许做的事）

- GUI 不出现任何 SQL（现状 grep 无匹配，E-138，保持）；node 写入只经 `EntryEditor`。
- 不改 `Placement` 公共形状、`place_components`/`normalize_contours`/`to_painter_path` 签名、`JianziLibrary` 读接口、schema、依赖；`app.py:59-71` 的 `__all__` 只增不改（新增预览辅助函数如需测试导入，加入 `__all__` 属接口新增，合并时随 SAD 05 一起记录）。
- 撤销历史不写文件；`component` 表的既有行不被编辑触碰（I6）。

## 4. 模块与接缝 map（SAD 05 view delta，供合并）

| 模块 | 新/旧 | 接口摘要 | 深度依据（删除测试） |
|---|---|---|---|
| `core.editing.EntryEditor` | 新 | §3.1 的 12 个成员 | 删除后行身份、Seq 记账、快照、几何规则、事务写会在 GUI 三处重现，且无 GUI 无法测试 |
| `core.editing.NodeRow` | 新 | 冻结数据类 | 行身份载体；无它则选中/撤销无法跨 Seq/撤销存活 |
| `CustomSession.entry_editor` | 扩 | 1 个方法 + 生命周期清空 | 删除后等价类比较/重绑定/清理散布在 MainWindow ≥4 处 |
| `gui/preview.py` 逐行合成与命中辅助 | 扩 | 模块级纯函数（hit_row、逐行路径合成、越界计数） | 删除后命中/拖动/渲染各自重推几何；复用 `place_components` 是规则不是包装 |
| `gui/component_browser.py` 加入当前减字模式 | 扩 | 模式参数 + `on_add_to_entry` 回调 | 删除后 MainWindow 要直操浏览器内部网格与来源选择 |
| `gui/app.py` 命令落点 | 扩 | 菜单/快捷键 → 编辑器调用 + 状态栏派生 | 既有命令层位置，无新接缝 |

**接缝与真实变化**：本设计只有两个真接缝——(1) GUI↔`core.editing`（变化：三种调用方——主窗口命令、浏览器加入模式、无 GUI 测试；且未来 M4 缩放/旋转落在同一接缝）；(2) 会话绑定（变化：四种清栈事件 + 版本切换 + 同类重命名，行为各异）。**被否决的假设接缝**（单 adapter，删除测试不通过）：撤销命令对象接口（只有 GUI 产生步骤）、渲染后端抽象（只有 QPainter）、选择存储接口（只有面板）、行身份策略（计数器即可）、浏览器模式子类化。

## 5. 测试表面（调用方与测试跨同一接缝）

**core.editing（无 GUI，临时库，沿用 `tests/test_library.py:38-74` 的 fixture 风格）**
- Seq 语义：shift 互换、move_to_edge 的 max+1/min−1（含负 Seq）、append 的 max+1 与空条目 = 1、删除后 Seq 不连续仍按序读出。
- 身份：重复 StrokeID/同值几何两行 id 不同；层级操作与 undo/redo 后 `row_id` 不变；undo 新增后该 id 消失、redo 后以同 id 重现。
- 撤销：连续 n 步、分支失效、undo/redo 后 DB 与 `rows()` 一致、undo/redo 写入触发 `on_write`、不产生新步骤。
- 几何：append 中位数/缩放/居中公式逐位复算（含乘积恰为 .5 的用例，锁定 Python `round()` 半偶舍入与 `// 2` 居中，`library.py:239-241` 同式）、空条目 `fit_component_placement` 等价性。
- 错误负例：未知 id（含对空条目 remove——无特例 KeyError）、remove 至 1 行、顶/底 shift、`offset` 非 ±1、轮廓两处皆缺（条目不变、无步骤、无 `on_write`）。
- 边界：全程 `jianzi` 表零写入（I6）；undo 新增后 component 行仍在；undo/redo 用重绑定后的新 InputText 写入（同类重命名场景）。

**会话绑定**
- 四种清栈事件各一条；同等价类重命名保留历史且 DB 键随新编码（Spec:310-311）；等价类验证用简体/繁体不同写法对（Spec:308 新验收）；版本切换返回同一编辑器对象（历史与选中保留）；`shown_text=None` 不清栈；`open/close/create_blank` 清栈；删除当前条目 → None。
- **非当前条目重命名**：不触发绑定路径；当前编辑器、选中与历史不变（对应 §3.2 调用方义务）。

**GUI（offscreen，`QT_QPA_PLATFORM=offscreen`，事件直调现有风格 `tests/test_gui.py:8,70-84,294-318`）**
- `hit_row`：矩形包含、孔洞/虚线框内命中、多命中取 Seq 最大、空白 None。
- 拖动：按下不写、移动不写、松开写 `DistX/DistY`、零位移三无（不写/不脏/无步）、被压件「置于顶层→拖动」两步撤销还原（Spec:243）。
- 选中：层级/撤销后 id 保持、撤销新增清空、重现不自动选、版本切换隐藏/恢复（按 id）。
- 状态栏：层数/共 N 层、越界计数、缺轮廓注记、禁用原因表（含「条目只有 1 个部件」优先，Spec:70）。
- 浏览器加入模式：单选、按钮文案、Esc/关闭不写、确认走回调且工作副本多一行、来源两种（有/无风格库）；目标切换后文案刷新且窗口保留；确认前回调再校验的负例——窗口开着切到风格库版本/关闭自定义库后点确认：无 node/轮廓写入、无撤销步、不标脏、状态栏为 Spec 既有只读原因文字。
- 回归：现有 44 个 GUI 测试全绿（Spec:347）；像素级「松开后逐像素一致」用 `grab()` 图像比对实现（见 §6）。

## 6. 留给实现运行验证的 Qt 事项（Spec【实现验证】+ 扫描未知项）

焦点在输入框时 Ctrl+Z/Ctrl+Y 只作用于文字；「添加部件」窗口打开期间主窗口快捷键被拦截；置灰命令悬停提示；状态栏定时恢复常驻行；Ctrl+Y 的平台绑定（U2）；拖动期间临时绘制与松开后重渲染的逐像素一致（U4，`grab()` 比对 + 分数缩放）；Windows 下会话重置与浏览器连接的临时目录清理（U7，既有路径）。

## 7. ADR 需求判断

已落：**「node 行身份与撤销快照放在 core.editing，内存身份不入库」**——不显然（身份契约反直觉：主键不是身份）、有真实取舍（新模块 + 新写路径接口 vs GUI 逻辑扩散）、难逆（调用方与测试都锚在 row_id 上，M4 会复用）。ADR 为 `docs/adr/0013-entry-editor-identity.md`（四段模板 + 客户摘要，status proposed，待客户接受）；决策日志与 ADR index 已同步（SAD 09）。其余决定（快照撤销、会话属主、逐行渲染、浏览器模式）随 SAD 05 的 AD 表与本 TRD 记录，不需要各自 ADR。

## 8. Open questions

**已裁定并同步（实现以 PRD/Spec 为准，本节只留出处）**
- **O-1/O-2（合并裁定，可逆 UX 细节）**：确认时以中栏当时显示的自定义库条目为目标；文案随目标/可编辑状态刷新；目标切到另一可编辑条目时窗口保留、文案更新；回调写入前再次解析校验，失败不产生 node/轮廓写入、撤销步或标脏。**已同步**：PRD `961467f` F8「加入当前减字」的目标与可用性 + 「禁用原因文字」表；Spec `ceec0b1` 同组验收（含窗口开着时目标变化的五条新验收）。
- **O-3**：退化包围盒不在 K5 扩展缺轮廓规则——无虚线框占位、无新产品行为，异常按现状上抛；Spec `ceec0b1`「留给下一阶段」已把它列为 K5 之外的既有 Bug 候选（§3.3），已移出 Qt 验证清单。
- **O-5**：取整已钉死——宽高 Python `round()`（半偶舍入）、居中 `(GRID_SIZE - w) // 2`，与全仓唯一取整点 `fit_component_placement`（`library.py:239-241`）逐式相同；Spec `ceec0b1` 已把它写成逐位复算验收（含 .5 边界判据），公式不变。

**仍然开放**
- O-4 同等价类两个自定义条目（重命名他条目进入同类）：`find()[0]` 取舍不定；属 U3 数据形态未知项，现阶段不设计；非当前条目重命名不触发绑定（§3.2），此边界不影响本设计。
- O-6 像素一致的自动化手段（`grab()` 比对）归实现验证。
- O-7 多库加载时「该风格库」取第一个已加载库——各风格库 component 表逐行一致（ADR 0002），无实质差别。

**分级信号**：无。无 schema/依赖/公共 API 扩张，范围维持 T-medium（Spec `size_history` 不变）。
