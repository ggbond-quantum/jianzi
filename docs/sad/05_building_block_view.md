---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 05 Building Block View

> Up: [index.md](index.md) · Previous: [04 Solution strategy](04_solution_strategy.md) · Next: [06 Runtime view](06_runtime_view.md)

## Whitebox overall system

```mermaid
flowchart TB
    subgraph EXT[外部数据 / 宿主]
        RAW[".raw/x.jdb + .raw/stk/*.emf"]
        HOST[Word / Dorico]
    end
    subgraph EXTRACT[extract 抽取面]
        EMF[emf.py EMF+ 解析]
        BUILD[build.py 按作者抽取]
        CLI_E[cli.py jianzi-extract]
    end
    subgraph CORE[core 纯逻辑内核]
        SCHEMA[schema.py 三段同 schema]
        SOURCE[source.py 原库统计]
        SCRIPTS[scripts.py 简繁/等价]
        SYNTH[synthesis.py 摆放/轮廓规整]
        LIB[library.py 库读写/入库/补齐]
        EDIT[editing.py 条目编辑器 K5]
    end
    subgraph COMPILE[compile 编译面]
        BUILDER[builder.py TTF/OTF/GSUB/OS2]
        CLI_C[cli.py jianzi-compile]
    end
    subgraph GUI[gui 桌面面]
        APP[app.py 主窗口]
        PREVIEW[preview.py 预览渲染]
        BROWSER[component_browser.py 部件浏览]
        SESSION[custom_session.py 工作副本]
        HISTORY[history.py 历史栈]
        IO[library_io.py 目录树/对话框/补齐]
    end
    subgraph GATE[tools 发布面]
        TESTPAGE[make_test_page.py 门禁]
    end
    RAW --> CLI_E --> BUILD
    BUILD --> EMF
    BUILD --> STYLE["styles/*.sqlite"]
    STYLE --> APP
    STYLE --> SESSION
    APP --> SESSION --> LIB
    SESSION --> EDIT
    EDIT --> LIB
    EDIT --> CUSTOM
    APP --> PREVIEW --> SYNTH
    BROWSER --> LIB
    SESSION --> CUSTOM["自定义库 .sqlite"]
    CUSTOM --> CLI_C --> BUILDER
    BUILDER --> SYNTH
    BUILDER --> FONT["dist/*.ttf + *.otf"]
    FONT --> TESTPAGE --> HOST
    SCHEMA --> BUILD
    SCHEMA --> LIB
    SCRIPTS --> LIB
    SCRIPTS --> BUILDER
```

## Building blocks

### BB1 — extract（抽取面）

- **Purpose:** 只读原库，按作者生成自包含风格库；把 EMF+ 部件解析为 SVG path 写入部件表。
- **Location:** `src/jianzipu/extract/{emf,build,cli}.py`
- **Interface:** `jianzi-extract --author <作者>` / `--all --min-chars 100` → `styles/<作者>.sqlite`。
- **Depends on:** `core.schema`（唯一 schema 定义）、`extract.emf`（自实现 EMF+ 解析，零系统依赖）。
- **边界:** 只读 `.raw/`，只写 `styles/`；重复 InputText 去重、非 CJK/超长编码跳过、悬空 StrokeID 跳过并告警。

### BB2 — core（纯逻辑内核）

- **Purpose:** 三段库定义与读写、简繁等价、几何摆放与轮廓规整、条目部件编辑；GUI 与编译的唯一事实来源。
- **Location:** `src/jianzipu/core/{schema,source,scripts,synthesis,library,editing}.py`
- **Interface:** `JianziLibrary` 读库；`create_custom_db` / `pick_entry` / `create_component_entry` / `rename_entry` / `delete_entry` / `save_custom_db_as` / `fill_missing_components`；`place_components` / `normalize_contours` / `orient_contours`；`EntryEditor` / `NodeRow`（K5 部件编辑，[ADR 0013](../adr/0013-entry-editor-identity.md)）；`to_simplified` / `equivalence_key` / `canonical_char`。
- **Depends on:** fontTools 无关；仅 svgpathtools、zhconv、sqlite3。
- **边界:** 无 GUI 依赖；GUI 不重实现 core 规则；编辑器不写 `jianzi` 表、不更新/删除 `component` 行（仅在轮廓缺失时插入）。

### BB3 — compile（编译面）

- **Purpose:** 从单一自包含库在内存中构建 TTF/OTF、PUA 映射与 fea 规则，写入 Windows/Word 所需元数据。
- **Location:** `src/jianzipu/compile/{builder,cli}.py`
- **Interface:** `jianzi-compile --db <库> --out-dir dist --formats ttf,otf` → `FontBuildResult` + 字体 + mapping + fea。
- **Depends on:** `core.scripts`（等价/前缀字符）、`core.synthesis`（摆放/规整）；fontTools FontBuilder / feaLib / pens。
- **边界:** 只读输入库、只写输出目录；OTF 直接写 CFF，TTF 经 Cu2QuPen。

### BB4 — gui（桌面面）

- **Purpose:** 加载多库、浏览/对比、挑选入库、单构件减字、工作副本生命周期、部件编辑（拖动/增删/层级/撤销，K5）与预览。
- **Location:** `src/jianzipu/gui/{app,preview,component_browser,custom_session,history,library_io}.py`（由 `app.py` 1090 行拆分而来，见 [Spec](../spec/2026-10-20-gui-split.md)）
- **Interface:** `jianzi-gui`；`app.py` 作为公共门面 re-export `JianziPreview` / `PreviewPanel` / `VersionItem` / `to_painter_path` / `TEXT_ROLE`；部件编辑命令经 `CustomSession.entry_editor(shown_text)` 取得的 `EntryEditor` 执行。
- **Depends on:** `core.library` / `core.editing` / `core.scripts` / `core.synthesis`；PySide6。
- **边界:** 写操作只落临时工作副本；`CustomSession` 持有工作副本与标脏状态；条目编辑期间 node 行只经 `EntryEditor` 写入，GUI 零 SQL（AD-6）；「加入当前减字」的浏览器实例是纯选择器 + 回调，不持有库连接。

### BB5 — tools（发布面）

- **Purpose:** 生成测试页/样张并执行发布门禁。
- **Location:** `tools/make_test_page.py`
- **Interface:** `--ttf <字体> --mapping <char_to_unicode.json> --out-dir <目录>`。
- **Depends on:** 编译产物（字体 + mapping）；uharfbuzz 塑形、Pillow 渲染、Windows GDI。
- **边界:** 消费产物、不进入编译管线；任一校验失败即不可发布。

## Important interfaces

| Interface | Contract | Consumer |
|---|---|---|
| `core.schema.SCHEMA` | 三段库唯一 schema：`jianzi` / `node` / `component` | extract、core.library |
| `JianziLibrary` / 写操作函数 | 读库 + 入库 + 补齐，保持自包含与简体不变量 | gui、compile |
| `EntryEditor` / `NodeRow` | 条目 node 行编辑：稳定内存 `row_id`、四类操作 + append 几何规则、快照撤销、单事务写工作副本；I1–I7 见 change-TRD §3.1 | gui.app、gui.component_browser（回调）、tests |
| `CustomSession.entry_editor(shown_text)` | 按等价类绑定编辑器：四种清栈事件、版本切换保留、同类重命名 rebind、`on_write` 重新标脏；契约见 change-TRD §3.2 | gui.app |
| `build_font(db_path, out_dir, formats)` | 单一库 → TTF/OTF + mapping + fea | compile.cli |
| `normalize_contours(paths)` | 逐部件切分/去重/统一朝向 | compile.builder、gui.preview |
| `liga` 规则 | 多字按长度降序；单字 `〇` 前缀；等价类归并到同一 PUA | Word / Dorico |
| `char_to_unicode*.json` | InputText ↔ PUA 码位映射 | make_test_page.py |

## Invariants

> AD 编号按采用顺序稳定，不重编号、不复用：既有 1–5 号不变量即 AD-1–AD-5（[ADOPTED]，随库存在），AD-6 起为 K5 新增。

| ID | Binds | Prevents | Rule | ADR / 依据 |
|---|---|---|---|---|
| AD-1 [ADOPTED] | core、gui、compile 的依赖方向 | GUI 重实现合成规则、反向依赖 | `core` 不依赖 `gui`；`gui` 与 `compile` 都复用 `core.synthesis`，不得重实现 | ADR 0005；AGENTS.md 仓库约定 |
| AD-2 [ADOPTED] | 三段库全部写入路径 | 有 node 无轮廓的半截条目 | 风格库与自定义库同 schema、自包含；写入自定义库必须同时复制部件轮廓 | ADR 0002、0003 |
| AD-3 [ADOPTED] | 数据安全边界 | 原始数据被改写 | 编译输入只有一个库文件；`.raw/` 与 `styles/` 从不被写入 | ADR 0002 |
| AD-4 [ADOPTED] | 部件引用完整性 | 悬空引用生成半截数据 | `StrokeID` 全局稳定；悬空引用跳过并告警 | ADR 0003 |
| AD-5 [ADOPTED] | 预览与编译一致 | 两套渲染语义分叉 | 预览 = 编译结果：nonzero winding + 同一规整实现 | ADR 0005 |
| AD-6 | gui 全部写入路径；未来 M4 编辑 | GUI 直写 SQL；node 行出现第二写方 | 绑定期间，该条目 node 行只经 `core.editing.EntryEditor` 写入；`src/jianzipu/gui/` 零 SQL | ADR 0013；change-TRD §3.1 |
| AD-7 | 选中、撤销、逐部件渲染的行映射 | 把 Seq 或属性值当行身份造成的选中漂移与撤销错配 | node 行的编辑期身份是编辑器内存 `row_id`，不入库、不是主键；主键 `(InputText, Seq)` 只是存储键 | ADR 0013 |
| AD-8 | EntryEditor、CustomSession、主窗口的切换/重命名/删除路径 | 版本切换被当成条目切换清空历史；撤销历史落盘 | 撤销历史属于条目（简繁等价类）：整条目行集快照、仅内存；清栈只有四种事件（切换到其他等价类条目、当前条目重命名到另一等价类、当前条目被删除、关闭自定义库），版本切换保留、同类重命名 rebind；写入工作副本的 undo/redo 重新标脏 | ADR 0013；Spec `ceec0b1`「撤销与重做」；change-TRD §3.2 |
| AD-9 | gui.preview 的逐部件渲染与命中 | 第二套摆放/规整实现；even-odd 空心 | 自定义库版本逐行复用 `place_components`/`normalize_contours`，每条 `QPainterPath`（含合并累加器）显式 `setFillRule(WindingFill)`；命中按摆放矩形判定、多命中取 Seq 最大 | ADR 0005；AGENTS.md 陷阱清单；change-TRD §3.3 |

## Module & seam map（K5）

新扩模块与接缝的完整论证（删除测试、被否决接缝）见 change-TRD §2 与 §4；摘要：

| 模块 | 新/旧 | 接口摘要 |
|---|---|---|
| `core.editing.EntryEditor` / `NodeRow` | 新 | 行身份 + 四类操作 + 快照撤销 + 单事务写（§3.1） |
| `CustomSession.entry_editor` | 扩 | 等价类绑定、四种清栈事件、rebind（§3.2） |
| `gui/preview.py` 逐行合成/命中/越界辅助 | 扩 | 模块级纯函数，复用 `place_components`（§3.3） |
| `gui/component_browser.py` 加入当前减字模式 | 扩 | 模式参数 + `on_add_to_entry` 回调，写前再校验（§3.4） |

真接缝两个：GUI↔`core.editing`（变化：主窗口命令、浏览器回调、无 GUI 测试三类调用方；M4 复用）；会话绑定（变化：四种清栈事件 + 版本切换 + 同类重命名）。被否决的单 adapter 假设接缝（撤销命令对象、渲染后端抽象、选择存储接口、行身份策略、浏览器模式子类化）不再引入。

## Component map

| 组件 | 职责 | 允许依赖 | 共享数据 owner |
|---|---|---|---|
| extract | 只读原库 → 自包含风格库 | → core.schema | `styles/*.sqlite`（只写抽取期） |
| core.library | 库读写、入库、补齐（整条目粒度） | → schema/scripts | 自定义库文件（经 CustomSession 工作副本） |
| core.editing | 绑定条目的 node 行编辑与撤销 | → schema/scripts/library（`_insert_components`、`fit_component_placement`） | **绑定条目的 node 行**（唯一写方，AD-6）；component 表仅按「已存在则跳过」插入 |
| compile | 单库 → 字体产物 | → core.scripts/synthesis | `dist/` |
| gui.app | 命令层：绑定调用、菜单/快捷键落点、状态栏派生 | → core.*、其余 gui 模块 | 编辑器绑定与选中（界面状态） |
| gui.preview | 渲染/命中/拖动（逐行同源合成） | → core.synthesis/editing | 无持久数据；行集来自编辑器 |
| gui.component_browser | 工具栏用法（自持连接写新条目）+ 加入当前减字用法（纯选择器回调） | → core.library；回调 → gui.app | 自身连接；写入目标由回调解析 |
| gui.custom_session | 工作副本生命周期、标脏、编辑器绑定 | → core.library/editing | 临时工作副本、`saved_path`、标脏标志、绑定编辑器 |
| gui.history / library_io | 浏览历史、目录树/对话框/补齐辅助 | → core | 各自局部状态 |

同步/异步边界：全部同步。GUI 单线程（Qt 主线程），DB 写入是短连接事务（操作内开、commit、关），无后台线程、无队列；拖动期间不发生任何 DB 写。共享数据无跨线程访问。

## Deferred

- GUI 布局与控件实现细节（底部区/索引框改造）——代码层自决，SAD 不约束。
- 「逐像素一致」的自动化比对手段（`grab()` 图像比对）——实现验证项（TRD §6）。
- 退化包围盒（`ValueError`）的渲染处理——K5 之外的既有 Bug 候选（Spec `ceec0b1`「留给下一阶段」），不新增行为。

## Open questions

仅剩数据形态边界与实现验证项：O-4 同等价类两个自定义条目、O-6 像素比对手段、O-7 多库来源选择（change-TRD §8）。无未决的产品问题。

## Related views

- State and data: [views/data-and-state.md](views/data-and-state.md)
- Runtime: [06 Runtime view](06_runtime_view.md)
