"""条目 node 行编辑（core 层，无 GUI 依赖）：行身份、移动/增删/层级/缩放/旋转、快照撤销、事务写。

绑定期间该条目的 node 行只经 EntryEditor 写入（ADR 0013）。row_id 是编辑器
分配的内存身份，不入库；Seq 只是排序键，层级命令会改写它而行身份不变。
撤销 = 整条目行集快照，恢复「各行是否存在、Seq 和位置、大小、旋转角」的完整状态。
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import median
from typing import Callable

from jianzipu.core.library import (
    ComponentEntry,
    JianziLibrary,
    _insert_components,
    fit_component_placement,
    has_rotation_column,
)
from jianzipu.core.scripts import equivalence_key
from jianzipu.core.synthesis import GRID_SIZE, _rotated, _rotation_pair


@dataclass(frozen=True)
class NodeRow:
    row_id: int  # 编辑器分配的稳定身份（1..，单调），不是 DB 列
    seq: int
    stroke_id: int
    dist_x: int
    dist_y: int
    dist_width: int
    dist_height: int
    rotation: int = 0  # 度 0–359，屏幕顺时针（I9；默认 0 = 兼容扩展）


class EntryEditor:
    """一个条目 node 行的编辑器：行身份、移动/增删/层级/缩放/旋转、撤销重做、写工作副本。

    每个变更操作的顺序：校验 → 快照 → 单事务写工作副本 → 提交成功后更新
    内存行集 → 压撤销栈、清重做栈 → 调 on_write。DB 失败时内存与栈不变、
    异常上抛、不调 on_write。
    """

    def __init__(
        self,
        library_path: Path,
        entry_text: str,
        on_write: Callable[[], None] = lambda: None,
    ) -> None:
        self._path = Path(library_path)
        self._text = entry_text
        self._on_write = on_write
        self._undo: list[list[NodeRow]] = []
        self._redo: list[list[NodeRow]] = []
        self._next_id = 1
        conn = sqlite3.connect(f"file:{self._path}?mode=ro", uri=True)
        try:
            if not conn.execute(
                "SELECT 1 FROM jianzi WHERE InputText = ?", (entry_text,)
            ).fetchone():
                raise ValueError(f"库中不存在编码「{entry_text}」")
            if has_rotation_column(conn):
                raw = conn.execute(
                    "SELECT Seq, StrokeID, DistX, DistY, DistWidth, DistHeight, Rotation"
                    " FROM node WHERE InputText = ? ORDER BY Seq",
                    (entry_text,),
                ).fetchall()
            else:  # 旧库无列按 0° 读（AD-10 双兼容）
                raw = [
                    (*values, 0)
                    for values in conn.execute(
                        "SELECT Seq, StrokeID, DistX, DistY, DistWidth, DistHeight"
                        " FROM node WHERE InputText = ? ORDER BY Seq",
                        (entry_text,),
                    ).fetchall()
                ]
        finally:
            conn.close()
        self._rows = [self._make_row(*values) for values in raw]

    # ---- 绑定 ----

    @property
    def entry_text(self) -> str:
        return self._text

    @property
    def entry_key(self) -> str:
        return equivalence_key(self._text)

    def rebind(self, entry_text: str) -> None:
        """仅会话绑定层调用：改写后续写入使用的 InputText，不改 DB、不动历史。"""
        self._text = entry_text

    # ---- 读 ----

    def rows(self) -> list[NodeRow]:
        """当前状态副本，按 Seq 升序（名次 = 下标 + 1）。"""
        return list(self._rows)

    # ---- 变更 ----

    def move(self, row_id: int, dist_x: int, dist_y: int) -> None:
        index = self._index(row_id)
        updated = replace(self._rows[index], dist_x=dist_x, dist_y=dist_y)
        self._commit(self._rows[:index] + [updated] + self._rows[index + 1:])

    def append(
        self, stroke_id: int, *, outline_source: JianziLibrary | None = None
    ) -> NodeRow:
        component = self._resolve_component(stroke_id, outline_source)
        x, y, w, h = self._append_box(component)
        seq = max((r.seq for r in self._rows), default=0) + 1
        snapshot = list(self._rows)
        pending = NodeRow(0, seq, stroke_id, x, y, w, h)
        self._write_rows(self._rows + [pending], components=[component])
        row = replace(pending, row_id=self._next_id)
        self._next_id += 1
        self._rows = self._sorted(self._rows + [row])
        self._undo.append(snapshot)
        self._redo.clear()
        self._on_write()
        return row

    def remove(self, row_id: int) -> None:
        index = self._index(row_id)
        if len(self._rows) <= 1:
            raise ValueError("条目至少保留 1 个部件")
        self._commit(self._rows[:index] + self._rows[index + 1:])

    def shift(self, row_id: int, offset: int) -> None:
        """与相邻名次行互换 Seq：+1 上移一层 / -1 下移一层。"""
        if offset not in (1, -1):
            raise ValueError("层级移动步长只能是 +1 或 -1")
        index = self._index(row_id)
        target = index + offset
        if not 0 <= target < len(self._rows):
            raise ValueError("已在最顶层" if offset > 0 else "已在最底层")
        rows = list(self._rows)
        a, b = rows[index], rows[target]
        rows[index] = replace(a, seq=b.seq)
        rows[target] = replace(b, seq=a.seq)
        self._commit(rows)

    def move_to_edge(self, row_id: int, *, to_front: bool) -> None:
        index = self._index(row_id)
        seqs = [r.seq for r in self._rows]
        new_seq = max(seqs) + 1 if to_front else min(seqs) - 1
        updated = replace(self._rows[index], seq=new_seq)
        self._commit(self._rows[:index] + [updated] + self._rows[index + 1:])

    def rotate(self, row_id: int, degrees: int) -> None:
        """写入归一化到 0–359 的旋转角（度，屏幕顺时针）；其余字段与其余行不动（I9）。"""
        index = self._index(row_id)
        updated = replace(self._rows[index], rotation=degrees % 360)
        self._commit(self._rows[:index] + [updated] + self._rows[index + 1:])

    def scale(
        self, row_id: int, new_width: float, new_height: float, *, anchor: tuple[int, int]
    ) -> None:
        """改宽高并保持锚点屏幕位置不动（D11）。

        anchor 是被拖角相对中心的符号 (±1, ±1)（+x 右、+y 下），对角为锚。
        宽高 round()（半偶舍入）且至少 1；x/y 取 round(c' − 新宽/2)，c' 由锚点
        在当前旋转角下反解（旋转数学复用 synthesis，AD-11）。
        """
        index = self._index(row_id)
        row = self._rows[index]
        width = max(1, round(new_width))
        height = max(1, round(new_height))
        cos_t, sin_t = _rotation_pair(row.rotation)
        sx, sy = anchor
        ax, ay = _rotated(-sx * row.dist_width / 2, -sy * row.dist_height / 2, cos_t, sin_t)
        anchor_x = row.dist_x + row.dist_width / 2 + ax
        anchor_y = row.dist_y + row.dist_height / 2 + ay
        nx, ny = _rotated(-sx * width / 2, -sy * height / 2, cos_t, sin_t)
        updated = replace(
            self._rows[index],
            dist_x=round(anchor_x - nx - width / 2),
            dist_y=round(anchor_y - ny - height / 2),
            dist_width=width,
            dist_height=height,
        )
        self._commit(self._rows[:index] + [updated] + self._rows[index + 1:])

    # ---- 撤销 / 重做 ----

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> None:
        if not self._undo:
            raise ValueError("没有可撤销的操作")
        target = self._undo[-1]
        self._write_rows(target)
        self._undo.pop()
        self._redo.append(list(self._rows))
        self._rows = self._sorted(target)
        self._on_write()

    def redo(self) -> None:
        if not self._redo:
            raise ValueError("没有可重做的操作")
        target = self._redo[-1]
        self._write_rows(target)
        self._redo.pop()
        self._undo.append(list(self._rows))
        self._rows = self._sorted(target)
        self._on_write()

    # ---- 内部 ----

    def _make_row(
        self, seq: int, stroke_id: int, x: int, y: int, w: int, h: int, rotation: int = 0
    ) -> NodeRow:
        row = NodeRow(self._next_id, seq, stroke_id, x, y, w, h, rotation)
        self._next_id += 1
        return row

    @staticmethod
    def _sorted(rows: list[NodeRow]) -> list[NodeRow]:
        return sorted(rows, key=lambda r: r.seq)

    def _index(self, row_id: int) -> int:
        for index, row in enumerate(self._rows):
            if row.row_id == row_id:
                return index
        raise KeyError(row_id)

    def _commit(self, new_rows: list[NodeRow]) -> None:
        snapshot = list(self._rows)
        self._write_rows(new_rows)
        self._rows = self._sorted(new_rows)
        self._undo.append(snapshot)
        self._redo.clear()
        self._on_write()

    def _write_rows(
        self, rows: list[NodeRow], components: list[ComponentEntry] | None = None
    ) -> None:
        """单事务整写当前条目的行集（DELETE+INSERT）；轮廓只补缺、不覆盖。"""
        conn = sqlite3.connect(self._path)
        try:
            if not has_rotation_column(conn):
                raise ValueError(
                    "目标库缺少 Rotation 列：写入只作用于经 CustomSession 升级的工作副本"
                )
            with conn:
                if components:
                    _insert_components(conn, components)
                conn.execute("DELETE FROM node WHERE InputText = ?", (self._text,))
                conn.executemany(
                    "INSERT INTO node (InputText, Seq, StrokeID, DistX, DistY,"
                    " DistWidth, DistHeight, Rotation) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        (self._text, r.seq, r.stroke_id, r.dist_x, r.dist_y,
                         r.dist_width, r.dist_height, r.rotation)
                        for r in rows
                    ],
                )
        finally:
            conn.close()

    def _resolve_component(
        self, stroke_id: int, outline_source: JianziLibrary | None
    ) -> ComponentEntry:
        if outline_source is not None:
            found = outline_source.component_entries([stroke_id])
            if found:
                return found[0]
        conn = sqlite3.connect(f"file:{self._path}?mode=ro", uri=True)
        try:
            row = conn.execute(
                "SELECT StrokeID, Title, PathData, OrgWidth, OrgHeight"
                " FROM component WHERE StrokeID = ?",
                (stroke_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            raise KeyError(stroke_id)
        return ComponentEntry(row[0], row[1] or "", row[2] or "", row[3], row[4])

    def _append_box(self, component: ComponentEntry) -> tuple[int, int, int, int]:
        """新部件摆放：非空条目取现有宽高中位数等比缩放居中；空条目适配居中。

        取整与 fit_component_placement 逐式相同：宽高 round()（半偶舍入），
        居中 (GRID_SIZE - w) // 2（余数归右/下）。
        """
        if not self._rows:
            p = fit_component_placement(component)
            return p.x, p.y, p.w, p.h
        w_med = median([r.dist_width for r in self._rows])
        h_med = median([r.dist_height for r in self._rows])
        scale = min(w_med / component.org_width, h_med / component.org_height)
        w = round(component.org_width * scale)
        h = round(component.org_height * scale)
        return (GRID_SIZE - w) // 2, (GRID_SIZE - h) // 2, w, h
