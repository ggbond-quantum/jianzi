"""减字浏览器：多库加载、跨作者版本对比、挑选写入自定义库。

预览直接调用 core.synthesis 合成轮廓（所见即所得 = 编译结果）；
检索、判重、简体转换复用 core.library / core.scripts，不在 GUI 重复实现。
部件浏览器另见 gui.component_browser：预览 258 个基本构件并把构件写为单构件减字。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from jianzipu.core.editing import EntryEditor
from jianzipu.core.library import (
    JianziEntry,
    JianziLibrary,
    delete_entry,
    pick_entry,
    rename_entry,
)
from jianzipu.core.scripts import equivalence_key
from jianzipu.gui.component_browser import ComponentBrowserWindow
from jianzipu.gui.custom_session import CustomSession
from jianzipu.gui.history import History
from jianzipu.gui.temp_session import TempSession
from jianzipu.gui.library_io import (
    LIB_ROLE,
    TEXT_ROLE,
    build_library_root,
    choose_open_db,
    choose_save_db,
    fill_missing_from_style,
)
from jianzipu.gui.preview import (
    MAX_ZOOM,
    MIN_ZOOM,
    JianziPreview,
    PreviewPanel,
    VersionItem,
    out_of_bounds_count,
    to_painter_path,
)

__all__ = [
    "LIB_ROLE",
    "MAX_ZOOM",
    "MIN_ZOOM",
    "TEXT_ROLE",
    "ComponentBrowserWindow",
    "JianziPreview",
    "MainWindow",
    "PreviewPanel",
    "VersionItem",
    "main",
    "to_painter_path",
]


class MainWindow(QMainWindow):
    """减字浏览器主窗口：左=自定义库目录树，中=版本对比预览，右=风格库目录树。

    自定义库按「工作副本」方式编辑：打开/新建时复制到临时文件，挑选、重命名、
    删除等写入只落在副本上（core 层写函数按路径操作，天然支持）；「保存」才把
    副本刷回磁盘原路径，「另存为」刷到新路径并改挂。有未保存更改时关闭窗口或
    取消加载会按 Word 方式提示（保存/不保存/取消）。
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("减字浏览器")
        self.resize(1000, 680)
        self._libraries: list[JianziLibrary] = []
        # 工作副本会话：动态读取 _ask_unsaved_changes，便于测试替换提示逻辑
        self._session = CustomSession(lambda: self._ask_unsaved_changes())
        # 临时库会话（风格库版本编辑存储，ADR 0015）：提示回调动态取方法，便于测试替换
        self._temp = TempSession(
            ask_create=lambda text: self._ask_first_edit(text),
            ask_discard=lambda: self._ask_discard_temp(),
        )
        self._current_text: str | None = None        # 中栏面板当前显示的编码
        self._status_seq = 0                          # 状态栏消息序号（TR-6 超时恢复防竞态）
        self._history = History()
        self._component_browser: ComponentBrowserWindow | None = None
        self._add_browser: ComponentBrowserWindow | None = None
        self._build_ui()
        self._refresh_status()

    # ---- 会话状态（主窗口接缝：状态由 _session 持有，此处对外暴露） ----

    @property
    def _custom(self) -> JianziLibrary | None:
        """当前自定义库工作副本（无则 None）。"""
        return self._session.library

    @property
    def _custom_dirty(self) -> bool:
        """工作副本是否有未保存的更改。"""
        return self._session.is_dirty

    @_custom_dirty.setter
    def _custom_dirty(self, value: bool) -> None:
        self._session.is_dirty = value

    @property
    def _custom_saved_path(self) -> Path | None:
        """工作副本对应的磁盘保存路径。"""
        return self._session.saved_path

    # ---- 公开操作（菜单/按钮与测试共用） ----

    def load_style_library(self, path: Path) -> None:
        """加载一个风格库（只读）并刷新浏览列表。"""
        path = Path(path)
        if any(lib.path == path for lib in self._libraries):
            return
        self._libraries.append(JianziLibrary.load(path))
        self._refresh_list()
        self._refresh_status()
        self._fill_missing_components()

    def load_custom_library(self, path: Path) -> None:
        """打开一个自定义库作为挑选目标（有未保存更改时先询问）。

        实际编辑的是临时工作副本；磁盘文件要等「保存」才更新。若已有风格库，
        顺带补齐副本中缺失的构件轮廓（补齐也算未保存的更改）。
        """
        if not self._confirm_save_custom():
            return
        self._current_text = None
        self._panel.clear()  # 先摘面板对旧库连接的引用，再丢弃工作副本
        self._session.open(Path(path))
        self._rebind_editor()
        self._refresh_status()
        self._refresh_custom_list()
        self._fill_missing_components()

    def _fill_missing_components(self) -> None:
        filled = fill_missing_from_style(self._session.library, self._libraries)
        if filled:
            self._show_temp_status(f"已从风格库补齐 {filled} 个构件轮廓", 8000)
            self._mark_custom_dirty()

    # ---- 工作副本与保存 ----

    def _mark_custom_dirty(self) -> None:
        """标记自定义库有未保存的更改，并刷新状态栏提示。"""
        self._session.is_dirty = True
        self._refresh_status()

    def _ask_unsaved_changes(self) -> QMessageBox.StandardButton:
        """Word 式三选：保存 / 不保存 / 取消。独立成方法便于测试替换。"""
        return QMessageBox.question(
            self,
            "未保存的更改",
            f"是否保存对自定义库「{self._session.display_name()}」的更改？\n"
            "如果不保存，你的更改将会丢失。",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )

    def _confirm_save_custom(self) -> bool:
        """继续之前确认未保存的更改：返回 True 表示可以安全继续（已保存或放弃）。"""
        return self._session.confirm_continue()

    def _ask_first_edit(self, text: str) -> bool:
        """首次编辑提示（Spec:304 文案）。独立成方法便于测试替换。"""
        answer = QMessageBox.question(
            self,
            "创建临时编辑副本",
            "将创建临时编辑副本，不会修改风格库；点「挑选」后才会进入自定义库。\n"
            f"（编码：{text}）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _ask_discard_temp(self) -> bool:
        """关闭时丢弃未挑选临时编辑的确认（Spec:325）。独立成方法便于测试替换。"""
        answer = QMessageBox.question(
            self,
            "未挑选的临时编辑",
            "有未挑选的临时编辑，继续关闭将丢弃它们。是否继续关闭？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    # ---- 界面搭建 ----

    def _build_ui(self) -> None:
        central = QWidget()
        outer = QVBoxLayout(central)

        bar = QHBoxLayout()
        load_style = QPushButton("加载风格库…")
        new_custom = QPushButton("新建自定义库…")
        open_custom = QPushButton("打开自定义库…")
        save_custom = QPushButton("保存")
        save_custom.setToolTip("把自定义库的更改写回磁盘（Ctrl+S）")
        save_custom_as = QPushButton("另存为…")
        save_custom_as.setToolTip("把自定义库副本存到新路径，后续保存写入新路径（Ctrl+Shift+S）")
        browse_components = QPushButton("浏览基本部件…")
        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索编码")
        bar.addWidget(load_style)
        bar.addWidget(new_custom)
        bar.addWidget(open_custom)
        bar.addWidget(save_custom)
        bar.addWidget(save_custom_as)
        bar.addWidget(browse_components)
        bar.addWidget(self._search, 1)
        outer.addLayout(bar)

        middle = QHBoxLayout()

        custom_box = QVBoxLayout()
        custom_box.addWidget(QLabel("自定义库（目录右键可取消加载；条目右键可重命名/删除）"))
        self._custom_tree = QTreeWidget()
        self._custom_tree.setHeaderLabel("自定义库")
        self._custom_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._custom_tree.customContextMenuRequested.connect(self._custom_context_menu)
        self._custom_tree.currentItemChanged.connect(self._on_custom_selection)
        custom_box.addWidget(self._custom_tree, 1)
        middle.addLayout(custom_box, 2)

        self._panel = PreviewPanel(self._pick)
        self._panel.set_editor_provider(self._editing_target)  # TD-5 首次编辑单接缝
        middle.addWidget(self._panel, 5)

        style_box = QVBoxLayout()
        style_box.addWidget(QLabel("风格库（只读；目录右键可取消加载）"))
        self._style_tree = QTreeWidget()
        self._style_tree.setHeaderLabel("风格库")
        self._style_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._style_tree.customContextMenuRequested.connect(self._style_context_menu)
        self._style_tree.currentItemChanged.connect(self._on_style_selection)
        style_box.addWidget(self._style_tree, 1)
        middle.addLayout(style_box, 2)

        outer.addLayout(middle, 1)
        self.setCentralWidget(central)

        load_style.clicked.connect(self._choose_load_style)
        new_custom.clicked.connect(self._choose_new_custom)
        open_custom.clicked.connect(self._choose_open_custom)
        save_custom.clicked.connect(self._save_custom_clicked)
        save_custom_as.clicked.connect(self._choose_save_custom_as)
        browse_components.clicked.connect(self._open_component_browser)
        self._search.textChanged.connect(self._refresh_list)

        save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        save_shortcut.activated.connect(self._save_custom_clicked)
        save_as_shortcut = QShortcut(QKeySequence.StandardKey.SaveAs, self)
        save_as_shortcut.activated.connect(self._choose_save_custom_as)
        back_shortcut = QShortcut(QKeySequence.StandardKey.Back, self)       # Alt+←
        back_shortcut.activated.connect(self._history_back)
        forward_shortcut = QShortcut(QKeySequence.StandardKey.Forward, self)  # Alt+→
        forward_shortcut.activated.connect(self._history_forward)
        reset_shortcut = QShortcut(QKeySequence("Ctrl+0"), self)
        reset_shortcut.activated.connect(self._panel.reset_view)
        undo_shortcut = QShortcut(QKeySequence.StandardKey.Undo, self)   # Ctrl+Z
        undo_shortcut.activated.connect(self._undo_shortcut)
        redo_shortcut = QShortcut(QKeySequence.StandardKey.Redo, self)   # Ctrl+Y
        redo_shortcut.activated.connect(self._redo_shortcut)
        self._panel.history_menu_requested.connect(self._preview_context_menu)
        self._panel.version_selected.connect(self._on_version_selected)
        self._panel.delete_requested.connect(self._on_delete_requested)
        self._panel.transform_feedback.connect(self._on_transform_feedback)
        self._panel.selection_changed.connect(lambda _row_id: self._refresh_status())

    # ---- 浏览与对比 ----

    def _refresh_list(self) -> None:
        """刷新风格库目录树：每个库一个可展开目录，条目挂在目录下。

        重建期间屏蔽树信号：clear() 会触发 currentItemChanged(None)，
        否则挑选/搜索刷新时会把中栏对比连带清掉。
        """
        query_key = equivalence_key(self._search.text())
        self._style_tree.blockSignals(True)
        try:
            self._style_tree.clear()
            marked = self._temp.marked_keys()  # 有临时编辑的条目挂「临时」标记（TD-4）
            for library in self._libraries:
                root = build_library_root(
                    Path(library.path).stem, library.path, library.entries(), query_key,
                    marked_keys=marked,
                )
                self._style_tree.addTopLevelItem(root)
                root.setExpanded(bool(query_key))
        finally:
            self._style_tree.blockSignals(False)
        self._refresh_custom_list()

    def _refresh_custom_list(self) -> None:
        """刷新自定义库目录树（目录 + 按 InputText 排序的条目，与搜索框联动）。

        重建期间屏蔽树信号：clear() 会触发 currentItemChanged(None)，
        否则挑选/重命名后的刷新会把中栏对比连带清掉。
        """
        query_key = equivalence_key(self._search.text())
        self._custom_tree.blockSignals(True)
        try:
            self._custom_tree.clear()
            custom = self._session.library
            if custom is None:
                return
            root = build_library_root(
                self._session.display_name(), custom.path, custom.entries(), query_key,
                sort_key=lambda e: e.input_text,
            )
            self._custom_tree.addTopLevelItem(root)
            root.setExpanded(True)  # 工作库默认展开，便于查看已入库条目
        finally:
            self._custom_tree.blockSignals(False)

    def _on_style_selection(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        """点击风格库条目：中栏显示该条目（默认显示该风格库版本）；点目录则清空。"""
        text = current.data(0, TEXT_ROLE) if current is not None else None
        library = self._library_by_path(current.data(0, LIB_ROLE)) if text else None
        self._show_entry(text, library)

    def _on_custom_selection(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        """点击自定义库条目：中栏显示该条目（默认显示自定义库版本）；点目录则清空。"""
        text = current.data(0, TEXT_ROLE) if current is not None else None
        self._show_entry(text, None)

    def _library_by_path(self, path: str | None) -> JianziLibrary | None:
        for library in self._libraries:
            if str(library.path) == path:
                return library
        return None

    def _show_entry(
        self,
        text: str | None,
        source_library: JianziLibrary | None,
        *,
        record: bool = True,
        keep_view: bool = False,
    ) -> None:
        """中栏显示某编码：版本列表 = 临时编辑（如有）→ 自定义库（若命中）→ 各风格库命中。

        默认视图：存在临时版本时恒显示临时版本（TD-4，无论点击来源）；否则取点击
        来源（source_library=None 表示来自自定义库）。record=False 用于历史回退与
        内部刷新；keep_view=True 保持缩放/平移（首次编辑物化切临时版本，TD-5）。
        """
        self._current_text = text
        self._panel.clear()  # 先摘旧版本引用（库可能已被换掉/关闭），选中映射用渲染缓存
        if not text:
            self._panel.clear()
            self._rebind_editor()
            self._refresh_status()
            return
        versions: list[VersionItem] = []
        current = 0
        temp_index = None
        temp = self._temp.library
        if temp is not None:
            matches = temp.find(text)
            if matches:
                versions.append(VersionItem(matches[0], temp, False, is_temp=True))
                temp_index = 0
        custom = self._session.library
        if custom is not None:
            matches = custom.find(text)
            if matches:
                versions.append(VersionItem(matches[0], custom, True))
        for library in self._libraries:
            matches = library.find(text)
            if not matches:
                continue
            if library is source_library:
                current = len(versions)
            versions.append(VersionItem(matches[0], library, False))
        if not versions:
            self._panel.clear()
            self._rebind_editor()
            self._refresh_status()
            return
        if temp_index is not None:
            current = temp_index  # 默认视图规则（TD-4）
        self._rebind_editor()  # 各存储编辑器先就位（含换条目清历史），再显示版本
        self._panel.show_versions(versions, current, keep_view=keep_view)
        self._refresh_status()
        if record:
            shown = self._panel.current_item()
            path = None if shown is None or shown.is_custom else str(shown.library.path)
            self._history.record(text, path)

    def _rebind_editor(self) -> None:
        """把各存储的会话编辑器接进中栏（每次 _show_entry / 重命名 / 删除后）。"""
        text = self._current_text
        self._panel.set_editors(
            custom=self._session.entry_editor(text),
            temp=self._temp.entry_editor(text),
        )

    def _editing_target(self) -> EntryEditor | None:
        """六种修改性操作的唯一编辑器解析点（TD-5）。

        custom → 自定义会话编辑器；temp → 临时会话编辑器；armed 风格版本 →
        首次编辑提示 → materialize → 中栏切临时版本（保持缩放/平移/选中）→
        返回临时编辑器（挂起操作按同一 row_id 重放，I10）；取消返回 None
        （三无：不建库、不写、无撤销步）。对照视图 / 缺轮廓降级 / 无显示 → None。
        """
        item = self._panel.current_item()
        if item is None or self._current_text is None:
            return None
        if item.is_custom:
            return self._session.entry_editor(self._current_text)
        if item.is_temp:
            return self._temp.entry_editor(self._current_text)
        if self._panel.is_armed():
            entry = self._temp.materialize(self._current_text, item.library)
            if entry is None:
                return None  # 取消 / 缺轮廓 / 来源缺失：三无
            self._refresh_list()  # 风格树「临时」标记
            self._show_entry(self._current_text, None, record=False, keep_view=True)
            return self._temp.entry_editor(self._current_text)
        return None  # 对照视图 / 缺轮廓整幅降级

    def _bound_editor(self) -> EntryEditor | None:
        """撤销/重做与菜单状态用的解析（不触发首次编辑提示，TD-5/T-1）。

        armed 风格版本物化前没有任何可撤销/可重做内容，返回 None 且不提示、
        不物化；对照视图同。
        """
        item = self._panel.current_item()
        if item is None or self._current_text is None:
            return None
        if item.is_custom:
            return self._session.entry_editor(self._current_text)
        if item.is_temp:
            return self._temp.entry_editor(self._current_text)
        return None

    # ---- 浏览历史（类浏览器：返回/前进/历史列表） ----

    def _on_version_selected(self, index: int) -> None:
        """索引框切换版本：面板已自行切换，这里把「同条目的另一版本」记入历史。"""
        del index  # 面板已完成切换，只需读当前版本
        item = self._panel.current_item()
        if item is None or self._current_text is None:
            self._refresh_status()
            return
        path = None if item.is_custom else str(item.library.path)
        self._history.record(self._current_text, path)
        self._refresh_status()  # 只读原因与层数段落随版本切换更新

    def _history_back(self) -> None:
        text = self._history.back()
        if text is not None:
            self._show_entry(text, self._library_by_path(self._history.path()), record=False)

    def _history_forward(self) -> None:
        text = self._history.forward()
        if text is not None:
            self._show_entry(text, self._library_by_path(self._history.path()), record=False)

    def _build_history_menu(self) -> QMenu:
        """预览区右键菜单（历史部分与编辑命令合并于 _build_preview_menu，CR-8）。"""
        menu, _disabled = self._build_preview_menu()
        return menu

    def _preview_context_menu(self, global_pos: QPoint) -> None:
        menu, disabled = self._build_preview_menu()
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if disabled:  # 菜单打开期间：状态栏列出所有置灰命令和原因（Spec「右键菜单」）
            self._status_seq += 1  # 作废未到期的定时恢复（R2-2）
            self.statusBar().showMessage(self._menu_status_text(disabled))
        chosen = menu.exec(global_pos)
        payload = chosen.data() if chosen is not None else None
        self._after_menu(payload)

    def _after_menu(self, payload) -> None:
        """菜单收尾（offscreen 可直调）：恢复常驻行、执行命令、焦点回预览（RR-4）。"""
        self._refresh_status()
        if payload is not None:
            self._run_menu_action(payload)
        self._panel._preview.setFocus()  # 菜单执行命令后焦点回到预览

    @staticmethod
    def _menu_status_text(disabled: list[tuple[object, str]]) -> str:
        return "；".join(f"{action.text()}：{reason}" for action, reason in disabled)

    def _run_menu_action(self, payload) -> None:
        if not isinstance(payload, tuple):
            return
        kind = payload[0]
        if kind == "select":
            self._panel.select_row(payload[1])
        elif kind == "layer":
            self._layer_command(payload[1])
        elif kind == "add":
            self._open_add_component()
        elif kind == "delete":
            self._delete_selected()
        elif kind == "undo":
            self._undo()
        elif kind == "redo":
            self._redo()
        elif kind == "back":
            self._history_back()
        elif kind == "forward":
            self._history_forward()
        elif kind == "jump":
            self._history.jump(payload[1])
            self._show_entry(
                self._history.text(), self._library_by_path(self._history.path()), record=False
            )

    def _build_preview_menu(self) -> tuple[QMenu, list[tuple[object, str]]]:
        """预览右键菜单（Spec 次序）：选择部件；四个层级命令；添加部件…；删除部件；
        撤销、重做；返回、前进、历史列表。只读状态只保留历史三项。

        返回 (菜单, [(置灰 action, 原因)])：置灰原因按「禁用原因文字」表，同时符合
        多条时取表中最靠前的一条。
        """
        menu = QMenu(self)
        menu.setToolTipsVisible(True)  # 悬停置灰命令显示原因（Spec:84，TR-7）
        disabled: list[tuple[object, str]] = []
        editable = self._read_only_reason() is None

        def grey(action, reason: str) -> None:
            action.setEnabled(False)
            action.setToolTip(reason)
            action.setStatusTip(reason)
            disabled.append((action, reason))

        if editable:
            editor = self._bound_editor()  # armed 物化前 None：撤销/重做置灰（T-1）
            rows = self._panel.current_rows()  # custom/temp 编辑器行；armed 瞬态行
            selected = self._panel.selected_row()
            titles = self._component_titles()

            select_menu = menu.addMenu("选择部件")
            occurrence: dict[int, int] = {}
            for row in rows:
                occurrence[row.stroke_id] = occurrence.get(row.stroke_id, 0) + 1
            if not rows:
                select_menu.addAction("没有部件").setEnabled(False)
            for index in range(len(rows) - 1, -1, -1):  # 层级从大到小（顶层在前）
                row = rows[index]
                name = titles.get(row.stroke_id) or "（无名）"
                text = f"第 {index + 1} 层：{name}（编号 {row.stroke_id}）"
                if occurrence[row.stroke_id] > 1:
                    same = sum(1 for other in rows[: index + 1] if other.stroke_id == row.stroke_id)
                    text += f"同编号第 {same} 个"
                if not self._has_outline(row.stroke_id):
                    text += "（缺少轮廓）"
                action = select_menu.addAction(text)
                action.setData(("select", row.row_id))

            menu.addSeparator()
            no_selection = "没有选中部件，请先点选一个部件"
            only_one = "条目只有 1 个部件，没有可调整的层级"

            def layer_action(label: str, direction: str) -> None:
                action = menu.addAction(label)
                action.setData(("layer", direction))
                if selected is None:
                    grey(action, no_selection)
                elif len(rows) <= 1:
                    grey(action, only_one)
                elif direction in ("up", "front") and rows[-1].row_id == selected:
                    grey(action, "已在最顶层")
                elif direction in ("down", "back") and rows[0].row_id == selected:
                    grey(action, "已在最底层")

            layer_action("上移一层", "up")
            layer_action("下移一层", "down")
            layer_action("置于顶层", "front")
            layer_action("置于底层", "back")

            add = menu.addAction("添加部件…")
            add.setData(("add",))
            if not self._component_candidates():
                grey(add, "没有可选的部件：请先加载风格库，或打开含有部件轮廓的自定义库")

            delete = menu.addAction("删除部件")
            delete.setData(("delete",))
            if selected is None:
                grey(delete, no_selection)
            elif len(rows) <= 1:
                grey(delete, "条目至少保留 1 个部件")

            undo = menu.addAction("撤销")
            undo.setData(("undo",))
            if editor is None or not editor.can_undo():
                grey(undo, "没有可撤销的操作")
            redo = menu.addAction("重做")
            redo.setData(("redo",))
            if editor is None or not editor.can_redo():
                grey(redo, "没有可重做的操作")
            menu.addSeparator()

        back = menu.addAction("返回")
        back.setData(("back",))
        back.setEnabled(self._history.can_back)
        forward = menu.addAction("前进")
        forward.setData(("forward",))
        forward.setEnabled(self._history.can_forward)
        menu.addSeparator()
        for index, text, path in self._history.newest_first():
            if path is None:
                name = "自定义库"
            elif (
                self._temp.library is not None
                and path == str(self._temp.library.path)
            ):
                name = "临时编辑（未挑选）"
            else:
                name = Path(path).stem
            action = menu.addAction(f"{name}：{text}")
            action.setData(("jump", index))
        return menu, disabled

    def _pick(
        self, entry: JianziEntry, library: JianziLibrary, target_text: str, target_title: str
    ) -> None:
        """把当前显示版本的数据挑入自定义库（TD-6）。

        临时版本 → temp 作 pick_entry 的 source，成功后清临时条目（先解绑再删，
        IT-1）并让中栏落到自定义库版本；对照视图/armed → 既有风格库挑选路径，
        所见即所选、临时数据保留（Spec:320）。没有自定义库 → 新建/打开/取消
        三分支，成功后自动重试本次挑选；取消不写入、临时数据保留（Spec:317）。
        挑选不经 EntryEditor：不是撤销步。
        """
        # 进入无库分支前记住原显示（new/open 会清空中栏，成功后恢复，TR-4）
        origin_text = self._current_text
        origin_item = self._panel.current_item()
        origin_library = (
            origin_item.library
            if origin_item is not None and not origin_item.is_custom
            else None
        )
        custom = self._session.library
        if custom is None:
            choice = self._ask_pick_target()
            if choice == "cancel":
                return  # 不写入、临时数据保留（Spec:317）
            if choice == "new":
                path = self._choose_new_custom_path()
                if path is None:
                    return
                self.new_custom_library(path)
            else:
                path = self._choose_open_custom_path()
                if path is None:
                    return
                self.load_custom_library(path)
            if self._session.library is None:
                return  # 新建/打开中途取消：不写入
            # 成功后自动重试本次挑选（TD-6）
        result = pick_entry(
            self._session.library.path,
            library.path,
            entry.input_text,
            target_text or None,
            target_title or None,
        )
        picked_from_temp = (
            self._temp.library is not None and library.path == self._temp.library.path
        )
        message = None
        if result.status == "inserted":
            message = f"已挑入：编码「{result.normalized_text}」"
            self._mark_custom_dirty()
            if picked_from_temp:
                # 临时版本挑选成功：清临时条目 → 树标记 → 中栏落自定义库版本
                # （Spec:319；目标编码可能被编辑过，按写入的新编码显示，TR-3）
                temp_rows = self._panel.current_rows()  # 落库前记录临时行集与选中名次（R2-1）
                selected = self._panel.selected_row()
                rank = next(
                    (i + 1 for i, r in enumerate(temp_rows) if r.row_id == selected),
                    None,
                )
                self._temp.clear_entry(entry.input_text)
                self._refresh_list()
                self._refresh_custom_list()
                self._show_entry(result.normalized_text, None, record=False)
                if rank is not None:
                    # 改编码后条目等价键变了，_map_selection 不适用：按行序显式映射（Spec:501）
                    rows = self._panel.current_rows()
                    if rank <= len(rows):
                        self._panel.select_row(rows[rank - 1].row_id)
                    else:
                        self._panel.select_row(None)
                self._refresh_status()
                self._show_temp_status(message, 5000)  # 结果消息在全部刷新之后（R2-2）
                return
        else:
            existing = result.existing
            existing_title = existing.title if existing is not None else ""
            QMessageBox.information(
                self,
                "已存在",
                f"已存在编码「{result.normalized_text}」（标题：{existing_title}）。"
                "\n可在左侧自定义库中右键重命名，或换个编码。",
            )  # 冲突不覆盖；临时数据保留
        self._refresh_custom_list()
        self._refresh_status()
        if self._current_text is None and origin_text is not None:
            # 新建/打开清空中栏后恢复原显示（TD-4 默认视图规则，TR-4）
            self._show_entry(origin_text, origin_library, record=False)
        elif (
            result.status == "inserted"
            and self._current_text is not None
            and equivalence_key(self._current_text) == equivalence_key(result.normalized_text)
        ):
            # 索引框立即补入新的自定义库版本；当前显示版本保持不变（风格挑选所见即所选）
            current_item = self._panel.current_item()
            preferred = (
                current_item.library
                if current_item is not None and not current_item.is_custom
                else None
            )
            self._show_entry(self._current_text, preferred)
        if message is not None:
            self._show_temp_status(message, 5000)  # 结果消息在全部刷新之后（R2-2）

    def _ask_pick_target(self) -> str:
        """挑选时没有自定义库：新建 / 打开 / 取消（Spec:317）。独立成方法便于测试替换。"""
        box = QMessageBox(self)
        box.setWindowTitle("挑选")
        box.setText(
            "还没有打开自定义库。「挑选」把当前版本的数据写入自定义库，"
            "请先新建或打开一个自定义库。"
        )
        new_button = box.addButton("新建…", QMessageBox.ButtonRole.AcceptRole)
        open_button = box.addButton("打开…", QMessageBox.ButtonRole.ActionRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is new_button:
            return "new"
        if box.clickedButton() is open_button:
            return "open"
        return "cancel"

    def _choose_new_custom_path(self) -> Path | None:
        """「新建…」的保存路径对话框。独立成方法便于测试替换。"""
        return choose_save_db(self, "新建空白自定义库", "自定义库.sqlite")

    def _choose_open_custom_path(self) -> Path | None:
        """「打开…」的文件对话框。独立成方法便于测试替换。"""
        return choose_open_db(self, "打开自定义库")

    # ---- 部件编辑命令（Spec「右键菜单」「删除部件」「层级调整」「撤销与重做」） ----

    def _layer_command(self, direction: str) -> None:
        editor = self._editing_target()  # TD-5：armed 在此提示并物化
        row_id = self._panel.selected_row()
        if editor is None or row_id is None:
            return
        if direction == "up":
            editor.shift(row_id, 1)
        elif direction == "down":
            editor.shift(row_id, -1)
        elif direction == "front":
            editor.move_to_edge(row_id, to_front=True)
        elif direction == "back":
            editor.move_to_edge(row_id, to_front=False)
        self._panel.refresh_rows()  # 操作后仍选中同一行，层数随状态栏更新
        self._refresh_status()

    def _delete_selected(self) -> None:
        editor = self._editing_target()
        row_id = self._panel.selected_row()
        if editor is None or row_id is None:
            return
        rows = editor.rows()
        index = next((i for i, row in enumerate(rows) if row.row_id == row_id), None)
        if index is None:
            return
        editor.remove(row_id)
        self._panel.refresh_rows()
        after = editor.rows()
        if after:
            # 删除后选中原来在它上方一层；被删的是最顶层则选中下方一层
            target = after[index] if index < len(after) else after[-1]
            self._panel.select_row(target.row_id)
        self._refresh_status()

    def _undo(self) -> None:
        editor = self._bound_editor()  # 撤销/重做不触发首次编辑提示（T-1）
        if editor is None or not editor.can_undo():
            return
        editor.undo()
        self._panel.refresh_rows()
        self._refresh_status()

    def _redo(self) -> None:
        editor = self._bound_editor()
        if editor is None or not editor.can_redo():
            return
        editor.redo()
        self._panel.refresh_rows()
        self._refresh_status()

    def _undo_shortcut(self) -> None:
        focus = QApplication.focusWidget()
        if isinstance(focus, QLineEdit):
            focus.undo()  # 焦点在输入框：Ctrl+Z 作用于文字（Spec「键盘与焦点」）
            return
        if self._add_browser is not None and self._add_browser.isVisible():
            return  # 「添加部件…」打开期间不作用于部件操作
        self._undo()

    def _redo_shortcut(self) -> None:
        focus = QApplication.focusWidget()
        if isinstance(focus, QLineEdit):
            focus.redo()
            return
        if self._add_browser is not None and self._add_browser.isVisible():
            return
        self._redo()

    def _on_delete_requested(self) -> None:
        reason = self._delete_disabled_reason()
        if reason is not None:
            self._show_temp_status(reason, 5000)  # 不删除、不弹框，提示 5 秒（超时回常驻行）
            return
        self._delete_selected()

    def _delete_disabled_reason(self) -> str | None:
        if self._read_only_reason() is not None:
            return None  # 只读状态：不动作
        rows = self._panel.current_rows()
        if self._panel.selected_row() is None:
            return "没有选中部件，请先点选一个部件"
        if len(rows) <= 1:
            return "条目至少保留 1 个部件"
        return None

    def _on_transform_feedback(self, text: str) -> None:
        """手势期状态栏临时显示「宽 × 高」「旋转 n°」；空串恢复常驻行。"""
        if text:
            self._status_seq += 1  # 作废未到期的定时恢复（R2-2）
            self.statusBar().showMessage(text)
        else:
            self._refresh_status()

    def _read_only_reason(self) -> str | None:
        """只读原因（Spec「新增部件与禁用原因」修订版）。

        旧「风格库版本只读」「未打开自定义库」两条已退役（D11）：armed 风格版本
        与临时版本都可编辑。真实不可用情形：中栏无显示、对照视图、缺轮廓降级。
        """
        item = self._panel.current_item()
        if item is None or self._current_text is None:
            return "中栏没有显示减字，请先选中一个减字"
        if self._panel.is_comparison():
            return "正在对照风格库原版，请切回「临时编辑」继续编辑"
        if not self._panel.is_editable():
            return "缺少构件数据，无法编辑"
        return None

    def _component_titles(self) -> dict[int, str]:
        cached = self._panel.rendered_titles()  # RR-3：复用当次渲染缓存
        if cached:
            return cached
        item = self._panel.current_item()
        if item is None:
            return {}
        return {c.stroke_id: c.title for c in item.library.component_list()}

    def _has_outline(self, stroke_id: int) -> bool:
        cached = self._panel.rendered_components()  # RR-3
        if cached:
            return bool(cached.get(stroke_id, "").strip())
        item = self._panel.current_item()
        if item is None:
            return False
        return bool(item.library.components().get(stroke_id, "").strip())

    def _component_candidates(self) -> list:
        """「添加部件…」候选：已加载风格库的全部部件；否则自定义库已有轮廓。"""
        if self._libraries:
            return self._libraries[0].component_list()
        custom = self._session.library
        return custom.component_list() if custom is not None else []

    def _open_add_component(self) -> None:
        candidates = self._component_candidates()
        if not candidates:
            return
        if self._add_browser is not None and self._add_browser.isVisible():
            self._add_browser.close()  # 避免多窗各持连接与过期目标（CR-6）
        browser = ComponentBrowserWindow(
            self, allow_opening_custom=False, on_add_to_entry=self._add_to_current_entry
        )
        browser.load_components(candidates)  # 纯选择器：候选作数据传入，不自开库连接
        name = self._current_text if self._read_only_reason() is None else None
        browser.set_target(name, self._read_only_reason())
        browser.show()
        self._add_browser = browser

    def _add_to_current_entry(self, stroke_id: int) -> bool:
        """「加入当前减字」确认：写入前再解析中栏目标并校验可编辑（§3.4）。

        目标是点确认那一刻中栏显示的条目（自定义/临时/armed 风格版本，后两者
        写入临时库，armed 先按首次编辑提示创建临时版本）。校验失败零写入、
        无撤销步、不改标脏状态，窗口保持打开；成功后自动选中新增行。
        """
        reason = self._read_only_reason()
        if reason is not None:
            self._show_temp_status(reason, 8000)
            return False
        editor = self._editing_target()  # TD-5：armed 在此提示并物化
        if editor is None:
            self._show_temp_status("中栏没有显示减字，请先选中一个减字", 8000)
            return False
        # 轮廓来源与候选来源一致（TR-2）：无风格库时回落自定义库轮廓
        outline_source = self._libraries[0] if self._libraries else self._session.library
        try:
            row = editor.append(stroke_id, outline_source=outline_source)
        except KeyError:
            self._show_temp_status("缺少该部件的轮廓数据，无法加入", 8000)
            return False
        self._panel.refresh_rows()
        self._panel.select_row(row.row_id)  # 新增后自动被选中
        titles = self._component_titles()
        name = titles.get(stroke_id) or "（无名）"
        self._show_temp_status(
            f"已将「{name}」加入「{self._current_text}」", 8000
        )
        return True

    # ---- 库加载 / 取消加载 ----

    def _unload_style_library(self, path: str) -> None:
        for index, library in enumerate(self._libraries):
            if str(library.path) == path:
                library.close()
                del self._libraries[index]
                break
        self._refresh_list()
        if self._current_text is not None:
            self._show_entry(self._current_text, None)  # 重建版本列表（剔除被卸载的库）
        self._refresh_status()

    def _unload_custom_library(self) -> None:
        if not self._confirm_save_custom():
            return
        self._current_text = None
        self._panel.clear()
        self._session.close()
        self._rebind_editor()
        self._refresh_custom_list()
        self._refresh_status()

    # ---- 右键菜单 ----

    def _custom_context_menu(self, pos: QPoint) -> None:
        item = self._custom_tree.itemAt(pos)
        if item is None or self._session.library is None:
            return
        text = item.data(0, TEXT_ROLE)
        menu = QMenu(self)
        if text is None:  # 点中目录：取消加载
            unload_action = menu.addAction(f"取消加载「{self._session.display_name()}」")
            if menu.exec(self._custom_tree.mapToGlobal(pos)) == unload_action:
                self._unload_custom_library()
            return
        rename_action = menu.addAction("重命名…")
        delete_action = menu.addAction("删除")
        chosen = menu.exec(self._custom_tree.mapToGlobal(pos))
        if chosen == rename_action:
            self._rename_custom_entry(text)
        elif chosen == delete_action:
            self._delete_custom_entry(text)

    def _style_context_menu(self, pos: QPoint) -> None:
        item = self._style_tree.itemAt(pos)
        if item is None or item.data(0, TEXT_ROLE) is not None:
            return  # 仅目录可操作（风格库条目只读）
        path = item.data(0, LIB_ROLE)
        menu = QMenu(self)
        unload_action = menu.addAction(f"取消加载「{Path(path).stem}」")
        if menu.exec(self._style_tree.mapToGlobal(pos)) == unload_action:
            self._unload_style_library(path)

    def _current_matches(self, text: str) -> bool:
        """当前中栏条目与给定编码是否同一等价类（Spec:193，TR-5）。"""
        return self._current_text is not None and (
            equivalence_key(self._current_text) == equivalence_key(text)
        )

    def _rename_custom_entry(self, text: str) -> None:
        custom = self._session.library
        if custom is None:
            return
        new_text, ok = QInputDialog.getText(self, "重命名", "新编码（保存时转简体）：", text=text)
        if not ok or not new_text.strip():
            return
        result = rename_entry(custom.path, text, new_text.strip())
        message = None
        if result.status == "conflict":
            QMessageBox.warning(self, "重命名", f"已存在「{result.normalized_text}」，未改动。")
        else:
            message = f"已重命名为「{result.normalized_text}」"
            if result.normalized_text != text:
                self._mark_custom_dirty()
        self._refresh_custom_list()
        if self._current_matches(text):  # 等价类命中（TR-5）：重建版本列表
            item = self._panel.current_item()
            if result.status != "conflict" and item is not None and item.is_custom:
                # 当前显示自定义版本：按新编码重显（按钮文案随之刷新，Spec:351）
                self._show_entry(result.normalized_text, None, record=False)
            else:
                # 显示风格/临时版本：剔除陈旧 custom 项（风格端保持/变为 armed）
                source = item.library if item is not None and not item.is_custom else None
                self._show_entry(self._current_text, source, record=False)
        else:
            self._rebind_editor()
            self._refresh_status()
        if message is not None:
            self._show_temp_status(message, 5000)  # 结果消息在全部刷新之后（R2-2）

    def _delete_custom_entry(self, text: str) -> None:
        custom = self._session.library
        if custom is None:
            return
        answer = QMessageBox.question(self, "删除", f"确定从自定义库删除「{text}」？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        message = None
        if delete_entry(custom.path, text):
            message = f"已删除「{text}」"
            self._mark_custom_dirty()
        self._refresh_custom_list()
        if self._current_matches(text):  # 等价类命中（TR-5）
            item = self._panel.current_item()
            if item is not None and item.is_custom:
                self._show_entry(None, None)  # 当前显示的自定义版本被删：中栏清空
            else:
                # 显示风格/临时版本：剔除陈旧 custom 项（风格端保持/变为 armed）
                source = item.library if item is not None and not item.is_custom else None
                self._show_entry(self._current_text, source, record=False)
        else:
            self._rebind_editor()
            self._refresh_status()
        if message is not None:
            self._show_temp_status(message, 5000)  # 结果消息在全部刷新之后（R2-2）

    # ---- 文件操作 ----

    def _choose_load_style(self) -> None:
        path = choose_open_db(self, "加载风格库")
        if path:
            self.load_style_library(path)

    def new_custom_library(self, path: Path) -> None:
        """新建空白自定义库并作为当前工作库（有未保存更改时先询问）。

        只在临时目录建工作副本；磁盘上的真实文件要等第一次「保存」才出现。
        """
        if not self._confirm_save_custom():
            return
        self._current_text = None
        self._panel.clear()
        self._session.create_blank(Path(path))
        self._rebind_editor()
        self._refresh_status()
        self._refresh_custom_list()

    def save_custom_library(self) -> str | None:
        """保存：把工作副本刷回磁盘原路径；未加载自定义库时返回 None。"""
        message = self._session.save()
        if message is not None:
            self._refresh_status()
        return message

    def save_custom_as(self, dest: Path) -> str:
        """另存为：已打开自定义库则把工作副本存到新路径并改挂（更改并入新路径，
        原路径保持不动）；未打开时从第一个风格库创建（批量转简体）并打开。"""
        dest = Path(dest)
        if self._session.library is not None:
            message = self._session.save_as(dest)
            self._refresh_custom_list()  # 目录名随新文件名更新
            self._refresh_status()
            return message
        style = self._libraries[0]
        self._current_text = None
        self._panel.clear()
        message = self._session.save_as(dest, source_style=style)
        self._refresh_status()
        self._refresh_custom_list()
        self._fill_missing_components()
        return message

    def _save_custom_clicked(self) -> None:
        """保存（Ctrl+S）：把自定义库的更改写回磁盘原路径。"""
        message = self.save_custom_library()
        if message is None:
            QMessageBox.information(self, "保存", "请先打开或新建一个自定义库。")
        else:
            self._show_temp_status(message, 8000)

    def _choose_save_custom_as(self) -> None:
        """另存为（Ctrl+Shift+S）：未打开自定义库但已加载风格库时，从该风格库创建。"""
        if self._session.library is None and not self._libraries:
            QMessageBox.information(
                self, "另存为", "请先打开一个自定义库，或加载一个风格库以便从其另存。"
            )
            return
        suggested = (
            f"{self._session.display_name()}.sqlite"
            if self._session.library is not None
            else "自定义库.sqlite"
        )
        path = choose_save_db(self, "另存为", suggested)
        if path:
            self._show_temp_status(self.save_custom_as(path), 8000)

    def _choose_new_custom(self) -> None:
        path = choose_save_db(self, "新建空白自定义库", "自定义库.sqlite")
        if path:
            self.new_custom_library(path)

    def _choose_open_custom(self) -> None:
        path = choose_open_db(self, "打开自定义库")
        if path:
            self.load_custom_library(path)

    def _open_component_browser(self) -> None:
        """打开基本部件浏览器（构件数据随风格库提供，需先加载风格库）。"""
        if not self._libraries:
            QMessageBox.information(self, "基本部件", "请先加载一个风格库：构件数据随风格库提供。")
            return
        browser = ComponentBrowserWindow(self, allow_opening_custom=False)
        browser.load_style_library(self._libraries[0].path)
        custom = self._session.library
        if custom is not None:
            browser.load_custom_library(custom.path)  # 与主窗口共用工作副本
            browser.on_custom_changed = self._mark_custom_dirty
        browser.show()
        self._component_browser = browser  # 持有引用，避免窗口被回收

    # ---- 状态与收尾 ----

    def _refresh_status(self) -> None:
        custom = self._session.library
        if custom is None:
            custom_info = "未加载"
        else:
            custom_info = f"{self._session.display_name()}（{len(custom.entries())} 个减字）"
            if self._session.is_dirty:
                custom_info += "（有未保存的更改）"
        parts = [f"已加载风格库：{len(self._libraries)} 个；当前自定义库：{custom_info}"]
        item = self._panel.current_item()
        if item is not None and self._read_only_reason() is None:
            if item.is_temp:
                parts.append("临时编辑（未挑选）")
            rows = self._panel.current_rows()
            if not rows:
                parts.append("这个减字没有部件，可用「添加部件…」加入")
            else:
                # 当次渲染的名称/轮廓取缓存（RR-3：避免每次刷新全量查询）
                components = self._panel.rendered_components()
                titles = self._panel.rendered_titles()
                selected = self._panel.selected_row()
                index = next(
                    (i for i, row in enumerate(rows) if row.row_id == selected), None
                )
                if index is not None:
                    row = rows[index]
                    name = titles.get(row.stroke_id) or "（无名）"
                    text = f"已选中「{name}」：第 {index + 1} 层，共 {len(rows)} 层"
                    if not components.get(row.stroke_id, "").strip():
                        text += "（缺少轮廓）"
                    parts.append(text)
                out = out_of_bounds_count(rows)
                if out:
                    parts.append(f"有 {out} 个部件超出字身框")
        else:
            reason = self._read_only_reason()
            if reason is not None:
                parts.append(reason)
        self._status_seq += 1  # 常驻行即最新消息：作废尚未触发的超时恢复
        self.statusBar().showMessage("；".join(parts))
        self._sync_add_browser()

    def _show_temp_status(self, message: str, timeout: int = 5000) -> None:
        """操作结果定时消息：超时后回到常驻行（Spec:522【实现验证】，TR-6）。

        QStatusBar 超时只清空不恢复前一条消息，这里用序号识别最新消息：
        超时回调只在仍是最新一条时恢复常驻行（连续消息/期间刷新不被打断）。
        """
        self._status_seq += 1
        seq = self._status_seq
        self.statusBar().showMessage(message)
        QTimer.singleShot(timeout, lambda: self._restore_status(seq))

    def _restore_status(self, seq: int) -> None:
        if seq == self._status_seq:
            self._refresh_status()

    def _sync_add_browser(self) -> None:
        """中栏条目/可编辑状态变化时刷新「添加部件」按钮文案与可用性（§3.4）。"""
        if self._add_browser is not None and self._add_browser.isVisible():
            # 可编辑目标（custom/temp/armed）都带条目名（TR-8）
            name = self._current_text if self._read_only_reason() is None else None
            self._add_browser.set_target(name, self._read_only_reason())

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt 命名约定
        # 两个提示都要处理（Spec:325）：自定义库三选 + 临时编辑丢弃确认，
        # 任一取消则不关闭（都问完再决定，两个提示都出现）
        save_ok = self._confirm_save_custom()
        discard_ok = self._temp.confirm_discard()
        if not (save_ok and discard_ok):
            event.ignore()
            return
        if self._component_browser is not None:
            self._component_browser.close()
        for library in self._libraries:
            library.close()
        self._current_text = None
        self._panel.clear()  # 先摘面板对库连接的引用，再丢弃工作副本
        self._session.close()
        self._temp.close()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
