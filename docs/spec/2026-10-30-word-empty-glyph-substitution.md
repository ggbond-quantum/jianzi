# 变更说明：空白汉字字形被 Word 视为缺字并替换为宋体

- Date: 2026-10-30
- Type: bug fix (compile)
- Supersedes the blank-glyph detail of ADR 0004; new ADR: docs/adr/0011-empty-glyph-font-substitution.md

## 现象

安装字体后在 Word 中（Ctrl+D 已把西文/中文两个槽位都设为 JianziPu），用拼音输入汉字时上屏文字被替换为宋体；输入库内编码（如「大九挑七」）也不出现减字。

## 根因（Word COM + PDF 字体探针，2026-10-30）

1. 文档 XML 的 run 字体已正确写为 JianziPu（`w:rFonts ascii/eastAsia = "JianziPu 少昊紫琴"`），但 Word 导出 PDF 时该 run 使用 SimSun。
2. 对同一字体的两个受控变体做对照：
   - 变体 A：空白汉字字形保持 0 轮廓、advance 改为 1000 → Word 仍用 SimSun（advance 不是判据）
   - 变体 B：空白汉字字形保持 advance 0、增加 1 单位退化三角轮廓 → Word 使用该字体并正确触发 `liga` 连字（PDF 只嵌入测试字体）
3. 结论：Word/Uniscribe 把**完全空轮廓（numberOfContours=0）的 CJK 字形**当作缺字，触发字体替换；给字形一个不可见的退化轮廓即可让字体被采用。
4. 旁证：同一字体中 PUA 减字字形（有真实轮廓）在 Word 中可正常显示，说明字体的 cmap/OS/2 声明没有问题。

## 修复

`src/jianzipu/compile/builder.py`：为所有空白 CJK 字形（编码涉及的汉字空白字形与 〇 前缀字形）绘制 1 单位退化三角（视觉不可见，advance 仍为 0），TTF 与 OTF 共用。

## 验收标准

- [x] `builder.py` 对空白汉字与 〇 字形绘制退化轮廓（TTF/OTF 均生效）
- [x] `tests/test_compile.py` 断言空白字形 `numberOfContours == 1`、3 个点、advance 0（RED 先行，修复后 GREEN）
- [x] `uv run pytest` 全量通过（119 passed）
- [x] ADR 0011 记录「Word 空字形 → 字体替换」的探针证据与替代方案
- [x] 重编译 `dist/JianziPu-少昊紫琴.ttf/.otf` 并复检空白字形非空（cp1=0x40001，发布门禁通过）

用户侧验证（重装字体后在 Word 中输入库内编码）作为后续人工步骤，不属于代码验收项。
