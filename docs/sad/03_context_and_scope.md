---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 03 Context and Scope

> Up: [index.md](index.md) · Previous: [02 Architecture constraints](02_architecture_constraints.md) · Next: [04 Solution strategy](04_solution_strategy.md)

## Business context

```mermaid
flowchart LR
    U[琴人 / 制谱者] -->|使用 GUI 组装| SYS[JIANZI 字体流水线]
    M[风格库维护者] -->|运行抽取与发布校验| SYS
    SYS -->|TTF/OTF 字体文件| HOST[Word / Dorico / OpenType 编辑器]
    SRC[广陵神器原始库 x.jdb + 部件 EMF] -->|只读输入| SYS
```

| Party / system | Relationship | Boundary |
|---|---|---|
| 琴人 / 制谱者 | 在 GUI 中加载风格库、挑选减字、编辑部件（拖动/缩放/旋转/增删/层级，自定义版本直接编辑、风格库版本经临时库编辑）、保存并编译字体 | 不接触字体工程细节；风格库文件与 `.raw` 对其永远只读 |
| 风格库维护者 | 运行 `jianzi-extract` 与发布门禁 | 只写 `styles/`，不改 `.raw/` |
| 广陵神器原始库 | 唯一原始数据来源，只读 | 系统不拥有、不改写 |
| Word / Dorico | 安装字体并按编码输入减字 | 排版引擎行为不受系统控制（936 位、空白字形、现代格式） |

## Technical context

```mermaid
flowchart TB
    RAW[".raw/x.jdb + .raw/stk/*.emf"] -->|jianzi-extract| STYLE["styles/*.sqlite 风格库"]
    STYLE -->|GUI 只读加载（文件只读）| GUI[桌面 GUI]
    GUI -->|挑选 / 单构件入库| CUSTOM[自定义库 .sqlite]
    GUI -.->|风格版本首次编辑物化 copy_entry| TEMP["临时库（会话级，关闭即弃）"]
    TEMP -.->|挑选 pick_entry 唯一出口| CUSTOM
    STYLE -->|另存| CUSTOM
    CUSTOM -->|jianzi-compile| FONT["dist/*.ttf + *.otf + mapping.json + .fea"]
    FONT -->|make_test_page.py| GATE[发布门禁]
    FONT -->|安装| HOST[Word / Dorico]
```

### External interfaces

| Interface | Direction | Data | Contract |
|---|---|---|---|
| `.raw/x.jdb` | in | 减字 node、InputText、作者信息 | SQLite，只读打开；原始库非唯一编码，抽取时去重 |
| `.raw/stk/*.emf` | in | 部件矢量轮廓 | EMF+ 双格式，矢量在 `EMR_GDICOMMENT` 的 EMF+ 负载；自实现解析 |
| `styles/*.sqlite` | in/out（抽取写、其余只读） | 风格库快照 | 与自定义库同 schema；每作者一个自包含文件 |
| 自定义库 `.sqlite` | in/out | 用户工作库 | 编译唯一输入；InputText 简体、无 SourceAuthor |
| `dist/*.ttf` / `*.otf` | out | 字体二进制 | TTF=glyf+cu2qu，OTF=CFF；PUA 码位 + GSUB liga |
| `char_to_unicode*.json` / `.fea` | out | PUA 映射与连字规则 | 发布门禁的输入；与字体同批产出 |
| Word / Dorico | out | 编码文本 → 减字 | 依赖宿主：双字体槽位、936 码页位、非空轮廓、现代格式文档 |

## Scope

**Inside:** 抽取（原库→风格库）、浏览/对比、挑选入库、单构件减字、自定义库生命周期、部件编辑（自定义版本经工作副本、风格库版本经会话级临时库，Q5 已落定）、字体编译、发布校验、Windows/Word 兼容适配器。

**Outside:** 风格包工具（M5）、输入面板与输入法（M6）、安装包与字体分发（M3）、macOS/Linux 等价验证（Q4）、云端协作、通用中文字库。

## Context-level invariants

1. `.raw/` 与 `styles/` 永远只读；用户编辑只落自定义库工作副本或会话级临时库（临时数据的唯一出口是「挑选」写入自定义库，关闭应用即丢弃）。
2. 风格库与自定义库自包含；编译不依赖原始库在场。
3. 自定义库是编译的唯一输入，不存在绕过库的字体生成路径。
4. 单字编码不自动连字；`〇` 只作转义前缀、被规则消费且自身不可见。
5. Word 的兼容模式不应用 `liga`，支持以现代格式文档为前提；用户的双槽位设置是必要配套。
