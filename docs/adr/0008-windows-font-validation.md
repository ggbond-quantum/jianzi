# 构建产物必须通过 Windows 字体校验（OS/2 度量 + nameID 3）

Windows 的字体验证会拒绝 **OS/2 垂直度量全为 0** 且 **name 表缺 nameID 3（唯一标识）** 的字体——两种缺陷同时存在时 `AddFontResource` 直接失败，安装时提示"不是有效的字体文件"。fontTools 的 FontBuilder 默认两者都不满足：`setupOS2()` 的默认垂直度量是 0，`setupNameTable()` 不生成 nameID 3。HarfBuzz 与 fontTools 读取并不检查这两项，因此塑形测试与发布校验全绿也不代表字体可安装（实测：少昊紫琴修复前 TTF/OTF 均被 GDI 拒绝）。

**决定**：编译时显式写入度量并补 nameID 3：

- OS/2：`sTypoAscender=880 / sTypoDescender=-120 / sTypoLineGap=0`（合计 1em）、`usWinAscent=1000 / usWinDescent=200`（非零且覆盖全部字形 bbox）、`fsSelection=REGULAR`、`fsType=0`（允许安装/嵌入）、`achVendID="JZPU"`、下划线/上下标/`sxHeight`/`sCapHeight` 常规值；代码页范围由 `recalcCodePageRanges` 依 cmap 推导
- name：追加 `(3, 1, 0x409)` 的 nameID 3，取值 `{psName};{version}`

**回归防护**（三条测试断言，位于 `tests/test_compile.py`）：

- OS/2 垂直度量非零（TTF 与 OTF）
- name 表含 nameID 3
- **GDI 真实接受构建产物**：`AddFontResourceEx(FR_PRIVATE)` 进程内私有注册并立即移除（Windows 专用，其他平台跳过）

实测（少昊紫琴）：修复后 TTF/OTF 均被 GDI 接受，`winAsc/Desc=1000/200`，`nameIDs=[1,2,3,4,5,6]`。