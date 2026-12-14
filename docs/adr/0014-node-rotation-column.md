---
id: adr-0014-node-rotation-column
type: adr
work_item: K5
status: accepted
created: 2026-12-14
accepted: 2026-12-14
---

# 0014 node 新增可选 Rotation 列；旋转在 core.synthesis 单点应用

> 接受记录：2026-12-14 客户目标决定「接受目标」（Orca item 10，event e240）。正文自接受起冻结；后续变化以新 ADR supersede。

> 一句话（给客户）：每个部件在数据库里多记一个「旋转角」（0–359 的整数度，默认 0）。旧库没有这一列也照常打开，一律按 0° 读；只有你点「保存」时，打开过的自定义库才会补上这一列。旋转只在预览和编译共用的那一个几何函数里应用，所以屏幕上看到的就是字体里编出来的。

## Context

客户于 2026-12-14（D9 轮次，Orca item 9）确认把缩放、旋转纳入部件编辑（D9-T1/D9-T2），旋转的保存方式取 D9-T3：`node` 表新增可选列 `Rotation INTEGER NOT NULL DEFAULT 0`，旧库按 0° 读，不批量迁移，风格库与 `.raw` 原始库永不改写。这是 K5 唯一的数据格式变化，触及风格库与自定义库共用的 schema（ADR 0002），因此 K5 由 T-medium 升级为 T-large（feature-refactor）。

现状：`node` 表无 Rotation 列（`src/jianzipu/core/schema.py:14-23`）；`place_components` 只做轴对齐的 bbox-fit 缩放（`src/jianzipu/core/synthesis.py:33-45`）；预览与编译共用 `core.synthesis`（AD-1/AD-5，`gui/preview.py:367-369`、`compile/builder.py:223`）；全部 5 处 node 写入点使用显式列名清单（`core/library.py:166-170,272-274,326-333`、`core/editing.py:203-211`、`extract/build.py:78`）。Spec `docs/spec/2026-12-08-component-editing.md`（2026-12-14 定稿）「数据边界」「旋转」两节是行为合同。

## Decision

1. **列定义**：`core.schema.SCHEMA` 的 `node` 表新增 `Rotation INTEGER NOT NULL DEFAULT 0`，单位是度，按屏幕方向顺时针，规范化到 0–359（360 记 0）。新建库（`create_custom_db`）自带该列。抽取建库同走 `SCHEMA`（`extract/build.py:6,22`），因此 schema 变更后**新抽取**的风格库也自带该列（抽取写入全部 0°）；存量风格库无列，由第 2 条的读取端双兼容覆盖，不需要也不允许重抽取或升级。
2. **读取端双兼容**：所有 node 读取方——`JianziLibrary.placements()`、`EntryEditor` 构造、`compile.builder.build_font`——先探测列是否存在（`PRAGMA table_info(node)`，单一共享辅助函数），无该列按 0° 读。风格库与 `.raw` 永不被改写，因此读取端必须永久保留无列分支。
3. **工作副本升级**：schema 升级只发生在 `CustomSession.open/create_blank`（编辑的唯一入口，`gui/custom_session.py:62-80`）：复制到临时工作副本后幂等补列（`ALTER TABLE node ADD COLUMN Rotation INTEGER NOT NULL DEFAULT 0`）。磁盘文件只有保存/另存为才带上该列；不保存则磁盘原文件一个字节不变。
4. **几何单点**：`Placement` 新增带默认值的字段 `rotation: float = 0`（兼容扩展：既有 3 处五参构造点 `library.py:74,241`、`builder.py:177` 与全部相等断言不改一字）。`place_components` 在现有缩放变换之后绕摆放矩形中心旋转；`rotation == 0` 时短路走原路径，输出与现状逐位相同。摆放矩形在数据中保持轴对齐；画出来的范围是旋转后的矩形。预览与编译继续消费同一函数，旋转自动满足「预览 = 编译」（AD-5）。
5. **写入端**：`NodeRow` 新增 `rotation: int = 0`；`EntryEditor` 新增 `scale()` 与 `rotate()` 两个变更方法，沿用既有顺序（校验 → 快照 → 单事务写 → 内存 → 压栈 → `on_write`），一次完成的手势 = 一步撤销。整条目快照天然包含旋转角（ADR 0013 机制不变）。既有 INSERT 全部显式列名，无列库上行为不变（DEFAULT 0 兜底），有列库上写入 0。

## Alternatives considered

- **把旋转后的图形写成派生部件**（D9-T3 落选项）：改变 StrokeID、破坏 ADR 0003 的部件稳定身份，反复变换会累积取整偏差。
- **旋转只在 GUI 绘制层应用、编译忽略**：违反 AD-5「预览 = 编译」，字体与屏幕分叉，被客户目标直接排除。
- **批量迁移所有库文件**：D9-T3 明确排除；风格库只读（AD-3），迁移无入口。
- **旋转角存独立元数据表**：违反 Spec「不增加额外条目元数据」，且破坏风格库/自定义库同 schema 的简单性（ADR 0002）。
- **给 `place_components` 另加旋转版函数**：两套摆放实现必然漂移；默认字段扩展即可，无需第二函数。

## Consequences

- 保存过的自定义库 schema 比旧版多一列。旧版程序读新库仍可用（显式列名 SELECT 忽略多余列），但若旧版程序重写 node 行会丢失旋转角（写回 DEFAULT 0）——自定义库是用户数据、旧版程序不再分发，接受该风险并记录于此。
- 含旋转条目的编译输出与 K5 之前不同：这是客户要的行为变化，由 Spec「旋转」「数据与兼容」验收组约束；`rotation == 0` 的回归输出逐位不变，由现有测试钉住。
- 命中判定、越界计数、选择框与手柄绘制都必须按旋转后的矩形（局部坐标 −θ 反变换 / 轴对齐包围盒）计算，见 change-TRD §9。
- `EntryEditor` 的写路径要求工作副本已补列（不变量 I8，change-TRD §9）：会话是唯一提供者，直接对未升级的旧库构造编辑器并写入属于接缝违例，由测试负例钉住。
- 旋转是 node 行的摆放属性：`component` 表、StrokeID、OrgWidth/OrgHeight 全部不受影响（ADR 0003/0005 不变）。
