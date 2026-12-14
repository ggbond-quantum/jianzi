"""临时库编辑验收（Spec:544-550 ①–⑦）与跨存储选中/重放合同（offscreen）。

窗口级真路径：MainWindow + 合成风格库 + 手势/命令触发首次编辑；
不打开自定义库也能编辑风格库版本（D11）。
"""

import hashlib
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from jianzipu.gui.app import MainWindow
from test_library import make_fixture_db
from test_preview_editing import device_point
from test_preview_transforms import move_to, press_at, release_at

# make_fixture_db 的大换七：两行 (Seq1: 甲@30,1,138,145) (Seq2: 乙@169,1,162,130)
ROW1 = (30, 1, 138, 145)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def file_hash(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_temp_window(tmp_path, *, confirm=True):
    """只加载风格库、不打开自定义库的窗口（验收① 的前提）。"""
    style = make_fixture_db(tmp_path / "style.sqlite")
    window = MainWindow()
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    prompts: list[str] = []
    window._ask_first_edit = lambda text: prompts.append(text) or confirm
    window._ask_discard_temp = lambda: True
    window.load_style_library(style)
    window.show()
    QApplication.processEvents()
    return window, style, prompts


def drag_row(window, dx=40, dy=20, gx=60, gy=60):
    """在中栏对当前选中行做一次拖动手势（第一次修改的真路径）。"""
    panel = window._panel
    press_at(panel, device_point(panel, gx, gy))
    move_to(panel, device_point(panel, gx + dx, gy + dy))
    release_at(panel, device_point(panel, gx + dx, gy + dy))


# ---- 验收① 第一次修改：提示一次、创建临时版本、修改生效、风格库哈希不变 ----


def test_first_edit_prompts_creates_temp_applies_change(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        before = file_hash(style)
        window._show_entry("大换七", window._libraries[0])
        assert window._panel.is_armed()  # 尚无临时版本：armed
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        assert prompts == ["大換七"]  # 提示一次（条目编码 = 风格库原文）
        assert window._temp.has_entry("大换七")  # 临时版本创建
        item = window._panel.current_item()
        assert item.is_temp  # 中栏显示「临时编辑（未挑选）」
        assert "临时编辑（未挑选）" in window.statusBar().currentMessage()
        # 修改生效（I10：瞬态 row_id=1 的操作落在临时编辑器第 1 行）
        editor = window._temp.entry_editor("大换七")
        row = editor.rows()[0]
        assert (row.dist_x, row.dist_y) == (ROW1[0] + 40, ROW1[1] + 20)
        assert editor.can_undo()
        assert file_hash(style) == before  # 风格库文件哈希不变（IT-2）
    finally:
        window.close()


# ---- 验收② 取消：三无 + 再次修改再次提示 ----


def test_first_edit_cancel_three_nothing_and_reprompts(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path, confirm=False)
    try:
        before = file_hash(style)
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        assert prompts == ["大換七"]
        assert window._temp.library is None  # 不创建临时版本
        item = window._panel.current_item()
        assert not item.is_temp and not item.is_custom  # 仍是风格原版
        assert window._panel.is_armed()
        assert window._panel.current_rows()[0].dist_x == ROW1[0]  # 数据未动
        drag_row(window, dx=25, dy=15)  # 再次修改
        assert prompts == ["大換七", "大換七"]  # 再次提示
        assert window._temp.library is None
        assert file_hash(style) == before
    finally:
        window.close()


# ---- 验收③ 加载/浏览不创建临时版本；只有第一次编辑才物化 ----


def test_load_and_browse_do_not_create_temp(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        for text in ("大七", "大换七", "上七九應合散勾五", "大七"):
            window._show_entry(text, window._libraries[0], record=True)
        window._history_back()
        window._history_forward()
        assert window._temp.library is None  # 加载、浏览零副作用
        assert prompts == []
        # 只有第一次编辑的条目进临时库
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        assert window._temp.has_entry("大换七")
        assert not window._temp.has_entry("大七")  # 未编辑的条目不在临时库
    finally:
        window.close()


# ---- 验收④ 临时版本上的编辑规则与自定义库版本相同（代表操作 + 撤销重做） ----


def test_temp_version_ops_and_undo_redo_work(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[1].row_id)  # 顶层（乙）
        window._run_menu_action(("layer", "down"))  # 首次修改 = 层级命令（六种之一）
        assert prompts == ["大換七"]
        editor = window._temp.entry_editor("大换七")
        assert [r.row_id for r in editor.rows()] == [2, 1]  # 乙（row_id=2）落到最底层
        assert editor.can_undo()
        window._undo_shortcut()  # 临时版本撤销/重做与自定义版本同规则
        assert [r.row_id for r in editor.rows()] == [1, 2]
        window._redo_shortcut()
        assert [r.row_id for r in editor.rows()] == [2, 1]
    finally:
        window.close()


# ---- 验收⑤ 切走再回来：临时编辑仍在、默认显示临时版本、树有标记 ----


def test_return_keeps_temp_edit_and_tree_marker(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        moved = window._temp.entry_editor("大换七").rows()[0]
        assert (moved.dist_x, moved.dist_y) == (ROW1[0] + 40, ROW1[1] + 20)
        window._show_entry("大七", window._libraries[0])  # 切到别的条目
        assert not window._panel.current_item().is_temp
        window._show_entry("大换七", window._libraries[0])  # 再回来
        assert window._panel.current_item().is_temp  # 默认显示临时版本
        again = window._temp.entry_editor("大换七").rows()[0]
        assert (again.dist_x, again.dist_y) == (ROW1[0] + 40, ROW1[1] + 20)  # 编辑仍在
        # 风格树条目带「临时」标记
        labels = []

        def collect(item):
            for i in range(item.childCount()):
                labels.append(item.child(i).text(0))

        for i in range(window._style_tree.topLevelItemCount()):
            collect(window._style_tree.topLevelItem(i))
        assert any(text.startswith("编码：大換七") and "（临时）" in text for text in labels)
    finally:
        window.close()


# ---- 验收⑥ 同编码版本列表与对照视图 ----


def test_version_list_and_comparison_view(tmp_path, qapp):
    from jianzipu.core.library import create_custom_db

    window, style, prompts = make_temp_window(tmp_path)
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)  # 自定义库也有同编码条目
    window.load_custom_library(custom)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))  # 物化
        # 「同编码版本」列出临时编辑、自定义库、风格库（TD-4 顺序：temp → custom → styles）
        versions = window._panel._versions
        kinds = [(v.is_temp, v.is_custom) for v in versions]
        assert kinds == [(True, False), (False, True), (False, False)]
        labels = [
            window._panel._index.topLevelItem(i).text(0)
            for i in range(window._panel._index.topLevelItemCount())
        ]
        assert labels[0].startswith("临时编辑（未挑选）")
        assert labels[1].startswith("自定义库")
        # 切到风格库原版 = 对照视图：只读、无手柄/线框、编辑命令置灰、状态栏原因
        window._panel.set_current(2)
        window._on_version_selected(2)
        assert window._panel.is_comparison()
        assert window._panel._preview._handles() == []
        assert window._panel._preview._selected_row is None  # 线框隐藏（选中保留）
        from test_main_window_editing import menu_map

        _menu, texts, reasons = menu_map(window)
        assert "选择部件" not in texts and "删除部件" not in texts
        assert (
            "正在对照风格库原版，请切回「临时编辑」继续编辑"
            in window.statusBar().currentMessage()
        )
        # 切回临时版本恢复编辑
        window._panel.set_current(0)
        window._on_version_selected(0)
        assert window._panel.current_item().is_temp
        assert window._read_only_reason() is None
    finally:
        window.close()


# ---- 验收⑦ 切换版本保留撤销历史；换条目再回来历史清空 ----


def test_version_switch_keeps_history_entry_switch_clears(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))
        editor = window._temp.entry_editor("大换七")
        assert editor.can_undo()
        # 临时版本 ↔ 对照视图切换：同一编辑器，历史保留
        window._panel.set_current(1)  # [temp, style] → style = 对照视图
        window._on_version_selected(1)
        assert window._panel.is_comparison()
        window._panel.set_current(0)
        window._on_version_selected(0)
        assert window._temp.entry_editor("大换七") is editor
        assert editor.can_undo()
        # 切到其他条目再回来：临时编辑仍在，撤销历史清空（Spec:550）
        window._show_entry("大七", window._libraries[0])
        window._show_entry("大换七", window._libraries[0])
        rebuilt = window._temp.entry_editor("大换七")
        assert rebuilt is not editor
        assert not rebuilt.can_undo()
        assert len(rebuilt.rows()) == 2  # 数据仍在
    finally:
        window.close()


# ---- I10 重放：同编号多行条目上，物化后操作落在同一物理行 ----


def test_first_edit_replays_on_same_physical_row(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[1].row_id)  # 选中第 2 行（乙）
        drag_row(window, dx=30, dy=10, gx=200, gy=60)  # 在乙的范围内按下
        editor = window._temp.entry_editor("大换七")
        rows = editor.rows()
        assert (rows[1].dist_x, rows[1].dist_y) == (169 + 30, 1 + 10)  # 乙被移动
        assert (rows[0].dist_x, rows[0].dist_y) == ROW1[:2]  # 甲不动
    finally:
        window.close()


# ---- IT-3 跨存储选中按行序映射 ----


def test_cross_store_selection_maps_by_row_order(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[1].row_id)  # armed 第 2 行（行序 k=2）
        window._run_menu_action(("layer", "back"))  # 物化（第 2 行移至底层）
        item = window._panel.current_item()
        assert item.is_temp
        # armed→temp：同名次同 id（I10）→ 物化后仍是选中行
        assert window._panel.selected_row() == rows[1].row_id
        # temp → 对照视图 → temp：row_id 保持（TD-4 同编辑器内）
        window._panel.set_current(1)
        window._on_version_selected(1)
        assert window._panel.selected_row() == rows[1].row_id
        window._panel.set_current(0)
        window._on_version_selected(0)
        assert window._panel.selected_row() == rows[1].row_id
    finally:
        window.close()


# ---- IT-2 全程哈希：临时编辑不写风格库/自定义库原文件、不标脏 ----


def test_temp_editing_keeps_files_and_custom_clean(tmp_path, qapp):
    from jianzipu.core.library import create_custom_db

    window, style, prompts = make_temp_window(tmp_path)
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)
    window.load_custom_library(custom)
    style_before = file_hash(style)
    custom_before = file_hash(custom)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._run_menu_action(("undo",))
        window._run_menu_action(("redo",))
        assert file_hash(style) == style_before
        assert file_hash(custom) == custom_before
        assert window._session.is_dirty is False  # 临时编辑不标脏自定义库（Spec:337）
    finally:
        window.close()


# ---- 验收④（补全）：临时版本上缩放/旋转/新增/删除/其余层级操作 ----


def test_temp_version_scale_rotate_add_delete_layers(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        preview = window._panel._preview
        # 缩放（角手柄）
        corner = [pos for kind, signs, pos in preview._handles() if kind == "scale" and signs == (1, 1)][0]
        press_at(window._panel, corner)
        move_to(window._panel, corner + QPointF(30, 20))
        release_at(window._panel, corner + QPointF(30, 20))
        # 旋转（旋转手柄）
        handle = [pos for kind, _s, pos in preview._handles() if kind == "rotate"][0]
        center = device_point(window._panel, 30 + 138 / 2, 1 + 145 / 2)
        press_at(window._panel, handle)
        move_to(window._panel, center + QPointF(120, 0))
        release_at(window._panel, center + QPointF(120, 0))
        editor = window._temp.entry_editor("大换七")
        row = editor.rows()[0]
        assert (row.dist_width, row.dist_height) != (138, 145)  # 缩放生效
        assert row.rotation != 0  # 旋转生效
        # 新增 / 删除
        assert window._add_to_current_entry(2)
        assert len(editor.rows()) == 3
        window._panel.select_row(editor.rows()[2].row_id)
        window._run_menu_action(("delete",))
        assert len(editor.rows()) == 2
        # 其余层级操作（上移已在验收④覆盖）
        window._panel.select_row(editor.rows()[0].row_id)
        window._run_menu_action(("layer", "up"))
        window._run_menu_action(("layer", "down"))
        window._run_menu_action(("layer", "front"))
        window._run_menu_action(("layer", "back"))
        assert prompts == ["大換七"]  # 全程只提示一次
    finally:
        window.close()


# ---- 验收⑧ 关闭应用：未挑选临时编辑提示一次 ----


def test_close_with_unpicked_temp_prompts_once(tmp_path, qapp):
    from PySide6.QtGui import QCloseEvent

    window, style, prompts = make_temp_window(tmp_path)
    before = file_hash(style)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        assert window._temp.has_unpicked()
        discards: list = []
        window._ask_discard_temp = lambda: discards.append(1) or False
        event = QCloseEvent()
        window.closeEvent(event)
        assert discards == [1]  # 一次确认
        assert not event.isAccepted()  # 取消则不关闭
        assert window._temp.has_entry("大换七")  # 临时数据保留
        window._ask_discard_temp = lambda: discards.append(1) or True
        event = QCloseEvent()
        window.closeEvent(event)
        assert discards == [1, 1]
        assert event.isAccepted()  # 继续则关闭并丢弃
        assert file_hash(style) == before  # 风格库文件不变
    finally:
        if window._temp.library is not None:
            window._temp.close()


# ---- 验收⑨ 双提示：两个都出现，任一取消则不关闭 ----


def test_close_double_prompt_either_cancel_keeps_open(tmp_path, qapp):
    from PySide6.QtGui import QCloseEvent

    window, style, _prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)  # 未挑选的临时编辑
        # 制造未保存的自定义库更改：打开带条目的自定义库并编辑
        from test_editing import make_edit_db

        window.load_custom_library(make_edit_db(tmp_path / "custom.sqlite"))
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert window._session.is_dirty

        calls: list = []

        # 任一取消则不关闭（先做：状态保留）
        for save_answer, temp_answer in (
            (QMessageBox.StandardButton.Cancel, True),
            (QMessageBox.StandardButton.Discard, False),
        ):
            calls.clear()
            window._ask_unsaved_changes = lambda: calls.append("save") or save_answer
            window._ask_discard_temp = lambda: calls.append("temp") or temp_answer
            event = QCloseEvent()
            window.closeEvent(event)
            assert calls == ["save", "temp"]  # 两个都处理（都出现）
            assert not event.isAccepted()
            assert window._temp.has_entry("大换七")  # 临时数据保留

        # 两个提示都出现且都继续：关闭
        calls.clear()

        def ask_save():
            calls.append("save")
            return QMessageBox.StandardButton.Discard

        def ask_discard():
            calls.append("temp")
            return True

        window._ask_unsaved_changes = ask_save
        window._ask_discard_temp = ask_discard
        event = QCloseEvent()
        window.closeEvent(event)
        assert calls == ["save", "temp"]
        assert event.isAccepted()
        window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
        window._ask_discard_temp = lambda: True
    finally:
        if window._temp.library is not None:
            window._temp.close()


# ---- 挑选辅助 ----


def pick_via_button(window):
    """点中栏底部的「挑选」按钮（真路径）。"""
    from PySide6.QtWidgets import QPushButton

    window._panel.findChild(QPushButton).click()


def make_window_without_entry(tmp_path):
    """带自定义库（不含目标条目「大换七」）的窗口，用于挑选落库。"""
    from test_main_window_editing import make_window

    window, style, custom = make_window(
        tmp_path, custom_rows=[(1, 1, 10, 10, 100, 100)]
    )  # 自定义库只有「大七」
    return window, style, custom


# ---- 验收⑩ 临时版本挑选（已打开自定义库）----


def test_pick_temp_with_custom_writes_clears_and_selects(tmp_path, qapp):
    window, style, custom = make_window_without_entry(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[1].row_id)  # 选中第 2 行（行序 k=2）
        window._run_menu_action(("layer", "down"))  # 物化 + 编辑
        editor = window._temp.entry_editor("大换七")
        editor.rotate(editor.rows()[0].row_id, 45)  # 带 Rotation 挑选
        selected = window._panel.selected_row()
        rank = [i for i, r in enumerate(editor.rows()) if r.row_id == selected][0] + 1
        pick_via_button(window)
        # 临时数据写入自定义库（含 Rotation）
        custom_editor = window._session.entry_editor("大换七")
        assert any(r.rotation == 45 for r in custom_editor.rows())
        assert len(custom_editor.rows()) == 2
        assert window._session.is_dirty  # 自定义库标脏
        # 临时条目清空、树标记消失、中栏显示自定义库版本
        assert not window._temp.has_entry("大换七")
        assert window._panel.current_item().is_custom
        labels = [
            window._style_tree.topLevelItem(0).child(i).text(0)
            for i in range(window._style_tree.topLevelItem(0).childCount())
        ]
        assert not any("（临时）" in text for text in labels)
        # 选中按行序映射到自定义版本（挑出时的名次 k=rank）
        assert window._panel.selected_row() == custom_editor.rows()[rank - 1].row_id
    finally:
        window.close()


# ---- 验收⑪ 挑选时没有自定义库：三分支 ----


def test_pick_without_custom_cancel_keeps_temp(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._ask_pick_target = lambda: "cancel"
        pick_via_button(window)
        assert window._session.library is None  # 不写入
        assert window._temp.has_entry("大换七")  # 临时数据保留
    finally:
        window.close()


def test_pick_without_custom_new_then_writes_and_clears(tmp_path, qapp):
    window, style, prompts = make_temp_window(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._ask_pick_target = lambda: "new"
        window._choose_new_custom_path = lambda: tmp_path / "new.sqlite"
        pick_via_button(window)
        assert window._session.library is not None  # 新建成功后重试挑选
        assert window._session.entry_editor("大换七") is not None
        assert len(window._session.entry_editor("大换七").rows()) == 2
        assert window._session.is_dirty
        assert not window._temp.has_entry("大换七")  # 清空临时条目
        assert window._panel.current_item().is_custom  # 中栏显示自定义库版本
    finally:
        window.close()


def test_pick_without_custom_open_then_writes_and_clears(tmp_path, qapp):
    from jianzipu.core.library import create_custom_db

    window, style, prompts = make_temp_window(tmp_path)
    custom = tmp_path / "opened.sqlite"
    create_custom_db(custom)  # 空自定义库（无目标条目）
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        window._ask_pick_target = lambda: "open"
        window._choose_open_custom_path = lambda: custom
        pick_via_button(window)
        assert window._session.library is not None
        assert window._session.entry_editor("大换七") is not None
        assert not window._temp.has_entry("大换七")
    finally:
        window.close()


# ---- 验收⑫ 新增部件后挑选：新部件行与轮廓入库、重复轮廓不覆盖 ----


def test_pick_after_add_component_includes_outline_without_overwrite(tmp_path, qapp):
    import sqlite3

    from test_main_window_editing import make_window

    window, style, custom = make_window(tmp_path, custom_rows=[(1, 1, 10, 10, 100, 100)])
    # 自定义库预置 StrokeID 2 的不同轮廓（挑选须跳过不覆盖）
    conn = sqlite3.connect(window._session.library.path)
    conn.execute("UPDATE component SET PathData = 'M 9 9 L 9 9' WHERE StrokeID = 2")
    conn.commit()
    conn.close()
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)  # 物化
        assert window._add_to_current_entry(2)  # 临时版本新增部件（第 3 行）
        pick_via_button(window)
        conn = sqlite3.connect(f"file:{window._session.library.path}?mode=ro", uri=True)
        try:
            rows_in = conn.execute(
                "SELECT StrokeID FROM node WHERE InputText = '大换七' ORDER BY Seq"
            ).fetchall()
            path2 = conn.execute(
                "SELECT PathData FROM component WHERE StrokeID = 2"
            ).fetchone()[0]
        finally:
            conn.close()
        assert [r[0] for r in rows_in] == [1, 2, 2]  # 新增的部件行进入自定义库
        assert path2 == "M 9 9 L 9 9"  # 重复 StrokeID 轮廓不覆盖
    finally:
        window.close()


# ---- 验收⑬ 对照视图挑选 = 所见即所选，临时数据保留 ----


def test_comparison_pick_keeps_temp_and_picks_original(tmp_path, qapp):
    window, style, custom = make_window_without_entry(tmp_path)
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window, dx=40, dy=20)  # 临时版本被编辑（行 1 移位）
        temp_rows = window._temp.entry_editor("大换七").rows()
        assert (temp_rows[0].dist_x, temp_rows[0].dist_y) == (70, 21)
        from test_main_window_editing import show_style_original

        show_style_original(window)  # 切到对照视图（风格原版）
        assert window._panel.is_comparison()
        pick_via_button(window)  # 所见即所选：挑风格原版数据
        custom_rows = window._session.entry_editor("大换七").rows()
        assert (custom_rows[0].dist_x, custom_rows[0].dist_y) == (30, 1)  # 原版数据
        assert window._temp.has_entry("大换七")  # 临时数据保留
        again = window._temp.entry_editor("大换七").rows()
        assert (again[0].dist_x, again[0].dist_y) == (70, 21)  # 编辑仍在
    finally:
        window.close()


# ---- 验收⑯ 关闭或切换自定义库不丢弃临时库 ----


def test_close_or_switch_custom_keeps_temp(tmp_path, qapp):
    from jianzipu.core.library import create_custom_db

    window, style, custom = make_window_without_entry(tmp_path)
    other = tmp_path / "other.sqlite"
    create_custom_db(other)  # 空自定义库（挑「大换七」不冲突）
    try:
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        drag_row(window)
        edited = window._temp.entry_editor("大换七").rows()[0]
        # 切换自定义库：临时库不动
        window.load_custom_library(other)
        assert window._temp.has_entry("大换七")
        assert window._temp.entry_editor("大换七").rows()[0].dist_x == edited.dist_x
        # 中栏回到该条目：默认显示临时版本，仍可编辑
        window._show_entry("大换七", window._libraries[0])
        assert window._panel.current_item().is_temp
        window._panel.select_row(window._panel.current_rows()[0].row_id)
        drag_row(window, dx=5, dy=5, gx=80, gy=30)
        assert window._temp.entry_editor("大换七").rows()[0].dist_x == edited.dist_x + 5
        # 仍可挑选（挑进当前自定义库）
        pick_via_button(window)
        assert not window._temp.has_entry("大换七")
        assert window._session.entry_editor("大换七") is not None
    finally:
        window.close()
