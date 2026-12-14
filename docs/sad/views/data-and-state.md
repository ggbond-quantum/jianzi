---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# Views — Data and State

> Up: [../index.md](../index.md)

数据/状态模型的入口视图。

## Truth hierarchy

| Layer | File | Answers | On conflict |
|---|---|---|---|
| 1 | `.raw/x.jdb` + `.raw/stk/*.emf` | 原始减字与部件轮廓是什么 | 唯一原始来源，永不被改写；只读 |
| 2 | `styles/<作者>.sqlite` | 某作者的减字版本与摆放风格是什么 | 由层 1 重建；只读使用，不手工编辑 |
| 3 | `自定义库.sqlite` | 用户选了哪些减字、如何命名 | 用户工作库；编译唯一输入；与层 2 同 schema、自包含 |
| 4 | `dist/*.ttf` / `*.otf` + `char_to_unicode*.json` + `.fea` | 实际可安装的字体与编码映射 | 由层 3 生成；可随时重建，不手改 |
| 5 | `docs/adr/`、`docs/sad/`、`docs/CONTEXT.md` | 决策、当前架构、术语 | 决策以 ADR 为准；SAD 是综合；术语以 CONTEXT 为准 |
| 6 | `.osp/` | 运行时状态与任务板 | 机器本地状态，非产品真相；不进入产品交付 |

## Directory layout

```text
jianzi/
├─ .raw/            # x.jdb + stk/ 原始库与部件 EMF（只读）
├─ styles/          # 按作者抽取的自包含风格库（只读使用）
├─ 自定义库.sqlite  # 用户工作库（示例，实际路径由用户选）
├─ src/jianzipu/    # core / extract / compile / gui
├─ tools/           # make_test_page.py 发布门禁
├─ dist/            # 字体产物 + mapping + fea
├─ docs/
│  ├─ sad/          # 本 SAD（living）
│  ├─ adr/          # 15 个架构决策 + 旧 CONTEXT.md
│  ├─ prd/          # 产品六件套
│  ├─ spec/         # 五篇变更说明
│  └─ CONTEXT.md    # 领域术语表
└─ .osp/            # 运行时状态（非产品数据）
```

## File contracts

### `.raw/x.jdb` 与 `.raw/stk/*.emf`

只读原始库与部件素材。EMF 为 EMF+ 双格式，矢量内容在 `EMR_GDICOMMENT` 的 EMF+ 负载；由 `extract.emf` 解析。抽取只读打开，编译路径从不读取。

### `styles/<作者>.sqlite` 与自定义库

同 schema（`core.schema.SCHEMA`）：`jianzi(InputText PK, Title, SourceAuthor, SourceID)`、`node(InputText, Seq, StrokeID, DistX, DistY, DistWidth, DistHeight, Rotation)`、`component(StrokeID PK, Title, PathData, OrgWidth, OrgHeight)`。风格库含 SourceAuthor；自定义库 SourceAuthor 为 NULL（混合来源），字体名回落 `Custom`。不变量：自定义库每条 InputText 为简体；任何入库操作同时复制部件轮廓。

`Rotation` 是可选列（INTEGER NOT NULL DEFAULT 0，屏幕顺时针整数度 0–359，[ADR 0014](../../adr/0014-node-rotation-column.md)）：新库自带；历史自定义库没有该列，读取端按 0° 读；只有自定义库的工作副本在打开时幂等补列，且只有保存/另存为才让磁盘文件带上它。风格库与 `.raw` 永不升级、永不改写；读取端的双兼容（有列/无列）是永久合同，不是过渡状态。写入侧同样双兼容（propagation 补全，TR-11）：`pick_entry` 按 `has_rotation_column` 双分写入，对无列旧库直接挑选走原 7 列 INSERT（DEFAULT 0 兜底）；`EntryEditor` 只写已升级的工作副本/临时库（I8）。

### `dist/*.ttf` / `*.otf`、`char_to_unicode*.json`、`.fea`

字体产物与映射：TTF 走 glyf + cu2qu，OTF 走 CFF；PUA 码位从 0xE000 分配；fea 为 GSUB `liga` 规则。mapping 是发布门禁的输入，与字体同批产出。产物可重建，不手工编辑。

### `docs/adr/*.md` 与 `docs/sad/**.md`

ADR 被接受后正文冻结；SAD 就地更新、每次追加一行 Revision history。冲突以最新被接受的 ADR 为准。

## Write ownership and concurrency

| File | Writer | Lock |
|---|---|---|
| `.raw/` | 无（只读资产） | 不写入 |
| `styles/*.sqlite` | `extract.build.build_style_db`（抽取） | 目标已存在时重建；其余流程只读 |
| 自定义库 `.sqlite` | `core.library` 写函数（经 `CustomSession` 工作副本）；绑定条目的 node 行另经 `core.editing.EntryEditor`（K5，唯一写方）；工作副本的 `Rotation` 补列由 `CustomSession.open/create_blank` 经 `core.library.ensure_rotation_column` 执行（唯一升级者） | 编辑写临时副本；保存才刷回；未保存三选提示；冲突不覆盖 |
| 临时库（系统临时目录，D11） | `gui.temp_session.TempSession`（懒建：`create_custom_db`；物化：`core.library.copy_entry`；条目编辑：`EntryEditor`；清条目：先解绑后 `delete_entry`） | 会话级，非产品真相：风格库条目首次编辑才创建，应用关闭即丢弃（提示一次）；数据出口唯一 = `pick_entry` 写入自定义库工作副本；风格库/`.raw`/自定义库磁盘原文件全程不写（ADR 0015） |
| `dist/` | `compile.builder`（经 `jianzi-compile`） | 只写输出目录 |
| `docs/sad/` | architect（唯一写入者） | 更新追加 Revision history |
| `.osp/` | OSP 运行时 | 非产品数据，受管 |

## Rebuild rules

| File | Rebuildable? | How |
|---|---|---|
| `styles/*.sqlite` | yes | `jianzi-extract --author <作者>` 从 `.raw/` 重建 |
| 自定义库 | yes | 从风格库新建/另存；或 `fill_missing_components()` 补齐缺部件 |
| `dist/` 字体 | yes | `jianzi-compile --db <库> --out-dir dist` |
| 测试页/样张 | yes | `tools/make_test_page.py` |
| docs 索引 | yes | `python scripts/osp_docs_index.py rebuild` |
| SAD / ADR | no（living / 冻结） | SAD 就地更新；ADR 被接受后不重写 |

## State lifecycles

```text
自定义库条目：  不存在 → 工作副本中新增/挑选(标脏) → 保存(刷回磁盘) → 重命名/删除
                       ↘ 关闭/切换：保存 / 放弃 / 取消 三选

自定义库 schema： 旧文件(无 Rotation 列) → 打开为工作副本时幂等补列(磁盘不动)
                       → 保存/另存为：磁盘文件带上该列(单向) ；不保存：原文件字节不变

临时库条目（D11）： 不存在 → 风格库版本首次修改(提示确认) → 物化(懒建库+copy_entry)
                       → 编辑/撤销(临时编辑器，按条目) → 挑选：pick_entry 入自定义库工作副本，
                         临时条目清空(先解绑后删) ；未挑选：应用关闭提示一次后整体丢弃
                       ↘ 关闭/切换自定义库不影响；切到其他条目再回来：数据在、撤销历史按规则清空
                       ↘ 卸载来源风格库不影响（条目自包含）；树标记随树项消失，
                         可达性靠中栏/浏览历史，兜底 = 关闭时的丢弃提示（change-TRD §10.4）

撤销历史（K5）：绑定条目时积累（仅内存，整条目行集快照） ⇄ 中栏版本切换保留
                       → 四种清栈事件：切换到其他等价类条目 / 当前条目重命名到另一等价类 /
                         当前条目被删除 / 关闭自定义库；保存不清空，不写入文件

字体产物：      未生成 → dist 生成(TTF/OTF + mapping + fea) → 发布门禁全绿 → 可发布
                       ↘ 任一校验失败 → 回编译或数据修正

轮廓：          原始 EMF+ → SVG path → 切分/去完全重复/去镜像重复 → 逐部件统一朝向 → pen 绘制

宿主输入：      编码文本 → 空白中间字形 → liga 匹配 → 减字 PUA 字形
                单字：〇 + 字 → 前缀规则 → 减字字形（直打保持空白）
```
