---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 07 Deployment View

> Up: [index.md](index.md) · Previous: [06 Runtime view](06_runtime_view.md) · Next: [08 Crosscutting concepts](08_crosscutting_concepts.md)

## Infrastructure level 1

```mermaid
flowchart TB
    subgraph Host[Windows 主机（发布门禁目标）]
        subgraph Repo[仓库工作区]
            SRC["src/jianzipu/ + tools/"]
            STYLES["styles/*.sqlite 风格库（只读使用）"]
            RAW[".raw/ 原始库（只读）"]
            CUSTOM["自定义库 .sqlite（用户文件）"]
            DIST["dist/*.ttf + *.otf + mapping + fea"]
        end
        VENV[".venv/ uv 虚拟环境"]
        FONT[系统字体目录 / FR_PRIVATE 私有注册]
        HOSTAPP[Word / Dorico]
    end
    VENV --> SRC
    SRC --> STYLES
    STYLES --> CUSTOM
    CUSTOM --> DIST
    DIST --> FONT --> HOSTAPP
```

| Building block | Deployment unit | Notes |
|---|---|---|
| extract / core / compile / gui | `src/jianzipu/` Python 包 | 由 `uv sync` 安装进 `.venv`；hatchling 打包 `src/jianzipu` |
| 风格库 | `styles/<作者>.sqlite` | 自包含快照，只读使用；由抽取生成 |
| 自定义库 | 用户自选路径的 `.sqlite` | 唯一可写工作库；编译唯一输入；用户自行备份 |
| 字体产物 | `dist/JianziPu-<作者>.ttf/.otf` + `char_to_unicode*.json` + `.fea` | 版本 0.1.0；`fsType=0` 允许安装/嵌入 |
| 发布工具 | `tools/make_test_page.py` | 生成测试页/样张并执行门禁 |
| 宿主 | Word / Dorico | Word 需双槽位 + 现代格式文档 |

## Infrastructure level 2

### Python 与依赖

- `.python-version` 指定 Python 3.12；`uv.lock` 锁定依赖；`uv run` 是唯一运行入口（依赖只在 uv venv 中）。
- 运行依赖：fonttools ≥4.50、pyside6 ≥6.11.2、svgpathtools ≥1.6、zhconv ≥1.4.3。开发依赖：pillow、pytest、uharfbuzz。
- 三个 console script：`jianzi-extract`、`jianzi-compile`、`jianzi-gui`。

### 字体安装与宿主

- 安装 TTF/OTF 到系统字体目录；门禁用 `AddFontResourceEx(FR_PRIVATE)` 做进程内验证后立即移除。
- Word：Ctrl+D 把西文与中文两个字体槽位都设为 JianziPu；仅现代格式文档应用 `liga`（ADR 0010、0012）。
- 字体名前缀 `JianziPu-` 用于降低误选为正文的风险；误选会得到一片空白（ADR 0004、0010 已接受副作用）。

## Installation

1. `git clone https://github.com/ggbond-quantum/jianzi.git && cd jianzi`
2. `uv sync`
3. `uv run jianzi-gui`
4. 编译：`uv run jianzi-compile --db <自定义库> --out-dir dist`
5. 安装 `dist/` 中的 TTF/OTF 并在 Word 中设置双字体槽位。
6. 安装包与可下载字体文件仍为 "Coming soon"（PRD M3）。

## Release procedure

1. 同步推进 `pyproject.toml` 与 `uv.lock` 的版本。
2. 把 `docs/sad/**.md` 的 `version` 与 `applies_to` 同步到同一版本。
3. 运行 `python scripts/osp_sad_check.py`，输出应为 `sad: OK`（`osp_*.py` 脚本位于 OSP 插件根的 `scripts/`，不在仓库内；从仓库根以插件路径调用）。
4. 运行 `uv run pytest`（基数与红/绿构成见 Spec `## Behavior baseline`；数据依赖测试需 `.raw/`、`styles/` 在场），再运行 `python scripts/osp_docs_index.py rebuild` 与 `check`。
5. 运行 `uv run python tools/make_test_page.py --ttf <font> --mapping <char_to_unicode.json> --out-dir <dir>`。
6. 记录证据；琐碎改动记「无架构变更」，不改 SAD。

## Upgrade and rollback

- 升级：替换 `dist/` 中的字体并在宿主中重新安装；自定义库文件与 schema 不变，可直接复用。
- 回滚：恢复上一版字体文件并重装；自定义库按用户备份恢复。
- Schema 变化需新 ADR；风格库与自定义库同 schema 的约束不允许单侧升级。

## Security and trust boundaries

- `.raw/` 与 `styles/` 是只读数据资产；抽取读、其余只读；编译只读输入库。
- 自定义库是用户私有数据，无云端/账号；编辑只落临时工作副本，冲突不静默覆盖。
- 字体产物 `fsType=0`（允许安装/嵌入），nameID 3 为 `{psName};{version}`。
- GDI 校验仅在 Windows 有效；非 Windows 跳过并明确记录，不宣称等价验证。
