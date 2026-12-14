"""中栏变换手势测试（offscreen）：手柄、手势状态机、旋转感知命中、状态栏反馈。

面板直接注入 EntryEditor（同 test_preview_editing 的用法）；复用其 make_panel 与
坐标助手。缩放/旋转的手势几何在 gui（D12），取整与锚点修正在 core（D11）。
"""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from jianzipu.core.editing import EntryEditor
from jianzipu.core.library import JianziLibrary
from jianzipu.gui.preview import GRID, PreviewPanel, VersionItem
from test_editing import disk_rotation, disk_rows, make_edit_db
from test_preview_editing import (
    OVERLAP_ROWS,
    device_point,
    make_panel,
    press,
    release,
    send_key,
)

SIZED_ROWS = [(1, 1, 50, 50, 100, 50)]  # 100×50 非正方形，区分等比与自由
ROTATED_ROW = [(1, 1, 50, 50, 200, 50)]  # 200×50，转 90° 后命中区显著变化


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def _mouse_mod(event_type, pos, button, buttons, modifiers):
    return QMouseEvent(event_type, pos, pos, button, buttons, modifiers)


def press_at(panel, device_pos, button=Qt.MouseButton.LeftButton, modifiers=Qt.KeyboardModifier.NoModifier):
    panel._preview.mousePressEvent(
        _mouse_mod(QEvent.Type.MouseButtonPress, device_pos, button, button, modifiers)
    )


def move_to(panel, device_pos, buttons=Qt.MouseButton.LeftButton, modifiers=Qt.KeyboardModifier.NoModifier):
    panel._preview.mouseMoveEvent(
        _mouse_mod(QEvent.Type.MouseMove, device_pos, Qt.MouseButton.NoButton, buttons, modifiers)
    )


def release_at(panel, device_pos, button=Qt.MouseButton.LeftButton, modifiers=Qt.KeyboardModifier.NoModifier):
    panel._preview.mouseReleaseEvent(
        _mouse_mod(QEvent.Type.MouseButtonRelease, device_pos, button, button, modifiers)
    )


def corner_device(panel, row, sx, sy):
    """行矩形的 (±1, ±1) 角（0° 时即手柄中心）的设备坐标。"""
    gx = row.dist_x + (row.dist_width if sx > 0 else 0)
    gy = row.dist_y + (row.dist_height if sy > 0 else 0)
    return device_point(panel, gx, gy)


# ---- 手柄出现与只读 ----


def test_handles_appear_only_when_selected_and_editable(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        preview = panel._preview
        assert preview._handles() == []  # 未选中：无手柄
        panel.select_row(editor.rows()[0].row_id)
        kinds = [kind for kind, _signs, _pos in preview._handles()]
        assert kinds.count("scale") == 4
        assert kinds.count("rotate") == 1

        item = panel.current_item()
        style_item = VersionItem(entry=item.entry, library=lib, is_custom=False)
        panel.show_versions([item, style_item], 0)
        panel.set_current(1)  # armed 风格版本（无临时版本）：选中后有手柄（Spec:381）
        kinds = [kind for kind, _signs, _pos in preview._handles()]
        assert kinds.count("scale") == 4 and kinds.count("rotate") == 1
        # 对照视图（有临时版本）：无手柄（§10.5 重定）
        from test_editing import make_edit_db
        from jianzipu.core.library import JianziLibrary

        temp_path = make_edit_db(tmp_path / "temp.sqlite", rows=OVERLAP_ROWS)
        temp_lib = JianziLibrary.load(temp_path)
        try:
            temp_item = VersionItem(
                entry=temp_lib.find("大七")[0], library=temp_lib, is_custom=False, is_temp=True
            )
            panel.show_versions([item, temp_item, style_item], 0)
            panel.set_current(2)
            assert preview._handles() == []
        finally:
            temp_lib.close()
    finally:
        panel.close()
        lib.close()


def test_handle_screen_size_independent_of_zoom(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=OVERLAP_ROWS)
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        preview._zoom = 2.0
        preview._pan = QPointF(30, 20)
        # 手柄仍画在（随视口变换的）角上；恒定的是屏幕尺寸与命中半径
        row = editor.rows()[0]
        scale_handles = [pos for kind, _signs, pos in preview._handles() if kind == "scale"]
        assert corner_device(panel, row, -1, -1) in scale_handles
        assert corner_device(panel, row, 1, 1) in scale_handles
    finally:
        panel.close()
        lib.close()


# ---- 手柄命中优先 ----


def test_corner_handle_press_scales_not_moves(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        preview = panel._preview
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)  # 角手柄中心（也是部件矩形角）
        press_at(panel, corner)
        assert preview._gesture == "scale"  # 手柄优先：不开始拖动
        assert panel.selected_row() == row.row_id  # 不改变选中
        release_at(panel, corner)
        assert writes == []  # 未移动松开：三无
        assert not editor.can_undo()
        assert disk_rows(path, "大七") == [(1, 1, 50, 50, 100, 50)]
    finally:
        panel.close()
        lib.close()


def test_rotation_handle_press_rotates_not_moves(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        preview = panel._preview
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        handle = [pos for kind, _s, pos in preview._handles() if kind == "rotate"][0]
        press_at(panel, handle)
        assert preview._gesture == "rotate"
        release_at(panel, handle)
        assert writes == []  # 无角度变化：三无
    finally:
        panel.close()
        lib.close()


# ---- 缩放手势 ----


def test_scale_free_stretch_with_shift_and_proportional_default(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        preview = panel._preview
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)
        # 拖到局部 (200, 60)：自由拉伸 = 200×60；等比（k=max(2,1.2)=2）= 200×100
        target = device_point(panel, 50 + 200, 50 + 60)

        press_at(panel, corner)
        move_to(panel, target, modifiers=Qt.KeyboardModifier.ShiftModifier)
        release_at(panel, target, modifiers=Qt.KeyboardModifier.ShiftModifier)
        assert disk_rows(path, "大七") == [(1, 1, 50, 50, 200, 60)]  # Shift 自由拉伸
        assert writes == [1]

        editor.undo()
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        corner = corner_device(panel, editor.rows()[0], 1, 1)
        press_at(panel, corner)
        move_to(panel, target)
        release_at(panel, target)
        assert disk_rows(path, "大七") == [(1, 1, 50, 50, 200, 100)]  # 默认等比
    finally:
        panel.close()
        lib.close()


def test_scale_keeps_opposite_corner_anchor(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)  # 拖右下 → 左上 (50,50) 为锚
        target = device_point(panel, 250, 110)
        press_at(panel, corner)
        move_to(panel, target)
        release_at(panel, target)
        after = disk_rows(path, "大七")[0]
        assert (after[2], after[3]) == (50, 50)  # 锚点角不动
        assert (after[4], after[5]) == (200, 100)  # 等比 k=2
    finally:
        panel.close()
        lib.close()


def test_scale_noop_when_rounded_size_unchanged(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)
        # Shift 自由拉伸到 100.4×50.4 → 取整后与拖动前相同：三无
        target = device_point(panel, 50 + 100.4, 50 + 50.4)
        press_at(panel, corner)
        move_to(panel, target, modifiers=Qt.KeyboardModifier.ShiftModifier)
        release_at(panel, target, modifiers=Qt.KeyboardModifier.ShiftModifier)
        assert writes == []
        assert not editor.can_undo()
        assert disk_rows(path, "大七") == [(1, 1, 50, 50, 100, 50)]
    finally:
        panel.close()
        lib.close()


# ---- 旋转手势 ----


def _rotation_handle_device(panel, editor):
    return [pos for kind, _s, pos in panel._preview._handles() if kind == "rotate"][0]


def test_rotate_free_and_shift_snaps_to_15(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        center = device_point(panel, 50 + 50, 50 + 25)  # 矩形中心 (100, 75)
        handle = _rotation_handle_device(panel, editor)

        # 自由旋转：从上方手柄（−90°）拖到右方（0°）→ +90°；再拖到 88.3° 位置取整 88
        press_at(panel, handle)
        move_to(panel, center + QPointF(100, 0))
        release_at(panel, center + QPointF(100, 0))
        assert disk_rotation(path, "大七") == [(1, 90)]
        assert writes == [1]

        editor.undo()
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        press_at(panel, handle)
        # 角度 ≈ 88.3° 的方向（相对起点 −90°）：temp ≈ 178.3 → 无吸附取整 178
        theta = math.radians(88.3)
        move_to(panel, center + QPointF(100 * math.cos(theta), 100 * math.sin(theta)))
        release_at(panel, center + QPointF(100 * math.cos(theta), 100 * math.sin(theta)))
        assert disk_rotation(path, "大七") == [(1, 178)]  # 自由：不吸附 15°

        editor.undo()
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        press_at(panel, handle)
        move_to(
            panel,
            center + QPointF(100 * math.cos(theta), 100 * math.sin(theta)),
            modifiers=Qt.KeyboardModifier.ShiftModifier,
        )
        release_at(
            panel,
            center + QPointF(100 * math.cos(theta), 100 * math.sin(theta)),
            modifiers=Qt.KeyboardModifier.ShiftModifier,
        )
        assert disk_rotation(path, "大七") == [(1, 180)]  # Shift：15° 吸附
    finally:
        panel.close()
        lib.close()


def test_rotate_noop_when_angle_unchanged(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        handle = _rotation_handle_device(panel, editor)
        press_at(panel, handle)
        move_to(panel, handle)  # 未动
        release_at(panel, handle)
        assert writes == []
        assert disk_rotation(path, "大七") == [(1, 0)]
    finally:
        panel.close()
        lib.close()


# ---- Esc 取消 ----


def test_esc_cancels_gesture_three_nothing(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)
        press_at(panel, corner)
        move_to(panel, device_point(panel, 250, 110))
        send_key(panel, Qt.Key.Key_Escape)
        assert panel._preview._gesture is None
        release_at(panel, device_point(panel, 250, 110))
        assert writes == [] and not editor.can_undo()  # 不写、不脏、无步
        assert disk_rows(path, "大七") == [(1, 1, 50, 50, 100, 50)]
    finally:
        panel.close()
        lib.close()


# ---- 旋转感知命中 ----


def test_rotated_hit_testing_uses_local_frame(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=ROTATED_ROW)
    try:
        rows = editor.rows()
        panel.select_row(rows[0].row_id)
        editor.rotate(rows[0].row_id, 90)
        panel.refresh_rows()
        # (50,50,200,50) 绕中心 (150,75) 转 90° → 局部命中判据
        press_at(panel, device_point(panel, 150, 0))   # 旋转后矩形内、原矩形外
        release_at(panel, device_point(panel, 150, 0))
        assert panel.selected_row() == rows[0].row_id
        press_at(panel, device_point(panel, 5, 340))   # 空白
        release_at(panel, device_point(panel, 5, 340))
        assert panel.selected_row() is None
        press_at(panel, device_point(panel, 240, 75))  # 原矩形内、旋转后矩形外
        release_at(panel, device_point(panel, 240, 75))
        assert panel.selected_row() is None
        assert writes == [1]  # 只有 rotate 写过一次
    finally:
        panel.close()
        lib.close()


# ---- 状态栏反馈 ----


def test_status_signals_during_scale_and_rotate(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        seen: list[str] = []
        panel.transform_feedback.connect(seen.append)
        row = editor.rows()[0]
        panel.select_row(row.row_id)
        corner = corner_device(panel, row, 1, 1)
        target = device_point(panel, 250, 110)
        press_at(panel, corner)
        move_to(panel, target)
        assert any(text.startswith("宽 ") and "× 高 " in text for text in seen)
        release_at(panel, target)
        assert seen[-1] == ""  # 手势结束清空

        seen.clear()
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        center = device_point(panel, 100, 75)
        press_at(panel, handle)
        move_to(panel, center + QPointF(100, 0))
        assert any(text.startswith("旋转 ") and text.endswith("°") for text in seen)
        release_at(panel, center + QPointF(100, 0))
        assert seen[-1] == ""
    finally:
        panel.close()
        lib.close()


# ---- 中键平移共存 ----


def test_middle_pan_still_works_with_handles_visible(tmp_path, qapp):
    from test_preview_editing import _mouse
    from PySide6.QtCore import QEvent

    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        assert preview._handles()  # 手柄可见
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
        assert writes == []
    finally:
        panel.close()
        lib.close()


# ---- CR-2：旋转部件的缩放锚点与松开逐像素 ----


def test_scale_on_rotated_row_keeps_screen_anchor(tmp_path, qapp):
    import math

    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        preview = panel._preview
        row = editor.rows()[0]
        editor.rotate(row.row_id, 90)
        panel.refresh_rows()
        panel.select_row(row.row_id)
        row = editor.rows()[0]
        sx, sy = 1, 1  # 拖右下角
        theta = math.radians(90)
        cx0, cy0 = row.dist_x + row.dist_width / 2, row.dist_y + row.dist_height / 2
        anchor = (
            cx0 - sx * row.dist_width / 2 * math.cos(theta) + sy * row.dist_height / 2 * math.sin(theta),
            cy0 - sx * row.dist_width / 2 * math.sin(theta) - sy * row.dist_height / 2 * math.cos(theta),
        )
        corner = [pos for kind, signs, pos in preview._handles() if kind == "scale" and signs == (sx, sy)][0]
        press_at(panel, corner)
        move_to(panel, corner + QPointF(60, -40))
        # 手势期：可视矩形的锚点角屏幕位置不动（CR-2 修复点）
        x, y, w, h, rot = preview._visual_row()
        cx, cy = x + w / 2, y + h / 2
        got = (
            cx - sx * w / 2 * math.cos(theta) + sy * h / 2 * math.sin(theta),
            cy - sx * w / 2 * math.sin(theta) - sy * h / 2 * math.cos(theta),
        )
        assert abs(got[0] - anchor[0]) <= 0.5
        assert abs(got[1] - anchor[1]) <= 0.5
        release_at(panel, corner + QPointF(60, -40))
        # 松开提交后：锚点仍不动（与 core.scale 同式）
        after = editor.rows()[0]
        cx2, cy2 = after.dist_x + after.dist_width / 2, after.dist_y + after.dist_height / 2
        got2 = (
            cx2 - sx * after.dist_width / 2 * math.cos(theta) + sy * after.dist_height / 2 * math.sin(theta),
            cy2 - sx * after.dist_width / 2 * math.sin(theta) - sy * after.dist_height / 2 * math.cos(theta),
        )
        assert abs(got2[0] - anchor[0]) <= 1
        assert abs(got2[1] - anchor[1]) <= 1
    finally:
        panel.close()
        lib.close()


def test_scale_release_preview_matches_rerender_pixels(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        preview = panel._preview
        editor.rotate(editor.rows()[0].row_id, 30)
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        row = editor.rows()[0]
        corner = [pos for kind, signs, pos in preview._handles() if kind == "scale" and signs == (1, 1)][0]
        target = corner + QPointF(40, 25)
        press_at(panel, corner)
        move_to(panel, target)
        QApplication.processEvents()
        during = preview.grab().toImage()
        release_at(panel, target)
        QApplication.processEvents()
        after = preview.grab().toImage()
        assert during == after  # 松开瞬间与重渲染逐像素一致
    finally:
        panel.close()
        lib.close()


def test_rotate_release_preview_matches_rerender_pixels(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        center = device_point(panel, 100, 75)
        press_at(panel, handle)
        move_to(panel, center + QPointF(80, 30))
        QApplication.processEvents()
        during = preview.grab().toImage()
        release_at(panel, center + QPointF(80, 30))
        QApplication.processEvents()
        after = preview.grab().toImage()
        assert during == after
    finally:
        panel.close()
        lib.close()


def test_rotate_esc_cancels_three_nothing(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        center = device_point(panel, 100, 75)
        press_at(panel, handle)
        move_to(panel, center + QPointF(80, 30))
        send_key(panel, Qt.Key.Key_Escape)
        release_at(panel, center + QPointF(80, 30))
        assert writes == [] and not editor.can_undo()
        assert disk_rotation(path, "大七") == [(1, 0)]
    finally:
        panel.close()
        lib.close()


def test_rotate_missing_outline_row_works(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 99, 50, 50, 100, 50)]  # 缺轮廓：虚线框行
    )
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        assert preview._shapes[0].paths is None
        handle = _rotation_handle_device(panel, editor)
        center = device_point(panel, 100, 75)
        press_at(panel, handle)
        move_to(panel, center + QPointF(100, 0))
        release_at(panel, center + QPointF(100, 0))
        assert disk_rotation(path, "大七") == [(1, 90)]  # 虚线框同样可旋转
    finally:
        panel.close()
        lib.close()


# ---- CR-5：旋转手势跨 ±180° 累计 ----


def test_rotate_drag_past_180_accumulates(tmp_path, qapp):
    import math

    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 50)]
    )
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        center = device_point(panel, 100, 75)
        press_at(panel, handle)
        # 逐帧绕中心拖过 180°：0° → 90° → 179° → 181°（显示为 −179°）
        for angle in (0, 90, 179, -179):
            theta = math.radians(angle)
            move_to(panel, center + QPointF(100 * math.cos(theta), 100 * math.sin(theta)))
        # 跨帧累计（unwrap）：目标角连续累到 +271°，不折返 −89°（CR-5）
        assert abs(preview._rotate_degrees - 271) < 1
        release_at(panel, center + QPointF(100 * math.cos(math.radians(-179)), 100 * math.sin(math.radians(-179))))
        assert disk_rotation(path, "大七") == [(1, 271)]
    finally:
        panel.close()
        lib.close()


# ---- CR-9：退化尺寸（宽/高 0）不再抛除零 ----


def test_scale_on_zero_size_row_does_not_crash(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 0, 100)]
    )
    try:
        panel.select_row(editor.rows()[0].row_id)
        corner = [pos for kind, signs, pos in panel._preview._handles() if kind == "scale" and signs == (1, 1)][0]
        press_at(panel, corner)
        move_to(panel, corner + QPointF(30, 30))  # 等比因子对 0 宽不再除零
        release_at(panel, corner + QPointF(30, 30))
        assert editor.rows()[0].dist_width >= 1
    finally:
        panel.close()
        lib.close()


# ---- RR-1 ⑥⑦：旋转端到端与层级（面板级） ----


def test_rotated_overlap_takes_largest_seq(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path,
        rows=[(1, 1, 50, 50, 100, 100), (2, 2, 60, 60, 100, 100)],
    )
    try:
        rows = editor.rows()
        editor.rotate(rows[0].row_id, 30)
        editor.rotate(rows[1].row_id, 30)
        panel.refresh_rows()
        # 重叠区（两行转后仍重叠）命中取 Seq 最大
        press_at(panel, device_point(panel, 110, 110))
        release_at(panel, device_point(panel, 110, 110))
        assert panel.selected_row() == rows[1].row_id
    finally:
        panel.close()
        lib.close()


def test_aabb_corner_non_hit_non_90_degree(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 1, 50, 50, 100, 100)]
    )
    try:
        rows = editor.rows()
        panel.select_row(rows[0].row_id)
        editor.rotate(rows[0].row_id, 45)
        panel.refresh_rows()
        # 45°：AABB 角区（旋转后矩形外、包围盒内）不算命中（Spec:317）
        press_at(panel, device_point(panel, 31, 31))
        release_at(panel, device_point(panel, 31, 31))
        assert panel.selected_row() is None
        press_at(panel, device_point(panel, 100, 100))  # 中心仍在旋转后矩形内
        release_at(panel, device_point(panel, 100, 100))
        assert panel.selected_row() == rows[0].row_id
    finally:
        panel.close()
        lib.close()


def test_same_value_row_does_not_take_over_selection(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path,
        rows=[(1, 1, 50, 50, 100, 100), (2, 1, 50, 50, 100, 100)],  # 两条同值行
    )
    try:
        rows = editor.rows()
        panel.select_row(rows[0].row_id)
        editor.move(rows[0].row_id, 55, 55)  # 只动选中行
        panel.refresh_rows()
        assert panel.selected_row() == rows[0].row_id  # 选中不转移到同值行
        editor.undo()
        panel.refresh_rows()
        assert panel.selected_row() == rows[0].row_id  # 撤销后仍是同一行（Spec:396）
    finally:
        panel.close()
        lib.close()


def test_no_overlap_layer_op_pixels_unchanged_one_step_dirty(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(
        tmp_path,
        rows=[(1, 1, 5, 5, 60, 60), (2, 2, 280, 280, 60, 60)],  # 不重叠
    )
    try:
        rows = editor.rows()
        panel.select_row(rows[0].row_id)
        before = panel._preview.grab().toImage()
        editor.shift(rows[0].row_id, 1)  # 无重叠也记一步、标脏
        panel.refresh_rows()
        QApplication.processEvents()
        after = panel._preview.grab().toImage()
        assert before == after  # 像素不变（当前渲染不随叠放顺序改变）
        assert editor.can_undo() and writes == [1]  # 一步、一次写
    finally:
        panel.close()
        lib.close()


# ---- RR-2/RR-3 ----


def test_rotate_display_initialized_at_press(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        preview = panel._preview
        row = editor.rows()[0]
        editor.rotate(row.row_id, 200)
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        handle = _rotation_handle_device(panel, editor)
        press_at(panel, handle)
        # 按下即为当前角：按下与首次移动之间若有 paint 不残留上一手势角度（RR-2）
        assert preview._rotate_display == 200
        release_at(panel, handle)
    finally:
        panel.close()
        lib.close()


def test_selection_signal_only_on_actual_change(tmp_path, qapp):
    panel, editor, writes, lib, path = make_panel(tmp_path, rows=SIZED_ROWS)
    try:
        seen: list[object] = []
        panel.selection_changed.connect(seen.append)
        row_id = editor.rows()[0].row_id
        panel.select_row(row_id)
        assert seen == [row_id]
        panel.refresh_rows()   # 选中未变：不重复发信号（RR-3）
        panel.refresh_rows()
        assert seen == [row_id]
        panel.select_row(None)
        assert seen == [row_id, None]
    finally:
        panel.close()
        lib.close()
