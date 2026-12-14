---
type: sad
version: 0.1.0
applies_to: 0.1.0
---

# 06 Runtime View

> Up: [index.md](index.md) · Previous: [05 Building block view](05_building_block_view.md) · Next: [07 Deployment view](07_deployment_view.md)

## Scenario 1 — 抽取风格库

```mermaid
sequenceDiagram
    actor M as 维护者
    participant CLI as jianzi-extract
    participant B as extract.build
    participant E as extract.emf
    participant SRC as .raw (只读)
    participant ST as styles/*.sqlite
    M->>CLI: --author <作者> / --all --min-chars 100
    CLI->>B: build_style_db(source, stk, author, out)
    B->>SRC: 只读打开 x.jdb
    B->>ST: 写入 SCHEMA 的 jianzi/node/component
    loop 每个部件
        B->>E: extract_component_paths(emf)
        E-->>B: SVG path（EMF+ 负载解析）
    end
    B-->>CLI: 风格库文件
    Note over B: 重复 InputText 去重；非 CJK/超长跳过；悬空 StrokeID 跳过并告警
```

输出为每作者一个自包含快照；目标文件已存在时重建。`.raw/stk/` 只在此路径读取一次，编译从不读它。

## Scenario 2 — GUI 编辑并保存自定义库

```mermaid
sequenceDiagram
    actor U as 制谱者
    participant G as gui.app
    participant S as CustomSession
    participant L as core.library
    participant C as 自定义库文件
    U->>G: 加载风格库 / 新建或另存为自定义库
    G->>S: 创建临时工作副本
    U->>G: 搜索编码、对比版本、挑选 / 单构件入库
    G->>L: pick_entry / create_component_entry（转简体 + 复制部件）
    L->>S: 写入工作副本并置脏
    U->>G: Ctrl+S 保存
    S->>C: 刷回原路径并清脏
    Note over G: 未保存切换/关闭 → 保存 / 放弃 / 取消 三选；同名冲突提示不覆盖
```

打开自定义库或加载风格库时自动执行 `fill_missing_components()`，只补缺不覆盖；缺部件不再导致预览/编译 KeyError。

## Scenario 3 — 编译字体

```mermaid
sequenceDiagram
    actor U as 制谱者
    participant CLI as jianzi-compile
    participant BD as compile.builder
    participant DB as 自定义库 (只读)
    participant SY as core.synthesis
    participant FS as dist/
    U->>CLI: --db <自定义库> --out-dir dist
    CLI->>BD: build_font(db, out, formats)
    BD->>DB: 只读读取 jianzi/node/component
    loop 每条 InputText
        BD->>BD: 分配 PUA 码位；空白 CJK 字形绘制退化三角
        BD->>SY: place_components + normalize_contours（逐部件）
        BD->>BD: 多字→liga（长度降序）；单字→〇前缀；简繁归并先到先得
    end
    BD->>BD: 写 OS/2 + nameID 3 + 936 码页位
    BD->>FS: TTF(cu2qu) / OTF(CFF) + mapping.json + .fea
```

## Scenario 4 — Word 中输入「大九挑七」

1. 用户先把西文与中文两个字体槽位都设为 JianziPu（Ctrl+D）；字体已声明 936 码页位，故出现在中文字体列表（ADR 0010）。
2. 逐字输入时前三个汉字是不可见空白字形，但带 1 单位退化三角，Word/Uniscribe 不判为缺字、不回退宋体（ADR 0011）。
3. 完整序列由 `liga` 按长度降序匹配，替换为减字 PUA 字形；简繁或混输写法归并到同一字形。
4. 单字省略形需输入 `〇勾`：`〇` 被规则消费、自身 advance 0，直打「勾」仍是空白（ADR 0007）。
5. 文档必须是现代格式；兼容模式（11/12）不应用 `liga`，只显示空白中间字形（ADR 0012）。

## 发布校验（门禁）

```mermaid
flowchart LR
    F[TTF + mapping.json] --> G1[全量连字塑形]
    G1 --> G2[简繁等价]
    G2 --> G3[单字 〇前缀 / 直打空白]
    G3 --> G4[Windows GDI 私有注册]
    G4 --> R{全绿?}
    R -- 是 --> OK[可发布]
    R -- 否 --> FIX[回编译或数据修正]
```

## Failure and recovery

| Failure | First response | Owner |
|---|---|---|
| 自定义库缺部件轮廓（有 node 无 component） | GUI/加载时 `fill_missing_components()` 从任一风格库补齐；仍缺则降级提示不崩溃 | core.library / gui |
| 镜像重复轮廓导致空心（「聲」） | `normalize_contours` 按 IoU ≥ 0.5 + 曲线距离 ≤ 5% 对角线去镜像副本 | core.synthesis |
| 跨部件方向不一致导致空洞 | `orient_contours` 逐部件统一朝向（以最大面积轮廓为准） | core.synthesis |
| even-odd 填充把重复走线画空 | `to_painter_path` 显式 `QPainterPath.WindingFill` | gui.preview |
| 字体被 Windows 拒装 | 编译写入 OS/2 垂直度量 + nameID 3；门禁 GDI 校验拦截 | compile.builder / tools |
| Word 汉字 run 被替换 | 936 码页位 + 空白字形退化三角 + 用户双槽位设置 | compile.builder / 用户 |
| 旧文档不出减字 | 让用户转换到现代格式文档；不改编译器 | 用户 |
| 简繁等价编码撞键 | 先到先得并告警；自定义库写入侧统一简体以从源头消除共存 | compile.builder / core.scripts |

## Related views

- State: [views/data-and-state.md](views/data-and-state.md)
- Gates: [10 Quality requirements](10_quality_requirements.md)、[tools/make_test_page.py](../../tools/make_test_page.py)
