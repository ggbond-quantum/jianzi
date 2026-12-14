"""EntryEditor 核心测试（无 GUI，临时库）：行身份、四种操作、撤销重做、事务写。

fixture 沿用 tests/test_library.py 的合成库风格：直接建 schema + 指定 node 行，
精确控制几何以逐位复算 append 的中位数/缩放/居中公式（含 .5 半偶舍入边界）。
"""

import os
import sqlite3
import stat
from pathlib import Path

import pytest

from jianzipu.core.editing import EntryEditor, NodeRow
from jianzipu.core.library import (
    ComponentEntry,
    fit_component_placement,
    rename_entry,
)
from jianzipu.core.schema import SCHEMA
from jianzipu.core.scripts import equivalence_key

DEFAULT_COMPONENTS = [
    (1, "甲", "M 0 0 L 100 0 L 100 100 Z", 100, 100),
    (2, "乙", "M 200 0 L 300 0 L 300 100 Z", 100, 100),
]
DEFAULT_ROWS = [
    # (Seq, StrokeID, DistX, DistY, DistWidth, DistHeight)
    (1, 1, 30, 1, 138, 145),
    (2, 2, 169, 1, 162, 130),
]


def make_edit_db(
    path: Path,
    *,
    entry: str = "大七",
    rows: list | None = None,
    components: list | None = None,
) -> Path:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO component (StrokeID, Title, PathData, OrgWidth, OrgHeight)"
        " VALUES (?, ?, ?, ?, ?)",
        DEFAULT_COMPONENTS if components is None else components,
    )
    conn.execute(
        "INSERT INTO jianzi (InputText, Title, SourceAuthor, SourceID) VALUES (?, ?, NULL, NULL)",
        (entry, entry),
    )
    conn.executemany(
        "INSERT INTO node (InputText, Seq, StrokeID, DistX, DistY, DistWidth, DistHeight)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(entry, *r) for r in (DEFAULT_ROWS if rows is None else rows)],
    )
    conn.commit()
    conn.close()
    return path


def disk_rows(path: Path, text: str) -> list[tuple]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT Seq, StrokeID, DistX, DistY, DistWidth, DistHeight"
            " FROM node WHERE InputText = ? ORDER BY Seq",
            (text,),
        ).fetchall()
    finally:
        conn.close()


def disk_table(path: Path, table: str) -> list[tuple]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
    finally:
        conn.close()


def make_editor(path: Path, entry: str = "大七") -> tuple[EntryEditor, list]:
    calls: list[int] = []
    editor = EntryEditor(path, entry, on_write=lambda: calls.append(1))
    return editor, calls


def as_tuples(rows: list[NodeRow]) -> list[tuple]:
    return [(r.seq, r.stroke_id, r.dist_x, r.dist_y, r.dist_width, r.dist_height) for r in rows]


# ---- 构造与读 ----


def test_construct_reads_rows_in_seq_order(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(5, 2, 169, 1, 162, 130), (-2, 1, 30, 1, 138, 145)])
    editor, calls = make_editor(path)
    rows = editor.rows()
    assert [r.row_id for r in rows] == [1, 2]
    assert [r.seq for r in rows] == [-2, 5]
    assert as_tuples(rows) == disk_rows(path, "大七")
    assert calls == []
    assert editor.entry_text == "大七"
    assert editor.entry_key == equivalence_key("大七")


def test_construct_missing_entry_raises(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    with pytest.raises(ValueError):
        EntryEditor(path, "不存在", on_write=lambda: None)


def test_construct_empty_entry_is_legal(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[])
    editor, _ = make_editor(path)
    assert editor.rows() == []
    assert not editor.can_undo()


def test_rows_returns_copy(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    rows = editor.rows()
    rows.clear()
    assert len(editor.rows()) == 2


def test_duplicate_stroke_and_geometry_get_distinct_ids(tmp_path):
    path = make_edit_db(
        tmp_path / "c.sqlite",
        rows=[(1, 1, 30, 1, 100, 100), (2, 1, 30, 1, 100, 100)],
    )
    editor, _ = make_editor(path)
    rows = editor.rows()
    assert rows[0].row_id != rows[1].row_id
    assert rows[0].stroke_id == rows[1].stroke_id


# ---- move ----


def test_move_writes_only_position_no_clamp(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    row = editor.rows()[0]
    editor.move(row.row_id, -40, 900)
    moved = editor.rows()[0]
    assert (moved.dist_x, moved.dist_y) == (-40, 900)
    assert (moved.dist_width, moved.dist_height) == (row.dist_width, row.dist_height)
    assert moved.row_id == row.row_id and moved.seq == row.seq
    assert as_tuples(editor.rows()) == disk_rows(path, "大七")
    assert calls == [1]
    assert editor.can_undo()


def test_move_unknown_id_raises_without_side_effects(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    before = disk_rows(path, "大七")
    with pytest.raises(KeyError):
        editor.move(99, 0, 0)
    assert calls == [] and not editor.can_undo()
    assert disk_rows(path, "大七") == before


# ---- append ----


def test_append_median_geometry_and_top_seq(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    row = editor.append(1)
    # W=median(138,162)=150, H=median(145,130)=137.5, s=min(1.5,1.375)=1.375
    # w=h=round(137.5)=138（半偶舍入到偶数）, x=y=(350-138)//2=106
    assert (row.dist_width, row.dist_height) == (138, 138)
    assert (row.dist_x, row.dist_y) == (106, 106)
    assert row.seq == 3
    assert row.row_id == 3
    assert as_tuples(editor.rows()) == disk_rows(path, "大七")
    assert calls == [1]


def test_append_half_to_even_rounding_boundary(tmp_path):
    # 构件 3：10×10；现有宽 [24,25] → 中位数 24.5，高 [100,100] → 100
    # s=min(24.5/10, 100/10)=2.45 → w=h=round(24.5)=24（舍到偶数）
    components = DEFAULT_COMPONENTS + [(3, "丙", "M 0 0 L 10 0 L 10 10 Z", 10, 10)]
    path = make_edit_db(
        tmp_path / "c.sqlite",
        rows=[(1, 1, 0, 0, 24, 100), (2, 2, 0, 0, 25, 100)],
        components=components,
    )
    editor, _ = make_editor(path)
    row = editor.append(3)
    assert (row.dist_width, row.dist_height) == (24, 24)
    assert (row.dist_x, row.dist_y) == ((350 - 24) // 2, (350 - 24) // 2)


def test_append_rounding_rounds_up_to_even(tmp_path):
    # 宽 [25,26] → 25.5 → round(25.5)=26（半偶舍入到偶数）
    components = DEFAULT_COMPONENTS + [(3, "丙", "M 0 0 L 10 0 L 10 10 Z", 10, 10)]
    path = make_edit_db(
        tmp_path / "c.sqlite",
        rows=[(1, 1, 0, 0, 25, 100), (2, 2, 0, 0, 26, 100)],
        components=components,
    )
    editor, _ = make_editor(path)
    row = editor.append(3)
    assert (row.dist_width, row.dist_height) == (26, 26)


def test_append_empty_entry_uses_fit_placement(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[])
    editor, calls = make_editor(path)
    row = editor.append(2)
    fit = fit_component_placement(ComponentEntry(2, "乙", DEFAULT_COMPONENTS[1][2], 100, 100))
    assert (row.dist_x, row.dist_y, row.dist_width, row.dist_height) == (fit.x, fit.y, fit.w, fit.h)
    assert row.seq == 1
    assert calls == [1]


def test_append_copies_outline_from_source(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", components=DEFAULT_COMPONENTS[:1])
    source = make_edit_db(tmp_path / "s.sqlite", entry="风格", rows=[])
    from jianzipu.core.library import JianziLibrary

    style = JianziLibrary.load(source)
    try:
        editor, _ = make_editor(path)
        row = editor.append(2, outline_source=style)
    finally:
        style.close()
    assert row.stroke_id == 2
    copied = disk_table(path, "component")
    assert (2, "乙", "M 200 0 L 300 0 L 300 100 Z", 100, 100) in copied


def test_append_outline_missing_everywhere_raises_keyerror(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    before = disk_rows(path, "大七")
    with pytest.raises(KeyError) as exc:
        editor.append(403)
    assert exc.value.args == (403,)
    assert calls == [] and not editor.can_undo()
    assert disk_rows(path, "大七") == before
    assert as_tuples(editor.rows()) == before


def test_append_does_not_overwrite_existing_component(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    before = disk_table(path, "component")
    editor.append(1)
    assert disk_table(path, "component") == before


# ---- remove ----


def test_remove_writes_and_keeps_other_ids(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    first, second = editor.rows()
    editor.remove(first.row_id)
    assert [r.row_id for r in editor.rows()] == [second.row_id]
    assert as_tuples(editor.rows()) == disk_rows(path, "大七")
    assert calls == [1]


def test_remove_last_row_raises_valueerror(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(1, 1, 30, 1, 138, 145)])
    editor, calls = make_editor(path)
    with pytest.raises(ValueError):
        editor.remove(editor.rows()[0].row_id)
    assert calls == [] and not editor.can_undo()
    assert len(disk_rows(path, "大七")) == 1


def test_remove_on_empty_entry_raises_keyerror(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[])
    editor, calls = make_editor(path)
    with pytest.raises(KeyError):
        editor.remove(1)
    assert calls == [] and not editor.can_undo()


def test_remove_unknown_id_raises_keyerror(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    with pytest.raises(KeyError):
        editor.remove(99)


# ---- shift / move_to_edge ----


def test_shift_swaps_seq_with_neighbor(tmp_path):
    path = make_edit_db(
        tmp_path / "c.sqlite",
        rows=[(1, 1, 0, 0, 10, 10), (4, 2, 0, 0, 10, 10), (9, 1, 0, 0, 10, 10)],
    )
    editor, _ = make_editor(path)
    bottom, middle, top = editor.rows()
    editor.shift(middle.row_id, 1)
    rows = editor.rows()
    assert [r.row_id for r in rows] == [bottom.row_id, top.row_id, middle.row_id]
    assert [r.seq for r in rows] == [1, 4, 9]
    assert as_tuples(rows) == disk_rows(path, "大七")
    editor.shift(middle.row_id, -1)
    assert [r.row_id for r in editor.rows()] == [bottom.row_id, middle.row_id, top.row_id]


def test_shift_at_edges_raises(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    bottom, top = editor.rows()
    with pytest.raises(ValueError):
        editor.shift(top.row_id, 1)
    with pytest.raises(ValueError):
        editor.shift(bottom.row_id, -1)
    assert calls == [] and not editor.can_undo()


def test_shift_invalid_offset_raises(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    for offset in (0, 2, -2):
        with pytest.raises(ValueError):
            editor.shift(editor.rows()[0].row_id, offset)


def test_move_to_edge_allows_zero_and_negative_seq(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(0, 1, 0, 0, 10, 10), (1, 2, 0, 0, 10, 10)])
    editor, _ = make_editor(path)
    bottom, top = editor.rows()
    editor.move_to_edge(bottom.row_id, to_front=True)
    assert [r.row_id for r in editor.rows()] == [top.row_id, bottom.row_id]
    assert editor.rows()[-1].seq == 2
    editor.move_to_edge(bottom.row_id, to_front=False)
    assert editor.rows()[0].row_id == bottom.row_id
    assert editor.rows()[0].seq == 0
    editor.move_to_edge(top.row_id, to_front=False)
    assert editor.rows()[0].row_id == top.row_id
    assert editor.rows()[0].seq == -1
    assert as_tuples(editor.rows()) == disk_rows(path, "大七")


# ---- undo / redo ----


def test_undo_redo_chain_and_db_consistency(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    original = as_tuples(editor.rows())
    first = editor.rows()[0]
    editor.move(first.row_id, 50, 60)
    after_move = as_tuples(editor.rows())
    editor.append(1)
    after_append = as_tuples(editor.rows())
    assert len(calls) == 2

    editor.undo()
    assert as_tuples(editor.rows()) == after_move == disk_rows(path, "大七")
    editor.undo()
    assert as_tuples(editor.rows()) == original == disk_rows(path, "大七")
    assert not editor.can_undo() and editor.can_redo()
    editor.redo()
    assert as_tuples(editor.rows()) == after_move == disk_rows(path, "大七")
    editor.redo()
    assert as_tuples(editor.rows()) == after_append == disk_rows(path, "大七")
    assert not editor.can_redo()
    # undo/redo 各触发一次 on_write，不产生新步骤
    assert len(calls) == 6
    editor.undo()
    assert len(calls) == 7


def test_undo_redo_preserve_row_ids(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    ids_before = [r.row_id for r in editor.rows()]
    editor.shift(editor.rows()[0].row_id, 1)
    editor.move_to_edge(editor.rows()[0].row_id, to_front=True)
    editor.undo()
    editor.undo()
    assert [r.row_id for r in editor.rows()] == ids_before
    editor.redo()
    editor.redo()
    assert sorted(r.row_id for r in editor.rows()) == ids_before


def test_undo_append_removes_id_redo_restores_same_id(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    row = editor.append(1)
    editor.undo()
    assert all(r.row_id != row.row_id for r in editor.rows())
    # 撤销新增只删 node 行，已复制的轮廓保留（此处轮廓本就存在，验证 component 不删）
    assert len(disk_table(path, "component")) == 2
    editor.redo()
    restored = editor.rows()[-1]
    assert restored.row_id == row.row_id
    assert restored == row


def test_undo_append_copied_outline_stays(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", components=DEFAULT_COMPONENTS[:1])
    source = make_edit_db(tmp_path / "s.sqlite", entry="风格", rows=[])
    from jianzipu.core.library import JianziLibrary

    style = JianziLibrary.load(source)
    try:
        editor, _ = make_editor(path)
        editor.append(2, outline_source=style)
    finally:
        style.close()
    editor.undo()
    assert disk_rows(path, "大七") == DEFAULT_ROWS
    assert any(r[0] == 2 for r in disk_table(path, "component"))


def test_new_operation_clears_redo(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    editor.move(editor.rows()[0].row_id, 5, 5)
    editor.undo()
    assert editor.can_redo()
    editor.move(editor.rows()[1].row_id, 7, 7)
    assert not editor.can_redo()


def test_undo_without_steps_raises(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    with pytest.raises(ValueError):
        editor.undo()
    editor.move(editor.rows()[0].row_id, 5, 5)
    editor.undo()
    editor.redo()
    with pytest.raises(ValueError):
        editor.redo()
    assert len(calls) == 3


# ---- 绑定与不变量 ----


def test_rebind_writes_under_new_text(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    rename_entry(path, "大七", "大七七")
    editor.rebind("大七七")
    assert editor.entry_text == "大七七"
    editor.move(editor.rows()[0].row_id, 11, 22)
    assert disk_rows(path, "大七") == []
    assert disk_rows(path, "大七七")[0][2:4] == (11, 22)
    editor.undo()
    assert disk_rows(path, "大七七") == DEFAULT_ROWS
    editor.redo()
    assert disk_rows(path, "大七七")[0][2:4] == (11, 22)


def test_jianzi_table_never_written(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    before = disk_table(path, "jianzi")
    row = editor.rows()[0]
    editor.move(row.row_id, 1, 2)
    editor.append(1)
    editor.shift(row.row_id, 1)
    editor.move_to_edge(row.row_id, to_front=False)
    editor.remove(editor.rows()[-1].row_id)
    editor.undo()
    editor.redo()
    assert disk_table(path, "jianzi") == before


def test_db_failure_keeps_memory_and_stacks(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    editor.move(editor.rows()[0].row_id, 5, 5)
    memory = editor.rows()
    undo_depth = len(editor._undo)
    os.chmod(path, stat.S_IREAD)
    try:
        with pytest.raises(sqlite3.OperationalError):
            editor.move(editor.rows()[0].row_id, 9, 9)
        with pytest.raises(sqlite3.OperationalError):
            editor.undo()
    finally:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    assert editor.rows() == memory
    assert len(editor._undo) == undo_depth
    assert len(calls) == 1


# ---- Rotation 与变换（批 3：D11/I8/I9） ----


def make_old_edit_db(path: Path, **kwargs) -> Path:
    """旧库（无 Rotation 列）：读按 0°（AD-10），写入须被拒（I8）。"""
    make_edit_db(path, **kwargs)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE node DROP COLUMN Rotation")
    conn.commit()
    conn.close()
    return path


def disk_rotation(path: Path, text: str) -> list[tuple]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT Seq, Rotation FROM node WHERE InputText = ? ORDER BY Seq", (text,)
        ).fetchall()
    finally:
        conn.close()


def test_construct_reads_rotation_with_zero_default(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    conn = sqlite3.connect(path)
    conn.execute("UPDATE node SET Rotation = 45 WHERE Seq = 1")
    conn.commit()
    conn.close()
    editor, _ = make_editor(path)
    assert [r.rotation for r in editor.rows()] == [45, 0]

    old = make_old_edit_db(tmp_path / "old.sqlite")
    editor2, _ = make_editor(old)
    assert [r.rotation for r in editor2.rows()] == [0, 0]


def test_rotate_normalizes_degrees(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    row_id = editor.rows()[0].row_id
    for degrees, expected in ((359, 359), (360, 0), (361, 1), (-15, 345), (-360, 0), (725, 5)):
        editor.rotate(row_id, degrees)
        assert editor.rows()[0].rotation == expected
        assert disk_rotation(path, "大七")[0] == (1, expected)


def test_rotate_keeps_every_other_field_and_row(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, calls = make_editor(path)
    before = as_tuples(editor.rows())
    editor.rotate(editor.rows()[0].row_id, 45)
    assert as_tuples(editor.rows()) == before  # Seq/StrokeID/Dist* 与另一行不动
    assert disk_rows(path, "大七") == before
    assert calls == [1] and editor.can_undo()


def test_scale_anchor_corner_fixed_at_zero_rotation(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(1, 1, 50, 60, 100, 80)])
    editor, _ = make_editor(path)
    row_id = editor.rows()[0].row_id
    for anchor, (w, h) in (((1, 1), (40, 30)), ((-1, 1), (70, 20)),
                           ((1, -1), (30, 90)), ((-1, -1), (60, 60))):
        before = editor.rows()[0]

        def corners(row):
            return {
                (-1, -1): (row.dist_x, row.dist_y),
                (1, -1): (row.dist_x + row.dist_width, row.dist_y),
                (1, 1): (row.dist_x + row.dist_width, row.dist_y + row.dist_height),
                (-1, 1): (row.dist_x, row.dist_y + row.dist_height),
            }

        fixed = corners(before)[(-anchor[0], -anchor[1])]  # 对角为锚
        editor.scale(row_id, w, h, anchor=anchor)
        after = editor.rows()[0]
        assert corners(after)[(-anchor[0], -anchor[1])] == fixed
        assert (after.dist_width, after.dist_height) == (w, h)


def test_scale_with_rotation_keeps_anchor_and_dragged_corner(tmp_path):
    import math

    path = make_edit_db(tmp_path / "c.sqlite", rows=[(1, 1, 50, 50, 100, 100)])
    editor, _ = make_editor(path)
    row_id = editor.rows()[0].row_id
    editor.rotate(row_id, 30)
    before = editor.rows()[0]

    def corner(row, sx, sy):
        cx, cy = row.dist_x + row.dist_width / 2, row.dist_y + row.dist_height / 2
        theta = math.radians(row.rotation)
        dx, dy = sx * row.dist_width / 2, sy * row.dist_height / 2
        return (cx + dx * math.cos(theta) - dy * math.sin(theta),
                cy + dx * math.sin(theta) + dy * math.cos(theta))

    anchor = (1, 1)          # 拖右下角
    fixed_signs = (-1, -1)   # 对角（左上）为锚
    a_before = corner(before, *fixed_signs)
    target_w, target_h = 60, 120
    editor.scale(row_id, target_w, target_h, anchor=anchor)
    after = editor.rows()[0]
    assert (after.dist_width, after.dist_height) == (target_w, target_h)
    assert after.rotation == 30  # scale 不改旋转角（I9）

    a_after = corner(after, *fixed_signs)
    assert abs(a_after[0] - a_before[0]) <= 1  # 锚点屏幕位置不动（取整容差）
    assert abs(a_after[1] - a_before[1]) <= 1

    # 被拖角偏差 ≤1：理想位置 = 锚点 + R(θ)·(被拖符号 × 新宽/高)
    theta = math.radians(30)
    ideal = (
        a_before[0] + anchor[0] * target_w * math.cos(theta) - anchor[1] * target_h * math.sin(theta),
        a_before[1] + anchor[0] * target_w * math.sin(theta) + anchor[1] * target_h * math.cos(theta),
    )
    dragged = corner(after, *anchor)
    assert abs(dragged[0] - ideal[0]) <= 1
    assert abs(dragged[1] - ideal[1]) <= 1


def test_scale_half_even_rounding_and_min_size(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(1, 1, 0, 0, 100, 100)])
    editor, _ = make_editor(path)
    row_id = editor.rows()[0].row_id
    editor.scale(row_id, 10.5, 11.5, anchor=(1, 1))
    assert (editor.rows()[0].dist_width, editor.rows()[0].dist_height) == (10, 12)
    editor.scale(row_id, 0.4, 12.5, anchor=(1, 1))
    assert (editor.rows()[0].dist_width, editor.rows()[0].dist_height) == (1, 12)


def test_other_operations_preserve_rotation(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    first, second = editor.rows()
    editor.rotate(first.row_id, 30)
    editor.move(first.row_id, 5, 6)
    editor.shift(first.row_id, 1)
    editor.move_to_edge(second.row_id, to_front=True)
    editor.scale(first.row_id, 200, 60, anchor=(1, 1))
    rows = editor.rows()
    assert {r.row_id: r.rotation for r in rows} == {first.row_id: 30, second.row_id: 0}
    assert sorted(rot for _, rot in disk_rotation(path, "大七")) == [0, 30]


def test_append_writes_rotation_zero(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    editor.rotate(editor.rows()[0].row_id, 30)
    appended = editor.append(1)
    assert appended.rotation == 0
    assert disk_rotation(path, "大七") == [(1, 30), (2, 0), (3, 0)]


def test_undo_redo_snapshot_restores_rotation(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite", rows=[(1, 1, 50, 50, 100, 100)])
    editor, _ = make_editor(path)
    row_id = editor.rows()[0].row_id
    editor.rotate(row_id, 45)
    editor.scale(row_id, 200, 50, anchor=(1, 1))
    editor.move(row_id, 5, 5)
    assert editor.rows()[0].rotation == 45
    editor.undo()  # 撤销 move
    assert editor.rows()[0].rotation == 45
    editor.undo()  # 撤销 scale：宽高回退，旋转角是上一步的状态
    row = editor.rows()[0]
    assert (row.dist_width, row.dist_height, row.rotation) == (100, 100, 45)
    editor.undo()  # 撤销 rotate
    assert editor.rows()[0].rotation == 0
    editor.redo()
    assert editor.rows()[0].rotation == 45
    assert disk_rotation(path, "大七") == [(1, 45)]


def test_write_on_unupgraded_db_rejected(tmp_path):
    path = make_old_edit_db(tmp_path / "old.sqlite")
    editor, calls = make_editor(path)
    assert [r.rotation for r in editor.rows()] == [0, 0]  # 读按 0°（AD-10）
    before = disk_rows(path, "大七")
    with pytest.raises(ValueError):
        editor.move(editor.rows()[0].row_id, 5, 5)
    with pytest.raises(ValueError):
        editor.rotate(editor.rows()[0].row_id, 30)
    assert disk_rows(path, "大七") == before
    assert calls == [] and not editor.can_undo()


def test_remove_keeps_other_rows_rotation(tmp_path):
    path = make_edit_db(tmp_path / "c.sqlite")
    editor, _ = make_editor(path)
    first, second = editor.rows()
    editor.rotate(first.row_id, 30)
    editor.rotate(second.row_id, 200)
    editor.remove(first.row_id)
    assert editor.rows()[0].rotation == 200  # remove 不改其余行 Rotation（I9）
    assert disk_rotation(path, "大七") == [(2, 200)]
