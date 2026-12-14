---
id: adr-0013-entry-editor-identity
type: adr
work_item: K5
status: accepted
created: 2026-12-08
accepted: 2026-12-14
---

# 0013 部件行身份与撤销快照位于 core.editing，内存身份不入库

> 接受记录：2026-12-14 客户集成验收确认 accepted（Orca item 23，event e360，与 ADR 0014/0015 一起作为已接受决定）。正文自接受起冻结；后续变化以新 ADR supersede。

> 一句话（给客户）：编辑减字部件时，「这一个部件」的身份只活在编辑器的内存里，不写进数据库；撤销按整条目的完整状态快照来回切换。这样改层级、增删部件、撤销重做都不会认错部件，数据库一个字段都不用加。

## Context

K5 的四类操作（拖动、新增、删除、层级）都会改写 node 行的 `Seq` 或行的存在性，而 node 表的主键是 `(InputText, Seq)`（`src/jianzipu/core/schema.py:22`）——主键本身会被编辑改掉，不能当行的身份。选中必须跨 Seq 改写、跨撤销/重做稳定指向「同一行」，即使条目里存在 StrokeID 与几何完全相同的两行（Spec `docs/spec/2026-12-08-component-editing.md`「选中」节：选中的是 node 行本身，不是某个固定的 Seq 值）。撤销要求恢复「该条目全部 node 行的完整状态，包括各行是否存在、Seq 和位置、大小」。约束：不改 schema、不加条目元数据、不加依赖、不改既有公共接口（Spec「数据边界」）。

## Decision

新增 `core.editing.EntryEditor`：

- 加载条目时按 Seq 顺序给每行分配编辑器内存 `row_id`（单调递增、不入库）；`NodeRow` 承载 row_id 与行数据。
- 四类操作与撤销/重做都以「整条目行集快照」实现：每个变更先快照、再单事务写工作副本、提交后更新内存并入栈；撤销/重做整写行集、切换栈顶、不产生新步骤。
- GUI 零 SQL：node 行写入只经编辑器；选中按 `row_id` 映射，行重现不自动选中。
- 撤销历史属于条目（简繁等价类），由 `CustomSession.entry_editor(shown_text)` 绑定持有；四种清栈事件（切换到其他等价类条目、重命名到另一等价类、删除条目、关闭自定义库）与版本切换保留、同类重命名 rebind 都由绑定比较一处裁决；写入工作副本的撤销/重做经 `on_write` 重新标脏。

完整接口、不变量（I1–I7）与调用方义务见 change-TRD `docs/trd/2026-12-08-component-editing.md` §3.1–§3.2。

## Alternatives considered

- **给 `Placement` 加 Seq/row_id 字段或给 node 表加列**：前者动 4 处构造点与 7 处相等断言（扫描 `E:/Projects/jianzi/.osp/context/scans/K5-targeted.md` E-209–E-213），后者改 schema——均被 Spec 排除；且把编辑期身份泄漏进编译与只读路径。
- **GUI 侧行模型 + core 细粒度写函数**：行身份、Seq 记账、快照逻辑散布在主窗口/预览/浏览器三处，无 GUI 无法测试；违反「core 是纯逻辑、gui 经 core 渲染不重实现」的仓库约定（AGENTS.md）。
- **命令对象撤销**：四种操作各写正逆命令，接口更大更易漏；Spec 要求的「恢复完整状态」用快照直接满足，快照天然覆盖「撤销新增保留已复制轮廓」这类 component 表副作用。

## Consequences

- 调用方与测试都锚定 `row_id`；未来 M4（缩放/旋转）落在同一接缝，不需新身份机制。
- 绑定期间该条目 node 行的唯一写方是编辑器（SAD 05 的 AD-6）；绑定生命周期由等价类比较一处管理。
- 撤销历史只在内存：崩溃或关闭即消失，磁盘原文件不受影响；保存不清空（Spec「撤销与重做」）。
- 快照是行集元组的复制，条目行数量级为几十，内存与 CPU 开销可忽略。
- `Seq` 回归为纯排序键（词表「Seq」）：可由层级命令改写为 0 或负数，主键不再被当作行的身份使用。
