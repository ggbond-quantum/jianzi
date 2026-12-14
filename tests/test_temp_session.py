"""临时库会话测试（批 6：TD-1/TD-3/IT-1/IT-2，ADR 0015）。

验证 TempSession 的懒创建、物化、条目编辑器绑定、clear_entry 先解绑（IT-1）、
丢弃确认与清理；全程风格库/自定义库原文件哈希不变（IT-2）。
"""

import hashlib
import sqlite3
from pathlib import Path

import pytest

from jianzipu.core.library import JianziLibrary, create_custom_db
from jianzipu.gui.temp_session import TempSession
from test_library import make_fixture_db


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_session(prompts: list | None = None, discards: list | None = None):
    """ask_create/ask_discard 记录调用；默认全部确认。"""
    prompts = [] if prompts is None else prompts
    discards = [] if discards is None else discards

    def ask_create(text: str) -> bool:
        prompts.append(text)
        return True

    def ask_discard() -> bool:
        discards.append(1)
        return True

    return TempSession(ask_create, ask_discard), prompts, discards


def test_lazy_creation_cancel_has_no_side_effects(tmp_path, monkeypatch):
    """取消首次编辑提示：不建库、不落文件（TD-1 懒创建）。"""
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    before = file_hash(style_path)

    def boom(*args, **kwargs):
        raise AssertionError("取消时不得创建临时目录")

    monkeypatch.setattr(
        "jianzipu.gui.temp_session.tempfile.TemporaryDirectory", boom
    )
    prompts: list = []
    session = TempSession(lambda text: prompts.append(text) or False, lambda: True)
    try:
        source = JianziLibrary.load(style_path)
        try:
            assert session.materialize("大七", source) is None
        finally:
            source.close()
        assert prompts == ["大七"]  # 提示过一次
        assert session.library is None  # 库未创建
        assert file_hash(style_path) == before
    finally:
        session.close()


def test_materialize_missing_outline_rejected(tmp_path):
    """缺轮廓的条目不可物化（Spec:533），且零副作用。"""
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    conn = sqlite3.connect(style_path)
    conn.execute("DELETE FROM component WHERE StrokeID = 2")  # 大換七 用到 2
    conn.commit()
    conn.close()
    session, prompts, _ = make_session()
    try:
        source = JianziLibrary.load(style_path)
        try:
            assert session.materialize("大換七", source) is None
        finally:
            source.close()
        assert prompts == ["大換七"]
        assert session.library is None
    finally:
        session.close()


def test_materialize_creates_library_and_copies_entry(tmp_path):
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    conn = sqlite3.connect(style_path)
    conn.execute("UPDATE node SET Rotation = 45 WHERE InputText = '大七' AND Seq = 1")
    conn.commit()
    conn.close()
    before = file_hash(style_path)
    session, prompts, _ = make_session()
    try:
        source = JianziLibrary.load(style_path)
        try:
            entry = session.materialize("大七", source)
        finally:
            source.close()
        assert entry is not None and entry.input_text == "大七"
        assert prompts == ["大七"]
        assert session.has_entry("大七")
        assert session.entry("大七") == entry
        from jianzipu.core.scripts import equivalence_key

        assert session.marked_keys() == {equivalence_key("大七")}  # 树标记为等价键集合
        # 临时库自包含：node 行含 Rotation、轮廓已复制
        conn = sqlite3.connect(f"file:{session.library.path}?mode=ro", uri=True)
        try:
            rotations = [row[0] for row in conn.execute("SELECT Rotation FROM node ORDER BY Seq")]
            components = {row[0] for row in conn.execute("SELECT StrokeID FROM component")}
        finally:
            conn.close()
        assert rotations == [45]
        assert components == {1}  # 只复制用到的轮廓
        assert file_hash(style_path) == before  # 风格库零写入（IT-2）
    finally:
        session.close()


def test_materialize_duplicate_returns_none(tmp_path):
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    session, prompts, _ = make_session()
    try:
        source = JianziLibrary.load(style_path)
        try:
            assert session.materialize("大七", source) is not None
            assert session.materialize("大七", source) is None  # 已存在不覆盖
        finally:
            source.close()
        assert prompts == ["大七", "大七"]
    finally:
        session.close()


def test_entry_editor_binding_equivalence_and_rebuild(tmp_path):
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    session, _, _ = make_session()
    try:
        assert session.entry_editor("大七") is None  # 未物化：无绑定
        source = JianziLibrary.load(style_path)
        try:
            session.materialize("大七", source)
        finally:
            source.close()
        editor = session.entry_editor("大七")
        assert editor is not None and editor.entry_text == "大七"
        assert session.entry_editor("大七") is editor  # 同等价类复用（历史保留）
        editor.move(editor.rows()[0].row_id, 5, 5)
        assert editor.can_undo()
        assert session.entry_editor("大七") is editor  # 历史仍在
        assert session.entry_editor("不存在") is None  # 无命中 → 清绑定
        rebuilt = session.entry_editor("大七")
        assert rebuilt is not None and rebuilt is not editor
        assert not rebuilt.can_undo()  # 释放重建 = 历史清空（Spec:550）
    finally:
        session.close()


def test_clear_entry_unbinds_first_then_deletes(tmp_path):
    """IT-1：clear_entry 先解绑编辑器再删条目（绑定期间唯一写方）。"""
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    session, _, _ = make_session()
    try:
        source = JianziLibrary.load(style_path)
        try:
            session.materialize("大七", source)
        finally:
            source.close()
        editor = session.entry_editor("大七")
        editor.move(editor.rows()[0].row_id, 5, 5)  # 产生绑定期内的写
        session.clear_entry("大七")
        assert session.entry_editor("大七") is None  # 绑定已解除
        assert not session.has_entry("大七")
        assert not session.has_unpicked()
        conn = sqlite3.connect(f"file:{session.library.path}?mode=ro", uri=True)
        try:
            assert conn.execute("SELECT COUNT(*) FROM node").fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM jianzi").fetchone()[0] == 0
        finally:
            conn.close()
    finally:
        session.close()


def test_has_unpicked_and_confirm_discard(tmp_path):
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    discards: list = []
    session = TempSession(lambda text: True, lambda: discards.append(1) or True)
    try:
        assert session.has_unpicked() is False
        assert session.confirm_discard() is True  # 无未挑选编辑：不打扰
        assert discards == []
        source = JianziLibrary.load(style_path)
        try:
            session.materialize("大七", source)
        finally:
            source.close()
        assert session.has_unpicked() is True
        assert session.confirm_discard() is True
        assert discards == [1]  # 有未挑选编辑：提示一次
    finally:
        session.close()


def test_close_cleans_up_temp_directory(tmp_path):
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    session, _, _ = make_session()
    source = JianziLibrary.load(style_path)
    try:
        session.materialize("大七", source)
    finally:
        source.close()
    work = session.library.path
    session.close()
    assert session.library is None
    assert not work.exists()  # 临时目录已清理
    assert session.entry_editor("大七") is None


def test_temp_edits_never_write_source_or_custom_original(tmp_path):
    """IT-2：物化/编辑/清条目全程风格库与自定义库原文件哈希不变。"""
    style_path = make_fixture_db(tmp_path / "style.sqlite")
    custom_path = tmp_path / "custom.sqlite"
    create_custom_db(custom_path, source=style_path)
    style_before = file_hash(style_path)
    custom_before = file_hash(custom_path)
    session, _, _ = make_session()
    try:
        source = JianziLibrary.load(style_path)
        try:
            session.materialize("大七", source)
        finally:
            source.close()
        editor = session.entry_editor("大七")
        editor.rotate(editor.rows()[0].row_id, 30)
        editor.scale(editor.rows()[0].row_id, 50, 60, anchor=(1, 1))
        session.clear_entry("大七")
        assert file_hash(style_path) == style_before
        assert file_hash(custom_path) == custom_before
    finally:
        session.close()
