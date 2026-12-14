"""临时库评审修订测试（TR-1..TR-12，2026-12-14）。

每条发现一个（组）测试；命名 test_trN_ 前缀便于映射。
"""

import hashlib
import os
import sqlite3
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPushButton,
)
from fontTools.ttLib import TTFont

from jianzipu.core.library import create_custom_db, pick_entry
from jianzipu.gui.app import MainWindow
from test_editing import make_edit_db
from test_library import make_fixture_db
from test_main_window_editing import make_window, menu_map, show_style_original
from test_preview_editing import device_point
from test_temp_editing import drag_row, file_hash, make_temp_window, pick_via_button
from test_preview_transforms import move_to, press_at, release_at


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def make_alias_window(tmp_path, custom_rows=None):
    """风格库 + 含「大换七」（简体）的自定义库；中栏可用繁体「大換七」显示同条目。"""
    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    if custom_rows is None:
        custom_rows = [(1, 1, 50, 50, 100, 100), (2, 2, 150, 50, 100, 100)]
    make_edit_db(custom, entry="大换七", rows=custom_rows)
    window = MainWindow()
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    window._ask_first_edit = lambda text: True
    window._ask_discard_temp = lambda: True
    window.load_style_library(style)
    window.load_custom_library(custom)
    window.show()
    QApplication.processEvents()
    return window, style, custom


# ---- TR-1：跨存储选中映射按行序（IT-3） ----


def test_tr1_custom_armed_maps_by_row_order_not_row_id(tmp_path, qapp):
    """custom↔armed 四方向 + id≠名次 + 重排后仍按行序（TR-1 主复现）。"""
    window, style, custom = make_alias_window(tmp_path)
    try:
        window._show_entry("大换七", None)  # 中栏显示自定义版本（编码别名繁体）
        editor = window._session.entry_editor("大换七")
        editor.shift(editor.rows()[0].row_id, 1)  # 行序 [id2, id1]（id≠名次）
        window._panel.refresh_rows()
        rows = window._panel.current_rows()
        assert [r.row_id for r in rows] == [2, 1]
        window._panel.select_row(1)  # 选 id1：名次 k=2

        show_style_original(window)  # 切 armed 风格版本（2 行瞬态 id1/id2）
        armed_rows = window._panel.current_rows()
        assert window._panel.selected_row() == armed_rows[1].row_id == 2  # 按名次 k=2

        window._panel.select_row(armed_rows[0].row_id)  # armed 选 k=1
        window._panel.set_current(0)  # 切回自定义版本
        window._on_version_selected(0)
        custom_rows_now = window._panel.current_rows()
        assert window._panel.selected_row() == custom_rows_now[0].row_id == 2  # k=1 → id2

        # 删行后按剩余行序映射：删 id2 → custom [id1]（选中 id1 是 k=1）
        window._session.entry_editor("大换七").remove(2)
        window._panel.refresh_rows()
        window._panel.select_row(1)
        show_style_original(window)
        assert window._panel.selected_row() == 1  # k=1 → 瞬态 id1
    finally:
        window.close()


def test_tr1_shorter_target_clears_selection(tmp_path, qapp):
    """custom 2 行、选中的 id 在 1 行目标中也存在：k=2 → 仍无选中（R2-3①）。

    旧 bug（按 row_id 保留）会因 id 存在于目标而误保持——此用例可判别。
    """
    window, style, custom = make_window(
        tmp_path, custom_rows=[(1, 1, 50, 50, 100, 100), (2, 2, 150, 50, 100, 100)]
    )
    try:
        window._show_entry("大七", None)  # custom 2 行；风格「大七」仅 1 行（瞬态 id1）
        editor = window._session.entry_editor("大七")
        editor.shift(editor.rows()[0].row_id, 1)  # 行序 [id2, id1]
        window._panel.refresh_rows()
        window._panel.select_row(1)  # 选 id1（k=2）；id1 在目标中存在
        show_style_original(window)
        assert window._panel.selected_row() is None  # 目标行数 < k → 无选中
    finally:
        window.close()


def test_tr1_custom_temp_maps_by_row_order(tmp_path, qapp):
    """custom↔temp 行序不同、双向 + id≠名次 + 更短目标 + armed→temp I10（R2-3②）。"""
    window, style, custom = make_alias_window(tmp_path)
    try:
        # 物化：armed k=1（id1）→ 层级命令 → temp 行序变为 [id2, id1]（I10：重放命中同一行，
        # 物化瞬间选中按名次保持为 id1）
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)  # k=1
        window._run_menu_action(("layer", "up"))
        assert window._panel.current_item().is_temp
        assert window._panel.selected_row() == 1  # I10：armed→temp 选中保持（id1）
        temp_rows = window._panel.current_rows()
        assert [r.row_id for r in temp_rows] == [2, 1]  # temp 行序 [id2, id1]

        # custom 行序保持 [id1, id2]（与 temp 不同）
        versions = window._panel._versions
        cidx = next(i for i, v in enumerate(versions) if v.is_custom)

        # custom→temp：custom id2 在 k=2 → temp 第 2 行（id1，id≠名次可判别）
        window._panel.set_current(cidx)
        window._on_version_selected(cidx)
        custom_rows = window._panel.current_rows()
        assert [r.row_id for r in custom_rows] == [1, 2]
        window._panel.select_row(2)  # id2，k=2
        window._panel.set_current(0)
        window._on_version_selected(0)
        assert window._panel.selected_row() == 1  # temp k=2 = id1

        # temp→custom：temp id1 在 k=2 → custom 第 2 行（id2）
        window._panel.select_row(1)
        window._panel.set_current(cidx)
        window._on_version_selected(cidx)
        custom_rows = window._panel.current_rows()
        assert window._panel.selected_row() == custom_rows[1].row_id == 2

        # 更短目标：custom 增至 3 行选 k=3 → temp 2 行 → 无选中
        editor = window._session.entry_editor("大换七")
        editor.append(1)
        window._panel.refresh_rows()
        window._panel.select_row(window._panel.current_rows()[2].row_id)  # k=3
        window._panel.set_current(0)
        window._on_version_selected(0)
        assert window._panel.selected_row() is None
    finally:
        window.close()


# ---- TR-2：风格库卸载后添加部件（轮廓源回落自定义库） ----


def test_tr2_add_after_style_unload_uses_custom_outline(tmp_path, qapp):
    components = [
        (1, "甲", "M 0 0 L 100 0 L 100 100 Z", 100, 100),
        (2, "乙", "M 200 0 L 300 0 L 300 100 Z", 100, 100),
        (3, "丙", "M 0 200 L 100 200 L 100 300 Z", 100, 100),
    ]
    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    make_edit_db(
        custom, entry="大七", rows=[(1, 1, 10, 10, 100, 100)], components=components
    )
    window = MainWindow()
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    window._ask_first_edit = lambda text: True
    window._ask_discard_temp = lambda: True
    window.load_style_library(style)
    window.load_custom_library(custom)
    window.show()
    QApplication.processEvents()
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)  # 物化（临时库只有轮廓 1/2）
        window._unload_style_library(str(window._libraries[0].path))
        window._show_entry("大换七", None)  # 回到临时版本（默认视图）
        assert window._panel.current_item().is_temp
        # 风格库已卸载：候选来自自定义库，轮廓源回落自定义库（TR-2）
        assert window._add_to_current_entry(3)
        editor = window._temp.entry_editor("大换七")
        assert [r.stroke_id for r in editor.rows()] == [1, 2, 3]
    finally:
        window.close()


def test_tr2_missing_outline_shows_status_not_crash(tmp_path, qapp):
    window, style, custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        assert not window._add_to_current_entry(42)  # 无此轮廓：不崩
        assert "缺少该部件的轮廓数据" in window.statusBar().currentMessage()
    finally:
        window.close()


# ---- TR-3：临时挑选改目标编码后中栏落自定义版本 ----


def test_tr3_pick_with_edited_code_lands_on_custom_version(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    # 另开一个不含该条目的自定义库（挑选目标；风格库随后卸载）
    make_edit_db(tmp_path / "host.sqlite", entry="大七", rows=[(1, 1, 10, 10, 100, 100)])
    window.load_custom_library(tmp_path / "host.sqlite")
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._unload_style_library(str(window._libraries[0].path))  # 含风格库卸载
        code_edit = next(
            le for le in window._panel.findChildren(QLineEdit) if le.text() == "大換七"
        )
        code_edit.setText("我的新码")  # 用户改了目标编码（重渲染会重建输入框，卸载在前）
        assert window._panel.selected_row() == 1  # k=1（临时首行）
        pick_via_button(window)
        assert window._session.entry_editor("我的新码") is not None  # 新编码入库
        assert not window._temp.has_entry("大換七")
        assert window._panel.current_item().is_custom  # 中栏落自定义库版本
        assert window._panel.current_item().entry.input_text == "我的新码"
        custom_rows = window._panel.current_rows()
        assert window._panel.selected_row() == custom_rows[0].row_id  # k=1 行序映射（R2-1）
    finally:
        window.close()


def test_r2_pick_edited_code_maps_selection_k2(tmp_path, qapp):
    """改编码挑选后选中按行序映射：k=2 → 自定义第 2 行（R2-1）。"""
    window, style, prompts = make_temp_window(tmp_path)
    make_edit_db(tmp_path / "host.sqlite", entry="大七", rows=[(1, 1, 10, 10, 100, 100)])
    window.load_custom_library(tmp_path / "host.sqlite")
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[1].row_id)  # k=2
        drag_row(window, gx=200, gy=60)  # 在第 2 行范围内拖动 → 物化
        assert window._panel.current_item().is_temp
        code_edit = next(
            le for le in window._panel.findChildren(QLineEdit) if le.text() == "大換七"
        )
        code_edit.setText("我的新码")
        pick_via_button(window)
        custom_rows = window._panel.current_rows()
        assert window._panel.selected_row() == custom_rows[1].row_id  # k=2 行序映射
    finally:
        window.close()


# ---- TR-4：无库挑选后恢复原显示 ----


def test_tr4_style_pick_no_custom_new_restores_display(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大七", window._libraries[0])  # armed（无临时版本）
        assert window._panel.is_armed()
        window._ask_pick_target = lambda: "new"
        window._choose_new_custom_path = lambda: tmp_path / "tr4.sqlite"
        pick_via_button(window)
        assert window._session.library is not None  # 已写入
        assert window._panel.current_item() is not None  # 中栏恢复显示
        assert window._panel.current_item().entry.input_text == "大七"
    finally:
        window.close()


def test_tr4_comparison_pick_no_custom_open_restores_display(tmp_path, qapp):
    from jianzipu.core.library import create_custom_db as _create

    window, style, prompts = make_temp_window(tmp_path)
    other = tmp_path / "opened.sqlite"
    _create(other)  # 空自定义库
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)  # 物化出临时版本
        show_style_original(window)  # 对照视图
        assert window._panel.is_comparison()
        window._ask_pick_target = lambda: "open"
        window._choose_open_custom_path = lambda: other
        pick_via_button(window)
        assert window._session.library is not None
        assert window._panel.current_item() is not None  # 中栏恢复显示
        assert window._panel.current_item().is_temp  # 默认视图规则 → 临时版本
        assert window._temp.has_entry("大换七")  # 对照挑选保留临时（所见即所选）
    finally:
        window.close()


# ---- TR-5：重命名/删除按等价类比较 ----


def test_tr5_alias_rename_rebuilds_version_list(tmp_path, qapp, monkeypatch):
    window, style, custom = make_alias_window(tmp_path)
    monkeypatch.setattr(
        QInputDialog, "getText", staticmethod(lambda *a, **k: ("新七", True))
    )
    try:
        window._show_entry("大換七", window._libraries[0])  # 显示风格版（繁体别名）
        assert any(v.is_custom for v in window._panel._versions)  # 列表含 custom 项
        window._rename_custom_entry("大换七")  # 自定义树（简体）重命名当前条目
        versions = window._panel._versions
        assert not any(v.is_custom for v in versions)  # 陈旧 custom 项已剔除
        assert window._panel.current_item() is not None  # 风格端保持
        assert window._panel.current_item().entry.input_text == "大換七"
    finally:
        window.close()


def test_tr5_alias_delete_clears_stale_custom(tmp_path, qapp, monkeypatch):
    window, style, custom = make_alias_window(tmp_path)
    monkeypatch.setattr(
        QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    )
    try:
        # E1：显示自定义版本（中栏文本来自风格繁体别名）→ 删除 → 中栏清空
        window._show_entry("大換七", None)
        assert window._panel.current_item().is_custom
        window._delete_custom_entry("大换七")  # 简体编码删除当前条目（别名路径）
        assert window._panel.current_item() is None

        # E2：显示风格版时删除自定义同条目 → 重建后无陈旧 custom 项、风格端保持
        result = pick_entry(window._session.library.path, style, "大換七")
        assert result.status == "inserted"
        window._show_entry("大換七", window._libraries[0])
        assert any(v.is_custom for v in window._panel._versions)
        window._delete_custom_entry("大换七")
        assert not any(v.is_custom for v in window._panel._versions)
        assert window._panel.current_item() is not None
        assert window._panel.current_item().entry.input_text == "大換七"
    finally:
        window.close()


# ---- TR-6：定时状态消息超时回常驻行 ----


def test_tr6_timed_status_restores_permanent_line(tmp_path, qapp):
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._show_temp_status("操作结果", 50)
        assert window.statusBar().currentMessage() == "操作结果"
        time.sleep(0.2)
        qapp.processEvents()
        assert "已加载风格库" in window.statusBar().currentMessage()  # 回常驻行
    finally:
        window.close()


def test_tr6_concurrent_messages_only_latest_restores(tmp_path, qapp):
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._show_temp_status("旧消息", 50)
        window._show_temp_status("新消息", 300)
        time.sleep(0.15)
        qapp.processEvents()
        assert window.statusBar().currentMessage() == "新消息"  # 旧消息超时不打断新消息
        time.sleep(0.3)
        qapp.processEvents()
        assert "已加载风格库" in window.statusBar().currentMessage()
    finally:
        window.close()


# ---- TR-7：菜单悬停显示置灰原因 ----


def test_tr7_menu_tooltips_visible_with_reasons(tmp_path, qapp):
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        menu, _texts, reasons = menu_map(window)
        assert menu.toolTipsVisible()  # 悬停提示已启用（Spec:84）
        disabled = [
            action for action in menu.actions() if not action.isEnabled()
        ]
        assert disabled  # 有置灰命令
        for action in disabled:
            assert action.toolTip()  # 每个置灰命令都带原因文本
        assert any("没有可撤销" in r for r in reasons.values()) or reasons
    finally:
        window.close()


# ---- TR-8：添加按钮文案保留条目名 ----


def test_tr8_add_button_keeps_entry_name_on_refresh(tmp_path, qapp):
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])  # armed 目标
        window._open_add_component()
        browser = window._add_browser
        assert "「大换七」" in browser._add_button.text() or "「大換七」" in (
            browser._add_button.text()
        )
        window._refresh_status()  # 刷新后不丢条目名（TR-8）
        assert browser._add_button.text().startswith("加入当前减字「")
        # 物化后仍带名（临时版本目标）
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))
        assert window._panel.current_item().is_temp
        assert browser._add_button.text().startswith("加入当前减字「")
    finally:
        window.close()


# ---- TR-9：缺轮廓虚线框跟随手势 ----


def test_tr9_dashed_frame_follows_gesture(tmp_path, qapp, monkeypatch):
    """虚线框（margin==0）跟随 move/scale/rotate 手势（R2-4：只断言虚线框调用）。"""
    from jianzipu.gui.preview import JianziPreview
    from test_preview_editing import make_panel

    panel, editor, writes, lib, path = make_panel(
        tmp_path, rows=[(1, 99, 50, 50, 100, 100)]  # 缺轮廓：虚线框行
    )
    try:
        preview = panel._preview
        panel.select_row(editor.rows()[0].row_id)
        seen: list = []
        original = JianziPreview._rect_path

        def capture(visual, k, margin=0.0):
            if margin == 0:  # 只记虚线框（选中框 margin=2.5 本来就用 _visual_row）
                seen.append(tuple(visual))
            return original(visual, k, margin)

        monkeypatch.setattr(JianziPreview, "_rect_path", staticmethod(capture))

        # move：虚线框位置随拖动偏移
        center = device_point(panel, 100, 100)  # 行中央：避开手柄，触发 move
        press_at(panel, center)
        assert preview._gesture == "move"
        move_to(panel, center + QPointF(40, 20))
        qapp.processEvents()
        preview.grab()
        assert any(
            abs(v[0] - (50 + 40)) < 1 and abs(v[1] - (50 + 20)) < 1 for v in seen
        ), seen
        release_at(panel, center + QPointF(40, 20))

        # scale：虚线框尺寸随角手柄缩放
        seen.clear()
        row = editor.rows()[0]
        corner = [
            pos
            for kind, signs, pos in preview._handles()
            if kind == "scale" and signs == (1, 1)
        ][0]
        press_at(panel, corner)
        assert preview._gesture == "scale"
        move_to(panel, corner + QPointF(30, 20))
        qapp.processEvents()
        preview.grab()
        assert any(abs(v[2] - 100) >= 1 or abs(v[3] - 100) >= 1 for v in seen), seen
        release_at(panel, corner + QPointF(30, 20))

        # rotate：虚线框旋转角随旋转手柄变化
        seen.clear()
        editor.rotate(editor.rows()[0].row_id, 0)
        panel.refresh_rows()
        panel.select_row(editor.rows()[0].row_id)
        handle = [pos for kind, _s, pos in preview._handles() if kind == "rotate"][0]
        center = device_point(
            panel,
            editor.rows()[0].dist_x + editor.rows()[0].dist_width / 2,
            editor.rows()[0].dist_y + editor.rows()[0].dist_height / 2,
        )
        press_at(panel, handle)
        assert preview._gesture == "rotate"
        move_to(panel, center + QPointF(120, 0))
        qapp.processEvents()
        preview.grab()
        assert any(abs(v[4]) > 1 for v in seen), seen  # 旋转角 ≠ 0
    finally:
        panel.close()
        lib.close()


# ---- TR-10：加入模式不自开风格库连接 ----


def test_tr10_add_mode_opens_no_style_connection(tmp_path, qapp):
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        assert browser._style is None  # 纯选择器：不持有库连接（TRD §3.4/D6）
        assert browser._components  # 候选以数据传入
    finally:
        window.close()


# ---- TR-11：pick_entry 对旧自定义库（无 Rotation 列）双 schema 写 ----


def test_tr11_pick_entry_writes_old_schema_custom(tmp_path, qapp):
    style = make_fixture_db(tmp_path / "style.sqlite")
    old_custom = tmp_path / "old.sqlite"
    create_custom_db(old_custom)
    conn = sqlite3.connect(old_custom)
    conn.execute("ALTER TABLE node DROP COLUMN Rotation")
    conn.commit()
    conn.close()
    result = pick_entry(old_custom, style, "大七")
    assert result.status == "inserted"
    conn = sqlite3.connect(f"file:{old_custom}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT Seq, StrokeID FROM node WHERE InputText = '大七'"
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(1, 1)]  # 7 列 INSERT，DEFAULT 0 兜底


# ---- TR-12：覆盖缺口 ----


def test_tr12_raw_sentinel_hash_in_temp_flow(tmp_path, qapp):
    """临时编辑/挑选/保存全程 .raw 哨兵哈希不变（Spec:558/567/568）。"""
    window, style, prompts = make_temp_window(tmp_path)
    raw = style.parent / ".raw"
    raw.write_bytes(b"raw-sentinel")
    raw_before = file_hash(raw)
    style_before = file_hash(style)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._ask_pick_target = lambda: "new"
        window._choose_new_custom_path = lambda: tmp_path / "tr12.sqlite"
        pick_via_button(window)
        window.save_custom_library()
        assert file_hash(raw) == raw_before
        assert file_hash(style) == style_before
    finally:
        window.close()


def test_tr12_armed_add_confirm_materializes_and_writes(tmp_path, qapp):
    """Spec:419：添加窗口开着时切到无临时版本的风格版本，确认按钮先建临时再写入（R2-5②）。"""
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        window._show_entry("大换七", window._libraries[0])  # armed 目标
        assert window._panel.is_armed()
        # 按钮可用且带条目名（真路径确认）
        assert browser._add_button.isEnabled()
        assert browser._add_button.text().startswith("加入当前减字「")
        browser.add_selected()  # 确认按钮路径：物化 + 写入 + 关窗
        assert window._panel.current_item().is_temp
        editor = window._temp.entry_editor("大换七")
        assert len(editor.rows()) == 3  # 原 2 行 + 新增 1 行
        assert not browser.isVisible()  # 成功后窗口关闭（§3.4）
    finally:
        window.close()


def test_tr12_preview_code_fields_skip_component_undo(tmp_path, qapp):
    """CR-10 补录：焦点在预览底部编码/标题输入框时 Ctrl+Z/Y 作用于文字。"""
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert editor.can_undo()
        window._show_entry("大换七", window._libraries[0])  # 编码/标题输入框在非自定义版本底部
        fields = window._panel.findChildren(QLineEdit)
        assert fields
        # offscreen 下真实焦点不稳，直接指定焦点控件（同 test_ctrl_z_y 的做法）
        original = QApplication.focusWidget
        QApplication.focusWidget = staticmethod(lambda: fields[0])
        try:
            fields[0].setText("ab")
            fields[0].insert("X")  # 两步输入：undo 撤销插入这一步
            window._undo_shortcut()  # 输入框文字撤销，不动部件撤销栈
            assert editor.can_undo()
            assert fields[0].text() == "ab"  # 输入框自身撤销生效
        finally:
            QApplication.focusWidget = original
    finally:
        window.close()


# ---- R2-2：结果消息可见性 + 定时恢复不覆盖菜单/手势 ----


def test_r2_pick_result_message_visible(tmp_path, qapp):
    """挑选结果消息在全部刷新之后仍可见，数秒后才回常驻行（R2-2①）。"""
    window, style, prompts = make_temp_window(tmp_path)
    make_edit_db(tmp_path / "host.sqlite", entry="大七", rows=[(1, 1, 10, 10, 100, 100)])
    window.load_custom_library(tmp_path / "host.sqlite")
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        pick_via_button(window)
        assert "已挑入" in window.statusBar().currentMessage()  # 结果未被常驻行覆盖
    finally:
        window.close()


def test_r2_rename_result_message_visible(tmp_path, qapp, monkeypatch):
    """重命名结果消息在全部刷新之后仍可见（R2-2①）。"""
    window, style, custom = make_alias_window(tmp_path)
    monkeypatch.setattr(
        QInputDialog, "getText", staticmethod(lambda *a, **k: ("新七", True))
    )
    try:
        window._show_entry("大换七", None)
        window._rename_custom_entry("大换七")
        assert "已重命名为" in window.statusBar().currentMessage()
    finally:
        window.close()


def test_r2_menu_open_status_not_overwritten_by_timer(tmp_path, qapp):
    """菜单打开期间的状态栏原因列表不被未到期定时恢复覆盖（R2-2②，R2R-1：等待期间驱动事件循环）。"""
    from PySide6.QtCore import QPoint, QTimer

    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        fired: list = []
        QTimer.singleShot(30, lambda: fired.append(1))  # 探针：证明等待期间定时器会真实到期
        window._show_temp_status("旧的定时消息", 30)  # 30ms 后到期
        seen: list = []
        original_build = window._build_preview_menu

        def build_and_stub():
            menu, disabled = original_build()

            def exec_and_wait(pos):
                # 模态菜单期间驱动事件循环，让旧定时器真实到期（R2R-1）
                deadline = time.monotonic() + 0.15
                while time.monotonic() < deadline:
                    qapp.processEvents()
                    time.sleep(0.005)
                seen.append(window.statusBar().currentMessage())
                return None

            menu.exec = exec_and_wait
            return menu, disabled

        window._build_preview_menu = build_and_stub
        try:
            window._preview_context_menu(QPoint(0, 0))
        finally:
            window._build_preview_menu = original_build
        assert fired  # 旧定时器已在等待期间到期（非空转）
        assert seen and "没有选中部件" in seen[0]  # 菜单打开期间仍是原因列表，未被定时恢复覆盖
    finally:
        window.close()


def test_r2_gesture_feedback_not_overwritten_by_timer(tmp_path, qapp):
    """手势反馈文字不被未到期定时恢复覆盖（R2-2②）。"""
    window, style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._show_temp_status("旧的定时消息", 30)
        window._on_transform_feedback("宽 10 × 高 20")
        time.sleep(0.15)
        qapp.processEvents()
        assert window.statusBar().currentMessage() == "宽 10 × 高 20"  # 反馈未被覆盖
        window._on_transform_feedback("")
        assert "已加载风格库" in window.statusBar().currentMessage()
    finally:
        window.close()
