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
- Status: integrated（与 front-matter 一致：§1–§8 已并入 SAD 05/08/09，见 `94c3271`；§9 为 2026-12-14 T-large 扩展 delta，已随 SAD 同日修订并入。架构 spine、全局 invariants、NFR、组件边界图归 `osp-architecture-design`）
- Revised: 2026-12-08 — AM 初审修订：O-1/O-2 合并裁定为确认时解析目标 + 文案随目标/可编辑状态刷新（可逆 UX 细节，待 UX/r-analyst 同步 PRD/Spec 验收）；O-3 不扩展缺轮廓规则，退化包围盒记为已知边界/后续 Bug 候选；I2 改为「remove 不得删到少于 1 行，空条目合法」；调用方义务限定「仅当前绑定条目的重命名才触发绑定」；append 取整钉死为项目既有约定并附证据。
- Revised: 2026-12-08 — 架构整合（基线 `ceec0b1`）：O-1/O-2 已由 PRD `961467f` 与 Spec `ceec0b1` 同步（含新增的第三条禁用原因「中栏没有显示减字，请先选中一个减字」），移除「待同步 / 未同步前以本节为准」的临时优先级表述；O-3 以 Spec「留给下一阶段」的既有 Bug 候选条目为准；O-5 的取整语义已由 Spec 写成逐位复算验收；ADR 0013 已落 `docs/adr/0013-entry-editor-identity.md`（proposed）；SAD 05/08/09/10、views/data-and-state、index 已并入本 delta。PRD/Spec/词表与代码零改动。
- Revised: 2026-12-14 — ADR 0013 接受收尾：客户集成验收确认 accepted（Orca item 23，event e360）；§7 与 §9.7 的状态注记同步，ADR 0001–0015 全部 accepted。
- Revised: 2026-12-14 — propagation 后文档评审修正（DR2-1/2/4/5/6，architect 部分）：§10.6/§10.9 的 file:line 校正（`app.py:917/:939-944/:1205-1222`、`_show_entry` `app.py:358-413`、`_map_selection` `preview.py:1012-1055`）；`set_editor` 表述改为「保留兼容转发，主窗口用 `set_editors`」；R2-1..R2-5 修复完成并复核，基数统一 347 passed / 6 failed / 8 errors；SAD 01–04/07–12 同步（见 SAD index 修订史）。
- Revised: 2026-12-14 — propagation（route 阶段 12）：批 1–8 全部实施完成（全部未提交，HEAD 仍 `94c3271`）；临时库实现评审第 1 轮 fail（TR-1..TR-12）→ 修复（+20 测试，全量 342 passed / 6+8 环境红）→ 第 2 轮 **pass with findings**（R2-1..R2-5 修订批在 Engineer 手中进行中）。§9.6/§10.6 记入实施状态；§10.9 新增 as-built 偏差记录（`set_editors`/`set_editor_provider`/`_bound_editor` 接缝形态、`pick_entry` 写侧双兼容等）；SAD 05（AD-10 写侧补充）、index、views/data-and-state 同步；docs index 重建。ADR 0014/0015 均 accepted，无新决定、无 ADR 改写。
- Revised: 2026-12-14 — D11 扩展 delta（§10）：客户在 Orca item 18 确认风格库版本经独立临时库编辑（模型终局）。新增 ADR 0015（会话级临时库 + 首次编辑单接缝 + 挑选唯一出口；提出时 proposed，2026-12-14 客户目标决定后 accepted）；`VersionItem.is_temp`/`TempSession`/`copy_entry` 接口 delta、I10/IT-1/IT-2/IT-3 不变量、AD-12/AD-13、批 6–8 计划；O-11（对照视图只以临时版本判定）与 O-12（撤销历史按条目×存储独立）已裁定并随 PM 修订的 Spec 定稿，O-13 为可逆 UX；旧「风格库版本只读」表述按 Spec「风格库版本编辑：临时库」节退役。同日按 doc-review T-1..T-7 修正：撤销/重做不触发首次编辑提示、跨存储选中行序映射、冲突测试清单补全（5 个暂停测试实位 + :709/:725 + transforms:83-87）、Spec 行号对齐修订版、RR-3 排入批 7、卸载风格库的临时编辑可达性记录。
- Revised: 2026-12-14 — T-large 扩展 delta（§9）：客户在 D9 轮次确认缩放、旋转与全变换撤销/重做（Spec 2026-12-14 定稿，153 条验收）。新增 ADR 0014（`node.Rotation` 可选列 + 旋转在 `core.synthesis` 单点应用；提出时 proposed，2026-12-14 客户目标决定后 accepted）；§3.6「不改 schema」边界被 D9-T3 授权推翻（仅限该列）；§8 的「无 schema 扩张、维持 T-medium」分级信号作废。同时按工作区实测修正基线认知：`app.py` 编辑接线与 `PreviewPanel` 集成缺失，`tests/test_preview_editing.py` 20 条全红，详见 §9.1 与 Spec `## Behavior baseline`。
- Inputs: 最终 Spec `docs/spec/2026-12-08-component-editing.md`（`ceec0b1` 时点为 125 条验收、14 组，全部未勾选；已由 2026-12-14 修订扩展为 153 条验收，D9 缩放/旋转/全变换撤销，见 §9；D11 临时库扩展后为 170 条，T-2 选中映射补充 4 条后共 174 条（2026-12-14 验收全部勾选），见 §10）；framing（D2–D9）；PRD F8 与流程 D（`961467f`）；词表 `docs/CONTEXT.md`（`916d8fd`）；SAD 05/08、`views/data-and-state.md`；ADR 0002/0003/0005/0009/0011；定向扫描 `E:/Projects/jianzi/.osp/context/scans/K5-targeted.md`（基线 `cdda4476`）；`AGENTS.md`。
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

已落：**「node 行身份与撤销快照放在 core.editing，内存身份不入库」**——不显然（身份契约反直觉：主键不是身份）、有真实取舍（新模块 + 新写路径接口 vs GUI 逻辑扩散）、难逆（调用方与测试都锚在 row_id 上，M4 会复用）。ADR 为 `docs/adr/0013-entry-editor-identity.md`（四段模板 + 客户摘要；提出时 proposed，2026-12-14 客户集成验收确认 accepted，Orca item 23 event e360）；决策日志与 ADR index 已同步（SAD 09）。其余决定（快照撤销、会话属主、逐行渲染、浏览器模式）随 SAD 05 的 AD 表与本 TRD 记录，不需要各自 ADR。

## 8. Open questions

**已裁定并同步（实现以 PRD/Spec 为准，本节只留出处）**
- **O-1/O-2（合并裁定，可逆 UX 细节）**：确认时以中栏当时显示的自定义库条目为目标；文案随目标/可编辑状态刷新；目标切到另一可编辑条目时窗口保留、文案更新；回调写入前再次解析校验，失败不产生 node/轮廓写入、撤销步或标脏。**已同步**：PRD `961467f` F8「加入当前减字」的目标与可用性 + 「禁用原因文字」表；Spec `ceec0b1` 同组验收（含窗口开着时目标变化的五条新验收）。
- **O-3**：退化包围盒不在 K5 扩展缺轮廓规则——无虚线框占位、无新产品行为，异常按现状上抛；Spec `ceec0b1`「留给下一阶段」已把它列为 K5 之外的既有 Bug 候选（§3.3），已移出 Qt 验证清单。
- **O-5**：取整已钉死——宽高 Python `round()`（半偶舍入）、居中 `(GRID_SIZE - w) // 2`，与全仓唯一取整点 `fit_component_placement`（`library.py:239-241`）逐式相同；Spec `ceec0b1` 已把它写成逐位复算验收（含 .5 边界判据），公式不变。

**仍然开放**
- O-4 同等价类两个自定义条目（重命名他条目进入同类）：`find()[0]` 取舍不定；属 U3 数据形态未知项，现阶段不设计；非当前条目重命名不触发绑定（§3.2），此边界不影响本设计。
- O-6 像素一致的自动化手段（`grab()` 比对）归实现验证。
- O-7 多库加载时「该风格库」取第一个已加载库——各风格库 component 表逐行一致（ADR 0002），无实质差别。

**分级信号**：~~无。无 schema/依赖/公共 API 扩张，范围维持 T-medium~~（已被 2026-12-14 的 D9 扩展作废：`node.Rotation` 列经客户确认，AM 复核升级为 T-large feature-refactor，见 §9 与 Spec `size_history`）。

## 9. T-large 扩展 delta（2026-12-14）：缩放、旋转与全变换撤销/重做

- Inputs：Spec 2026-12-14 定稿（153 条验收，「缩放」「旋转」「数据边界」「范围扩展决定（D9）」诸节）；客户决定 D9-T1..T4（Orca item 9，均取建议值 A，终局）；ADR 0014（accepted）；工作区实测基线（worktree HEAD `94c3271`，分支 `feat/K5-component-editing`，含未提交/未跟踪文件；stash@{0}/stash@{1} 保留不动）。
- 目标决定：客户于 **2026-12-14** 接受目标（Orca item 10，event e240「接受目标」）；ADR 0014 同日由 proposed 转 accepted，设计门关闭。本节的设计即实施批次的合同。
- 本节决定编号从 §2 续接（D7、D8、D10…）；**不使用 D9 编号**，避免与客户决定轮次「D9」混淆。
- 本节与 §1–§8 冲突时以本节为准；§1–§8 的其余内容（行身份、快照撤销、会话绑定、浏览器双用法）全部继续有效。

### 9.1 实际基线（与本 TRD 原假设的差异）

原 §3.3/§4 假设的 GUI 集成**未落地**，实测（2026-12-14，`QT_QPA_PLATFORM=offscreen`，`uv run pytest`）：

| 层 | 状态 | 证据 |
|---|---|---|
| `core/editing.py`（未跟踪） | 绿：31 条 `tests/test_editing.py` 通过 | move/append/remove/shift/move_to_edge/undo/redo、快照、append 几何 |
| 会话绑定（staged） | 绿：14 条 `tests/test_session_binding.py` 通过 | `custom_session.py:96-116` |
| `gui/preview.py` 纯函数（staged） | 存在但**无调用方**：`hit_row`/`out_of_bounds_count`/`RowShape`（`preview.py:44-77`） | `_render_current` 仍走 `library.placements` + 合并路径（`preview.py:366-369`），未逐行渲染 |
| `PreviewPanel` 编辑集成 | **缺失**：无 `set_editor/select_row/selected_row/refresh_rows/delete_requested` | `tests/test_preview_editing.py` 20 条全部 `AttributeError: 'PreviewPanel' object has no attribute 'set_editor'` |
| `app.py` 编辑接线 | **缺失**：无编辑菜单、无拖动/快捷键/状态栏接线、无 `EntryEditor` 引用 | `app.py` 全文实测（647 行）；`git show 94c3271:src/jianzipu/gui/app.py` 同；两个 stash 与可见 Orca checkpoint `16b1398` 均无 |
| `tests/test_main_window_editing.py` | **缺失**（`test_preview_editing.py:4` 的 docstring 引用它） | tests/ 目录实测无此文件 |
| 既有回归面 | 绿：`test_gui` 44、`test_library`+`test_compile`+`test_compile_cli` 56、`test_synthesis` 纯逻辑 7 | 共 107 + 上述 45 = 152 绿 |
| 浏览器「加入当前减字」模式 | **缺失**：`confirm_add_to_entry`/「加入当前减字」0 匹配 | worktree、E master `b252917`、`stash@{0}`、`stash@{1}`、`stash@{0}^3`、checkpoint `16b1398` 均无；`component_browser.py` 无未提交改动（doc-review 核对）。原 §3.4 的设计待建，归批 5（§9.6） |
| 数据依赖测试 | worktree 内红（环境性）：`.raw/`、`styles/` 被 gitignore、worktree 无数据 | 同 4 文件命令（emf/extract/extract_cli/source）在 `E:/Projects/jianzi`（master `b252917`）实测 12 passed；加 `test_synthesis.py` 的 5 文件组 21 passed |

结论：K6 记录中的 GUI 集成（含 `app.py:449-513`）在任何 ref 中都不存在，须按「待建」处理，不得假设接线已存在。完整命令与逐项结果见 Spec `## Behavior baseline`。

### 9.2 设计决定（续 §2）

**D7 — `Placement` 加默认字段 `rotation: float = 0`，不另设旋转版接口。**
推荐。3 处生产构造点（`library.py:74,241`、`builder.py:177`）与全部测试相等断言（`test_library.py:100-101,180-181,237-238,322-323,354-355,542,560`、`test_synthesis.py:22,32,51`、`test_gui.py:218,231,245,262`）零改动即兼容（两侧同为默认 0）。原 §3.6「不改 `Placement` 公共形状」按「不破坏」重新解读：带默认值的字段新增是兼容扩展，Spec「留给下一阶段」明确授权架构阶段裁决。备选（`placements_with_rotation()` 第二读接口）被拒：读路径分叉，违反单点原则。

**D8 — 旋转在 `place_components` 单点应用，0° 短路。**
推荐。变换顺序：bbox-fit 缩放平移到 `(x, y, w, h)` → 绕矩形中心 `(x + w/2, y + h/2)` 旋转 `rotation` 度（网格坐标 Y 向下，正角 = 屏幕顺时针；编译端 `_to_font_units` 的 Y 翻转发生在旋转之后，视觉方向自动一致）。`rotation == 0` 走原变换路径，输出逐位不变——这是「现有编译/预览回归零差异」的保证机制。预览 = 编译（AD-5）由共用同一函数自动成立。备选（GUI 用 `QPainter.rotate`、编译另算）被拒：双实现必漂移，客户目标（保存后编译一致，Spec「数据与兼容」）直接排除。

**D10 — 工作副本 schema 升级归 `CustomSession`，读取端永久双兼容。**
推荐。升级点唯一：`open()/create_blank()` 复制出工作副本后，幂等执行 `PRAGMA table_info(node)` 探测 + `ALTER TABLE node ADD COLUMN Rotation INTEGER NOT NULL DEFAULT 0`。读取端（`placements()`、`EntryEditor` 构造、`build_font`）共享同一个列探测辅助（放 `core.library`，单实现），无列按 0 读——风格库/`.raw` 永不升级、永不改写（AD-3），无列分支不是过渡代码，是永久合同。`save/save_as` 走 `sqlite3.backup`（`library.py:382-395`），列随整文件自然到盘，无需保存路径改动。

**D11 — 缩放与旋转的几何规则进 `core.editing`：新增 `EntryEditor.scale()` 与 `EntryEditor.rotate()`。**
推荐，延续 D1（几何进 core，GUI 不计算摆放）。
- `rotate(row_id, degrees)`：`degrees % 360` 归一化到 0–359 后写入；其余字段不动（Spec「数据边界」）。
- `scale(row_id, new_width, new_height, anchor)`：GUI 手势只产出「目标宽/高」（浮点）与被拖角标识；core 负责：宽/高 `round()`（半偶舍入）且 `max(1, …)`；在当前旋转角下解出新的 `DistX/DistY`，使锚点（被拖角的对角）的**屏幕位置**不动——锚点屏幕位置 `A = c + R(θ)·(±w/2, ±h/2)`，新中心 `c' = A − R(θ)·(±w'/2, ±h'/2)`，`x' = round(c'x − w'/2)`、`y' = round(c'y − h'/2)`；被拖角因取整与光标偏差 ≤ 1 单位（Spec「缩放」）。等比/自由拉伸的比例计算留在 GUI 手势层（视图操作），取整与锚点修正必须在 core（可测、单一舍入点，与 O-5 钉死的约定同源）。
- 两个方法与 `move` 同序：校验 → 快照 → 单事务整写 → 内存 → 压栈清重做 → `on_write`。一次完成的手势恰好调用一次 = 一步撤销（Spec「撤销与重做」）；无变化（目标宽高/角度与当前相同）时 GUI 不调用，三无（不写/不脏/无步）。
- 备选（GUI 算好四个 Dist* 再调 `move` 式通用写）被拒：舍入与锚点规则会落进 GUI，违反 AD-6 的「GUI 零几何」方向，且无法无 GUI 测试。

**D12 — 手柄、命中与手势状态机归 `gui/preview.py`，不进 core。**
推荐。与 `hit_row` 同侧（视图几何，无 DB、无舍入合同）：
- 命中：点击先按手柄（设备坐标、恒定屏幕尺寸，与 zoom 无关，Spec「变换手柄」）→ 再按部件：有旋转角的行把点击按 −θ 绕中心反变换到局部坐标后判轴对齐矩形（Spec「选择」；`hit_row` 扩展 `rotation` 感知），多命中取 Seq 最大不变。
- 旋转后的选择框、四角缩放手柄、上边中点外侧旋转手柄都画在旋转框上（随 θ 一起转）；只读状态（风格库版本/未打开自定义库/未选中）不画任何手柄。
- 手势状态机：`IDLE → MOVE | SCALE | ROTATE`，按下即定模式（手柄优先于拖动，Spec「选择」）；拖动期间只更新预览不落库；Esc 取消恢复原状、三无；松开时换算目标值并调用 `EntryEditor` 一次。中键平移与左键手势两组状态分流（原 §3.3 要求，红测试 `test_middle_drag_still_pans_with_rows` 钉住）。
- 状态栏反馈：缩放「宽 × 高」、旋转「旋转 n°」经面板信号上报 MainWindow（派生值不进 core，原 §3.5 不变）。

**D13 — 越界与包围盒：新增 `core.synthesis.rotated_aabb()` 纯函数，单点实现。**
推荐。`out_of_bounds_count`（`preview.py:59-68`）与手柄/选择框绘制都需要旋转矩形的轴对齐包围盒；放 core.synthesis 与 `place_components` 同侧（同一旋转数学，避免 GUI 重推公式，AD-1）。`rotated_aabb(x, y, w, h, rotation) -> (x0, y0, x1, y1)`：四角 `c + R(θ)·(±w/2, ±h/2)` 取 min/max。0° 时退化为原矩形。

### 9.3 接口 delta（SAD 05/08 view delta，供合并）

```python
# core/schema.py — SCHEMA 的 node 表追加（ADR 0014）
#   Rotation INTEGER NOT NULL DEFAULT 0

# core/synthesis.py
@dataclass(frozen=True)
class Placement:
    stroke_id: int; x: float; y: float; w: float; h: float
    rotation: float = 0          # 度，屏幕顺时针，0–359；默认 0 = 兼容扩展

def place_components(...)        # 签名不变；内部：缩放平移 → 绕矩形中心旋转（0° 短路）
def rotated_aabb(x, y, w, h, rotation) -> tuple[float, float, float, float]  # 新

# core/library.py
def has_rotation_column(conn) -> bool            # 新：PRAGMA 探测，读取端共享
def ensure_rotation_column(path) -> None         # 新：幂等 ALTER；仅 CustomSession 调用
# placements()：SELECT 追加 Rotation（无列按 0）；返回类型不变

# core/editing.py
@dataclass(frozen=True)
class NodeRow:
    ...                          # 既有 7 字段不变
    rotation: int = 0            # 新，默认 0 = 兼容扩展
class EntryEditor:
    def scale(self, row_id: int, new_width: float, new_height: float,
              *, anchor: tuple[int, int]) -> None   # 新；anchor = 被拖角标识（对角为锚）
    def rotate(self, row_id: int, degrees: int) -> None  # 新；% 360 归一化
    # 构造与 _write_rows：SELECT/INSERT 追加 Rotation（要求工作副本已升级，I8）

# compile/builder.py — node SELECT 追加 Rotation（经 has_rotation_column，无列按 0）

# gui/custom_session.py — open()/create_blank() 末尾 ensure_rotation_column(工作副本)

# gui/preview.py（形状已被 20 条红测试钉住）
class PreviewPanel:
    def set_editor(self, editor: EntryEditor | None) -> None
    def refresh_rows(self) -> None
    def select_row(self, row_id: int | None) -> None
    def selected_row(self) -> int | None
    delete_requested = Signal()          # Delete 键只发请求，删除决策在主窗口
    # 后续 T-large 追加：scale/rotate 手势反馈信号（状态栏「宽 × 高」「旋转 n°」）
class JianziPreview:
    # _shapes: list[RowShape] | None（逐行渲染 + 缺轮廓虚线框 + 选中框 + 手柄）
    # _selected_row: int | None

# gui/app.py — 编辑命令接线（右键菜单次序、Ctrl+Z/Y、Delete、Tab 焦点链、
#   Shift+F10、添加部件模式、状态栏段落、只读置灰与禁用原因）

# gui/component_browser.py — 「加入当前减字」模式参数 + on_add_to_entry 回调
#   （原 §3.4 合同不变；当前缺失，与 app.py 接线同归批 5 重建）
```

不变量增量（随 SAD 05 合并）：
- **I8** `EntryEditor` 的写路径要求目标库已有 `Rotation` 列；`CustomSession` 是唯一升级者，升级只作用于工作副本。直接对未升级库构造编辑器属接缝违例（测试负例钉住）。
- **I9** `Rotation` 取值恒为 0–359 的整数：`rotate()` 归一化，`scale()/move()/shift()/move_to_edge()/append()` 不改写它（append 写 0）。
- **AD-10**（SAD 05）：读取端永久双兼容（有列/无列），风格库与 `.raw` 永不升级、永不改写。
- **AD-11**（SAD 05）：旋转只在 `place_components` 应用一次；GUI 不实现第二套旋转变换（AD-1/AD-5 的旋转特化）。

### 9.4 边界（修订 §3.6）

- 「不改 schema」被 D9-T3 授权推翻：唯一允许的变化是 `node.Rotation` 列；`jianzi`/`component` 表、主键、索引不动。
- `Placement`/`NodeRow` 以默认字段做兼容扩展；`place_components`/`normalize_contours`/`to_painter_path`/`JianziLibrary` 既有方法签名不变；`EntryEditor` 只增方法。无新依赖（旋转数学用标准库 `math`）。
- `.raw/` 与 `styles/`：不写入、不升级、不迁移（AD-3 + AD-10）。
- GUI 零 SQL 不变（AD-6）；`ensure_rotation_column` 在 session 层经 core 函数执行，不在 GUI 内联 SQL。

### 9.5 测试表面增量（补 §5）

- **表征（先钉现状）**：现有 152 条绿测试即回归面；另补「0° 短路」断言——`place_components` 对 rotation=0 与不传 rotation 的输出逐位相同（D8 的回归机制）。
- **core**：`rotated_aabb` 数学（0/90/45/任意角、负角、≥360）；`rotate` 归一化（359/360/361/−15）与 I9（其余方法不触碰 rotation）；`scale` 锚点复算（四角各一、有旋转角时锚点屏幕位置不动、半偶舍入、min 1、被拖角偏差 ≤1）；旧库兼容（无列读 0、`ensure_rotation_column` 幂等、保存后有列且各行 0、风格库文件哈希不变）；`EntryEditor` 对未升级库写入的负例（I8）。
- **compile**：含旋转条目的字形与 `core.synthesis` 合成一致（轮廓数相同、包围盒差 ≤1 字体单位，Spec「数据与兼容」）；无旋转库编译输出与基线逐位一致。
- **GUI**：`test_preview_editing.py` 20 条恢复绿（行为恢复批的门）；手柄命中优先、旋转框绘制、Esc 取消三无、手势反馈信号；`test_main_window_editing.py` 重建（接线批的门，覆盖 Spec「可编辑的状态」「右键菜单」「键盘与焦点」「状态栏」组）。
- 数据依赖测试需要 `.raw/`、`styles/`：在 worktree 跑红是环境性的，验证命令与环境见 Spec `## Behavior baseline`。

### 9.6 批次裁定

**不需要独立的结构批。**论证（完整版见 Spec `## Refactor brief`）：T-large 扩展全部落在既有接缝上——行身份/快照撤销（ADR 0013）、会话绑定、`gui → core.editing` 调用面——以兼容扩展（默认字段、新方法、新纯函数）承载，没有任何现存结构需要先行重排；唯一的「结构」缺口是 GUI 集成缺失，那是**行为批欠账**（红测试是验收测试而非表征测试），按 feature-refactor 路线归行为批恢复，不是结构重构。实施顺序：
1. **行为恢复批**：`PreviewPanel`/`JianziPreview` 集成（逐行渲染、选择、拖动、键盘），门 = `test_preview_editing.py` 20 绿 + 既有 152 绿不破。
2. **数据与几何批**：schema/读取端双兼容/`Placement.rotation`/`place_components` 旋转/`rotated_aabb`/`ensure_rotation_column`，门 = core+compile 新测试绿 + 0° 回归逐位一致。
3. **变换行为批**：`EntryEditor.scale/rotate` + NodeRow.rotation + 撤销快照含旋转角，门 = core 测试绿。
4. **GUI 变换批**：手柄、手势状态机、旋转命中、状态栏反馈，门 = 面板级新测试绿。
5. **接线批**：`app.py` 编辑命令 + `component_browser.py`「加入当前减字」模式（原 §3.4，当前缺失）+ `test_main_window_editing.py` 重建，门 = Spec 验收组逐条 + §5/§9.5 浏览器加入模式测试组。

每批之后全量套件必须回到「除环境性数据测试外全绿」；批 1 完成前基线为红，**红基线只阻塞批 2–5，不阻塞批 1 自身**（批 1 就是恢复批，其门是红测试转绿）。

**实施状态（propagation 2026-12-14）**：批 1–5 全部完成，After 链 152→172→186→196→209→220 已逐批记录于 Spec `## Behavior baseline`；两轮代码评审后（CR-1..CR-9、RR-1..RR-4 修复）随 D11 批次继续推进，当前基数见 §10.6。

### 9.7 ADR 需求判断

已落：**「node 新增可选 Rotation 列；旋转在 core.synthesis 单点应用」**——不显然（共享 schema 的第一次扩张；读取端永久双兼容是反直觉的长期合同）、有真实取舍（派生部件/元数据表/GUI 侧旋转均被否决）、难逆（落盘后客户数据带列，单向门）。ADR 为 `docs/adr/0014-node-rotation-column.md`（accepted：客户于 2026-12-14 接受目标，Orca item 10 event e240）。**propagate 待确认项（PM 裁定 2026-12-14，已了结）**：ADR 0013 当时不随 0014 的目标决定自动接受，保持 proposed，由 PM 在下一个客户检查点或 integrated acceptance 提交——**客户已于 2026-12-14 在集成验收确认 accepted（Orca item 23，event e360）**；依赖它的 AD-6..AD-8 自此无 proposed 依赖注记。缩放锚点数学、手柄布局、手势状态机是可逆模块细节，随本节与 SAD 05 记录，不需独立 ADR。

### 9.8 Open questions（增补 §8）

- O-8 旋转/越界字形在 Word 中的裁切与行距表现：Spec「留给下一阶段」既有候选，人工验收项（Spec「全链路验收」最后一条），不阻塞设计。
- O-9 极端 zoom 下手柄命中容差与锚点漂移的感受：实现验证项（`grab()` 比对与设备坐标容差在批 4 钉住）。
- O-10 等比缩放取整后宽高比微调：Spec 已预判为可接受并要求写入测试（批 3），非开放决定。
- O-4（同等价类两个自定义条目）维持开放，与本扩展无交互（绑定规则未变）。

**分级信号**：schema 扩张已获客户授权（D9-T3），AM 已复核升级 T-large（Spec `size_history` 2026-12-14）；无新依赖、无公共 API 破坏。

## 10. D11 扩展 delta（2026-12-14）：风格库版本经临时库编辑

- Inputs：Spec「风格库版本编辑：临时库（2026-12-14 客户确认）」节（客户决定 D11，Orca item 18，模型终局不重开）+ 修订后的「可编辑的状态」「变换手柄」「新增部件」「撤销与重做」「缺轮廓」「全链路验收」诸节（临时库验收 16 条，Spec:544-559）；PRD Q5/F8/流程 D 与 `docs/CONTEXT.md` 已由 PM 同步；ADR 0015（accepted）；批 1–5 已实施的代码（worktree HEAD `94c3271` + 未提交改动；全量 `uv run pytest -q`（offscreen）= **282 passed / 6 failed / 8 errors**，2026-12-14 本设计阶段实测，较第 2 轮评审的 248 绿有新增；6+8 红项全部为 `.raw`/`styles` 缺失的环境红，逐项与基线相同）。
- 目标决定：客户于 **2026-12-14** 接受目标（Orca item 19，event e330「接受目标」）；ADR 0015 同日由 proposed 转 accepted。本节的设计即批 6–8 的实施合同。
- **编号约定**：本节设计决定用 `TD-n` 前缀。原 §9.2 的 D 序号与客户决定轮次名冲突（§9.2 D11「缩放几何进 core」≠ 客户轮次 D11「临时库」），既有代码注释/测试中的「D11」均指 §9.2 决定，不改写；「客户 D11」「D11 轮次」一律指 item 18 的范围决定。
- 本节与 §1–§9 冲突时以本节为准；行身份/快照撤销（ADR 0013）、`Rotation` 数据契约（ADR 0014）、会话绑定模式、同源合成（AD-1/AD-5/AD-11）全部继续有效并被复用。

### 10.1 现状接缝（file:line，2026-12-14 实测）

| 接缝 | 现状 | 对 D11 的意义 |
|---|---|---|
| `EntryEditor` 目标 | 任意带 `Rotation` 列的 SQLite 路径；构造只读读入（`core/editing.py:59-82`），写路径校验列存在（`editing.py:250-253`） | 临时库是真实 SQLite 即零改动复用 |
| `pick_entry(custom, source, …)` | source 为任意同 schema 库路径；简体转换、冲突返回、轮廓 INSERT OR IGNORE（`core/library.py:282-337`、`:186-195`） | 临时→自定义的挑选路径已存在，temp 作 source 即可 |
| 编辑器绑定 | `CustomSession.entry_editor`：等价类比较、rebind、四种清栈（`gui/custom_session.py:103-123`） | `TempSession.entry_editor` 沿用同一模式（数据落库后切条目即释放，回来重建=历史清空，恰为 Spec:550 语义） |
| 版本模型 | `VersionItem(entry, library, is_custom)` 二值（`gui/preview.py:745-751`）；可编辑 = `editor 非 None 且 is_custom`（`preview.py:875-877`、`app.py:585-589`） | 加 `is_temp` 默认字段；可编辑性改为三态判定（custom/temp/armed-style） |
| 版本解析 | `_show_entry`：custom 先、styles 后，current=点击来源（`app.py:325-362`） | 插入 temp 版本并改默认视图规则（temp 存在→默认 temp） |
| 手势提交 | 面板 `_on_move/scale/rotate_committed` 直调 `self._editor`（`preview.py:883-903`） | 提交点改为经编辑器解析回调（TD-5 首次编辑接缝） |
| 菜单命令 | `_layer_command/_delete_selected/_undo/_redo/_add_to_current_entry` 经 `_editor()`/`_read_only_reason()`（`app.py:585-676,734-756`） | 同一解析点；`_read_only_reason` 前两条退役（Spec:331） |
| 风格库版本渲染 | 合并路径 + 整幅 KeyError 降级（`preview.py:951-959`） | armed 风格版本改逐行渲染（瞬态行）；缺轮廓整幅降级保留（Spec:533） |
| 挑选按钮 | 风格库版本底部编码/标题 + 挑选（`preview.py:963-974`）→ `_pick`（`app.py:541-581`） | 临时版本底部复用同一套；`_pick` 增加「无自定义库→提示新建/打开」分支 |
| 关闭 | `closeEvent`：自定义三选 → 清理（`app.py:994-1005`） | 追加临时库丢弃确认（两个提示都要处理，任一取消不关闭，Spec:325） |
| 编译 | `build_font` 只读 `--db` 指定的自定义库（`compile/builder.py:163-178`） | 临时库永不进编译路径；**编译面零改动** |

### 10.2 设计决定（TD-n）

**TD-1 — 临时库 = 会话级真实 SQLite 文件，懒创建。**
推荐（ADR 0015 决定 1）。`tempfile.TemporaryDirectory(prefix="jianzipu-temp-")` + `create_custom_db(work)`（新 SCHEMA 自带 `Rotation`，`core/schema.py:22`，I8 天然满足）。首次确认编辑才创建——加载/浏览/选择/缩放平移零副作用（Spec:546、:304）。备选（进程内行集）被拒：撤销快照/事务/挑选要写第二套实现，违反 AD-1/AD-6 的「规则只有一份」。

**TD-2 — 物化 = 新 core 函数 `copy_entry(dest_path, source_path, input_text) -> JianziEntry`。**
复制 `jianzi` 行（**保留原 InputText，不转简体**：简体不变量只约束自定义库（ADR 0006），转换点保持在 `pick_entry`；显示与等价匹配用原文）、`node` 行（读取端双兼容 `Rotation`，AD-10）、所需 `component` 轮廓（复用 `_insert_components`，已存在则跳过）。目标已有该编码 → `ValueError` 不覆盖。放 `core/library.py`：GUI 零 SQL（AD-6），与 `pick_entry`/`delete_entry` 同层同风格。

**TD-3 — 生命周期属主 = 新 `gui/temp_session.py::TempSession`（与 `CustomSession` 平级、互不依赖）。**
推荐。职责：懒建临时库；`materialize(entry_text, style_library)`（前置校验整条目轮廓齐备，缺轮廓拒绝——Spec:533）；`entry_editor(shown_text)`（沿用等价类绑定模式：同类复用/rebind，异类释放重建——临时数据已在库中，重建编辑器历史为空正是 Spec:550 的「切换条目清空」）；`has_entry/entry/marked_keys`（目录树标记）；`clear_entry(text)`（**先解绑编辑器再 `delete_entry`**，维持绑定期间唯一写方，IT-1）；`confirm_discard()`（关闭时一次性提示）与 `close()`。备选（扩展 `CustomSession`）被拒：生命周期与脏语义都不同（临时编辑不标脏自定义库，Spec:337；关闭/切换自定义库不丢临时库，Spec:326），合并会把两种清栈矩阵耦合。提示回调注入方式与 `CustomSession(ask_unsaved)` 一致（`custom_session.py:35`），offscreen 测试可替换。

**TD-4 — 版本模型三态 + 默认视图规则 + 跨存储选中的行序映射。**
`VersionItem` 加 `is_temp: bool = False`（默认字段兼容扩展，同 D7 模式；`preview.py:745-751` 与全部测试构造点不改）。`_show_entry` 版本列表顺序：**temp（如有）→ custom（如有）→ styles**（Spec:310 钉成员集合，顺序未钉；保持既有 custom→styles 相对序，改动最小，可逆 UX 细节）。默认视图：条目存在临时版本时 current=temp，无论点击来源是树、历史返回/前进（Spec:305/:311）；否则维持现状（点击来源决定）。对照视图 = 「已有临时版本时的风格库原版」（**判定只看临时版本存在与否**，与自定义版本是否存在无关——Spec 已由 PM 修订定稿：:62/:305/:346，原括注歧义消除，O-11 已决）：只读、无手柄/线框/编辑命令、状态栏「正在对照风格库原版，请切回「临时编辑」继续编辑」。**armed 风格版本** = 尚无临时版本的风格库原版：可编辑（首改经 TD-5 物化），选中后缩放手柄与旋转手柄出现、可发起首次缩放/旋转（Spec:113/:124/:381/:499），无论自定义版本是否存在。浏览历史记录：temp 版本以临时库路径入 `History.record`（`_library_by_path` 查不到 → source=None，默认视图规则仍落回 temp，行为正确；历史菜单标签按「临时编辑」显示）。

**跨存储选中映射（行序合同）**：选中在同一编辑器内（custom↔对照视图、temp↔对照视图）按 `row_id` 保持（现状，CR-4 规则不变）；跨存储切换（自定义版本 ↔ 临时版本 ↔ armed 风格版本）按**行序**映射——源版本选中 `Seq` 从小到大第 k 行，目标版本部件数 ≥ k 时选中其第 k 行，否则没有选中（Spec:203/:498/:500）。首次编辑物化后原选中行仍是选中（I10 保证瞬态 row_id 与临时编辑器 row_id 同名次同值，Spec:499）；挑选成功后中栏切自定义版本，选中同样按行序映射（Spec:501）。实现归属：面板在版本切换处按名次重算 `select_row`，不进 core。

**TD-5 — 首次编辑单接缝：编辑器解析回调 + 同 row_id 重放。**
主窗口新增唯一解析点 `_editing_target() -> EntryEditor | None`，**触发首次编辑提示的修改性入口**（面板手势提交 move/scale/rotate、删除、四个层级命令、「添加部件」确认回调——即 Spec:304 钉死的六种修改：拖动、缩放、旋转、新增部件、删除部件、层级命令）改经它取编辑器：
- 当前版本 custom → `CustomSession.entry_editor`（现状不变）；
- 当前版本 temp → `TempSession.entry_editor`；
- 当前版本 armed style → 弹一次性确认（Spec:304 文案）→ 确认：`materialize` → 重建版本列表并切到 temp（**保持缩放/平移与选中**，不走 `set_current` 的 `reset_view`，`preview.py:856-862`；物化发生在手势松开后的提交信号内，`_finish_gesture` 已先清手势状态（`preview.py:531-540`），模态框安全）→ 返回临时编辑器；取消：返回 None，调用方静默丢弃本次操作（三无：不建库、不写、无撤销步；再次修改再次提示）；
- 当前版本对照视图 / 缺轮廓降级 / 中栏无显示 → None（只读）。

**撤销/重做不触发提示（T-1 修正）**：armed 风格版本上「撤销」「重做」（菜单与 Ctrl+Z/Y）直接解析为 None——临时版本尚不存在，没有任何可撤销/可重做的内容，不提示、不物化、菜单中两项置灰（原因文字沿用「没有可撤销/可重做的操作」）。对照视图同样 None（Spec:482）。即提示只由六种修改性操作触发，撤销/重做不在其列（Spec:304）。

**重放合同（I10）**：armed 风格版本的瞬态 `NodeRow` 由 `JianziLibrary.placements()` 按 `Seq` 序数构造 `row_id = 1..n`（GUI 构造数据类，无 SQL）；`copy_entry` 保留 `Seq`，临时编辑器按 `ORDER BY Seq` 重新分配 `row_id = 1..n`（`editing.py:59-82`）——两侧逐位相同，挂起的手势提交 `(row_id, …)` 在物化后原样重放即命中同一物理行。面板提交处理器（`preview.py:883-903`）改为调用注入的解析回调；`set_editor` 保留（custom/temp 直接绑定渲染）。

**TD-6 — 挑选：temp 作 `pick_entry` 的 source，复用全部既有规则。**
临时版本底部 = 编码/标题输入框 + 「挑选」（与今天风格库版本相同，`preview.py:963-974` 复用），预填临时条目的原文/标题。`_pick(entry, temp_library, code, title)` 走既有 `pick_entry(custom.path, temp_db_path, …)`：转简体、冲突提示不覆盖、轮廓跳过、标脏（`app.py:541-567`）全部沿用。**无自定义库分支**：提示「新建/打开/取消」（替换现警告框 `app.py:544-547`）；新建/打开成功后自动重试本次挑选；取消则不写入、临时数据保留（Spec:317/:554）。**成功后**：`TempSession.clear_entry` → 刷新风格树标记 → `_show_entry`（temp 已不存在 → 默认视图落 custom，Spec:319）→ 自定义编辑器全新绑定（历史重新开始），选中按行序映射到自定义版本（TD-4，Spec:501）。挑选不经 `EntryEditor`：无撤销步、不与 I7 冲突（目标条目此前不存在于自定义库——已存在则冲突被拒，不产生第二写方窗口）。对照视图/armed 风格版本上的「挑选」= 既有风格库挑选路径，所见即所选（Spec:320），临时数据保留。

**TD-7 — 撤销历史按「条目 × 存储」各自独立（O-12，已裁定）。**
Spec:300「撤销历史仍属于当前条目：在临时版本 ↔ 风格库原版 ↔ 自定义版本之间切换保留」按存储实现：快照是某一个库的行集，跨库共享一个栈无意义。规则：temp 编辑器历史在 temp↔对照视图切换间保留（绑定不释放，同 `CustomSession` 的版本切换语义）；custom 编辑器历史独立、同样跨版本切换保留；显示哪个版本，哪个存储的撤销/重做生效。Spec:550「切换版本保留撤销历史」在此规则下成立；「切换到其他条目后再回来…历史已清空」由 TD-3 的释放重建满足。PM 已裁定按此解读（2026-12-14，doc-review T-3），非开放问题。

**TD-8 — armed 风格版本逐行渲染；缺轮廓整幅降级保留。**
armed 风格版本用瞬态行 + `row_shapes`（`preview.py:102-124`）逐行渲染——选择/手柄/命中/拖动预览与 custom/temp 同一套代码（AD-9；手柄出现条件 = 可编辑版本且选中，Spec:113/:124/:381）；任一 `StrokeID` 缺轮廓时**不进入 armed 模式**，沿用现有整幅「缺少构件数据 …，无法预览」降级且不可物化（Spec:533，物化前置校验同此判据）。对照视图维持现状的合并路径只读渲染（像素不变，既有测试不破）。瞬态行仅存在于渲染/命中层，永不写库。

### 10.3 接口 delta（SAD 05/08 view delta，供合并）

```python
# core/library.py
def copy_entry(dest_path: Path, source_path: Path, input_text: str) -> JianziEntry
    # 新增：jianzi 行原样（不转简体）+ node 行（双兼容读 Rotation）+ 轮廓补缺；
    # dest 已有该编码 → ValueError

# gui/temp_session.py（新模块）
AskCreateTemp = Callable[[str], bool]      # 首次编辑提示（条目编码入参）
AskDiscardTemp = Callable[[], bool]        # 关闭时丢弃确认
class TempSession:
    def __init__(self, ask_create: AskCreateTemp, ask_discard: AskDiscardTemp) -> None
    @property
    def library(self) -> JianziLibrary | None          # 懒建；未建时 None
    def has_entry(self, text: str) -> bool             # 等价类命中
    def entry(self, text: str) -> JianziEntry | None   # 临时版本 VersionItem 数据
    def marked_keys(self) -> set[str]                  # 风格树标记（等价键集合）
    def materialize(self, text: str, source: JianziLibrary) -> JianziEntry | None
        # ask_create 确认 → 懒建库 → 轮廓齐备校验 → copy_entry；取消/缺轮廓 → None
    def entry_editor(self, shown_text: str | None) -> EntryEditor | None
    def clear_entry(self, text: str) -> None           # 先解绑编辑器再 delete_entry（IT-1）
    def has_unpicked(self) -> bool
    def confirm_discard(self) -> bool                  # 无未挑选编辑 → True 不打扰
    def close(self) -> None

# gui/preview.py
@dataclass(frozen=True)
class VersionItem:
    entry: JianziEntry; library: JianziLibrary; is_custom: bool
    is_temp: bool = False                              # 兼容扩展（同 D7 模式）
class PreviewPanel:
    def set_editor_provider(self, provider: Callable[[], EntryEditor | None]) -> None
    # 提交路径（move/scale/rotate committed、面板级命令）经 provider 解析；
    # provider 返回 None → 本次提交丢弃（三无）
    # armed 风格版本：瞬态行渲染/命中/选择启用；对照视图：现状只读
    # temp 版本底部操作区复用风格库版本的编码/标题+挑选（TD-6）

# gui/app.py
class MainWindow:
    # _temp = TempSession(...)；_editing_target() 唯一解析点（TD-5）
    # _show_entry：版本列表插入 temp（TD-4 顺序与默认视图）；风格树标记刷新
    # _read_only_reason：前两行退役；新增对照视图原因（Spec:331）
    # _pick：无自定义库 → 新建/打开/取消 → 重试（TD-6）
    # closeEvent：自定义三选后追加 temp_session.confirm_discard()（Spec:325）

# compile/builder.py — 零改动（临时库永不编译，TD-1/ADR 0015 决定 6）
```

不变量增量：
- **I10**（重放合同）：armed 风格版本瞬态 `row_id` = `Seq` 序数 = 物化后临时编辑器对同一物理行的 `row_id`；瞬态行构造与 `EntryEditor` 构造同源（`ORDER BY Seq`，1..n）。
- **IT-1**（临时库唯一写方）：绑定期间临时条目的 node 行只经其 `EntryEditor` 写入；`clear_entry` 先解绑后删除；`materialize/copy_entry` 发生在绑定之前。
- **IT-2**（磁盘边界）：临时库路径只出现在系统临时目录；风格库、`.raw`、自定义库磁盘原文件在临时编辑全程哈希不变（Spec:558 验收）。
- **IT-3**（跨存储选中映射）：选中跨存储切换按行序（`Seq` 第 k 行）映射，目标版本无第 k 行则无选中；同编辑器内（含对照视图往返）按 `row_id` 保持（TD-4，Spec:203/:498-:501）。
- **AD-12/AD-13**（SAD 05）：临时库存储与生命周期；首次编辑单接缝 + I10。

### 10.4 边界（修订）

- GUI 零 SQL 不变：`TempSession` 只经 `core.library` 函数（`copy_entry`/`delete_entry`/`create_custom_db`）与 `EntryEditor`。
- 风格库与 `.raw` 永不写入的边界从「GUI 不写」加强为「临时路径全程无任何写入点」：armed 渲染只读、物化方向是 style→temp、挑选方向是 temp→custom 工作副本。
- `CustomSession` 合同不变：临时编辑不触碰其脏标志/编辑器/清栈事件；`open/create_blank/close` 不影响 `TempSession`。
- **卸载风格库与未挑选的临时编辑（T-6）**：临时条目自包含（`copy_entry` 已复制轮廓），卸载其来源风格库不影响临时数据与临时编辑器；`_show_entry` 重建版本列表时 temp 版本独立于风格库加载状态、仍列出（`app.py:760-769` 的卸载刷新路径覆盖）。可达性与标记：风格树重建后该条目的「临时」标记随树项消失（标记宿主不存在）；若中栏正显示该条目则 temp 版本保持可见可编辑，否则仅能经浏览历史返回/前进回到该条目（`History` 不受卸载影响，`gui/history.py:60-66`）；历史也被清掉时该临时条目在本会话内不可达——数据不丢（临时库仍在），关闭应用时的丢弃确认（Spec:325）仍兜底提示一次。实现批不为「不可达的临时条目」增加额外恢复入口（无验收要求）；如客户后续要求，可在风格树为空目录节点下挂标记，属可逆增强。
- 无新依赖、无 schema 变化（临时库用现行 SCHEMA）、无公共 API 破坏（全部默认字段/新增）、无数据迁移。

### 10.5 测试表面与既有测试影响

**冲突测试（实现批必须随行为同步更新，断言的是被 D11 撤销的旧合同；行号为 2026-12-14 实测）：**

5 个「暂停」测试——当前**无 skip 标记**，旧合同在批 7 前继续绿；批 7（行为翻转批）同批改写，不允许中间态：
- `test_main_window_editing.py:123`（`test_read_only_menu_and_status`：风格库版本只读菜单/状态栏 + 「未打开自定义库，无法编辑部件」）→ 改为 armed 可编辑 + 对照视图只读断言（新文案，Spec:62/:346）。
- `test_main_window_editing.py:251`（`test_add_component_validation_failure_keeps_open` 的风格分支，含 :263/:271 的「风格库版本只读…」断言）→ 按修订后 Spec:419 三态规则重写（armed 可用并物化；对照视图不可用，原因「正在对照风格库原版…」）。
- `test_main_window_editing.py:947`（`test_status_layer_after_version_switch` 的风格分支：风格版本无层数段）→ armed 风格版本有层数段；对照视图无。
- `test_main_window_editing.py:1057`（`test_style_version_ctrl_z_key_path_noop`：风格库版本 Ctrl+Z 无操作）→ 重定为对照视图 Ctrl+Z/Y 不可用（Spec:482）；armed 风格版本 Ctrl+Z 在物化前无可撤销步、不提示（TD-5）。
- `test_main_window_editing.py:1288`（`test_no_handles_when_custom_not_open`，RR-1⑩）→ 被 D11 作废：未打开自定义库不再是无手柄的理由；重定为「对照视图不出现手柄」+「armed 风格版本选中后出现手柄」（Spec:381/:499）。

另两处需改写（非暂停，但前置条件被 D11 改变）：
- `test_main_window_editing.py:709`（`test_add_confirm_after_unload_custom_writes_nothing`：关库后确认零写入）→ D11 下「未打开自定义库」不再是失败路径（armed 可编辑写临时库）；改用对照视图作为零写入失败路径，或保留断言但改走「中栏没有显示减字」。
- `test_main_window_editing.py:725`（`test_add_validation_failure_keeps_dirty_state`：以切到风格版本作为校验失败路径）→ D11 后切风格版本会物化写临时库而非失败；失败路径改用对照视图（保持「零写入、无撤销步、脏状态不变」断言）。
- `test_preview_transforms.py:83-87`（风格分支：`set_current(1)` 后 `_handles() == []`）→ 改为对照视图无手柄；armed 风格版本选中后有手柄（Spec:381）。
- RR-1 清单中引用旧只读语义的其余断言：⑤ 旧 :415「风格库版本 Ctrl+Z/Y」→ 现 Spec:482 对照视图；⑩ 旧 :314「未打开自定义库不出现手柄」→ 现 Spec:381。由 reviewer/PM 按修订后 Spec 重定范围后交 Engineer，避免补了即废。

**新增测试面（对应 Spec:544-559 的 16 条 + :564 全链路）：**
- core：`copy_entry`（jianzi/node/轮廓复制、Rotation 携带、原文保留不转简体、目标已有编码 ValueError、旧库无列按 0）；
- TempSession：懒创建（取消零副作用、文件不存在）、materialize 缺轮廓拒绝、等价类绑定/释放重建（历史清空）、clear_entry 先解绑（IT-1 负例）、has_unpicked/confirm_discard、close 清理；
- 首次编辑接缝：六种修改性操作各一次「提示→确认→物化→重放」（手势用 press/move/release 直调；取消路径三无 + 再改再提示）；I10 重放行身份（含同 StrokeID 多行条目）；物化后缩放/平移/选中保持；
- 版本模型：列表成员与顺序、默认视图（树点击/历史返回前进）、对照视图只读全套（菜单/手柄/线框/状态栏文案/快捷键）、armed 渲染与合并渲染像素等价（无旋转时）、缺轮廓整幅降级不可物化；跨存储选中行序映射（IT-3：custom↔temp↔armed 各方向、目标无第 k 行→无选中、物化后原选中行保持、挑选成功后映射，Spec:498-:501）；armed 风格版本撤销/重做不提示不物化（TD-5）；
- 挑选：temp→custom（含 Rotation 与新轮廓、标脏、清临时、切 custom、历史重新开始）、无自定义库三分支（新建/打开/取消）、冲突保留临时、对照视图挑选=原版数据（临时保留）、temp 编辑不标脏 custom；
- 关闭：单提示、双提示（任一取消不关闭）、关闭/切换自定义库不丢临时库；
- 标记：风格树标记出现/消失（挑选后/关闭丢弃后）；
- 回归：282 绿不破（除上列冲突测试按新合同更新）；风格库/`.raw`/自定义原文件哈希（Spec:558，扩展现有哈希测试 `test_session_binding.py:214-226` 的模式）。

### 10.6 批次计划（D11 增量，接 §9.6 批 1–5）

前置：第 2 轮代码评审 fail 项中 **RR-2/RR-4（小修）随批 6 捎带**；**RR-1 残余覆盖批**与 D11 冲突条目（§10.5）需 PM/reviewer 先重定范围——其中引用「风格库版本只读」旧语义的条目按修订后 Spec 验收，避免补了即废的测试。

- **批 6（core/会话基础，无 GUI 行为变化）**：`copy_entry` + `TempSession` + 单元测试（+RR-2/RR-4 小修）。门：新单元测试绿 + 全量 282 绿不破（GUI 行为未变，冲突测试不动；282 为 2026-12-14 实测基数，批前以当日复跑为准）。
- **批 7（版本模型与首次编辑接缝）**：`VersionItem.is_temp`、`_show_entry` 三态版本解析、armed 渲染（TD-8）、`_editing_target` 单接缝 + 提示/物化/重放（撤销/重做不触发提示，TD-5）、跨存储选中的行序映射（TD-4/IT-3）、目录树标记、状态栏段落与 `_read_only_reason` 重构、**RR-3 顺手修**（状态栏刷新冗余：缓存当次渲染的 components/titles、`_render_current` 双查合一、提交路径单次刷新——第 2 轮评审 Low 项，与本批的状态栏重构同区，一并落地最省）、**冲突测试同批更新**（§10.5 清单）。门：临时库验收 ①②③④⑤⑥⑦（Spec:544-550）+ 回归全绿（按更新后合同）。
- **批 8（挑选/关闭/全链路）**：`_pick` temp 分支与无库提示流、`clear_entry`、`closeEvent` 双提示、对照视图挑选、RR-1 重定范围后的残余补测、全链路 :564。门：临时库验收组 16 条全绿 + 全链路 + 第 3 轮评审范围（RR-1 清单 ∪ 批 7/8 新增面）。

每批之后全量套件必须回到「除环境性数据测试外全绿」；批 7 是行为翻转批（冲突测试更新与新行为同批落地，不允许中间态红着过夜）。

**实施状态（propagation 2026-12-14）**：批 6–8 全部完成——`core/library.py` 新增 `copy_entry`（`library.py:383`）与 `pick_entry` 写侧双兼容（TR-11，`library.py:359-372`）；`gui/temp_session.py` 落地（TD-3 全职责）；`gui/preview.py` 三态版本/armed 渲染/行序映射（`VersionItem.is_temp` 与 `_map_selection`、`_compute_armed`，`preview.py:756-764,1012-1055,1194-1202`）；`gui/app.py` `_editing_target`/`_bound_editor`/树标记/挑选流/关闭双提示；`gui/library_io.py` `build_library_root(marked_keys=…)`（`library_io.py:27-47`）；新测试文件 `test_temp_session.py`、`test_temp_editing.py`、`test_full_chain.py`、`test_tr_fixes.py`。临时库实现评审第 1 轮 **fail**（2 High TR-1/TR-2 + 5 Medium + 5 Low）→ TR-1..TR-12 全部修复（+20 测试，全量 342 passed）→ 第 2 轮 **pass with findings**（0 Blocker/High；R2-1/R2-2 Medium + R2-3..R2-5 Low）→ **R2-1..R2-5 修复完成并经评审复核**（挑选后选中行序映射、状态栏结果消息归属/定时器竞争、三处测试补强；均为实现修正，未触及本节设计决定与 ADR）。最终基数：全量 **347 passed / 6 failed / 8 errors**（356 collected；6+8 为 `.raw`/`styles` 缺失的环境红）。全链路验收（Spec:564-571）已有 `test_full_chain.py` 4 条覆盖；Spec:572 Word 人工核对归客户，未完成（O-8）。

### 10.7 ADR 需求判断

已落：**「风格库版本经会话级临时库编辑；首次编辑单接缝物化，挑选是唯一出口」**——不显然（第三种库身份 + 懒创建 + row_id 重放合同都反直觉）、有真实取舍（进程内存储/急切复制/扩展 CustomSession 均被否决，ADR 0015）、难逆（TempSession 成为编辑/挑选/关闭三条路径的属主，后续编辑范围扩展都以其为前提）。ADR 为 `docs/adr/0015-temp-library-style-editing.md`（accepted：客户于 2026-12-14 接受目标，Orca item 19 event e330）。版本框顺序、提示时机等是可逆 UX 细节，随本节记录。

### 10.8 Open questions（增补）

- **O-11（已裁定，2026-12-14）**：原 Spec:348「（或自定义版本）」括注与 :305/:330 及 UI 文案不一致。PM 已修订 Spec 定稿：对照视图**只以「已有临时版本」判定**（Spec:62/:305/:346），armed 风格版本与自定义版本是否存在无关（Spec:113/:124/:381/:499）。本设计（TD-4）与之一致，无遗留分歧。
- **O-12（已裁定，2026-12-14）**：跨存储撤销历史按「条目 × 存储」各自独立（TD-7）；PM 确认，不构成新产品决定。
- **O-13（可逆 UX，已按设计落地）**：版本框顺序 temp→custom→styles（`app.py:379-406`）；版本框标签「临时编辑（未挑选）」（`preview.py:1211-1212`）。无需客户决定，已实现。
- 既有 O-4/O-8/O-9/O-10 与本扩展无交互，维持原状。

**分级信号**：D11 无 schema/依赖/公共 API 扩张（临时库用现行 SCHEMA，全部默认字段/新增接口）；范围仍在 K5 T-large feature-refactor 内，批 6–8 是新增行为批；无新单向门（临时库不落盘、挑选复用既有出口），唯一的客户决定 D11 已确认，建议无需 AM 重新分级。

### 10.9 As-built 偏差记录（propagation 2026-12-14）

实施与 §10.3 接口草图的差异，均为实现层细化、不改变设计决定与不变量；以代码为准记录于此：

- **面板编辑器接缝**：草图的单一 `set_editor_provider` 落地为三件套——`PreviewPanel.set_editors(custom=…, temp=…)`（双存储渲染绑定，主窗口 `_rebind_editor` 调用）+ `set_editor_provider(self._editing_target)`（六种修改性操作的提交解析，`MainWindow._build_ui` 中接线）+ 主窗口侧 `_bound_editor()`（撤销/重做与菜单状态专用，**不触发首次编辑提示**，即 T-1 裁定的落点）。原 `set_editor` 单编辑器入口**保留为兼容转发**（`preview.py:842-844`；`tests/test_preview_editing.py:58` 等既有测试仍用），主窗口改用 `set_editors`。
- **armed 判定归属**：`_compute_armed` 在面板内（`preview.py:1194-1202`：无临时版本 + 全部 StrokeID 有轮廓），主窗口经 `panel.is_armed()` 消费——草图未钉归属，实现取「渲染数据在哪、判定在哪」。
- **`_show_entry` 增加 `keep_view` 参数**（`app.py:358-413`）：物化切临时版本时保持缩放/平移（TD-5 的「保持视图」由此承载）；`show_versions(…, keep_view=…)` 同步扩展。
- **`pick_entry` 写侧双兼容**（TR-11，`core/library.py:359-372`）：§10.1 原记「pick_entry 零改动」，实施中发现对无 `Rotation` 列的旧自定义库直接写入会失败，已按 `has_rotation_column(conn)` 双分（有列写 Rotation、无列走原 7 列 INSERT 由 DEFAULT 0 兜底）。这是 ADR 0014 决定 5「无列库上行为不变」在写入侧的补全，读取侧合同（AD-10）不变；ADR 0014 已 accepted 冻结，补全记录于此与 SAD（AD-10 行）。
- **「加入当前减字」浏览器零连接落实**（TR-10，`app.py:917`）：一律 `load_components(candidates)`，不再对 add 模式调 `load_style_library`——原 §3.4/D6「纯选择器不持有库连接」自此完全成立（此前 add 模式仍自开只读连接，属实现偏差已修）。
- **添加部件的轮廓来源回落**（TR-2，`app.py:939-944`）：`outline_source = 第一个已加载风格库，否则自定义库工作副本`，与候选来源一致；轮廓缺失 `KeyError` 被捕获并状态栏提示（不崩溃）。§10.2 TD-6 未覆盖「临时版本 + 风格库已卸载」组合，此为实现批补全的边界。
- **状态栏定时恢复机制**（TR-6，`app.py:1205-1222`：`_status_seq`、`_show_temp_status`、`_restore_status`）：`QTimer.singleShot` 序号校验后恢复常驻行（QStatusBar 超时只清空、不回退的 Qt 行为由此补偿）；归属/竞争的残差 R2-2 已在 R2 修订批修复并复核（见 §10.6 实施状态）。
- **树标记实现**：`build_library_root(…, marked_keys=…)`（`library_io.py:27-47`，等价键命中在条目名后挂「（临时）」），由 `_refresh_list` 传入 `TempSession.marked_keys()`（`app.py:303-307`）。
- **`copy_entry` 签名与 TD-2 一致**（`library.py:383`），物化前置的轮廓齐备校验落在 `TempSession.materialize`（`temp_session.py:85-88`），与 TD-3 一致。
