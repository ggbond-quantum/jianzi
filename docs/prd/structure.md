---
id: prd-2026-12-08-jianzipu-structure
type: prd
version: 0.1.0
applies_to: 0.1.0
---

# 产品结构 — JianziPu 减字谱字体

## 信息架构

产品由一条数据链和四个使用面组成：

```mermaid
flowchart LR
    subgraph 数据
        A[.raw/x.jdb 原库 只读] --> B[styles/*.sqlite 风格库 只读]
        A2[.raw/stk 部件 EMF] --> B
        B --> C[自定义库 用户文件]
        C --> D[dist TTF/OTF + mapping + fea]
    end
    subgraph 使用面
        E[jianzi-extract CLI] --> B
        F[桌面 GUI] --> C
        G[jianzi-compile CLI] --> D
        H[make_test_page.py 发布校验] --> D
    end
```

- **使用面**：抽取 CLI、桌面 GUI、编译 CLI、发布校验工具。
- **数据层**：原始库（只读）→ 风格库（每作者一个，只读；其版本可经会话级临时库编辑）→ 临时库（风格库版本的临时编辑存储，会话级、不落盘）→ 自定义库（唯一可写工作库，编译唯一输入）→ 字体产物。

## 模块地图

| 模块 | 职责 | 边界 |
|---|---|---|
| `core/schema.py`、`core/source.py` | 三段库 schema；原库统计 | 不含业务写操作 |
| `core/library.py` | 库读取、挑选/重命名/删除、新建/另存、部件补齐、`copy_entry` | 自定义库条目/轮廓的写入入口；绑定条目的 node 行写入唯一经 `core/editing.py`（ADR 0013）；保持自包含 |
| `core/editing.py` | 条目 node 行编辑：行身份（内存 row_id）、快照撤销/重做、缩放/旋转、写工作副本 | 绑定期间该条目 node 行的唯一写方（ADR 0013）；不依赖 GUI |
| `core/scripts.py` | 简繁/异体归并、等价键、简体转换 | 只处理编码文本 |
| `core/synthesis.py` | node 摆放、轮廓切分/去重/朝向、SVG 渲染 | 纯几何，无 GUI 依赖 |
| `extract/emf.py`、`extract/build.py`、`extract/cli.py` | EMF+ 解析、原库→风格库、命令入口 | 只读 `.raw/`，只写 `styles/` |
| `compile/builder.py`、`compile/cli.py` | TTF/OTF 构建、GSUB、Windows 元数据、mapping/fea | 只读输入库，只写输出目录 |
| `gui/app.py` | 主窗口：加载、浏览、对比、挑选、菜单/快捷键、状态栏、临时库接线 | 通过 core 执行写操作 |
| `gui/preview.py` | 预览逐行渲染、缩放/平移、三态版本索引、历史菜单、选中/手柄/手势/旋转感知命中 | 不重新实现轮廓合成；几何复用 core |
| `gui/component_browser.py` | 部件网格、搜索、单构件入库、「加入当前减字」选择器 | 复用 core 入库与补齐；选择器不自持库连接 |
| `gui/custom_session.py` | 工作副本、脏标记、保存/另存、未保存确认、条目编辑器绑定 | 写操作只落临时副本 |
| `gui/temp_session.py` | 风格库版本的临时库：懒创建、物化（copy_entry）、临时编辑绑定、清空、关闭确认与清理 | 会话级、不落盘；不写风格库/`.raw`/自定义原文件 |
| `gui/history.py`、`gui/library_io.py` | 浏览历史；目录树/文件对话框/补齐辅助 | 无业务规则 |
| `tools/make_test_page.py` | 测试页/样张与发布门禁 | 消费字体与 mapping，只写输出目录 |

## 依赖

- `gui` → `core`：GUI 渲染与写操作都经 core；`core` 不反向依赖 GUI。
- `compile` → `core`：复用摆放与轮廓规整，保证“预览 = 编译结果”。
- `extract` → `core`（schema/scripts）+ `extract.emf`：抽取是唯一写风格库的路径。
- `tools` → 编译产物：消费字体与 mapping，不进入编译管线。
- 数据依赖方向单一：原库 → 风格库 → 自定义库 → 字体；风格库与自定义库均自包含，编译不需要原库在场。
- `docs/adr/` 与 `docs/spec/` 是决策记录，本 PRD 只引用、不修改。
