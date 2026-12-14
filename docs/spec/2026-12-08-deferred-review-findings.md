# 代码评审遗留项

> 迁移自 `_bmad-output/implementation-artifacts/deferred-work.md`（2026-10-20 代码评审的 deferred 项），该目录已于 2026-12-08 删除。
> 2026-12-08 逐条复核，状态如下。

## 未处理

- [ ] **f-string 插值无 HTML 转义** — `author`/`default_text`/`hints` 裸插入模板属性与正文；GUI 录入路径为自由文本（`gui/app.py` 重命名/pick_entry/create_component_entry），可含 `"`/`<` 字符破坏页面结构。本地开发工具、数据可信，severity minor [tools/make_test_page.py:175,201,207-209] — deferred, pre-existing。复核：仍未处理。
- [ ] **空库/全短编码库使 make_test_page 在样张步骤崩溃** — samples 仅取长度 3/4/5/6 的前 2 条 + 「大九挑七」+ 最短简繁变体，不涵盖单字与 ≤2 字编码；空 samples 时 `Image.new("RGB",(960,0))` 可创建但 `img.save` 抛 `ValueError: cannot write empty image`，测试页永不生成。空库可正常编译（builder 无空库守卫），端到端已复现 [tools/make_test_page.py:142-160] — deferred, pre-existing（major）。复核：仍未处理。
- [ ] **`--out-dir` 不存在时裸抛 FileNotFoundError** — 工具无 mkdir；编译侧 `builder.py:149` 有 `mkdir(parents=True, exist_ok=True)` 对照实现 [tools/make_test_page.py:160] — deferred, pre-existing。复核：仍未处理。
- [ ] **LF/CRLF 幻影修改** — `src/jianzipu/core/library.py`、`src/jianzipu/extract/build.py` 永久显示 modified 但内容 diff 为空；仓库无 `.gitattributes`，建议补 `* text=auto` + 显式 eol 规则根治 — deferred, pre-existing。复核：根因仍在（仍无 `.gitattributes`），当前工作区未复现。

## 已处理

- [x] **README.md:25 "including FFT and OFT" → TTF/OTF 笔误** — deferred, pre-existing（diff 范围外，验证时顺带发现）。2026-12-08 已修正。
