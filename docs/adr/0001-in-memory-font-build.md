# 内存直构字体，整字 SVG 不落盘

字体编译不经过"导出完整减字 SVG 再导入"的中间步骤。编译器从自定义库读取部件轮廓（SVG path 数据）与 qnode 位置参数，在内存中做仿射变换（缩放 + 平移 + Y 轴翻转），直接用 fontTools 的 TTGlyphPen 绘制轮廓并保存字体。

原因：SVG 在此只是中间表示，序列化到磁盘再读回纯属浪费；fontTools 纯 Python，与 uv 环境天然契合（FontForge 在 Windows 上安装痛苦、脚本环境隔离差，故排除）。保留 `--dump-svg` 调试开关用于排查字形问题。

EMF 部件转换不使用 Inkscape：实测发现部件素材是 **EMF+ 双格式**（矢量内容在 `EMR_GDICOMMENT` 记录的 `EMF+` 负载里），Inkscape 不支持 EMF+，转换产出为空。这些文件结构高度统一（单个 Path 对象 + FillPath），故在 `jianzipu.extract.emf` 中内置了一个纯 Python 的 EMF+ 解析器（约百行，已验证全部 266 个部件文件可解）。系统级依赖因此为零。

输出双格式：内存中保留三次贝塞尔母轮廓，OTF/CFF 直接写入，TTF/glyf 经 cu2qu 转换。
