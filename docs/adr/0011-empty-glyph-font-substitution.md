# 空白汉字字形必须带不可见轮廓（Word 把空轮廓字形当作缺字并替换字体）

在 Word 中把西文/中文两个字体槽位都设为 JianziPu 后，用拼音输入汉字，上屏文字仍被替换为宋体，输入库内编码（如「大九挑七」）也看不到减字。文档 XML 里 run 字体已正确写为 `JianziPu 少昊紫琴`（ascii/eastAsia 两槽位都是），但导出 PDF 时该 run 嵌入的是 **SimSun**——说明 Word 在**排版阶段**放弃了这个字体，而不是文档格式没设置对。[ADR 0010](0010-declare-chinese-codepage.md) 只解决了"字体能否出现在中文字体列表"，不解决"Word 是否愿意用它的字形"。

用两个受控字体变体定位判据（Word COM 建文档 → 显式设置两槽位 → 导出 PDF，检查 `BaseFont`）：

| 变体 | 空白汉字字形 | Word 实际使用 |
|---|---|---|
| 现状 | 0 轮廓、advance 0 | **SimSun**（替换） |
| A | 0 轮廓、advance 1000 | **SimSun**（替换）——advance 不是判据 |
| B | 1 单位三角轮廓、advance 0 | **JianziPu**，且 `liga` 连字正常触发 |

同一字体里 PUA 减字字形（有真实轮廓）在 Word 中显示正常，佐证 cmap/OS/2 声明没有问题。结论：**Word/Uniscribe 把完全空轮廓（`numberOfContours == 0`）的 CJK 字形当作缺字**，触发逐字字体替换；给字形一个不可见的退化轮廓即可让 Word 采用该字体，随后 GSUB 连字按预期工作。

**决定**：编译时为所有空白 CJK 字形（编码涉及的汉字空白字形与 〇 前缀字形）绘制 1 单位退化三角，advance 保持 0：

```python
BLANK_MARKER_POINTS = ((0, 0), (1, 0), (0, 1))
```

TTF 与 OTF 共用同一 helper（`_draw_blank_marker`）；`.notdef` 与 `space` 保持真空轮廓（它们不触发该替换）。这是 [ADR 0004](0004-blank-hanzi-glyphs.md) 空白字形设计的必要补充：空白仍不可见，但不再"不存在"。

原因与边界：

- 改 advance 无效（变体 A 实测），所以不能用"占位宽度"绕开；退化三角在 1000 UPEM 下不足 1 像素，视觉等价空白
- 声明 936（ADR 0010）与用户 Ctrl+D 双槽位设置都已完成仍被替换，证明问题在字形层而非字体/文档元数据层；三者缺一不可
- 库外汉字（如「你好」）不在 cmap 中，仍会被 Word 回退成宋体——这是 ADR 0004 的既有设计（只为编码涉及的汉字提供空白字形），本条不扩大覆盖面
- 1 单位轮廓是"存在性标记"而非图形：不参与连字、不影响 advance、不改变 mapping 统计

回归防护：`tests/test_compile.py::test_blank_hanzi_glyphs_carry_invisible_marker` 断言 `numberOfContours == 1`、3 个点、坐标 ≤ 1 单位、advance 0，并覆盖 〇 前缀字形（commit `3ab3228`，119 tests green）。重编译后用同一 PDF 探针复检：PDF 只嵌入 JianziPu，且「大九挑七」渲染为减字。
