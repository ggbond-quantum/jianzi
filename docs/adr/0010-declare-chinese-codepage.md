# 声明 936（GB2312）码页位：让 Word 把减字谱字体当作中文字体

Word 对每个文字 run 使用「西文/中文」双槽位字体。用户把异构字体设为西文字体后，**汉字 run 仍走中文字体槽位**，Word 先用 `OS/2 ulCodePageRange1` 的 936（GB2312）位判断该字体是否"支持中文"：缺位时直接做字体替换（等线/宋体），用户看到的就是"选中减字谱字体打字却自动切换"（实测：少昊紫琴修复前 TTF/OTF 的 `ulCodePageRange1 = 0x00000001`，只有 Latin 1252 位）。

根因不是我们的 cmap 不够中文：`recalcUnicodeRanges` 已从 cmap 推出 `ulUnicodeRange2 = 0x18010000`（CJK Unified Ideographs、PUA、CJK Symbols And Punctuation，覆盖空白汉字与 〇 U+3007）。缺位的是码页——fontTools 的 `recalcCodePageRanges` 沿用 FontForge 启发式，936 位只在 cmap 含 **ㄅ（U+3105）** 等探测字符时才置位；我们的 cmap 是 PUA + 汉字空白字形 + 〇，推不出它。

**决定**：`_setup_os2` 在 `recalcCodePageRanges` 之后显式置位：

```python
os2.ulCodePageRange1 |= 1 << 18  # 936 GB2312
```

TTF 与 OTF 共用该函数，两种产物都带此声明；**不声明 950（Big5）**，也不手写 CJK Unicode range 位（保持 recalc 依 cmap 推导）。这条约束与 [ADR 0008](0008-windows-font-validation.md) 同属"平台宿主行为"：ADR 0008 中"代码页范围由 recalcCodePageRanges 推导"只覆盖垂直度量等安装校验，不含 Word 的中文识别需求，本条为其补充。

原因与边界：

- 纯用户层方案（Ctrl+D 把中文字体槽位也设为 JianziPu）单独无效：字体没声明 936 就不会出现在"中文字体"下拉列表里，无从选起；VBA 宏逐文档设置 eastAsia 字体同样绕不开这一点，且每台机器每份文档都要重做
- 用户层设置仍是**必要配套**：字体声明只是让 Word 可选，用户必须把西文与中文两个槽位都指向 JianziPu，否则中文字体槽位保持原值
- 不声明 Big5：自定义库统一简体（[ADR 0006](0006-code-normalization-on-entry.md)），950 位没有实际收益
- 副作用（接受）：声明 936 后 JianziPu 会出现在所有 Word 文档的中文字体列表；误选它打正文会得到一片空白（汉字全为空白字形，[ADR 0004](0004-blank-hanzi-glyphs.md) 的设计），用 `JianziPu-` 字体名前缀缓解
- 不声明 936 的替代方案（保持现状 + 仅改用户设置）不可行，见上；声明 936+950 的方案被简体约定与误选风险否决

回归防护：`tests/test_compile.py` 新增 `test_os2_declares_gb2312_codepage_for_word`，对 TTF/OTF 断言 `ulCodePageRange1 & (1 << 18)`，并顺带盯住 recalc 推导出的两个 CJK Unicode range 位（48 CJK Symbols、59 CJK Unified）。实测修复后 `dist/JianziPu-少昊紫琴` 的 `ulCodePageRange1 = 0x40001`，`tools/make_test_page.py` 发布门禁（连字/简繁/前缀/GDI）全部通过。
