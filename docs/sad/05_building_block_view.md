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

- **Purpose:** 三段库定义与读写、简繁等价、几何摆放与轮廓规整；GUI 与编译的唯一事实来源。
- **Location:** `src/jianzipu/core/{schema,source,scripts,synthesis,library}.py`
- **Interface:** `JianziLibrary` 读库；`create_custom_db` / `pick_entry` / `create_component_entry` / `rename_entry` / `delete_entry` / `save_custom_db_as` / `fill_missing_components`；`place_components` / `normalize_contours` / `orient_contours`；`to_simplified` / `equivalence_key` / `canonical_char`。
- **Depends on:** fontTools 无关；仅 svgpathtools、zhconv、sqlite3。
- **边界:** 无 GUI 依赖；GUI 不重实现 core 规则。

### BB3 — compile（编译面）

- **Purpose:** 从单一自包含库在内存中构建 TTF/OTF、PUA 映射与 fea 规则，写入 Windows/Word 所需元数据。
- **Location:** `src/jianzipu/compile/{builder,cli}.py`
- **Interface:** `jianzi-compile --db <库> --out-dir dist --formats ttf,otf` → `FontBuildResult` + 字体 + mapping + fea。
- **Depends on:** `core.scripts`（等价/前缀字符）、`core.synthesis`（摆放/规整）；fontTools FontBuilder / feaLib / pens。
- **边界:** 只读输入库、只写输出目录；OTF 直接写 CFF，TTF 经 Cu2QuPen。

### BB4 — gui（桌面面）

- **Purpose:** 加载多库、浏览/对比、挑选入库、单构件减字、工作副本生命周期与预览。
- **Location:** `src/jianzipu/gui/{app,preview,component_browser,custom_session,history,library_io}.py`（由 `app.py` 1090 行拆分而来，见 [Spec](../spec/2026-10-20-gui-split.md)）
- **Interface:** `jianzi-gui`；`app.py` 作为公共门面 re-export `JianziPreview` / `PreviewPanel` / `VersionItem` / `to_painter_path` / `TEXT_ROLE`。
- **Depends on:** `core.library` / `core.scripts` / `core.synthesis`；PySide6。
- **边界:** 写操作只落临时工作副本；`CustomSession` 持有 `_custom` / `_custom_dirty` / `_custom_saved_path` 状态。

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
| `build_font(db_path, out_dir, formats)` | 单一库 → TTF/OTF + mapping + fea | compile.cli |
| `normalize_contours(paths)` | 逐部件切分/去重/统一朝向 | compile.builder、gui.preview |
| `liga` 规则 | 多字按长度降序；单字 `〇` 前缀；等价类归并到同一 PUA | Word / Dorico |
| `char_to_unicode*.json` | InputText ↔ PUA 码位映射 | make_test_page.py |

## Invariants

1. `core` 不依赖 `gui`；`gui` 与 `compile` 都复用 `core.synthesis`，不得重实现。
2. 风格库与自定义库同 schema、自包含；写入自定义库必须同时复制部件轮廓。
3. 编译输入只有一个库文件；`.raw/` 与 `styles/` 从不被写入。
4. `StrokeID` 全局稳定；悬空引用跳过并告警，不生成半截数据。
5. 预览 = 编译结果：nonzero winding + 同一规整实现。

## Related views

- State and data: [views/data-and-state.md](views/data-and-state.md)
- Runtime: [06 Runtime view](06_runtime_view.md)
