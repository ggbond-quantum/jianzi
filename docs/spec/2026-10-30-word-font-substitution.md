# 变更说明：Word 中输入减字谱字体时自动切换为中文字体（OS/2 缺 936 码页位）

- Date: 2026-10-30
- Type: bug fix (compile)
- ADR: docs/adr/0010-declare-chinese-codepage.md

## 现象

安装 JianziPu 字体后，在 Word 中选中该字体输入汉字时，字形 run 被替换为等线/宋体等中文字体。

## 根因链

1. Word 对文字 run 使用「西文/中文」双槽位字体；中文字体槽位独立于西文字体槽位。
2. Word 判断字体是否支持中文时读取 OS/2 `ulCodePageRange1` 的 936（GB2312）位；当前构建产物 `ulCodePageRange1 = 0x00000001`（仅 Latin 1252），因此被视为非中文字体并触发字体替换。
3. `fontTools` 的 `recalcCodePageRanges` 采用 FontForge 启发式：936 位只在 cmap 含 U+3105（ㄅ）时才置位；本字体 cmap 为 PUA + 汉字空白字形 + 〇，推不出 936。
4. `ulUnicodeRange2` 已由 `recalcUnicodeRanges` 推出 CJK Unified Ideographs、PUA、CJK Symbols And Punctuation 位，无需额外声明。

## 修复

`src/jianzipu/compile/builder.py` 的 `_setup_os2` 在 `recalcCodePageRanges` 之后显式置 `ulCodePageRange1` bit 18（936 GB2312），TTF 与 OTF 共用该函数。

## 验收标准

- [x] `tests/test_compile.py` 新增断言：TTF 与 OTF 的 `ulCodePageRange1` 含 bit 18（RED 先行，修复后 GREEN）
- [x] `uv run pytest` 全量通过（119 passed）
- [x] ADR 0010 记录「Word 双槽位 → eastAsia 替换 → 码页声明」决策链与 Big5 取舍
- [x] 重新编译 `dist/JianziPu-少昊紫琴.ttf/.otf`，复检 cp1 = 0x40001；发布门禁 `tools/make_test_page.py` 全部通过

用户侧实测（Word 中真机验证）不属于代码验收项，见下节操作步骤。

## 用户侧配套操作（非代码）

Ctrl+D「字体」对话框：把「西文字体」与「中文字体」两个槽位都设为 JianziPu，否则 Word 仍会用中文字体槽位的旧值。
