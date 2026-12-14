"""减字预览控件与中栏版本面板。

预览直接调用 core.synthesis 合成轮廓（所见即所得 = 编译结果），不在 GUI 重复
实现摆放逻辑；填充规则与 TrueType 一致（非零环绕）。
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, degrees, radians
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QWheelEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from jianzipu.core.editing import EntryEditor, NodeRow
from jianzipu.core.library import JianziEntry, JianziLibrary
from jianzipu.core.scripts import equivalence_key
from jianzipu.core.synthesis import (
    Placement,
    normalize_contours,
    place_components,
    rotated_aabb,
)
from jianzipu.core.synthesis import _rotated, _rotate_path, _rotation_pair, _transform_path

GRID = 350.0
PREVIEW_SIZE = 140
TILE_SIZE = 88
MIN_ZOOM = 0.25    # Ctrl+滚轮缩放下限
MAX_ZOOM = 16.0    # Ctrl+滚轮缩放上限
ZOOM_STEP = 1.25   # 每一格滚轮的缩放倍率
HANDLE_HALF = 7    # 手柄边长的一半（设备像素，与 zoom 无关）
HANDLE_HIT = 10    # 手柄命中半径（设备像素）
ROT_HANDLE_GAP = 24  # 旋转手柄在上边中点外侧的距离（设备像素）

# 「挑选」回调：把来源库的条目写入自定义库（编码与标题可在列内编辑）
PickHandler = Callable[[JianziEntry, JianziLibrary, str, str], None]


def _normalize_delta(degrees_value: float) -> float:
    """角差折算到 (−180, 180]，避免跨 0° 时手势跳变。"""
    result = (degrees_value + 180) % 360 - 180
    return result if result != -180 else 180.0


def hit_row(rows: list[NodeRow], point: tuple[float, float]) -> int | None:
    """按摆放矩形命中（含孔洞与缺轮廓虚线框内部）；多命中取 Seq 最大。

    rows 须按 Seq 升序（EntryEditor.rows() 的顺序），从后向前找第一个命中的行。
    有旋转角的行把点击按 −θ 绕矩形中心反变换到局部坐标后判轴对齐矩形（D12）。
    """
    x, y = point
    for row in reversed(rows):
        local_x, local_y = x, y
        if row.rotation:
            cx, cy = row.dist_x + row.dist_width / 2, row.dist_y + row.dist_height / 2
            cos_t, sin_t = _rotation_pair(-row.rotation)
            local_x, local_y = _rotated(x - cx, y - cy, cos_t, sin_t)
            local_x, local_y = cx + local_x, cy + local_y
        if (
            row.dist_x <= local_x <= row.dist_x + row.dist_width
            and row.dist_y <= local_y <= row.dist_y + row.dist_height
        ):
            return row.row_id
    return None


def out_of_bounds_count(rows: list[NodeRow]) -> int:
    """有任何部分超出 0–350 字身框的部件个数（恰好压线不算）；按旋转后的矩形判定。"""
    total = 0
    for row in rows:
        x0, y0, x1, y1 = rotated_aabb(
            row.dist_x, row.dist_y, row.dist_width, row.dist_height, row.rotation
        )
        if x0 < 0 or y0 < 0 or x1 > GRID or y1 > GRID:
            total += 1
    return total


@dataclass(frozen=True)
class RowShape:
    """一个 node 行的渲染数据：paths 为 None 表示缺轮廓（画虚线框）。"""

    row: NodeRow
    paths: list | None


def row_shapes(rows: list[NodeRow], components: dict[int, str]) -> list[RowShape]:
    """逐行合成渲染数据：每行调 place_components([p], components)（与编译同源）。

    缺轮廓（StrokeID 不在 components）的行按行捕获 KeyError → paths=None，
    由渲染层以摆放矩形虚线框占位，条目其余行照常；包围盒退化等其余异常
    按现状上抛（不在 K5 扩展缺轮廓规则，O-3）。
    """
    shapes: list[RowShape] = []
    for row in rows:
        placement = Placement(
            row.stroke_id,
            row.dist_x,
            row.dist_y,
            row.dist_width,
            row.dist_height,
            row.rotation,
        )
        try:
            placed = place_components([placement], components)
        except KeyError:
            placed = None
        shapes.append(RowShape(row, placed))
    return shapes


def to_painter_path(paths: list, size: int) -> QPainterPath:
    """svgpathtools 的 Path 列表 → QPainterPath（350 网格等比映射到 size×size）。

    轮廓先经 core 的规整（去完全重复、去镜像重复），与编译层同一条代码路径；
    填充用非零环绕（与 TrueType 一致）。源数据中「三/七/九/十」的轮廓被原样走
    两遍、「聲」有正反两份重复图形，不规整会在 even-odd 或抵消下渲染成空心。
    """
    scale = size / GRID
    result = QPainterPath()
    result.setFillRule(Qt.FillRule.WindingFill)
    for contour in normalize_contours(paths):
        if not contour:
            continue
        cursor = contour[0].start
        result.moveTo(cursor.real * scale, cursor.imag * scale)
        for seg in contour:
            if abs(seg.start - cursor) > 1e-6:
                result.moveTo(seg.start.real * scale, seg.start.imag * scale)
            kind = type(seg).__name__
            if kind == "Line":
                result.lineTo(seg.end.real * scale, seg.end.imag * scale)
            elif kind == "CubicBezier":
                result.cubicTo(
                    seg.control1.real * scale,
                    seg.control1.imag * scale,
                    seg.control2.real * scale,
                    seg.control2.imag * scale,
                    seg.end.real * scale,
                    seg.end.imag * scale,
                )
            elif kind == "QuadraticBezier":
                result.quadTo(
                    seg.control.real * scale,
                    seg.control.imag * scale,
                    seg.end.real * scale,
                    seg.end.imag * scale,
                )
            else:
                raise TypeError(f"未知段类型: {kind}")
            cursor = seg.end
        if abs(cursor - contour[0].start) < 1e-6:
            result.closeSubpath()
    return result


def clear_layout(layout: QLayout) -> None:
    """清空布局：控件立即摘出控件树，再交由事件循环销毁。"""
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            continue
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


class JianziPreview(QWidget):
    """单个减字的预览控件：绘制 core 合成的轮廓，与编译结果一致。

    默认固定尺寸（部件缩略图）：Ctrl+滚轮以中心为锚缩放。
    interactive=True（中栏大预览）：随布局扩展填充（字形适配居中的方形视口），
    Ctrl+滚轮以鼠标位置为锚缩放，中键（滚轮键）按住拖动平移；
    右键经 context_menu_requested 交给上层（历史导航菜单）。

    编辑模式（set_shapes 后）：逐行渲染（缺轮廓虚线框、选中线框、拖动期临时
    平移），左键命中选中/拖动、右键命中先选中、Tab/Shift+Tab 循环选中、
    Delete 发删除请求、Shift+F10 发右键菜单请求、方向键不移动部件。
    """

    context_menu_requested = Signal(QPoint)  # 全局坐标
    selection_changed = Signal(object)       # 选中行 row_id 或 None
    move_committed = Signal(int, int, int)   # 拖动松开：row_id, 新 DistX, 新 DistY
    scale_committed = Signal(int, float, float, object)  # row_id, 目标宽, 目标高, 被拖角符号
    rotate_committed = Signal(int, int)      # row_id, 目标角度（0–359）
    delete_requested = Signal()              # Delete 键只发请求，删除决策在上层
    transform_feedback = Signal(str)         # 手势期状态栏文字（「宽 × 高」「旋转 n°」）

    def __init__(self, size: int = PREVIEW_SIZE, *, interactive: bool = False) -> None:
        super().__init__()
        self._paths: list = []
        self._size = size
        self._zoom = 1.0
        self._pan = QPointF(0, 0)
        self._interactive = interactive
        self._drag_start: QPointF | None = None
        self._pan_start = QPointF(0, 0)
        self._shapes: list[RowShape] | None = None
        self._components: dict[int, str] = {}
        self._selected_row: int | None = None
        # 左键手势：IDLE → move | scale | rotate（按下即定模式，手柄优先）
        self._gesture: str | None = None
        self._gesture_row: NodeRow | None = None
        self._gesture_start = QPointF(0, 0)      # 按下点（网格坐标）
        self._drag_delta = QPointF(0, 0)         # move 临时位移（网格坐标，浮点）
        self._drag_row_origin = (0, 0)           # move 起点 DistX/DistY
        self._scale_anchor = (1, 1)              # scale 被拖角符号（对角为锚）
        self._scale_size = (0.0, 0.0)            # scale 目标宽高（取整后，与提交一致）
        self._rotate_degrees = 0.0               # rotate 累计角度（度，未取整）
        self._rotate_display = 0                 # rotate 显示/提交角度（整数度）
        self._rotate_start_angle = 0.0           # rotate 按下时指针绕中心的角度（度）
        self._focus_from_user = False            # 点击/Tab 进入后才画焦点框（窗口激活不算）
        if interactive:
            self.setMinimumSize(size, size)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # Tab 停靠点 + 点击聚焦
        else:
            self.setFixedSize(size, size)

    def set_paths(self, paths: list) -> None:
        self._paths = paths
        self.update()

    def set_shapes(
        self, shapes: list[RowShape] | None, components: dict[int, str] | None = None
    ) -> None:
        """逐行渲染数据（编辑模式）；None 回到合并路径渲染（风格库版本）。

        components 供手势期按临时摆放重算轮廓（与提交同一 place_components）。
        """
        self._shapes = shapes
        self._components = components or {}
        self.update()

    def reset_view(self) -> None:
        """复位缩放与平移（切换条目 / Ctrl+0）。"""
        self._zoom = 1.0
        self._pan = QPointF(0, 0)
        self.update()

    def _viewport(self) -> tuple[float, float, float]:
        """interactive 模式的居中方形视口：返回 (左偏移, 上偏移, 边长)。"""
        side = min(self.width(), self.height())
        return (self.width() - side) / 2, (self.height() - side) / 2, side

    def content_point_at(self, pos: QPointF) -> QPointF:
        """控件坐标 → 内容坐标（屏幕点 = 视口原点 + 平移 + 缩放×内容点）。"""
        ox, oy, _side = self._viewport()
        return (pos - QPointF(ox, oy) - self._pan) / self._zoom

    def grid_point_at(self, pos: QPointF) -> QPointF:
        """控件坐标 → 网格坐标（350×350 字身框，含缩放与平移的逆变换）。"""
        _ox, _oy, side = self._viewport()
        return self.content_point_at(pos) / (side / GRID)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt 命名约定
        if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(event)
            return
        steps = event.angleDelta().y() / 120
        if steps:
            if self._interactive:
                # 以光标为锚：缩放前后光标下的内容点不动
                content = self.content_point_at(event.position())
                self._zoom = min(MAX_ZOOM, max(MIN_ZOOM, self._zoom * ZOOM_STEP**steps))
                ox, oy, _side = self._viewport()
                self._pan = event.position() - QPointF(ox, oy) - self._zoom * content
            else:
                self._zoom = min(MAX_ZOOM, max(MIN_ZOOM, self._zoom * ZOOM_STEP**steps))
            self.update()
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt 命名约定
        self._focus_from_user = True
        self.setFocus(Qt.FocusReason.MouseFocusReason)  # 点击后焦点进入预览
        if self._interactive and event.button() == Qt.MouseButton.MiddleButton:
            self._drag_start = event.position()
            self._pan_start = QPointF(self._pan)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if self._shapes is not None and event.button() == Qt.MouseButton.LeftButton:
            self._begin_gesture(event.position())
            event.accept()
            return
        if self._shapes is not None and event.button() == Qt.MouseButton.RightButton:
            row_id = self._hit_at(event.position())
            if row_id is not None:
                self.selection_changed.emit(row_id)  # 右键部件先选中
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt 命名约定
        if self._drag_start is not None:
            self._pan = self._pan_start + (event.position() - self._drag_start)
            self.update()
            return
        if self._gesture is not None:
            self._update_gesture(event.position(), event.modifiers())
            self.update()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt 命名约定
        if self._drag_start is not None and event.button() == Qt.MouseButton.MiddleButton:
            self._drag_start = None
            self.unsetCursor()
            event.accept()
            return
        if self._gesture is not None and event.button() == Qt.MouseButton.LeftButton:
            self._finish_gesture(event.position(), event.modifiers())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def event(self, event: QEvent) -> bool:
        """重实现 event()：Tab/Shift+Tab 默认被 Qt 用于切换焦点（QWidget 文档），
        编辑模式下必须在这里拦截，才能作为选中循环送达本控件。"""
        if event.type() == QEvent.Type.KeyPress and self._handle_key(event):
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if self._handle_key(event):
            return
        super().keyPressEvent(event)

    def _handle_key(self, event) -> bool:
        """编辑模式按键：Tab/Shift+Tab 循环选中、Delete 删除请求、Shift+F10 菜单、
        方向键不移动部件。未处理返回 False。"""
        if self._shapes is None:
            return False
        key, modifiers = event.key(), event.modifiers()
        shift = Qt.KeyboardModifier.ShiftModifier
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self._focus_from_user = True
            if modifiers & Qt.KeyboardModifier.ControlModifier:
                self.focusNextChild()  # Ctrl+Tab 把焦点移出预览（Spec「键盘与焦点」）
            else:
                backward = key == Qt.Key.Key_Backtab or bool(modifiers & shift)
                self._cycle_selection(-1 if backward else 1)
        elif key == Qt.Key.Key_Escape:
            self._cancel_gesture()
        elif key == Qt.Key.Key_Delete:
            self.delete_requested.emit()
        elif key == Qt.Key.Key_F10 and modifiers & shift:
            self.context_menu_requested.emit(self._menu_position())
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            pass  # 方向键不移动部件（移动只用拖动，Spec:47）
        else:
            return False
        event.accept()
        return True

    # ---- 手柄 ----

    def _handles(self) -> list[tuple[str, tuple[int, int], QPointF]]:
        """选中行的手柄：(kind, 被拖角符号, 设备坐标)。只读/未选中时为空。

        四个角是缩放手柄（kind='scale'），上边中点外侧是旋转手柄（kind='rotate'）；
        位置随旋转后的矩形，屏幕大小与命中半径恒定（与 zoom 无关，D12）。
        """
        if self._shapes is None or self._selected_row is None:
            return []
        row = self._visual_row()
        if row is None:
            return []
        x, y, w, h, rotation = row
        cx, cy = x + w / 2, y + h / 2
        cos_t, sin_t = _rotation_pair(rotation)
        handles = []
        for signs in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            rx, ry = _rotated(signs[0] * w / 2, signs[1] * h / 2, cos_t, sin_t)
            handles.append(("scale", signs, self._device_from_grid(QPointF(cx + rx, cy + ry))))
        # 旋转手柄：上边中点外侧（局部上方 = 旋转后的 −y 方向）
        rx, ry = _rotated(0.0, -h / 2, cos_t, sin_t)
        normal = QPointF(*_rotated(0.0, -1.0, cos_t, sin_t))
        mid = self._device_from_grid(QPointF(cx + rx, cy + ry))
        handles.append(("rotate", (0, 0), mid + normal * ROT_HANDLE_GAP))
        return handles

    def _handle_at(self, pos: QPointF) -> tuple[str, tuple[int, int]] | None:
        for kind, signs, center in self._handles():
            if (pos - center).manhattanLength() <= 2 * HANDLE_HIT:
                return kind, signs
        return None

    def _device_from_grid(self, point: QPointF) -> QPointF:
        ox, oy, side = self._viewport()
        k = side / GRID
        return QPointF(ox, oy) + self._pan + self._zoom * QPointF(point.x() * k, point.y() * k)

    # ---- 手势状态机 ----

    def _hit_at(self, pos: QPointF) -> int | None:
        grid = self.grid_point_at(pos)
        return hit_row([shape.row for shape in self._shapes], (grid.x(), grid.y()))

    def _visual_row(self, ) -> tuple[float, float, float, float, float] | None:
        """选中行的可视摆放 (x, y, w, h, rotation)（含手势临时状态）。"""
        for shape in self._shapes:
            if shape.row.row_id != self._selected_row:
                continue
            row = shape.row
            if self._gesture == "move" and self._gesture_row is row:
                return (
                    row.dist_x + self._drag_delta.x(),
                    row.dist_y + self._drag_delta.y(),
                    row.dist_width, row.dist_height, row.rotation,
                )
            if self._gesture == "scale" and self._gesture_row is row:
                w, h = self._scale_size  # 已是取整后的目标宽高（与提交一致）
                cx0 = row.dist_x + row.dist_width / 2
                cy0 = row.dist_y + row.dist_height / 2
                cos_t, sin_t = _rotation_pair(row.rotation)
                sx, sy = self._scale_anchor
                ax, ay = _rotated(
                    -sx * row.dist_width / 2, -sy * row.dist_height / 2, cos_t, sin_t
                )
                nx, ny = _rotated(-sx * w / 2, -sy * h / 2, cos_t, sin_t)
                # 锚点 = 旋转后的对角、新中心 = 锚点 + R(θ)·(±新半宽半高)（与 core.scale 同式）
                cx, cy = cx0 + ax - nx, cy0 + ay - ny
                return (round(cx - w / 2), round(cy - h / 2), w, h, row.rotation)
            if self._gesture == "rotate" and self._gesture_row is row:
                return (
                    row.dist_x, row.dist_y, row.dist_width, row.dist_height,
                    self._rotate_display,
                )
            return (row.dist_x, row.dist_y, row.dist_width, row.dist_height, row.rotation)
        return None

    def _begin_gesture(self, pos: QPointF) -> None:
        """左键按下：手柄优先（缩放/旋转，不改变选中）→ 部件拖动 → 空白取消选中。"""
        handle = self._handle_at(pos)
        if handle is not None:
            kind, signs = handle
            row = self._selected_shape_row()
            if row is None:
                return
            self._gesture = kind
            self._gesture_row = row
            self._gesture_start = self.grid_point_at(pos)
            if kind == "scale":
                self._scale_anchor = signs
                self._scale_size = (float(row.dist_width), float(row.dist_height))
            else:
                self._rotate_degrees = float(row.rotation)
                self._rotate_display = int(row.rotation)  # 按下即为当前角（RR-2）
                self._rotate_start_angle = self._pointer_angle(pos, row)
                self._last_pointer_angle = self._rotate_start_angle
            return
        row_id = self._hit_at(pos)
        if row_id is None:
            self._gesture = None
            self.selection_changed.emit(None)
            return
        self.selection_changed.emit(row_id)
        for shape in self._shapes:
            if shape.row.row_id == row_id:
                self._gesture_row = shape.row
                self._drag_row_origin = (shape.row.dist_x, shape.row.dist_y)
                break
        self._gesture = "move"
        self._gesture_start = self.grid_point_at(pos)
        self._drag_delta = QPointF(0, 0)

    def _selected_shape_row(self) -> NodeRow | None:
        for shape in self._shapes:
            if shape.row.row_id == self._selected_row:
                return shape.row
        return None

    def _pointer_angle(self, pos: QPointF, row: NodeRow) -> float:
        """指针绕摆放矩形中心的角度（度，屏幕顺时针为正）。"""
        grid = self.grid_point_at(pos)
        cx = row.dist_x + row.dist_width / 2
        cy = row.dist_y + row.dist_height / 2
        return degrees(atan2(grid.y() - cy, grid.x() - cx))

    def _update_gesture(self, pos: QPointF, modifiers: Qt.KeyboardModifier) -> None:
        row = self._gesture_row
        if row is None:
            return
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        if self._gesture == "move":
            self._drag_delta = self.grid_point_at(pos) - self._gesture_start
        elif self._gesture == "scale":
            # 光标在局部坐标系中的位置决定目标宽高（对角为锚，D12）
            grid = self.grid_point_at(pos)
            cx, cy = row.dist_x + row.dist_width / 2, row.dist_y + row.dist_height / 2
            cos_t, sin_t = _rotation_pair(-row.rotation)
            lx, ly = _rotated(grid.x() - cx, grid.y() - cy, cos_t, sin_t)
            sx, sy = self._scale_anchor
            ax, ay = cx - sx * row.dist_width / 2, cy - sy * row.dist_height / 2
            w = abs(lx + cx - ax)
            h = abs(ly + cy - ay)
            if not shift and row.dist_width and row.dist_height:  # 默认等比
                factor = max(w / row.dist_width, h / row.dist_height)
                w, h = row.dist_width * factor, row.dist_height * factor
            self._scale_size = (float(max(1, round(w))), float(max(1, round(h))))
            self.transform_feedback.emit(
                f"宽 {int(self._scale_size[0])} × 高 {int(self._scale_size[1])}"
            )
        elif self._gesture == "rotate":
            angle = self._pointer_angle(pos, row)
            # 逐帧小增量累计（unwrap）：连续拖过 ±180° 不跳变（CR-5）
            self._rotate_degrees += _normalize_delta(angle - self._last_pointer_angle)
            self._last_pointer_angle = angle
            self._rotate_display = (
                round(self._rotate_degrees / 15) * 15 if shift else round(self._rotate_degrees)
            )
            self.transform_feedback.emit(f"旋转 {self._rotate_display % 360}°")

    def _finish_gesture(self, pos: QPointF, modifiers: Qt.KeyboardModifier) -> None:
        row = self._gesture_row
        kind = self._gesture
        self._gesture = None
        self._gesture_row = None
        self._drag_delta = QPointF(0, 0)
        if row is None or kind is None:
            self.transform_feedback.emit("")
            self.update()
            return
        if kind == "move":
            delta = self.grid_point_at(pos) - self._gesture_start
            dx, dy = round(delta.x()), round(delta.y())
            if dx or dy:  # 整数位移非零才写（松开一步，Spec:93）
                x, y = self._drag_row_origin
                self.move_committed.emit(row.row_id, x + dx, y + dy)
        elif kind == "scale":
            w, h = self._scale_size
            if (max(1, round(w)), max(1, round(h))) != (row.dist_width, row.dist_height):
                self.scale_committed.emit(row.row_id, w, h, self._scale_anchor)
        elif kind == "rotate":
            raw = self._rotate_degrees
            if modifiers & Qt.KeyboardModifier.ShiftModifier:
                raw = round(raw / 15) * 15
            target = round(raw) % 360
            if target != row.rotation:
                self.rotate_committed.emit(row.row_id, target)
        # 反馈空串在提交之后：状态栏刷新读到的是写入后的行集（CR-3）
        self.transform_feedback.emit("")
        self.update()

    def _cancel_gesture(self) -> None:
        """Esc 取消手势：不写、不脏、无步（三无）。"""
        if self._gesture is None:
            return
        self._gesture = None
        self._gesture_row = None
        self._drag_delta = QPointF(0, 0)
        self._scale_size = (0.0, 0.0)
        self._rotate_degrees = 0.0
        self.transform_feedback.emit("")
        self.update()

    def _cycle_selection(self, step: int) -> None:
        """Tab/Shift+Tab 在行集内循环选中（第 1 层 = 底层），无选中时 Tab 到第 1 层。"""
        ids = [shape.row.row_id for shape in self._shapes]
        if not ids:
            return
        if self._selected_row in ids:
            index = ids.index(self._selected_row)
        else:
            index = -1 if step > 0 else 0
        self.selection_changed.emit(ids[(index + step) % len(ids)])

    def _menu_position(self) -> QPoint:
        """Shift+F10 的右键菜单位置：选中部件中心，否则控件中心（全局坐标）。"""
        if self._selected_row is not None:
            for shape in self._shapes:
                if shape.row.row_id == self._selected_row:
                    row = shape.row
                    grid = QPointF(
                        row.dist_x + row.dist_width / 2,
                        row.dist_y + row.dist_height / 2,
                    )
                    ox, oy, side = self._viewport()
                    k = side / GRID
                    device = (
                        QPointF(ox, oy)
                        + self._pan
                        + self._zoom * QPointF(grid.x() * k, grid.y() * k)
                    )
                    return self.mapToGlobal(device.toPoint())
        return self.mapToGlobal(self.rect().center())

    def contextMenuEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if self._interactive:
            self.context_menu_requested.emit(event.globalPos())
            return
        super().contextMenuEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt 命名约定
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(Qt.GlobalColor.black, 0))
        painter.setBrush(Qt.GlobalColor.black)
        painter.save()
        if self._interactive:
            ox, oy, side = self._viewport()
            painter.translate(ox + self._pan.x(), oy + self._pan.y())
            painter.scale(self._zoom, self._zoom)
        else:
            side = self._size
            center = side / 2
            painter.translate(center, center)
            painter.scale(self._zoom, self._zoom)
            painter.translate(-center, -center)
        if self._shapes is not None:
            self._paint_rows(painter, side)
        else:
            painter.drawPath(to_painter_path(self._paths, side))
        painter.restore()
        if self._shapes is not None:
            self._paint_handles(painter)
        if self.hasFocus() and self._focus_from_user:  # 用户聚焦后显示焦点框
            painter.setPen(QPen(Qt.GlobalColor.black, 0, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ox, oy, side = self._viewport()
            painter.drawRect(QRectF(ox + 1, oy + 1, side - 2, side - 2))

    def focusInEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        super().focusOutEvent(event)
        self.update()

    def _paint_rows(self, painter: QPainter, side: float) -> None:
        """逐行渲染：每行一个 QPainterPath 合并进一条显示路径（与合并绘制逐像素等价）。

        缺轮廓行画摆放矩形虚线框；选中行画旋转矩形外侧的线框；手势期对被操作行
        应用临时变换（平移 / 局部缩放 / 绕中心旋转），与松开后的写入结果一致。
        """
        k = side / GRID
        combined = QPainterPath()
        combined.setFillRule(Qt.FillRule.WindingFill)
        dashed: list[QPainterPath] = []
        frame: QPainterPath | None = None
        for shape in self._shapes:
            if shape.row.row_id == self._selected_row:
                frame = self._rect_path(self._visual_row(), k, margin=2.5)
            paths = self._gesture_paths(shape)
            if paths is None:
                visual = (
                    self._visual_row()
                    if shape.row.row_id == self._selected_row
                    and self._visual_row() is not None
                    else self._visual_row_for(shape.row)
                )
                dashed.append(self._rect_path(visual, k))
                continue
            combined.addPath(to_painter_path(paths, side))
        painter.drawPath(combined)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if dashed:
            painter.setPen(QPen(Qt.GlobalColor.black, 0, Qt.PenStyle.DashLine))
            for rect in dashed:
                painter.drawPath(rect)
        if frame is not None:
            painter.setPen(QPen(Qt.GlobalColor.black, 0))
            painter.drawPath(frame)

    def _paint_handles(self, painter: QPainter) -> None:
        """手柄层（设备空间）：角手柄方块、旋转手柄圆点，大小与 zoom 无关（D12）。"""
        painter.setBrush(QColor(255, 255, 255))
        painter.setPen(QPen(Qt.GlobalColor.black, 0))
        for kind, _signs, center in self._handles():
            rect = QRectF(
                center.x() - HANDLE_HALF,
                center.y() - HANDLE_HALF,
                2 * HANDLE_HALF,
                2 * HANDLE_HALF,
            )
            if kind == "rotate":
                painter.drawEllipse(rect)
            else:
                painter.drawRect(rect)

    def _visual_row_for(self, row: NodeRow) -> tuple[float, float, float, float, float]:
        return (row.dist_x, row.dist_y, row.dist_width, row.dist_height, row.rotation)

    @staticmethod
    def _rect_path(
        visual: tuple[float, float, float, float, float], k: float, margin: float = 0.0
    ) -> QPainterPath:
        """摆放矩形（含旋转与外扩边距）→ 绘制路径；0° 时即轴对齐矩形。"""
        x, y, w, h, rotation = visual
        cx, cy = x + w / 2, y + h / 2
        cos_t, sin_t = _rotation_pair(rotation)
        path = QPainterPath()
        corners = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            rx, ry = _rotated(
                sx * (w / 2 + margin), sy * (h / 2 + margin), cos_t, sin_t
            )
            corners.append(QPointF((cx + rx) * k, (cy + ry) * k))
        path.moveTo(corners[0])
        for point in corners[1:]:
            path.lineTo(point)
        path.closeSubpath()
        return path

    def _gesture_paths(self, shape: RowShape) -> list | None:
        """被手势操作行的临时轮廓；其余行原样返回（0° 静止时逐位不变）。

        缩放/旋转按临时摆放重算 place_components——与松开提交同一函数同一组值，
        保证「松开瞬间 = 重渲染」逐像素一致（CR-2）。
        """
        paths = shape.paths
        row = shape.row
        if paths is None or self._gesture is None or self._gesture_row is not row:
            return paths
        if self._gesture == "move":
            return [
                _transform_path(p, 1.0, 1.0, self._drag_delta.x(), self._drag_delta.y())
                for p in paths
            ]
        visual = self._visual_row()
        if visual is None:
            return paths
        x, y, w, h, rotation = visual
        data = self._components.get(row.stroke_id, "")
        if not data.strip():
            return paths
        return place_components(
            [Placement(row.stroke_id, x, y, w, h, rotation)],
            {row.stroke_id: data},
        )


@dataclass(frozen=True)
class VersionItem:
    """中栏可显示的一个版本：条目 + 所属库 + 存储身份（custom / temp / 风格库）。

    is_temp=True 是临时编辑（未挑选）版本（ADR 0015）；is_custom=False 且
    is_temp=False 是风格库原版——存在临时版本时它是只读对照视图，否则是
    可编辑的 armed 版本（TD-4/TD-8）。
    """

    entry: JianziEntry
    library: JianziLibrary
    is_custom: bool
    is_temp: bool = False


class PreviewPanel(QWidget):
    """中栏单版本预览面板。

    中央大预览（缩放/平移/右键历史）满铺；左上叠加编码/来源信息，右上叠加
    「同编码版本」索引框（样式同侧栏目录树，单击切换版本）；底部操作区随版本
    类型切换：风格库版本为编码/标题输入框 + 挑选按钮，自定义库版本为只读标题。

    经 set_editor 注入条目编辑器后进入部件编辑：逐行渲染，选中归属本面板
    （随行集重算、版本切换只隐藏线框不丢 id），拖动松开经编辑器落一步。
    """

    version_selected = Signal(int)           # 索引框点了第 i 个版本
    history_menu_requested = Signal(QPoint)  # 预览区右键（全局坐标）
    delete_requested = Signal()              # Delete 键只发请求，删除决策在主窗口
    transform_feedback = Signal(str)         # 手势期状态栏文字（「宽 × 高」「旋转 n°」）
    selection_changed = Signal(object)       # 选中变化（row_id 或 None）→ 上层刷新状态栏

    def __init__(self, on_pick: PickHandler) -> None:
        super().__init__()
        self._on_pick = on_pick
        self._versions: list[VersionItem] = []
        self._current = -1
        self._editor: EntryEditor | None = None          # 自定义库版本的编辑器
        self._temp_editor: EntryEditor | None = None     # 临时编辑版本的编辑器
        self._editor_provider: Callable[[], EntryEditor | None] | None = None  # TD-5
        self._selected: int | None = None
        self._selection_emitted: int | None = None  # 上次发给上层的选中值（RR-3）
        self._render_components: dict[int, str] = {}
        self._render_titles: dict[int, str] = {}
        self._armed = False  # 当前版本是否 armed（无临时版本且轮廓齐备的风格原版）
        self._rendered_entry: str | None = None      # 上次渲染的条目/存储/行集
        self._rendered_store: str | None = None      # （选中映射用，见 _selection_state）
        self._rendered_rows: list[NodeRow] = []

        self._preview = JianziPreview(interactive=True)
        self._preview.context_menu_requested.connect(self.history_menu_requested)
        self._preview.delete_requested.connect(self.delete_requested)
        self._preview.transform_feedback.connect(self.transform_feedback)
        self._preview.selection_changed.connect(self._on_selection_changed)
        self._preview.move_committed.connect(self._on_move_committed)
        self._preview.scale_committed.connect(self._on_scale_committed)
        self._preview.rotate_committed.connect(self._on_rotate_committed)

        self._info_host = QWidget()  # 左上：编码/来源（叠加在预览上）
        QVBoxLayout(self._info_host)
        self._index = QTreeWidget()  # 右上：同编码版本索引（叠加在预览上）
        self._index.setHeaderLabel("同编码版本")
        self._index.setFixedSize(170, 160)
        self._index.hide()
        self._index.currentItemChanged.connect(self._on_index_changed)

        stage = QWidget()
        grid = QGridLayout(stage)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(self._preview, 0, 0)
        grid.addWidget(
            self._info_host, 0, 0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )
        grid.addWidget(
            self._index, 0, 0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )

        self._bottom = QWidget()  # 底部操作区（随版本类型重建）
        self._bottom.setFixedHeight(96)
        QVBoxLayout(self._bottom)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(stage, 1)
        layout.addWidget(self._bottom)

    # ---- 对外操作 ----

    def set_editor(self, editor: EntryEditor | None) -> None:
        """兼容入口：注入自定义库版本的编辑器（等价 set_editors(custom=…)）。"""
        self.set_editors(custom=editor)

    def set_editors(
        self,
        *,
        custom: EntryEditor | None = None,
        temp: EntryEditor | None = None,
    ) -> None:
        """注入各存储的条目编辑器（主窗口经 CustomSession / TempSession 提供）。

        选中映射不在此处处理（row_id 跨存储语义见 _map_selection；换条目清选中
        由 show_versions 的行序映射负责）。
        """
        self._editor = custom
        self._temp_editor = temp
        self._render_current()

    def set_editor_provider(
        self, provider: Callable[[], EntryEditor | None] | None
    ) -> None:
        """提交路径的编辑器解析回调（TD-5 首次编辑单接缝）。

        手势松开的 move/scale/rotate 提交经它取编辑器（armed 风格版本在此物化）；
        返回 None 时本次提交静默丢弃（三无）。未注入时用当前绑定编辑器。
        """
        self._editor_provider = provider

    def refresh_rows(self) -> None:
        """行集变化后（撤销/重做/外部写入）重算渲染；选中 id 仍在则保留，不在则清空。

        对照视图不参与（无行集，选中按 row_id 隐藏保留，TD-4 同编辑器内）。
        """
        if self._selected is not None and self._current_store() != "style_ro":
            if self._selected not in {row.row_id for row in self.current_rows()}:
                self._selected = None
        self._render_current()

    def select_row(self, row_id: int | None) -> None:
        """选中指定行（None = 取消选中）；只改界面状态，不写库。"""
        self._selected = row_id
        self._sync_selection()

    def selected_row(self) -> int | None:
        """当前选中行的 row_id（没有选中时为 None）。"""
        return self._selected

    def show_versions(
        self, versions: list[VersionItem], current: int, *, keep_view: bool = False
    ) -> None:
        """设置同编码的版本列表与当前版本；空列表等价于 clear()。

        keep_view=True 时不复位缩放/平移（首次编辑物化切临时版本用，TD-5）。
        """
        old = self._selection_state()
        self._versions = list(versions)
        self._current = current if self._versions else -1
        if not keep_view:
            self._preview.reset_view()
        self._render_current()
        self._map_selection(old)

    def clear(self) -> None:
        self._versions = []
        self._current = -1
        self._render_current()

    def set_current(self, index: int) -> None:
        """切换显示的版本（索引框单击；切换即复位缩放/平移）。"""
        if index == self._current or not 0 <= index < len(self._versions):
            return
        old = self._selection_state()
        self._current = index
        self._preview.reset_view()
        self._render_current()
        self._map_selection(old)

    def current_item(self) -> VersionItem | None:
        """当前显示的版本（无显示时为 None）。"""
        if 0 <= self._current < len(self._versions):
            return self._versions[self._current]
        return None

    def reset_view(self) -> None:
        self._preview.reset_view()

    # ---- 版本状态（TD-4/TD-8） ----

    def is_comparison(self) -> bool:
        """对照视图：已有临时版本时的风格库原版（只读，O-11 只看临时版本）。"""
        item = self.current_item()
        return (
            item is not None
            and not item.is_custom
            and not item.is_temp
            and any(v.is_temp for v in self._versions)
        )

    def is_armed(self) -> bool:
        """armed 风格版本：尚无临时版本且轮廓齐备的风格库原版（可发起首次编辑）。"""
        return self._armed

    def is_editable(self) -> bool:
        item = self.current_item()
        if item is None:
            return False
        if item.is_custom:
            return self._editor is not None
        if item.is_temp:
            return self._temp_editor is not None
        return self._armed

    def current_rows(self) -> list[NodeRow]:
        """当前版本的行集：custom/temp 取绑定编辑器，armed 取瞬态行（I10 同源）。"""
        item = self.current_item()
        if item is None:
            return []
        if item.is_custom:
            return self._editor.rows() if self._editor is not None else []
        if item.is_temp:
            return self._temp_editor.rows() if self._temp_editor is not None else []
        if self._armed:
            return self._transient_rows(item)
        return []  # 对照视图 / 缺轮廓整幅降级

    @staticmethod
    def _transient_rows(item: VersionItem) -> list[NodeRow]:
        """armed 风格版本的瞬态行：按 Seq 序数 1..n 分配（I10 重放合同）。"""
        return [
            NodeRow(
                i, i, p.stroke_id, int(p.x), int(p.y), int(p.w), int(p.h), int(p.rotation)
            )
            for i, p in enumerate(
                item.library.placements(item.entry.input_text), start=1
            )
        ]

    def rendered_components(self) -> dict[int, str]:
        """当次渲染的轮廓表（RR-3：供上层复用，避免重复全量查询）。"""
        return self._render_components

    def rendered_titles(self) -> dict[int, str]:
        """当次渲染的构件名称表（RR-3）。"""
        return self._render_titles

    # ---- 内部 ----

    def _is_editable(self) -> bool:
        return self.is_editable()

    def _selection_state(self) -> tuple[str | None, str | None, list[NodeRow], int | None]:
        """切换前的选中映射输入（上次渲染缓存；clear() 后仍可用，供 _show_entry 先清再建）。"""
        return self._rendered_entry, self._rendered_store, self._rendered_rows, self._selected

    def _current_store(self) -> str | None:
        """当前版本的存储身份：custom / temp / style_armed / style_ro（对照视图）。

        armed 与对照视图数据来源相同但选中语义不同（IT-3：armed 是跨存储映射的
        一端，对照视图是同编辑器的透明往返），必须区分（TR-1）。
        """
        item = self.current_item()
        if item is None:
            return None
        if item.is_custom:
            return "custom"
        if item.is_temp:
            return "temp"
        return "style_ro" if self.is_comparison() else "style_armed"

    def _map_selection(self, old: tuple) -> None:
        """跨版本切换的选中映射（TD-4/IT-3，TR-1 修正）。

        换条目 → 清空（row_id 是行集内身份，CR-4）；对照视图往返（style_ro）→
        按 row_id 保持（同编辑器内），落地可编辑存储时校验行存在（Spec:430）；
        同一存储内 → 保持仍在的 row_id；跨存储（custom/temp/style_armed 两两）→
        按行序映射（Seq 第 k 行 → 目标第 k 行，目标行数 < k 则无选中）。
        armed→temp 物化由 I10 保证同名次同 id，映射结果与保持一致。
        """
        old_text, old_store, old_rows, old_selected = old
        if old_selected is None:
            self._sync_selection()
            return
        item = self.current_item()
        if item is None or (
            old_text is not None
            and equivalence_key(item.entry.input_text) != equivalence_key(old_text)
        ):
            self._selected = None
        else:
            new_store = self._current_store()
            new_rows = self.current_rows()
            if old_store == "style_ro" or new_store == "style_ro":
                # 对照视图透明往返（TD-4 同编辑器内 row_id 保持）；落地可编辑存储时
                # 校验行仍存在，已消失则无选中（Spec:430）
                if (
                    new_store != "style_ro"
                    and self._selected not in {r.row_id for r in new_rows}
                ):
                    self._selected = None
            elif old_store == new_store:
                if old_selected not in {r.row_id for r in new_rows}:
                    self._selected = None
            else:
                # 跨存储（custom/temp/style_armed）：按行序映射（IT-3）
                rank = next(
                    (i + 1 for i, r in enumerate(old_rows) if r.row_id == old_selected),
                    None,
                )
                if rank is None or rank > len(new_rows):
                    self._selected = None
                else:
                    self._selected = new_rows[rank - 1].row_id
        self._sync_selection()

    def _bound_editor(self) -> EntryEditor | None:
        """当前版本已绑定的编辑器（不触发首次编辑提示；armed/对照视图为 None）。"""
        item = self.current_item()
        if item is None:
            return None
        if item.is_custom:
            return self._editor
        if item.is_temp:
            return self._temp_editor
        return None

    def _commit_editor(self) -> EntryEditor | None:
        """提交路径的编辑器解析：优先 provider（TD-5），否则当前绑定编辑器。"""
        if self._editor_provider is not None:
            return self._editor_provider()
        return self._bound_editor()

    def _on_selection_changed(self, row_id: int | None) -> None:
        self._selected = row_id
        self._sync_selection()

    def _on_move_committed(self, row_id: int, dist_x: int, dist_y: int) -> None:
        """拖动松开的整数位移：经编辑器落一步并刷新（撤销步由此产生）。"""
        editor = self._commit_editor()
        if editor is None:
            return  # 解析失败/取消：三无（TD-5）
        editor.move(row_id, dist_x, dist_y)
        self.refresh_rows()

    def _on_scale_committed(
        self, row_id: int, width: float, height: float, anchor: tuple[int, int]
    ) -> None:
        """缩放松开的目标宽高（浮点）：取整与锚点修正在 core（D11）。"""
        editor = self._commit_editor()
        if editor is None:
            return
        editor.scale(row_id, width, height, anchor=anchor)
        self.refresh_rows()

    def _on_rotate_committed(self, row_id: int, degrees: int) -> None:
        editor = self._commit_editor()
        if editor is None:
            return
        editor.rotate(row_id, degrees)
        self.refresh_rows()

    def _sync_selection(self) -> None:
        """选中归属面板；只有自定义库版本显示线框（风库版本只隐藏不丢 id）。

        只在选中值实际变化时发 selection_changed（RR-3：避免每次渲染都触发
        上层的状态栏全量刷新）。
        """
        self._preview._selected_row = self._selected if self._is_editable() else None
        self._preview.update()
        if self._selected != self._selection_emitted:
            self._selection_emitted = self._selected
            self.selection_changed.emit(self._selected)

    def _on_index_changed(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        if current is None:
            return
        index = self._index.indexOfTopLevelItem(current)
        if 0 <= index < len(self._versions):
            self.set_current(index)               # 面板自己完成切换
            self.version_selected.emit(index)     # 通知上层（历史记录）

    def _render_current(self) -> None:
        for host in (self._info_host, self._bottom):
            clear_layout(host.layout())
        if not 0 <= self._current < len(self._versions):
            self._preview.set_shapes(None)
            self._preview.set_paths([])
            self._index.hide()
            self._armed = False
            return
        item = self._versions[self._current]
        entry, library = item.entry, item.library

        info_layout = self._info_host.layout()
        code_info = QLabel(f"编码：{entry.input_text}")
        if item.is_custom:
            source_text = "来源：自定义库"
        elif item.is_temp:
            source_text = "来源：临时编辑（未挑选）"
        else:
            source_text = f"作者：{library.author}"
        info_layout.addWidget(code_info)
        info_layout.addWidget(QLabel(source_text))

        bottom_layout = self._bottom.layout()
        # 当次渲染的轮廓/名称一次取足（RR-3：单查询 + 上层复用缓存）
        component_list = library.component_list()
        self._render_components = {c.stroke_id: c.path_data for c in component_list}
        self._render_titles = {c.stroke_id: c.title for c in component_list}
        self._armed = self._compute_armed(item)
        self._rendered_entry = entry.input_text
        self._rendered_store = self._current_store()
        self._rendered_rows = self.current_rows()

        if self.is_editable():
            # 逐行渲染（custom/temp 编辑器行；armed 瞬态行）：缺轮廓行以虚线框占位
            self._preview.set_shapes(
                row_shapes(self.current_rows(), self._render_components),
                self._render_components,
            )
        else:
            self._preview.set_shapes(None)
            try:
                self._preview.set_paths(
                    place_components(
                        library.placements(entry.input_text), self._render_components
                    )
                )
            except KeyError as exc:  # 历史数据或手工 SQL 可能缺构件：降级提示
                self._preview.set_paths([])
                bottom_layout.addWidget(QLabel(f"缺少构件数据 {exc}，无法预览"))

        if item.is_custom:
            bottom_layout.addWidget(QLabel(f"标题：{entry.title or '（无标题）'}"))
        else:
            code = QLineEdit(entry.input_text)
            code.setToolTip("写入自定义库的编码（InputText），保存时转简体")
            title = QLineEdit(entry.title)
            title.setToolTip("写入自定义库的标题（Title），默认为来源中的值")
            button = QPushButton("挑选")
            button.clicked.connect(
                lambda: self._on_pick(entry, library, code.text().strip(), title.text().strip())
            )
            bottom_layout.addWidget(self._row("编码：", code))
            bottom_layout.addWidget(self._row("标题：", title))
            bottom_layout.addWidget(button)

        self._sync_selection()
        self._refresh_index()

    def _compute_armed(self, item: VersionItem) -> bool:
        """armed 判定（TD-8）：无临时版本的风格原版且全部 StrokeID 有轮廓。"""
        if item.is_custom or item.is_temp:
            return False
        if any(v.is_temp for v in self._versions):
            return False  # 对照视图
        rows = self._transient_rows(item)
        components = self._render_components
        return all(components.get(r.stroke_id, "").strip() for r in rows)

    def _refresh_index(self) -> None:
        self._index.blockSignals(True)
        try:
            self._index.clear()
            for version in self._versions:
                if version.is_custom:
                    name = "自定义库"
                elif version.is_temp:
                    name = "临时编辑（未挑选）"
                else:
                    name = version.library.author or Path(version.library.path).stem
                QTreeWidgetItem(self._index, [f"{name}：{version.entry.input_text}"])
            if 0 <= self._current < self._index.topLevelItemCount():
                self._index.setCurrentItem(self._index.topLevelItem(self._current))
        finally:
            self._index.blockSignals(False)
        self._index.setVisible(bool(self._versions))

    @staticmethod
    def _row(label: str, field: QLineEdit) -> QWidget:
        row = QWidget()
        inner = QHBoxLayout(row)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.addWidget(QLabel(label))
        inner.addWidget(field)
        return row
