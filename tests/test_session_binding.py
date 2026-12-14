"""CustomSession.entry_editor 绑定测试：等价类判同、四种清栈事件、脏标记汇合。

会话层不依赖 QApplication（只用到 QMessageBox 枚举），但统一 offscreen 以防
Qt 平台插件在无显示环境初始化失败。
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QMessageBox

from jianzipu.core.library import create_custom_db, delete_entry, rename_entry
from jianzipu.gui.custom_session import CustomSession
from test_library import make_fixture_db


def make_session(tmp_path):
    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)
    session = CustomSession(lambda: QMessageBox.StandardButton.Discard)
    session.open(custom)
    return session


def test_resolves_shown_text_to_stored_input_text(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大換七")  # 繁体写法 → 库内简体
        assert editor is not None
        assert editor.entry_text == "大换七"
    finally:
        session.close()


def test_version_switch_returns_same_editor_with_history(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        again = session.entry_editor("大換七")  # 切到风格库版本的写法
        assert again is editor
        assert again.can_undo()
    finally:
        session.close()


def test_switch_entry_replaces_editor_and_history(tmp_path):
    session = make_session(tmp_path)
    try:
        first = session.entry_editor("大换七")
        first.move(first.rows()[0].row_id, 5, 5)
        second = session.entry_editor("大七")
        assert second is not first
        assert not second.can_undo()
        assert second.entry_text == "大七"
    finally:
        session.close()


def test_find_miss_clears_binding(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert session.entry_editor("不存在的编码") is None
        fresh = session.entry_editor("大换七")
        assert fresh is not editor
        assert not fresh.can_undo()
    finally:
        session.close()


def test_none_shown_text_does_not_clear_binding(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert session.entry_editor(None) is None
        again = session.entry_editor("大换七")
        assert again is editor
        assert again.can_undo()
    finally:
        session.close()


def test_close_clears_binding(tmp_path):
    session = make_session(tmp_path)
    editor = session.entry_editor("大换七")
    editor.move(editor.rows()[0].row_id, 5, 5)
    session.close()
    assert session.entry_editor("大换七") is None


def test_open_clears_binding(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        other = tmp_path / "other.sqlite"
        create_custom_db(other, source=make_fixture_db(tmp_path / "s2.sqlite"))
        session.open(other)
        fresh = session.entry_editor("大换七")
        assert fresh is not editor
        assert not fresh.can_undo()
    finally:
        session.close()


def test_create_blank_clears_binding(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        session.create_blank(tmp_path / "blank.sqlite")
        assert session.entry_editor("大换七") is None
    finally:
        session.close()


def test_write_marks_session_dirty(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        assert not session.is_dirty
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert session.is_dirty
        session.save()
        assert not session.is_dirty
        editor.undo()  # 撤销写入同样重新标脏
        assert session.is_dirty
    finally:
        session.close()


def test_rename_current_entry_same_class_keeps_history(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        # 同等价类重命名：简体不变量下文本不变，绑定原样保留
        result = rename_entry(session.library.path, "大换七", "大換七")
        assert result.normalized_text == "大换七"
        again = session.entry_editor(result.normalized_text)
        assert again is editor
        assert again.can_undo()
    finally:
        session.close()


def test_rename_current_entry_other_class_resets(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        result = rename_entry(session.library.path, "大换七", "大换七七")
        fresh = session.entry_editor(result.normalized_text)
        assert fresh is not editor
        assert not fresh.can_undo()
        assert fresh.entry_text == "大换七七"
        assert len(fresh.rows()) == 2  # node 行随重命名级联
    finally:
        session.close()


def test_rename_other_entry_does_not_touch_binding(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        rename_entry(session.library.path, "大七", "大七六")
        again = session.entry_editor("大换七")
        assert again is editor
        assert again.can_undo()
    finally:
        session.close()


def test_delete_current_entry_returns_none(tmp_path):
    session = make_session(tmp_path)
    try:
        editor = session.entry_editor("大换七")
        editor.move(editor.rows()[0].row_id, 5, 5)
        delete_entry(session.library.path, "大换七")
        assert session.entry_editor("大换七") is None
    finally:
        session.close()


def test_no_library_returns_none(tmp_path):
    session = CustomSession(lambda: QMessageBox.StandardButton.Discard)
    assert session.entry_editor("大换七") is None
    assert session.entry_editor(None) is None


# ---- 工作副本 schema 升级（批 2：D10/I8 前置） ----


def test_open_upgrades_work_copy_only_not_disk_file(tmp_path):
    """open 把 Rotation 列补在工作副本上；磁盘原文件一个字节不变。"""
    import hashlib
    import sqlite3

    from jianzipu.core.library import has_rotation_column

    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)
    conn = sqlite3.connect(custom)
    conn.execute("ALTER TABLE node DROP COLUMN Rotation")  # 旧库现场
    conn.commit()
    conn.close()
    before = hashlib.sha256(custom.read_bytes()).hexdigest()

    session = CustomSession(lambda: QMessageBox.StandardButton.Discard)
    session.open(custom)
    try:
        work = session.library.path
        assert work != custom
        wconn = sqlite3.connect(f"file:{work}?mode=ro", uri=True)
        try:
            assert has_rotation_column(wconn)
        finally:
            wconn.close()
        assert hashlib.sha256(custom.read_bytes()).hexdigest() == before
    finally:
        session.close()


def test_create_blank_work_copy_has_rotation_column(tmp_path):
    import sqlite3

    from jianzipu.core.library import has_rotation_column

    session = CustomSession(lambda: QMessageBox.StandardButton.Discard)
    session.create_blank(tmp_path / "new.sqlite")
    try:
        wconn = sqlite3.connect(f"file:{session.library.path}?mode=ro", uri=True)
        try:
            assert has_rotation_column(wconn)
        finally:
            wconn.close()
        assert not (tmp_path / "new.sqlite").exists()  # 磁盘文件等保存才出现
    finally:
        session.close()


def test_save_writes_rotation_column_to_disk_with_zero(tmp_path):
    """旧库打开（工作副本补列）→ 保存 → 磁盘带上列且各行 0°（数据与兼容）。"""
    import hashlib
    import sqlite3

    from jianzipu.core.library import has_rotation_column

    style = make_fixture_db(tmp_path / "style.sqlite")
    custom = tmp_path / "custom.sqlite"
    create_custom_db(custom, source=style)
    conn = sqlite3.connect(custom)
    conn.execute("ALTER TABLE node DROP COLUMN Rotation")  # 旧库现场
    conn.commit()
    conn.close()
    session = CustomSession(lambda: QMessageBox.StandardButton.Discard)
    session.open(custom)
    try:
        session.save()
        conn = sqlite3.connect(f"file:{custom}?mode=ro", uri=True)
        try:
            assert has_rotation_column(conn)
            rotations = {row[0] for row in conn.execute("SELECT Rotation FROM node")}
        finally:
            conn.close()
        assert rotations == {0}
    finally:
        session.close()
