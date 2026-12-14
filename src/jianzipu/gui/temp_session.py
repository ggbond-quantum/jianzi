"""风格库版本的临时编辑存储会话：懒建临时库、物化、条目编辑器绑定与丢弃确认。

临时库既不是风格库也不是自定义库（ADR 0015）：只保存被编辑过的风格库条目，
关闭应用丢弃（提示一次），「挑选」是唯一出口（temp 作 pick_entry 的 source）。
本模块不触碰 CustomSession 的脏标志/编辑器；风格库、`.raw` 与自定义库磁盘
原文件全程零写入（IT-2）。
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable

from jianzipu.core.editing import EntryEditor
from jianzipu.core.library import (
    JianziEntry,
    JianziLibrary,
    copy_entry,
    create_custom_db,
    delete_entry,
)
from jianzipu.core.scripts import equivalence_key

AskCreateTemp = Callable[[str], bool]   # 首次编辑提示（条目编码入参）
AskDiscardTemp = Callable[[], bool]     # 关闭时丢弃确认


class TempSession:
    """会话级临时库的生命周期属主（与 CustomSession 平级、互不依赖）。

    库懒创建：只在首次确认编辑（materialize 确认）时落地；取消/缺轮廓/
    来源缺失一律零副作用。entry_editor 沿用 CustomSession 的等价类绑定
    模式：切换条目即释放重建，撤销历史随之清空（Spec:550）。
    """

    def __init__(self, ask_create: AskCreateTemp, ask_discard: AskDiscardTemp) -> None:
        self._ask_create = ask_create
        self._ask_discard = ask_discard
        self._work_dir: tempfile.TemporaryDirectory | None = None
        self._library: JianziLibrary | None = None
        self._editor: EntryEditor | None = None

    # ---- 状态 ----

    @property
    def library(self) -> JianziLibrary | None:
        """临时库读取连接；未建库时 None（懒创建）。"""
        return self._library

    def has_entry(self, text: str) -> bool:
        """临时库中是否有该条目（等价类命中）。"""
        return self.entry(text) is not None

    def entry(self, text: str | None) -> JianziEntry | None:
        if text is None or self._library is None:
            return None
        found = self._library.find(text)
        return found[0] if found else None

    def marked_keys(self) -> set[str]:
        """风格树「临时」标记的等价键集合。"""
        if self._library is None:
            return set()
        return {equivalence_key(e.input_text) for e in self._library.entries()}

    def has_unpicked(self) -> bool:
        """临时库是否还有未挑选的编辑（关闭时据此决定是否打扰）。"""
        return self._library is not None and bool(self._library.entries())

    # ---- 物化 ----

    def materialize(self, text: str, source: JianziLibrary) -> JianziEntry | None:
        """首次编辑物化：提示 → 轮廓齐备校验 → 懒建库 + copy_entry。

        取消、缺轮廓（Spec:533）、来源无该编码、目标已有该编码 → None
        （不覆盖、零副作用）。
        """
        found = source.find(text)
        if not found:
            return None
        entry = found[0]
        if not self._ask_create(entry.input_text):
            return None
        placements = source.placements(entry.input_text)
        wanted = {p.stroke_id for p in placements}
        if len(source.component_entries(wanted)) < len(wanted):
            return None  # 缺轮廓不可物化（Spec:533）
        self._ensure_library()
        try:
            return copy_entry(self._library.path, source.path, entry.input_text)
        except ValueError:
            return None  # 已物化过（不覆盖）

    def _ensure_library(self) -> None:
        if self._library is not None:
            return
        self._work_dir = tempfile.TemporaryDirectory(prefix="jianzipu-temp-")
        work = Path(self._work_dir.name) / "temp.sqlite"
        create_custom_db(work)  # 新 SCHEMA 自带 Rotation（I8 天然满足）
        self._library = JianziLibrary.load(work)

    # ---- 条目编辑绑定 ----

    def entry_editor(self, shown_text: str | None) -> EntryEditor | None:
        """当前条目的临时编辑器（绑定期间唯一写方，IT-1）。

        同等价类 → 原编辑器（必要时 rebind，历史保留）；另一等价类 → 新建
        替换（历史清空）；find 无命中 → 清空绑定返回 None。shown_text=None
        只返回 None，不清空绑定。临时编辑不标脏任何库。
        """
        if shown_text is None or self._library is None:
            return None
        found = self._library.find(shown_text)
        if not found:
            self._editor = None
            return None
        input_text = found[0].input_text
        if self._editor is not None and self._editor.entry_key == equivalence_key(input_text):
            if self._editor.entry_text != input_text:
                self._editor.rebind(input_text)
            return self._editor
        self._editor = EntryEditor(self._library.path, input_text)
        return self._editor

    def clear_entry(self, text: str) -> None:
        """挑选成功后清空该条目：先解绑编辑器再删除（IT-1）。"""
        entry = self.entry(text)
        if entry is None:
            return
        if self._editor is not None and self._editor.entry_key == equivalence_key(
            entry.input_text
        ):
            self._editor = None
        delete_entry(self._library.path, entry.input_text)

    # ---- 关闭 ----

    def confirm_discard(self) -> bool:
        """关闭应用前确认丢弃：无未挑选编辑 → True 不打扰。"""
        if not self.has_unpicked():
            return True
        return self._ask_discard()

    def close(self) -> None:
        """丢弃临时库：关闭读取连接并清理临时目录。"""
        self._editor = None
        if self._library is not None:
            self._library.close()
            self._library = None
        if self._work_dir is not None:
            self._work_dir.cleanup()
            self._work_dir = None
