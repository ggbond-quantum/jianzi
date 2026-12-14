"""中栏预览的部件编辑交互测试（offscreen）：命中、逐行渲染、拖动、选择、键盘。

面板直接注入 EntryEditor（主窗口经 CustomSession.entry_editor 提供），
不经过 MainWindow；主窗口级接线在 test_main_window_editing.py 覆盖。
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QLabel

from jianzipu.core.editing import EntryEditor
from jianzipu.core.library import JianziLibrary
from jianzipu.gui.preview import (
    GRID,
    PreviewPanel,
    RowShape,
    VersionItem,
    hit_row,
    out_of_bounds_count,
)
from test_editing import disk_rows, make_edit_db

OVERLAP_ROWS = [
    # (Seq, StrokeID, DistX, DistY, DistWidth, DistHeight)
    (1, 1, 50, 50, 150, 150),
    (2, 2, 100, 100, 150, 150),
]


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def _mouse(event_type, pos, button, buttons=Qt.MouseButton.NoButton):
    return QMouseEvent(event_type, pos, pos, button, buttons, Qt.KeyboardModifier.NoModifier)


def _key(key, modifiers=Qt.KeyboardModifier.NoModifier):
    return QKeyEvent(QEvent.Type.KeyPress, key, modifiers)


def make_panel(tmp_path, *, rows=None, components=None, with_editor=True, name="custom.sqlite"):
    path = make_edit_db(tmp_path / name, rows=rows, components=components)
    lib = JianziLibrary.load(path)
    item = VersionItem(entry=lib.find("大七")[0], library=lib, is_custom=True)
    panel = PreviewPanel(lambda *a: None)
    writes: list[int] = []
    editor = EntryEditor(path, "大七", on_write=lambda: writes.append(1))
    panel.show_versions([item], 0)
    if with_editor:
        panel.set_editor(editor)
    panel.resize(350, 446)  # 底部操作区固定 96 → 预览约 350×350，scale=1
    panel.show()
    QApplication.processEvents()
    return panel, editor, writes, lib, path


def device_point(panel, gx, gy):
    preview = panel._preview
    ox, oy, side = preview._viewport()
    scale = side / GRID
    return QPointF(ox, oy) + preview._pan + preview._zoom * QPointF(gx * scale, gy * scale)


def press(panel, gx, gy, button=Qt.MouseButton.LeftButton):
    pos = device_point(panel, gx, gy)
    panel._preview.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, pos, button, button))


def move(panel, gx, gy, buttons=Qt.MouseButton.LeftButton):
    pos = device_point(panel, gx, gy)
    panel._preview.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, buttons))


def release(panel, gx, gy, button=Qt.MouseButton.LeftButton):
    pos = device_point(panel, gx, gy)
    panel._preview.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease, pos, button))


# ---- 纯函数：命中与越界 ----


def test_hit_row_rect_containment(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path)
    try:
        rows = editor.rows()
        bottom = rows[0]
        # 矩形内部（包括轮廓孔洞位置）与边界都算命中
        assert hit_row(rows, (bottom.dist_x + 5, bottom.dist_y + 5)) == bottom.row_id
        assert hit_row(rows, (bottom.dist_x, bottom.dist_y)) == bottom.row_id
        assert hit_row(rows, (bottom.dist_x + bottom.dist_width,
                              bottom.dist_y + bottom.dist_height)) == bottom.row_id
        assert hit_row(rows, (5, 340)) is None  # 空白
    finally:
        panel.close()
        lib.close()


def test_hit_row_multi_hit_prefers_largest_seq(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        rows = editor.rows()
        assert hit_row(rows, (120, 120)) == rows[1].row_id  # 重叠处取 Seq 最大
        assert hit_row(rows, (60, 60)) == rows[0].row_id    # 只命中底层
    finally:
        panel.close()
        lib.close()


def test_out_of_bounds_count(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path)
    try:
        assert out_of_bounds_count(editor.rows()) == 0
    finally:
        panel.close()
        lib.close()
    path2 = make_edit_db(
        tmp_path / "oob.sqlite",
        rows=[(1, 1, -5, 10, 100, 100), (2, 2, 300, 10, 100, 100)],
    )
    lib2 = JianziLibrary.load(path2)
    editor2 = EntryEditor(path2, "大七")
    try:
        assert out_of_bounds_count(editor2.rows()) == 2
    finally:
        lib2.close()
    path3 = make_edit_db(tmp_path / "edge.sqlite", rows=[(1, 1, 250, 250, 100, 100)])
    lib3 = JianziLibrary.load(path3)
    editor3 = EntryEditor(path3, "大七")
    try:
        assert out_of_bounds_count(editor3.rows()) == 0  # 恰好压线不算越界
    finally:
        lib3.close()


# ---- 逐行渲染 ----


def test_per_row_render_matches_merged_pixels(tmp_path, qapp):
    panel_new, editor, writes, lib, path = make_panel(tmp_path)
    panel_old, _, _, lib_old, _ = make_panel(tmp_path, with_editor=False, name="merged.sqlite")
    try:
        img_new = panel_new._preview.grab().toImage()
        img_old = panel_old._preview.grab().toImage()
        assert img_new.size() == img_old.size()
        assert img_new == img_old
    finally:
        panel_new.close()
        panel_old.close()
        lib.close()
        lib_old.close()


def test_missing_outline_row_degrades_to_dashed_only(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 30, 1, 138, 145), (2, 99, 169, 1, 162, 130)]
    )
    try:
        shapes = panel._preview._shapes
        assert shapes is not None and len(shapes) == 2
        assert shapes[0].paths is not None
        assert shapes[1].paths is None  # 缺轮廓 → 虚线框占位
        labels = [label.text() for label in panel.findChildren(QLabel)]
        assert not any("缺少构件数据" in text for text in labels)
    finally:
        panel.close()
        lib.close()


# ---- 选择 ----


def test_left_click_selects_and_blank_deselects(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        rows = editor.rows()
        press(panel, 120, 120)
        release(panel, 120, 120)
        assert panel.selected_row() == rows[1].row_id
        press(panel, 5, 340)
        release(panel, 5, 340)
        assert panel.selected_row() is None
        assert writes == []  # 选择/取消选择不写库
    finally:
        panel.close()
        lib.close()


def test_right_click_selects_component_blank_keeps(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        rows = editor.rows()
        press(panel, 60, 60)
        release(panel, 60, 60)
        assert panel.selected_row() == rows[0].row_id
        press(panel, 5, 340, Qt.MouseButton.RightButton)
        release(panel, 5, 340, Qt.MouseButton.RightButton)
        assert panel.selected_row() == rows[0].row_id  # 右键空白保留选中
        press(panel, 120, 120, Qt.MouseButton.RightButton)
        release(panel, 120, 120, Qt.MouseButton.RightButton)
        assert panel.selected_row() == rows[1].row_id  # 右键部件先选中
        assert writes == []
    finally:
        panel.close()
        lib.close()


def test_selection_frame_drawn_outside_rect(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        base = panel._preview.grab().toImage()
        panel.select_row(editor.rows()[0].row_id)
        QApplication.processEvents()
        selected = panel._preview.grab().toImage()
        assert base != selected  # 选中线框可见
    finally:
        panel.close()
        lib.close()


def test_refresh_keeps_existing_selection_clears_gone(tmp_path, qapp):
    # 第 3 行保证两次 remove 后条目仍留 1 个部件（「至少保留 1 个部件」，D9-T4 / I2）
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=OVERLAP_ROWS + [(3, 1, 200, 200, 100, 100)]
    )
    try:
        rows = editor.rows()
        panel.select_row(rows[1].row_id)
        editor.remove(rows[0].row_id)
        panel.refresh_rows()
        assert panel.selected_row() == rows[1].row_id  # 仍在 → 保留
        editor.remove(rows[1].row_id)
        panel.refresh_rows()
        assert panel.selected_row() is None            # 不在 → 清空
        editor.undo()
        panel.refresh_rows()
        assert panel.selected_row() is None            # 重新出现不自动选中
    finally:
        panel.close()
        lib.close()


def test_version_switch_hides_and_restores_selection(tmp_path, qapp):
    """对照视图隐藏线框、按 row_id 保留选中（TD-4 同编辑器内）；切回恢复。"""
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    temp_path = make_edit_db(tmp_path / "temp.sqlite", rows=OVERLAP_ROWS)
    temp_lib = JianziLibrary.load(temp_path)
    try:
        item = panel.current_item()
        temp_item = VersionItem(
            entry=temp_lib.find("大七")[0], library=temp_lib, is_custom=False, is_temp=True
        )
        style_item = VersionItem(entry=item.entry, library=lib, is_custom=False)
        row_id = editor.rows()[0].row_id
        panel.show_versions([item, temp_item, style_item], 0)
        panel.select_row(row_id)
        panel.set_current(2)  # 对照视图（有临时版本）：不显示线框
        assert panel._preview._selected_row is None
        assert panel.selected_row() == row_id         # 面板仍记住这一行
        panel.set_current(0)  # 切回自定义版本：恢复线框
        assert panel._preview._selected_row == row_id  # 切回恢复
    finally:
        panel.close()
        temp_lib.close()
        lib.close()


# ---- 拖动 ----


def test_drag_writes_only_on_release_with_integer_delta(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        rows = editor.rows()
        target = rows[0]
        press(panel, 70, 70)
        assert writes == []  # 按下不写
        move(panel, 87.4, 90.6)
        assert writes == []  # 拖动期间不写
        release(panel, 87.4, 90.6)
        assert writes == [1]
        after = disk_rows(path, "大七")
        assert after[0] == (1, 1, 50 + 17, 50 + 21, 150, 150)  # round(17.4)=17, round(20.6)=21
        assert after[1] == (2, 2, 100, 100, 150, 150)          # 其余行不变
        assert editor.can_undo()
    finally:
        panel.close()
        lib.close()


def test_drag_zero_displacement_no_write(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        before = disk_rows(path, "大七")
        press(panel, 70, 70)
        release(panel, 70, 70)
        assert writes == []
        assert not editor.can_undo()
        assert disk_rows(path, "大七") == before
    finally:
        panel.close()
        lib.close()


def test_drag_preview_matches_rerender_pixels(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        press(panel, 70, 70)
        move(panel, 93, 84)
        QApplication.processEvents()
        during = panel._preview.grab().toImage()
        release(panel, 93, 84)
        QApplication.processEvents()
        after = panel._preview.grab().toImage()
        assert during == after
    finally:
        panel.close()
        lib.close()


def test_drag_under_zoom_and_pan(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        preview = panel._preview
        preview._zoom = 2.0
        preview._pan = QPointF(30, 20)
        press(panel, 70, 70)
        # 设备坐标 +40px → 网格位移 40 / (zoom × scale) = 20
        pos = device_point(panel, 70, 70) + QPointF(40, 0)
        preview.mouseMoveEvent(
            _mouse(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
        )
        preview.mouseReleaseEvent(
            _mouse(QEvent.Type.MouseButtonRelease, pos, Qt.MouseButton.LeftButton)
        )
        after = disk_rows(path, "大七")
        assert after[0] == (1, 1, 70, 50, 150, 150)
    finally:
        panel.close()
        lib.close()


def test_middle_drag_still_pans_with_rows(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        preview = panel._preview
        start = device_point(panel, 70, 70)
        preview.mousePressEvent(
            _mouse(QEvent.Type.MouseButtonPress, start, Qt.MouseButton.MiddleButton,
                   Qt.MouseButton.MiddleButton)
        )
        preview.mouseMoveEvent(
            _mouse(QEvent.Type.MouseMove, start + QPointF(25, 15), Qt.MouseButton.NoButton,
                   Qt.MouseButton.MiddleButton)
        )
        assert preview._pan == QPointF(25, 15)
        preview.mouseReleaseEvent(
            _mouse(QEvent.Type.MouseButtonRelease, start + QPointF(25, 15),
                   Qt.MouseButton.MiddleButton)
        )
        assert writes == []  # 平移不写库
    finally:
        panel.close()
        lib.close()


# ---- 键盘 ----


def send_key(panel, key, modifiers=Qt.KeyboardModifier.NoModifier):
    QApplication.sendEvent(panel._preview, _key(key, modifiers))


def test_tab_cycles_selection_with_wrap(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        rows = editor.rows()
        panel._preview.setFocus()
        send_key(panel, Qt.Key.Key_Tab)
        assert panel.selected_row() == rows[0].row_id  # 无选中 → 第 1 层
        send_key(panel, Qt.Key.Key_Tab)
        assert panel.selected_row() == rows[1].row_id
        send_key(panel, Qt.Key.Key_Tab)
        assert panel.selected_row() == rows[0].row_id  # 顶层回绕到底层
        send_key(panel, Qt.Key.Key_Backtab)
        assert panel.selected_row() == rows[1].row_id  # 底层回绕到顶层
        assert writes == []
    finally:
        panel.close()
        lib.close()


def test_tab_on_empty_entry_does_nothing(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=[])
    try:
        panel._preview.setFocus()
        send_key(panel, Qt.Key.Key_Tab)
        send_key(panel, Qt.Key.Key_Backtab)
        assert panel.selected_row() is None
        assert writes == []
    finally:
        panel.close()
        lib.close()


def test_delete_key_emits_delete_requested(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        seen = []
        panel.delete_requested.connect(lambda: seen.append(1))
        panel._preview.setFocus()
        send_key(panel, Qt.Key.Key_Delete)
        assert seen == [1]
        assert writes == []  # 删除决策在主窗口，预览只发请求
    finally:
        panel.close()
        lib.close()


def test_shift_f10_emits_context_menu(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        seen = []
        panel.history_menu_requested.connect(lambda pos: seen.append(pos))
        panel._preview.setFocus()
        send_key(panel, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
        assert len(seen) == 1
    finally:
        panel.close()
        lib.close()


def test_arrow_keys_do_not_move(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        before = disk_rows(path, "大七")
        panel._preview.setFocus()
        panel.select_row(editor.rows()[0].row_id)
        for key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            send_key(panel, key)
        assert disk_rows(path, "大七") == before
        assert writes == []
    finally:
        panel.close()
        lib.close()
