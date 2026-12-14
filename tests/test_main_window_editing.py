"""主窗口编辑接线集成测试（offscreen）：菜单次序与置灰原因、Delete/Ctrl+Z/Y、
只读状态、状态栏段落、添加部件窗口生命周期、键盘与焦点（Spec 验收组的自动化部分）。
"""

import os
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from jianzipu.core.library import create_custom_db
from jianzipu.gui.app import MainWindow
from jianzipu.gui.component_browser import ComponentBrowserWindow
from test_editing import disk_rows
from test_library import make_fixture_db


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def make_window(tmp_path, custom_rows=None):
    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    if custom_rows is not None:
        from test_editing import make_edit_db

        make_edit_db(custom, rows=custom_rows)  # 直接给定 node 行的自定义库
    else:
        create_custom_db(custom, source=style)
    window = MainWindow()
    # 关闭窗口时如有未保存更改，直接放弃（不弹模态框，测试替换提示逻辑）
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    # 首次编辑/临时库丢弃提示默认确认（不弹模态框）；断言提示的测试自行替换
    window._ask_first_edit = lambda text: True
    window._ask_discard_temp = lambda: True
    window.load_style_library(style)
    window.load_custom_library(custom)
    window.show()
    QApplication.processEvents()
    return window, style, custom


def menu_map(window):
    menu, disabled = window._build_preview_menu()
    reasons = {action.text(): reason for action, reason in disabled}
    texts = [action.text() for action in menu.actions() if not action.isSeparator()]
    return menu, texts, reasons


def send_to(widget, key, modifiers=Qt.KeyboardModifier.NoModifier):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, key, modifiers))


def show_style_original(window):
    """经「同编码版本」索引切到风格库原版（有临时版本时 _show_entry 默认显示临时版本）。"""
    versions = window._panel._versions
    index = next(i for i, v in enumerate(versions) if not v.is_custom and not v.is_temp)
    window._panel.set_current(index)
    window._on_version_selected(index)


# ---- 菜单次序与置灰 ----


def test_menu_order_in_editable_state(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        _menu, texts, _reasons = menu_map(window)
        assert texts[:9] == [
            "选择部件",
            "上移一层",
            "下移一层",
            "置于顶层",
            "置于底层",
            "添加部件…",
            "删除部件",
            "撤销",
            "重做",
        ]
        assert texts[9:11] == ["返回", "前进"]
    finally:
        window.close()


def test_menu_grey_reasons_by_rule(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)  # 2 个部件
        _menu, _texts, reasons = menu_map(window)
        # 没有选中部件：层级命令与删除部件
        assert reasons["上移一层"] == "没有选中部件，请先点选一个部件"
        assert reasons["删除部件"] == "没有选中部件，请先点选一个部件"
        assert reasons["撤销"] == "没有可撤销的操作"
        assert reasons["重做"] == "没有可重做的操作"

        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)  # 底层
        _menu, _texts, reasons = menu_map(window)
        assert reasons["下移一层"] == "已在最底层"
        assert reasons["置于底层"] == "已在最底层"
        assert "上移一层" not in reasons
        window._panel.select_row(rows[-1].row_id)  # 顶层
        _menu, _texts, reasons = menu_map(window)
        assert reasons["上移一层"] == "已在最顶层"
        assert reasons["置于顶层"] == "已在最顶层"
    finally:
        window.close()


def test_menu_single_component_reasons_priority(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)  # 1 个部件
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        _menu, _texts, reasons = menu_map(window)
        # 「条目只有 1 个部件」优先于「已在最顶层/最底层」
        assert reasons["上移一层"] == "条目只有 1 个部件，没有可调整的层级"
        assert reasons["下移一层"] == "条目只有 1 个部件，没有可调整的层级"
        assert reasons["删除部件"] == "条目至少保留 1 个部件"
    finally:
        window.close()


def test_read_only_menu_and_status(tmp_path, qapp):
    """D11 三态（§10.5 改写）：armed 可编辑；对照视图只读 + 原因；缺轮廓降级只读。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        # armed 风格库版本（尚无临时版本）：编辑命令齐全（旧「风格库版本只读」退役）
        window._show_entry("大换七", window._libraries[0])
        assert window._panel.is_armed()
        _menu, texts, _reasons = menu_map(window)
        assert "选择部件" in texts and "删除部件" in texts
        assert "风格库版本只读" not in window.statusBar().currentMessage()
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        assert "第 1 层" in window.statusBar().currentMessage()

        # 首次编辑物化后，风格原版成为对照视图：只读 + 状态栏原因
        window._run_menu_action(("layer", "up"))
        assert window._temp.has_entry("大换七")
        show_style_original(window)  # 有临时版本时默认显示临时版本，对照视图走索引
        assert window._panel.is_comparison()
        _menu, texts, _reasons = menu_map(window)
        assert texts[:2] == ["返回", "前进"]
        assert "选择部件" not in texts and "删除部件" not in texts
        assert (
            "正在对照风格库原版，请切回「临时编辑」继续编辑"
            in window.statusBar().currentMessage()
        )
    finally:
        window.close()


def test_missing_outline_style_version_is_read_only(tmp_path, qapp):
    """缺轮廓的风格原版不进 armed：整幅降级且不可编辑（TD-8/Spec:533）。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        import sqlite3 as _sqlite3

        conn = _sqlite3.connect(window._libraries[0].path)
        conn.execute("DELETE FROM component WHERE StrokeID = 2")  # 大換七 用到 2
        conn.commit()
        conn.close()
        window._show_entry("大换七", window._libraries[0])
        assert not window._panel.is_armed()
        assert window._read_only_reason() == "缺少构件数据，无法编辑"
        _menu, texts, _reasons = menu_map(window)
        assert "选择部件" not in texts
    finally:
        window.close()


# ---- Delete 与撤销重做 ----


def test_delete_key_grey_reason_then_deletes(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        work = window._session.library.path  # 编辑只落在工作副本
        window._show_entry("大换七", None)
        preview = window._panel._preview
        preview.setFocus()
        send_to(preview, Qt.Key.Key_Delete)  # 没有选中：提示 5 秒，不删除
        assert window.statusBar().currentMessage() == "没有选中部件，请先点选一个部件"
        assert len(disk_rows(work, "大换七")) == 2

        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)
        send_to(preview, Qt.Key.Key_Delete)
        assert len(disk_rows(work, "大换七")) == 1
        # 删除最底层后选中原来在它上方一层
        assert window._panel.selected_row() == rows[1].row_id
    finally:
        window.close()


def test_ctrl_z_y_work_and_skip_input_fields(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)
        window._layer_command("up")
        assert editor.can_undo()
        window._undo_shortcut()
        assert not editor.can_undo() and editor.can_redo()
        window._redo_shortcut()
        assert editor.can_undo()

        # 焦点在输入框：Ctrl+Z 作用于文字，不撤销部件操作
        # （offscreen 下真实焦点不稳，直接指定焦点控件）
        original = QApplication.focusWidget
        QApplication.focusWidget = staticmethod(lambda: window._search)
        try:
            window._search.setText("大七")
            window._undo_shortcut()
            assert editor.can_undo()  # 部件撤销栈不动
        finally:
            QApplication.focusWidget = original
    finally:
        window.close()


# ---- 状态栏段落 ----


def test_status_segments_layer_bounds_and_empty(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)
        window._refresh_status()
        message = window.statusBar().currentMessage()
        assert "已选中「甲」：第 1 层，共 2 层" in message

        editor.move(rows[0].row_id, -5, 5)  # 越界
        window._refresh_status()
        assert "有 1 个部件超出字身框" in window.statusBar().currentMessage()

        # 没有部件的条目
        conn = sqlite3.connect(window._session.library.path)
        conn.execute(
            "INSERT INTO jianzi (InputText, Title, SourceAuthor, SourceID)"
            " VALUES ('空条目', 't', NULL, NULL)"
        )
        conn.commit()
        conn.close()
        window._refresh_custom_list()
        window._show_entry("空条目", None)
        assert "这个减字没有部件，可用「添加部件…」加入" in window.statusBar().currentMessage()
    finally:
        window.close()


# ---- 添加部件窗口 ----


def test_add_component_lifecycle(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        assert browser is not None and browser.isVisible()
        assert browser.windowTitle() == "添加部件"
        assert browser._add_button.text() == "加入当前减字「大七」"

        editor = window._session.entry_editor("大七")
        before = len(editor.rows())
        browser.select_component(0)
        browser.add_selected()
        assert not browser.isVisible()  # 确认成功后窗口关闭
        assert len(editor.rows()) == before + 1
        assert editor.rows()[-1].stroke_id == browser._components[0].stroke_id
        assert "已将「甲」加入「大七」" in window.statusBar().currentMessage()
        assert len(disk_rows(window._session.library.path, "大七")) == before + 1
    finally:
        window.close()


def test_add_component_validation_failure_keeps_open(tmp_path, qapp):
    """对照视图是校验失败路径（§10.5 改写）：确认零写入、窗口保持打开、原因提示。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        # 首次编辑物化出临时版本后，风格原版成为对照视图（只读）
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))
        show_style_original(window)  # 有临时版本时默认显示临时版本，对照视图走索引
        assert window._panel.is_comparison()
        assert not browser._add_button.isEnabled()
        assert (
            browser._add_button.toolTip()
            == "正在对照风格库原版，请切回「临时编辑」继续编辑"
        )
        before = window._temp.entry_editor("大换七").rows()
        browser.add_selected()
        assert browser.isVisible()  # 校验不过：窗口保持打开
        assert window._temp.entry_editor("大换七").rows() == before  # 零写入
        assert (
            window.statusBar().currentMessage()
            == "正在对照风格库原版，请切回「临时编辑」继续编辑"
        )
    finally:
        window.close()


def test_add_component_esc_closes_without_write(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        before = window._session.entry_editor("大七").rows()
        send_to(browser, Qt.Key.Key_Escape)
        assert not browser.isVisible()
        assert window._session.entry_editor("大七").rows() == before
    finally:
        window.close()


# ---- 键盘与焦点 ----


def test_focus_chain_preview_is_tab_stop(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        preview = window._panel._preview
        assert preview.focusPolicy() & Qt.FocusPolicy.TabFocus  # Tab 停靠点
        # Ctrl+Tab 把焦点移出预览（offscreen 下真实焦点不稳，观测焦点链推进）
        moved: list[int] = []
        original = preview.focusNextChild
        preview.focusNextChild = lambda: moved.append(1)
        try:
            send_to(preview, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier)
        finally:
            preview.focusNextChild = original
        assert moved  # Ctrl+Tab 触发了焦点移出
    finally:
        window.close()


# ---- CR-3：选中变化与提交后状态栏自动刷新（不手动 _refresh_status） ----


def test_selection_change_refreshes_status_automatically(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._panel.select_row(editor.rows()[0].row_id)
        # 不手动 _refresh_status：选中变化即刷新（CR-3）
        assert "已选中「甲」：第 1 层，共 2 层" in window.statusBar().currentMessage()
        window._panel.select_row(None)  # 空白取消选中
        assert "已选中" not in window.statusBar().currentMessage()
    finally:
        window.close()


def test_menu_select_refreshes_status(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._run_menu_action(("select", editor.rows()[1].row_id))
        assert "第 2 层，共 2 层" in window.statusBar().currentMessage()
    finally:
        window.close()


def test_gesture_commit_refreshes_bounds_status(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._panel.select_row(editor.rows()[0].row_id)
        # 缩放手势拖到越界：提交后状态栏立刻反映（反馈空串在提交之后，CR-3）
        preview = window._panel._preview
        corner = [
            pos
            for kind, signs, pos in preview._handles()
            if kind == "scale" and signs == (1, 1)
        ][0]
        from test_preview_editing import device_point
        from test_preview_transforms import press_at, move_to, release_at

        press_at(window._panel, corner)
        move_to(window._panel, device_point(window._panel, 345, 345))
        release_at(window._panel, device_point(window._panel, 345, 345))
        assert "有 1 个部件超出字身框" in window.statusBar().currentMessage()
    finally:
        window.close()


# ---- CR-4：切换条目清空选中（row_id 作用域） ----


def test_switching_entries_clears_selection(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._panel.select_row(editor.rows()[0].row_id)
        assert window._panel.selected_row() is not None
        window._show_entry("大七", None)  # 换条目：旧 row_id 失效
        assert window._panel.selected_row() is None
        assert "已选中" not in window.statusBar().currentMessage()
    finally:
        window.close()


def test_switch_entry_does_not_prompt_unsaved(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)  # 标脏
        prompts: list[int] = []

        def ask():
            prompts.append(1)
            return QMessageBox.StandardButton.Discard

        window._ask_unsaved_changes = ask
        window._show_entry("大七", None)  # 切条目不弹提示（Spec）
        assert prompts == []
    finally:
        window.close()


def test_save_keeps_undo_and_reopen_rows_match(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        row_id = editor.rows()[0].row_id
        editor.rotate(row_id, 45)
        editor.move(row_id, 7, 8)
        before = editor.rows()
        window.save_custom_library()
        assert editor.can_undo()  # 保存不清空撤销历史
        assert window._session.entry_editor("大换七").rows() == before

        conn = sqlite3.connect(f"file:{custom}?mode=ro", uri=True)
        try:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(node)")]
            assert "Rotation" in columns  # 保存后磁盘自带列
            stored = conn.execute(
                "SELECT Seq, Rotation FROM node WHERE InputText = '大换七' ORDER BY Seq"
            ).fetchall()
        finally:
            conn.close()
        assert stored[0][1] == 45  # 旋转角随保存落盘
        assert [r.rotation for r in before] == [rot for _seq, rot in stored]
    finally:
        window.close()


# ---- CR-6：添加部件窗口不重复打开 ----


def test_add_component_window_not_duplicated(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        first = window._add_browser
        window._open_add_component()
        second = window._add_browser
        assert second is not first
        assert not first.isVisible() and second.isVisible()
        visible = [w for w in window.findChildren(ComponentBrowserWindow) if w.isVisible()]
        assert len(visible) == 1
    finally:
        window.close()


# ---- ①「选择部件」临时列表 ----


def test_select_component_list_texts_and_order(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 1, 50, 50, 100, 50), (2, 1, 150, 50, 100, 50), (3, 99, 50, 150, 100, 50),
    ])
    try:
        window._show_entry("大七", None)
        menu, _texts, _reasons = menu_map(window)
        select_menu = next(a.menu() for a in menu.actions() if a.text() == "选择部件")
        entries = [a.text() for a in select_menu.actions()]
        # 层级从大到小（顶层在前）；同编号第 i 个从最底层数起；缺轮廓标注
        assert entries[0] == "第 3 层：（无名）（编号 99）（缺少轮廓）"
        assert entries[1] == "第 2 层：甲（编号 1）同编号第 2 个"
        assert entries[2] == "第 1 层：甲（编号 1）同编号第 1 个"
    finally:
        window.close()


def test_select_component_menu_action_selects_row(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._run_menu_action(("select", editor.rows()[1].row_id))
        assert window._panel.selected_row() == editor.rows()[1].row_id
    finally:
        window.close()


def test_select_component_list_shows_no_components(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[])
    try:
        window._show_entry("大七", None)
        menu, _texts, _reasons = menu_map(window)
        select_menu = next(a.menu() for a in menu.actions() if a.text() == "选择部件")
        assert [a.text() for a in select_menu.actions()] == ["没有部件"]
    finally:
        window.close()


# ---- ⑤ 焦点与菜单状态栏 ----


def test_click_focuses_preview_and_menu_returns_focus(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        preview = window._panel._preview
        focus_calls: list[int] = []
        original = preview.setFocus

        def spy(*args, **kwargs):
            focus_calls.append(1)

        preview.setFocus = spy
        try:
            from test_preview_editing import device_point
            from test_preview_transforms import press_at, release_at

            press_at(window._panel, device_point(window._panel, 70, 70))
            release_at(window._panel, device_point(window._panel, 70, 70))
            assert preview._focus_from_user  # 点击后焦点进入预览
            window._run_menu_action(("undo",))  # 菜单执行命令后焦点回预览
            assert focus_calls
        finally:
            preview.setFocus = original
    finally:
        window.close()


def test_menu_status_text_lists_disabled_reasons(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        _menu, _texts, reasons = menu_map(window)

        class Action:
            def __init__(self, t):
                self._t = t

            def text(self):
                return self._t

        disabled = [(Action(t), r) for t, r in reasons.items()]
        text = window._menu_status_text(disabled)
        assert "上移一层：没有选中部件，请先点选一个部件" in text
        assert "撤销：没有可撤销的操作" in text
    finally:
        window.close()


# ---- ②「新增部件」组 ----


def test_add_component_target_refresh_success_path(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        assert browser._add_button.text() == "加入当前减字「大七」"
        # 窗口开着时切到另一个可编辑条目：文案刷新，确认写入新目标（§3.4）
        window._show_entry("大七六就挑四", None)
        assert browser._add_button.text() == "加入当前减字「大七六就挑四」"
        editor = window._session.entry_editor("大七六就挑四")
        before = len(editor.rows())
        browser.select_component(0)
        browser.add_selected()
        assert not browser.isVisible()
        assert len(window._session.entry_editor("大七六就挑四").rows()) == before + 1
        assert len(window._session.entry_editor("大七").rows()) == 1  # 旧目标未写
    finally:
        window.close()


def test_add_component_third_disable_reason(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        window._show_entry(None, None)  # 中栏清空
        assert not browser._add_button.isEnabled()
        assert (
            browser._add_button.toolTip()
            == "中栏没有显示减字，请先选中一个减字"
        )
    finally:
        window.close()


def test_add_component_no_selection_hint(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        before = len(window._session.entry_editor("大七").rows())
        browser.add_selected()  # 没有选中构件
        assert browser.statusBar().currentMessage() == "请先选中一个构件。"
        assert len(window._session.entry_editor("大七").rows()) == before
    finally:
        window.close()


def test_add_component_dual_sources(tmp_path, qapp):
    from jianzipu.gui.app import MainWindow as MW

    style = make_fixture_db(tmp_path / "style.sqlite")
    # 只开自定义库（无风格库）：候选来自自定义库已有轮廓
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)
    window = MW()
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    window.load_custom_library(custom)
    window.show()
    QApplication.processEvents()
    try:
        window._show_entry("大七", None)
        assert window._component_candidates()  # 自定义库轮廓
        window._open_add_component()
        assert window._add_browser is not None
    finally:
        window.close()

    # 两处皆无候选：入口置灰（可编辑状态 + 空轮廓来源）
    empty = MW()
    empty._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    empty.new_custom_library(tmp_path / "blank.sqlite")
    empty.show()
    QApplication.processEvents()
    try:
        conn = sqlite3.connect(empty._session.library.path)
        conn.execute(
            "INSERT INTO jianzi (InputText, Title, SourceAuthor, SourceID)"
            " VALUES ('大七', 't', NULL, NULL)"
        )
        conn.execute(
            "INSERT INTO node (InputText, Seq, StrokeID, DistX, DistY, DistWidth, DistHeight)"
            " VALUES ('大七', 1, 1, 50, 50, 100, 100)"
        )
        conn.commit()
        conn.close()
        empty._refresh_custom_list()
        empty._show_entry("大七", None)
        assert empty._component_candidates() == []
        menu, _texts, reasons = menu_map(empty)
        assert (
            reasons["添加部件…"]
            == "没有可选的部件：请先加载风格库，或打开含有部件轮廓的自定义库"
        )
    finally:
        empty.close()


def test_add_component_repeat_adds(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        before = len(editor.rows())
        for _ in range(2):
            window._open_add_component()
            browser = window._add_browser
            browser.select_component(0)
            browser.add_selected()
        assert len(editor.rows()) == before + 2  # 同一部件可重复加入
    finally:
        window.close()


# ---- ⑤ 层级调整改变「选择部件」列表顺序 ----


def test_layer_ops_change_select_list_order(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)

        def list_order():
            menu, _texts, _reasons = menu_map(window)
            select_menu = next(a.menu() for a in menu.actions() if a.text() == "选择部件")
            return [a.text() for a in select_menu.actions()]

        before = list_order()
        window._layer_command("up")  # 无重叠也算一次操作，列表顺序随之变
        after = list_order()
        assert before != after
        assert window._panel.selected_row() == rows[0].row_id  # 仍选中同一行
    finally:
        window.close()


# ---- ⑥ 数据与兼容：风格库哈希不变 ----


def test_style_library_file_hash_unchanged(tmp_path, qapp):
    import hashlib

    window, style, _custom = make_window(tmp_path)
    try:
        before = hashlib.sha256(style.read_bytes()).hexdigest()
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.rotate(editor.rows()[0].row_id, 30)
        editor.append(1)
        window.save_custom_library()
        assert hashlib.sha256(style.read_bytes()).hexdigest() == before
    finally:
        window.close()


# ---- RR-1 ① 新增部件负路径 ----


def test_add_confirm_after_unload_custom_writes_nothing(tmp_path, qapp):
    """卸载自定义库后确认零写入（§10.5 改写：失败路径 = 中栏没有显示减字）。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        window._unload_custom_library()
        assert window._session.library is None
        assert not browser.add_selected()  # 确认零写入（Spec:353 直调确认路径）
        assert browser.isVisible()  # 校验失败窗口保持打开
        assert window.statusBar().currentMessage() == "中栏没有显示减字，请先选中一个减字"
    finally:
        window.close()


def test_add_validation_failure_keeps_dirty_state(tmp_path, qapp):
    """校验失败不改标脏状态（§10.5 改写：失败路径用对照视图）。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        # 先物化出临时版本（此后风格原版 = 对照视图）
        window._show_entry("大换七", window._libraries[0])
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))
        show_style_original(window)
        assert window._panel.is_comparison()
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        # 干净状态：校验失败后仍干净（临时编辑不标脏自定义库，Spec:337）
        browser.add_selected()
        assert window._session.is_dirty is False
        # 脏状态：校验失败后仍脏（不改变既有标脏状态，Spec:355）
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert window._session.is_dirty is True
        show_style_original(window)
        browser.add_selected()
        assert window._session.is_dirty is True
    finally:
        window.close()


def test_add_button_refreshes_on_history_rename_delete(tmp_path, qapp):
    from PySide6.QtWidgets import QInputDialog

    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        # 浏览历史：按钮文案跟随中栏条目（Spec:351）
        window._show_entry("大七六就挑四", None, record=True)
        assert browser._add_button.text() == "加入当前减字「大七六就挑四」"
        window._history_back()
        assert browser._add_button.text() == "加入当前减字「大七」"
        # 重命名当前条目（另一等价类）：中栏重显新编码，文案刷新
        window._show_entry("大七", None)
        original = QInputDialog.getText
        QInputDialog.getText = lambda *a, **k: ("新七", True)
        try:
            window._rename_custom_entry("大七")
        finally:
            QInputDialog.getText = original
        assert browser._add_button.text() == "加入当前减字「新七」"
        # 删除当前条目：中栏清空，按钮不可用（第三禁用原因）
        original_q = QMessageBox.question
        QMessageBox.question = lambda *a, **k: QMessageBox.StandardButton.Yes
        try:
            window._delete_custom_entry("新七")
        finally:
            QMessageBox.question = original_q
        assert not browser._add_button.isEnabled()
        assert (
            browser._add_button.toolTip()
            == "中栏没有显示减字，请先选中一个减字"
        )
    finally:
        window.close()


def test_save_close_styles_reopen_still_previews_and_compiles(tmp_path, qapp):
    from jianzipu.compile.builder import build_font

    window, style, custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.rotate(editor.rows()[0].row_id, 30)
        window.save_custom_library()
        # 关闭全部风格库后重开：自包含轮廓仍可预览与编译（Spec:361）
        for library in list(window._libraries):
            window._unload_style_library(str(library.path))
        window.load_custom_library(custom)
        window._show_entry("大七", None)
        preview = window._panel._preview
        assert preview._shapes and preview._shapes[0].paths is not None
        result = build_font(window._session.library.path, tmp_path / "out", formats=("ttf",))
        assert result.ttf_path.exists()
    finally:
        window.close()


# ---- RR-1 ② 空条目 GUI ----


def test_empty_entry_first_add_selected_and_status(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[])
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        browser.add_selected()
        editor = window._session.entry_editor("大七")
        assert window._panel.selected_row() == editor.rows()[0].row_id  # 新增后自动选中
        assert "已将「甲」加入「大七」" in window.statusBar().currentMessage()  # 操作结果
        window._refresh_status()  # 闪示过后常驻行的层数段（Spec:373）
        assert "已选中「甲」：第 1 层，共 1 层" in window.statusBar().currentMessage()
    finally:
        window.close()


def test_empty_entry_undo_first_add_returns_state(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[])
    try:
        window._show_entry("大七", None)
        window._open_add_component()
        browser = window._add_browser
        browser.select_component(0)
        browser.add_selected()
        window._undo_shortcut()  # 撤销首次新增：回到没有部件、没有选中（Spec:376）
        assert window._session.entry_editor("大七").rows() == []
        assert window._panel.selected_row() is None
        assert (
            "这个减字没有部件，可用「添加部件…」加入"
            in window.statusBar().currentMessage()
        )
    finally:
        window.close()


def test_empty_entry_blank_preview(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[])
    try:
        window._show_entry("大七", None)
        assert window._panel._preview._shapes == []  # 预览空白（Spec:368）
    finally:
        window.close()


def test_empty_entry_no_components_row_not_selectable(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[])
    try:
        window._show_entry("大七", None)
        menu, _texts, _reasons = menu_map(window)
        select_menu = next(a.menu() for a in menu.actions() if a.text() == "选择部件")
        (only,) = select_menu.actions()
        assert only.text() == "没有部件"
        assert not only.isEnabled()  # 「没有部件」行不可选（Spec:369）
    finally:
        window.close()


# ---- RR-1 ③ 删除 ----


def test_delete_topmost_selects_one_below(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path, custom_rows=[
        (1, 1, 5, 5, 60, 60), (2, 2, 100, 5, 60, 60), (3, 1, 200, 5, 60, 60),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        rows = editor.rows()
        window._panel.select_row(rows[2].row_id)  # 最顶层
        window._run_menu_action(("delete",))
        assert window._panel.selected_row() == rows[1].row_id  # 删顶层 → 选中下方一层
    finally:
        window.close()


def test_delete_and_scale_keep_component_table(tmp_path, qapp):
    from test_editing import disk_table

    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 1, 5, 5, 60, 60), (2, 2, 100, 5, 60, 60), (3, 1, 200, 5, 60, 60),
    ])
    try:
        work = window._session.library.path
        before = disk_table(work, "component")
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[2].row_id)
        window._run_menu_action(("delete",))
        window._panel.select_row(editor.rows()[0].row_id)
        window._run_menu_action(("layer", "front"))
        assert disk_table(work, "component") == before  # component 表不变（Spec:380/:329）
    finally:
        window.close()


# ---- RR-1 ④ 撤销/版本 ----


def test_undo_redo_transform_keeps_same_row_selected(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        rows = editor.rows()
        window._panel.select_row(rows[0].row_id)
        editor.move(rows[0].row_id, 5, 5)
        window._panel.refresh_rows()
        window._undo_shortcut()
        assert window._panel.selected_row() == rows[0].row_id  # 撤销后仍选中原行（Spec:405）
        window._redo_shortcut()
        assert window._panel.selected_row() == rows[0].row_id
    finally:
        window.close()


def test_switch_back_with_gone_row_no_selection(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path, custom_rows=[
        (1, 1, 5, 5, 60, 60), (2, 2, 100, 5, 60, 60),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        rows = editor.rows()
        window._panel.select_row(rows[1].row_id)
        window._panel.set_current(1)  # 切到风格库版本（隐藏线框、记住 id）
        editor.remove(rows[1].row_id)  # 行在后台被删
        window._panel.refresh_rows()
        window._panel.set_current(0)  # 切回：行不存在 → 无选中（Spec:430）
        assert window._panel.selected_row() is None
        assert "已选中" not in window.statusBar().currentMessage()
    finally:
        window.close()


def test_status_layer_after_version_switch(tmp_path, qapp):
    """层数段随版本切换（§10.5 改写）：custom/temp/armed 有层数段；对照视图无。"""
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        window._panel.select_row(editor.rows()[0].row_id)
        assert "第 1 层" in window.statusBar().currentMessage()
        # armed 风格版本：有层数段（Spec:429 修订）
        window._panel.set_current(1)
        window._on_version_selected(1)
        assert "第 1 层" in window.statusBar().currentMessage()
        # 在 armed 上首次编辑 → 物化：临时版本有层数段 + 「临时编辑（未挑选）」
        window._run_menu_action(("layer", "up"))
        assert "临时编辑（未挑选）" in window.statusBar().currentMessage()
        assert "共 2 层" in window.statusBar().currentMessage()  # 层级命令后名次变化
        # 对照视图：无层数段
        show_style_original(window)
        assert "层" not in window.statusBar().currentMessage()
    finally:
        window.close()


def test_save_undo_redo_dirty_and_prompt(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        window.save_custom_library()
        assert window._session.is_dirty is False
        window._undo_shortcut()
        assert window._session.is_dirty is True  # 撤销重标脏
        window._redo_shortcut()
        assert window._session.is_dirty is True
        prompts: list[int] = []

        def ask():
            prompts.append(1)
            return QMessageBox.StandardButton.Cancel

        window._ask_unsaved_changes = ask
        from PySide6.QtGui import QCloseEvent

        event = QCloseEvent()
        window.closeEvent(event)
        assert prompts == [1]  # 关闭时三选提示（Spec:421）
        assert not event.isAccepted()  # 取消则不关
        window._ask_unsaved_changes = (
            lambda: QMessageBox.StandardButton.Discard
        )  # 真正放行关闭，避免临时工作副本滞留
    finally:
        window.close()


# ---- RR-1 ⑤ 键盘/状态栏 ----


def test_keyboard_only_flow(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path, custom_rows=[
        (1, 1, 5, 5, 60, 60), (2, 2, 100, 5, 60, 60),
    ])
    try:
        window._show_entry("大七", None)
        preview = window._panel._preview
        preview.setFocus()
        send_to(preview, Qt.Key.Key_Tab)          # 选中第 1 层
        assert window._panel.selected_row() == 1
        send_to(preview, Qt.Key.Key_Tab)          # 第 2 层
        assert window._panel.selected_row() == 2
        send_to(preview, Qt.Key.Key_Delete)        # 删除（键盘全流程，Spec:442）
        assert len(disk_rows(window._session.library.path, "大七")) == 1
    finally:
        window.close()


def test_dashed_and_selection_line_styles_distinct(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 99, 50, 50, 100, 100),  # 缺轮廓：虚线框
    ])
    try:
        window._show_entry("大七", None)
        preview = window._panel._preview
        dashed = preview.grab().toImage()
        window._panel.select_row(window._session.entry_editor("大七").rows()[0].row_id)
        QApplication.processEvents()
        framed = preview.grab().toImage()
        assert dashed != framed  # 选中线框叠加可见
        # 线型区分：虚线框边缘列有缺口，选中框边缘列连续（Spec:443）
        from jianzipu.gui.preview import GRID

        ox, oy, side = preview._viewport()
        k = side / GRID

        def ink_columns(image, y_grid, x_from, x_to):
            y0 = int(oy + y_grid * k)
            cols = []
            for x in range(x_from, x_to):
                px = int(ox + x * k)
                cols.append(
                    any(
                        image.pixel(px, yy) != image.pixel(1, 1)
                        for yy in range(max(0, y0 - 2), y0 + 3)
                    )
                )
            return cols

        dashed_cols = ink_columns(dashed, 50, 55, 145)      # 虚线框贴摆放矩形顶边
        frame_cols = ink_columns(framed, 47.5, 55, 145)     # 选中框外扩 2.5 的顶边
        assert not all(dashed_cols)  # 虚线断点（有缺口）
        assert all(frame_cols)      # 实线连续
        assert dashed != framed
    finally:
        window.close()


def test_style_version_ctrl_z_key_path_noop(tmp_path, qapp):
    """armed/对照视图的 Ctrl+Z/Y：不提示、不物化、撤销栈不动（TD-5/T-1）。"""
    window, _style, _custom = make_window(tmp_path)
    prompts: list = []
    window._ask_first_edit = lambda text: prompts.append(text) or True
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert editor.can_undo()
        # armed 风格版本：物化前无可撤销步，撤销/重做不触发首次编辑提示
        window._show_entry("大换七", window._libraries[0])
        assert window._panel.is_armed()
        window._undo_shortcut()
        window._redo_shortcut()
        assert prompts == []
        assert window._temp.library is None  # 未物化
        assert editor.can_undo()  # 自定义撤销栈不动
        # 对照视图同样不动（Spec:482）
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        window._run_menu_action(("layer", "up"))  # 物化出临时版本
        show_style_original(window)
        assert window._panel.is_comparison()
        window._undo_shortcut()
        window._redo_shortcut()
        assert editor.can_undo()  # 两个栈都不动
    finally:
        window.close()


def test_missing_outline_selection_status_note(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 99, 50, 50, 100, 100),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        message = window.statusBar().currentMessage()
        assert "已选中「（无名）」：第 1 层，共 1 层（缺少轮廓）" in message  # Spec:450
    finally:
        window.close()


def test_menu_open_status_list_shown_and_restored(tmp_path, qapp):
    from PySide6.QtCore import QPoint

    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        seen: list[str] = []
        original_build = window._build_preview_menu

        def build_and_stub():
            menu, disabled = original_build()
            # 实例级补丁：菜单 exec 直接返回，收集打开期间的状态栏文本
            menu.exec = lambda pos: (
                seen.append(window.statusBar().currentMessage()),
                None,
            )[1]
            return menu, disabled

        window._build_preview_menu = build_and_stub
        try:
            window._preview_context_menu(QPoint(0, 0))
        finally:
            window._build_preview_menu = original_build
        assert any("没有选中部件" in text for text in seen)  # 打开期间列出原因
        assert "没有选中部件" not in window.statusBar().currentMessage()  # 关闭后恢复
    finally:
        window.close()


def test_delete_hint_at_one_component(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)  # 1 个部件
        editor = window._session.entry_editor("大七")
        window._panel.select_row(editor.rows()[0].row_id)
        window._on_delete_requested()  # 不删除，原因提示 5 秒（Spec:383）
        assert window.statusBar().currentMessage() == "条目至少保留 1 个部件"
        assert len(editor.rows()) == 1
    finally:
        window.close()


# ---- RR-1 ⑥ 旋转端到端（状态栏） ----


def test_rotated_aabb_out_of_bounds_status(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 1, 300, 100, 100, 100),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.rotate(editor.rows()[0].row_id, 45)  # AABB 越出 350（Spec:340）
        window._panel.refresh_rows()
        assert "有 1 个部件超出字身框" in window.statusBar().currentMessage()
    finally:
        window.close()


def test_scale_out_of_bounds_with_rotation(tmp_path, qapp):
    from test_preview_editing import device_point
    from test_preview_transforms import press_at, move_to, release_at

    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 1, 250, 250, 60, 60),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.rotate(editor.rows()[0].row_id, 30)
        window._panel.refresh_rows()
        window._panel.select_row(editor.rows()[0].row_id)
        preview = window._panel._preview
        corner = [
            pos
            for kind, signs, pos in preview._handles()
            if kind == "scale" and signs == (1, 1)
        ][0]
        press_at(window._panel, corner)
        move_to(window._panel, device_point(window._panel, 345, 345))
        release_at(window._panel, device_point(window._panel, 345, 345))
        assert "有 1 个部件超出字身框" in window.statusBar().currentMessage()
    finally:
        window.close()


# ---- RR-1 ⑦ 层级 ----


def test_layer_op_hit_and_list_order_agree(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path, custom_rows=[
        (1, 1, 50, 50, 100, 100), (2, 2, 60, 60, 100, 100),
    ])
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        rows = editor.rows()
        window._panel.select_row(rows[1].row_id)
        window._run_menu_action(("layer", "back"))  # 置于底层：Seq 对调
        menu, _texts, _reasons = menu_map(window)
        select_menu = next(a.menu() for a in menu.actions() if a.text() == "选择部件")
        listed = [a.text() for a in select_menu.actions()]
        # 乙（原第 2 层）置于底层后：列表顶层是甲（第 2 层），底层是乙（第 1 层）
        assert listed[0].startswith("第 2 层：甲")
        assert listed[1].startswith("第 1 层：乙")
        # 命中与列表一致：重叠区现在命中 Seq 最大者（原第 1 行）
        from test_preview_editing import device_point
        from test_preview_transforms import press_at, release_at

        press_at(window._panel, device_point(window._panel, 110, 110))
        release_at(window._panel, device_point(window._panel, 110, 110))
        assert window._panel.selected_row() == rows[0].row_id
    finally:
        window.close()


# ---- RR-1 ⑧ 保存回归 ----


def test_ctrl_s_shortcut_saves(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert window._session.is_dirty
        window.activateWindow()  # 多窗环境下激活（offscreen 需显式激活）
        QApplication.processEvents()
        send_to(
            QApplication.focusWidget() or window,
            Qt.Key.Key_S,
            Qt.KeyboardModifier.ControlModifier,
        )  # Ctrl+S 真实按键路径（Spec:455）
        assert window._session.is_dirty is False  # 快捷键触发保存
    finally:
        window.close()


def test_reopen_compares_all_dist_fields(tmp_path, qapp):
    window, _style, custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        row_id = editor.rows()[0].row_id
        editor.move(row_id, 11, 22)
        editor.scale(row_id, 77, 88, anchor=(1, 1))
        editor.rotate(row_id, 15)
        expected = editor.rows()
        window.save_custom_library()
    finally:
        window.close()
    reopened = MainWindow()
    reopened._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    reopened.load_style_library(_style)
    reopened.load_custom_library(custom)
    reopened.show()
    QApplication.processEvents()
    try:
        reopened._show_entry("大换七", None)
        rows = reopened._session.entry_editor("大换七").rows()
        # 四个 Dist* 与 Rotation 全量比对（Spec:456）
        assert [
            (r.seq, r.stroke_id, r.dist_x, r.dist_y, r.dist_width, r.dist_height, r.rotation)
            for r in rows
        ] == [
            (r.seq, r.stroke_id, r.dist_x, r.dist_y, r.dist_width, r.dist_height, r.rotation)
            for r in expected
        ]
    finally:
        reopened.close()


# ---- RR-1 ⑨ .raw 与风格库哈希 ----


def test_raw_and_style_hashes_unchanged(tmp_path, qapp):
    import hashlib

    window, style, _custom = make_window(tmp_path)
    raw_sentinel = style.parent / ".raw"  # TR-12：哨兵文件，前后哈希必须相同
    raw_sentinel.write_bytes(b"raw-sentinel")
    raw_before = hashlib.sha256(raw_sentinel.read_bytes()).hexdigest()
    style_before = hashlib.sha256(style.read_bytes()).hexdigest()
    try:
        window._show_entry("大七", None)
        editor = window._session.entry_editor("大七")
        editor.rotate(editor.rows()[0].row_id, 30)
        editor.append(1)
        window.save_custom_library()
        assert hashlib.sha256(style.read_bytes()).hexdigest() == style_before
        assert hashlib.sha256(raw_sentinel.read_bytes()).hexdigest() == raw_before
    finally:
        window.close()


# ---- RR-1 ⑩ 未打开自定义库不出现手柄 ----


def test_handles_armed_vs_comparison_without_custom(tmp_path, qapp):
    """D11 重定（§10.5，原「未打开自定义库不出现手柄」作废）：
    未打开自定义库时 armed 风格版本选中后出现手柄；对照视图不出现手柄。"""
    style = make_fixture_db(tmp_path / "style.sqlite")
    window = MainWindow()
    window._ask_unsaved_changes = lambda: QMessageBox.StandardButton.Discard
    window._ask_first_edit = lambda text: True
    window._ask_discard_temp = lambda: True
    window.load_style_library(style)
    window.show()
    QApplication.processEvents()
    try:
        window._show_entry("大换七", window._libraries[0])
        assert window._panel.is_armed()
        preview = window._panel._preview
        assert preview._handles() == []  # 未选中：无手柄
        rows = window._panel.current_rows()
        window._panel.select_row(rows[0].row_id)
        kinds = [kind for kind, _signs, _pos in preview._handles()]
        assert kinds.count("scale") == 4 and kinds.count("rotate") == 1  # Spec:381
        # 物化后风格原版 = 对照视图：无手柄（选中被隐藏保留）
        window._run_menu_action(("layer", "up"))
        show_style_original(window)
        assert window._panel.is_comparison()
        assert preview._handles() == []
    finally:
        window.close()


# ---- RR-4：菜单执行命令后焦点回预览（独立断言） ----


def test_menu_return_focus_path(tmp_path, qapp):
    window, _style, _custom = make_window(tmp_path)
    try:
        window._show_entry("大换七", None)
        editor = window._session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        preview = window._panel._preview
        focus_calls: list[int] = []
        original = preview.setFocus

        def spy(*args, **kwargs):
            focus_calls.append(1)

        preview.setFocus = spy
        try:
            window._after_menu(("undo",))  # 菜单收尾路径（app.py 焦点回预览）
            assert focus_calls == [1]
        finally:
            preview.setFocus = original
    finally:
        window.close()
