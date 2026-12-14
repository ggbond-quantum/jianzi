"""全链路验收（Spec:564，自动化部分）：界面操作 → 保存 → 编译 → 发布校验。

【人工】Word 核对（O-8）归客户，不在本组。
"""

import hashlib
import os
import subprocess
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from pathlib import Path

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from fontTools.ttLib import TTFont

from jianzipu.compile.builder import build_font
from jianzipu.core.synthesis import normalize_contours, place_components
from test_preview_editing import device_point
from test_preview_transforms import move_to, press_at, release_at


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def file_hash(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drag_row(window, dx=40, dy=20, gx=60, gy=60):
    panel = window._panel
    press_at(panel, device_point(panel, gx, gy))
    move_to(panel, device_point(panel, gx + dx, gy + dy))
    release_at(panel, device_point(panel, gx + dx, gy + dy))


def do_scale(window):
    preview = window._panel._preview
    corner = [
        pos for kind, signs, pos in preview._handles() if kind == "scale" and signs == (1, 1)
    ][0]
    press_at(window._panel, corner)
    move_to(window._panel, corner + QPointF(30, 20))
    release_at(window._panel, corner + QPointF(30, 20))


def do_rotate(window):
    preview = window._panel._preview
    handle = [pos for kind, _s, pos in preview._handles() if kind == "rotate"][0]
    row = window._panel.current_rows()[0]
    center = device_point(
        window._panel,
        row.dist_x + row.dist_width / 2,
        row.dist_y + row.dist_height / 2,
    )
    press_at(window._panel, handle)
    move_to(window._panel, center + QPointF(120, 0))
    release_at(window._panel, center + QPointF(120, 0))


# ---- 全链路 1：自定义库工作副本上全部编辑操作 + 另存临时路径 + 哈希不变 ----


def test_full_chain_custom_ops_save_as_and_hashes(tmp_path, qapp):
    from test_main_window_editing import make_window

    window, style, custom = make_window(
        tmp_path, custom_rows=[(1, 1, 50, 50, 100, 100), (2, 2, 150, 50, 100, 100)]
    )
    raw = style.parent / ".raw"  # R2-5①：.raw 哨兵，前后哈希必须相同
    raw.write_bytes(b"raw-sentinel")
    raw_before = file_hash(raw)
    style_before = file_hash(style)
    custom_before = file_hash(custom)
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        # 拖动
        drag_row(window)
        # 缩放 / 旋转（当前选中行）
        window._panel.select_row(window._session.entry_editor("大七").rows()[0].row_id)
        do_scale(window)
        window._panel.select_row(window._session.entry_editor("大七").rows()[0].row_id)
        do_rotate(window)
        # 新增
        assert window._add_to_current_entry(1)
        # 删除（删掉新增行）
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[2].row_id)
        window._run_menu_action(("delete",))
        # 四种层级操作
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        for direction in ("up", "down", "front", "back"):
            window._run_menu_action(("layer", direction))
        # 保存到临时路径（用户磁盘原文件不写入）
        saved = tmp_path / "saved.sqlite"
        window.save_custom_as(saved)
        assert saved.exists()
        assert file_hash(custom) == custom_before  # 用户自定义库原文件不变
        assert file_hash(style) == style_before  # 风格库文件不变
        assert file_hash(raw) == raw_before  # .raw 哨兵不变
    finally:
        window.close()


# ---- 全链路 2/3：只加载风格库 → 编辑 → 挑选 → 保存 → 编译成功 ----


def test_full_chain_style_only_edit_pick_save_compile(tmp_path, qapp):
    from test_temp_editing import make_temp_window, pick_via_button

    window, style, prompts = make_temp_window(tmp_path)
    raw = style.parent / ".raw"  # R2-5①：.raw 哨兵
    raw.write_bytes(b"raw-sentinel")
    raw_before = file_hash(raw)
    style_before = file_hash(style)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)  # 首次提示 → 物化
        assert prompts == ["大換七"]
        window._show_entry("大七", window._libraries[0])  # 切走
        window._show_entry("大换七", window._libraries[0])  # 再回来
        assert window._panel.current_item().is_temp
        # 挑选（无自定义库 → 新建）
        window._ask_pick_target = lambda: "new"
        window._choose_new_custom_path = lambda: tmp_path / "chain.sqlite"
        pick_via_button(window)
        assert window._session.library is not None
        assert not window._temp.has_entry("大换七")
        # 保存 + 编译
        window.save_custom_library()
        result = build_font(
            window._session.saved_path, tmp_path / "out", formats=("ttf",)
        )
        assert result.ttf_path.exists()
        assert file_hash(style) == style_before  # 风格库文件不变
        assert file_hash(raw) == raw_before  # .raw 哨兵不变
    finally:
        window.close()


# ---- 全链路 4：make_test_page 各项校验失败数为 0 ----


def test_full_chain_make_test_page_zero_failures(tmp_path, qapp):
    from test_main_window_editing import make_window

    window, style, custom = make_window(tmp_path)  # 含 3–6 字编码（样张需要）
    try:
        window._show_entry("大七六就挑四", None)
        editor = window._session.entry_editor("大七六就挑四")
        editor.rotate(editor.rows()[0].row_id, 30)
        saved = tmp_path / "gate.sqlite"
        window.save_custom_as(saved)
    finally:
        window.close()
    result = build_font(saved, tmp_path / "out", formats=("ttf",))
    (tmp_path / "page").mkdir()  # 工具不自建输出目录
    tool = Path(__file__).resolve().parent.parent / "tools" / "make_test_page.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(tool),
            "--ttf", str(result.ttf_path),
            "--mapping", str(result.mapping_path),
            "--out-dir", str(tmp_path / "page"),
        ],
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert proc.returncode == 0, proc.stderr
    for line in proc.stdout.splitlines():
        if "失败" in line:
            assert "失败 0" in line, proc.stdout
    assert "可安装性校验（GDI）: 接受" in proc.stdout  # Windows GDI 门禁


# ---- 全链路 5：编译字形与 core.synthesis 合成一致 ----


def test_full_chain_glyph_matches_synthesis(tmp_path, qapp):
    from test_main_window_editing import make_window

    window, style, custom = make_window(
        tmp_path, custom_rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        do_scale(window)
        window._panel.select_row(window._session.entry_editor("大七").rows()[0].row_id)
        do_rotate(window)
        saved = tmp_path / "glyph.sqlite"
        window.save_custom_as(saved)
    finally:
        window.close()

    from jianzipu.core.library import JianziLibrary

    lib = JianziLibrary.load(saved)
    try:
        placements = lib.placements("大七")
        components = lib.components()
    finally:
        lib.close()
    result = build_font(saved, tmp_path / "out", formats=("ttf",))
    font = TTFont(result.ttf_path)
    name = f"uni{result.mapping['大七']:04X}"

    placed = place_components(placements, components)
    expected_contours = normalize_contours(placed)

    glyf = font["glyf"]
    coords, end_pts, _flags = glyf[name].getCoordinates(glyf)
    assert len(end_pts) == len(expected_contours)  # 轮廓数量相同

    s = 1000 * (1 - 2 * 0.05) / 350

    def to_font(x, y):
        return (50 + x * s, 950 - y * s)

    boxes = [p.bbox() for p in placed]  # (xmin, xmax, ymin, ymax)
    xmin = min(b[0] for b in boxes)
    xmax = max(b[1] for b in boxes)
    ymin = min(b[2] for b in boxes)
    ymax = max(b[3] for b in boxes)
    expected = [to_font(xmin, ymax), to_font(xmax, ymin)]
    got = [
        (min(x for x, _ in coords), min(y for _, y in coords)),
        (max(x for x, _ in coords), max(y for _, y in coords)),
    ]
    for (gx, gy), (ex, ey) in zip(got, expected):
        assert abs(gx - ex) <= 1  # 包围盒差 ≤1 字体单位
        assert abs(gy - ey) <= 1
