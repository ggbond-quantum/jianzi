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
│  ├─ adr/          # 12 个架构决策 + 旧 CONTEXT.md
│  ├─ prd/          # 产品六件套
│  ├─ spec/         # 三篇变更说明
│  └─ CONTEXT.md    # 领域术语表
└─ .osp/            # 运行时状态（非产品数据）
```

## File contracts

### `.raw/x.jdb` 与 `.raw/stk/*.emf`

只读原始库与部件素材。EMF 为 EMF+ 双格式，矢量内容在 `EMR_GDICOMMENT` 的 EMF+ 负载；由 `extract.emf` 解析。抽取只读打开，编译路径从不读取。

### `styles/<作者>.sqlite` 与自定义库

同 schema（`core.schema.SCHEMA`）：`jianzi(InputText PK, Title, SourceAuthor, SourceID)`、`node(InputText, Seq, StrokeID, DistX, DistY, DistWidth, DistHeight)`、`component(StrokeID PK, Title, PathData, OrgWidth, OrgHeight)`。风格库含 SourceAuthor；自定义库 SourceAuthor 为 NULL（混合来源），字体名回落 `Custom`。不变量：自定义库每条 InputText 为简体；任何入库操作同时复制部件轮廓。

### `dist/*.ttf` / `*.otf`、`char_to_unicode*.json`、`.fea`

字体产物与映射：TTF 走 glyf + cu2qu，OTF 走 CFF；PUA 码位从 0xE000 分配；fea 为 GSUB `liga` 规则。mapping 是发布门禁的输入，与字体同批产出。产物可重建，不手工编辑。

### `docs/adr/*.md` 与 `docs/sad/**.md`

ADR 被接受后正文冻结；SAD 就地更新、每次追加一行 Revision history。冲突以最新被接受的 ADR 为准。

## Write ownership and concurrency

| File | Writer | Lock |
|---|---|---|
| `.raw/` | 无（只读资产） | 不写入 |
| `styles/*.sqlite` | `extract.build.build_style_db`（抽取） | 目标已存在时重建；其余流程只读 |
| 自定义库 `.sqlite` | `core.library` 写函数（经 `CustomSession` 工作副本）；绑定条目的 node 行另经 `core.editing.EntryEditor`（K5，唯一写方） | 编辑写临时副本；保存才刷回；未保存三选提示；冲突不覆盖 |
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

撤销历史（K5）：绑定条目时积累（仅内存，整条目行集快照） ⇄ 中栏版本切换保留
                       → 四种清栈事件：切换到其他等价类条目 / 当前条目重命名到另一等价类 /
                         当前条目被删除 / 关闭自定义库；保存不清空，不写入文件

字体产物：      未生成 → dist 生成(TTF/OTF + mapping + fea) → 发布门禁全绿 → 可发布
                       ↘ 任一校验失败 → 回编译或数据修正

轮廓：          原始 EMF+ → SVG path → 切分/去完全重复/去镜像重复 → 逐部件统一朝向 → pen 绘制

宿主输入：      编码文本 → 空白中间字形 → liga 匹配 → 减字 PUA 字形
                单字：〇 + 字 → 前缀规则 → 减字字形（直打保持空白）
```
