"""Lienzo interactivo en PySide6 para visualizar la red dirigida sin NetworkX."""

from __future__ import annotations

import math
from typing import Callable, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.gui.theme import (
    NODE_STYLE,
    PATH_HIGHLIGHT_HEX,
    SELECTED_HIGHLIGHT_HEX,
    THEME_DARK,
    THEME_LIGHT,
    get_canvas_colors,
    get_color_scale_items,
)
from src.models.entities import Node, Pipe
from src.simulation.models import NodeState, PipeState, SimulationSnapshot
from src.structures import DirectedGraph, HashTable

_SCENE_WIDTH = 1150.0
_SCENE_HEIGHT = 1150.0
_SCENE_PADDING = 55.0


class PipeGraphicsItem(QGraphicsPathItem):
    """Representación gráfica dirigida y seleccionable de una tubería."""

    def __init__(
        self,
        pipe: Pipe,
        start_pt: QPointF,
        end_pt: QPointF,
        start_radius: float,
        end_radius: float,
        on_click: Callable[[str], None],
        theme_mode: str = THEME_LIGHT,
    ) -> None:
        super().__init__()
        self.pipe_id: str = pipe.pipe_id
        self.pipe: Pipe = pipe
        self._on_click = on_click
        self._theme_mode = theme_mode

        dx = end_pt.x() - start_pt.x()
        dy = end_pt.y() - start_pt.y()
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            ux, uy = 1.0, 0.0
        else:
            ux, uy = dx / dist, dy / dist

        p1 = QPointF(start_pt.x() + ux * start_radius, start_pt.y() + uy * start_radius)
        p2 = QPointF(
            end_pt.x() - ux * (end_radius + 2.0),
            end_pt.y() - uy * (end_radius + 2.0),
        )

        path = QPainterPath(p1)
        path.lineTo(p2)

        arrow_len = 9.0
        arrow_angle = math.radians(26.0)
        angle = math.atan2(uy, ux)
        a1 = QPointF(
            p2.x() - arrow_len * math.cos(angle - arrow_angle),
            p2.y() - arrow_len * math.sin(angle - arrow_angle),
        )
        a2 = QPointF(
            p2.x() - arrow_len * math.cos(angle + arrow_angle),
            p2.y() - arrow_len * math.sin(angle + arrow_angle),
        )
        path.moveTo(p2)
        path.lineTo(a1)
        path.moveTo(p2)
        path.lineTo(a2)

        self.setPath(path)
        self.setZValue(1.0)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        # Desplazamiento perpendicular para que la etiqueta no se monte en la flecha
        nx, ny = -uy, ux
        mid_x = (p1.x() + p2.x()) / 2.0 + nx * 11.0
        mid_y = (p1.y() + p2.y()) / 2.0 + ny * 11.0

        self._label_bg = QGraphicsRectItem(self)
        self._label_bg.setPen(QPen(Qt.PenStyle.NoPen))
        self._label = QGraphicsSimpleTextItem(self.pipe_id, self)
        font = QFont("Segoe UI", 7)
        font.setBold(True)
        self._label.setFont(font)

        rect = self._label.boundingRect()
        lx = mid_x - rect.width() / 2.0
        ly = mid_y - rect.height() / 2.0
        self._label.setPos(lx, ly)
        self._label_bg.setRect(lx - 2.0, ly - 1.0, rect.width() + 4.0, rect.height() + 2.0)

        self.update_visual(None, theme_mode=theme_mode)

    def shape(self) -> QPainterPath:
        """Área de clic ampliada (12 px) para facilitar la selección."""
        stroker = QPainterPathStroker()
        stroker.setWidth(12.0)
        return stroker.createStroke(self.path())

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click(self.pipe_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def update_visual(
        self,
        state: Optional[PipeState],
        is_selected: bool = False,
        is_path_highlighted: bool = False,
        theme_mode: Optional[str] = None,
    ) -> None:
        """Actualiza color, grosor, etiqueta y tooltip según el estado y tema."""
        if theme_mode is not None:
            self._theme_mode = theme_mode

        colors = get_canvas_colors(self._theme_mode)
        self._label.setBrush(QBrush(QColor(colors["pipe_label_text"])))
        self._label_bg.setBrush(QBrush(QColor(colors["pipe_label_bg"])))

        color_hex = state.color_hex if state is not None else colors["default_pipe"]
        width = 2.6

        if state is not None and state.is_overloaded:
            width = 4.5 if self._theme_mode == THEME_DARK else 4.2
        if is_path_highlighted:
            color_hex = PATH_HIGHLIGHT_HEX
            width = max(width, 4.6)
        if is_selected:
            color_hex = SELECTED_HIGHLIGHT_HEX
            width = max(width, 5.2)

        pen = QPen(QColor(color_hex), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.setPen(pen)
        self.setZValue(3.0 if (is_selected or is_path_highlighted) else 1.0)

        if state is None:
            self.setToolTip(
                f"{self.pipe_id} ({self.pipe.from_node} -> {self.pipe.to_node})\n"
                f"Qmax: {self.pipe.q_max:.4f} m³/s | Sin simular"
            )
        else:
            self.setToolTip(
                f"{self.pipe_id} ({self.pipe.from_node} -> {self.pipe.to_node})\n"
                f"Q: {state.q_demanded_m3s:.4f} / {state.q_max_m3s:.4f} m³/s\n"
                f"Uso: {state.utilization_pct:.1f}% ({state.status_label})"
            )


class NodeGraphicsItem(QGraphicsEllipseItem):
    """Representación gráfica seleccionable de un nodo de la red."""

    def __init__(
        self,
        node: Node,
        center: QPointF,
        on_click: Callable[[str], None],
        theme_mode: str = THEME_LIGHT,
    ) -> None:
        style = NODE_STYLE.get(node.node_type, NODE_STYLE["manhole"])
        radius = float(style["radius"])
        super().__init__(
            center.x() - radius,
            center.y() - radius,
            radius * 2.0,
            radius * 2.0,
        )
        self.node_id: str = node.node_id
        self.node_type: str = node.node_type
        self.radius: float = radius
        self.center: QPointF = center
        self._on_click = on_click
        self._theme_mode = theme_mode

        self.setZValue(5.0)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        halo_pad = 5.0
        self._halo = QGraphicsEllipseItem(
            center.x() - radius - halo_pad,
            center.y() - radius - halo_pad,
            (radius + halo_pad) * 2.0,
            (radius + halo_pad) * 2.0,
            self,
        )
        self._halo.setPen(QPen(QColor(NODE_STYLE["storage_halo"]["color"]), 3.0))
        self._halo.setBrush(Qt.BrushStyle.NoBrush)
        self._halo.setVisible(False)
        self._halo.setZValue(4.0)

        # ID centrado dentro del círculo
        self._label = QGraphicsSimpleTextItem(node.node_id, self)
        font = QFont("Segoe UI", 8 if node.node_type != "sink" else 9)
        font.setBold(True)
        self._label.setFont(font)
        rect = self._label.boundingRect()
        self._label.setPos(
            center.x() - rect.width() / 2.0,
            center.y() - rect.height() / 2.0,
        )

        # Marca externa pequeña para fuentes (S) y sumidero (PTAR)
        self._ext_tag: Optional[QGraphicsSimpleTextItem] = None
        if node.node_type in ("source", "sink"):
            tag_text = "(S)" if node.node_type == "source" else "(PTAR)"
            self._ext_tag = QGraphicsSimpleTextItem(tag_text, self)
            tag_font = QFont("Segoe UI", 7)
            tag_font.setBold(True)
            self._ext_tag.setFont(tag_font)
            t_rect = self._ext_tag.boundingRect()
            if node.node_type == "sink":
                self._ext_tag.setPos(center.x() - t_rect.width() / 2.0, center.y() - radius - 14.0)
            else:
                self._ext_tag.setPos(center.x() - t_rect.width() / 2.0, center.y() + radius + 2.0)

        self.update_visual(None, theme_mode=theme_mode)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click(self.node_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def update_visual(
        self,
        state: Optional[NodeState],
        is_selected: bool = False,
        is_path_highlighted: bool = False,
        theme_mode: Optional[str] = None,
    ) -> None:
        """Actualiza relleno, borde, halo de almacenamiento y tooltip."""
        if theme_mode is not None:
            self._theme_mode = theme_mode

        colors = get_canvas_colors(self._theme_mode)
        style = NODE_STYLE.get(self.node_type, NODE_STYLE["manhole"])

        if self.node_type == "manhole":
            fill_color = colors["manhole_fill"]
            border_color = colors["manhole_border"]
            text_color = colors["node_label_text"]
        else:
            fill_color = style["fill"]
            border_color = style["border"]
            text_color = style["text"]

        self.setBrush(QBrush(QColor(fill_color)))
        self._label.setBrush(QBrush(QColor(text_color)))

        if self._ext_tag is not None:
            tag_color = (
                colors["sink_tag_text"]
                if self.node_type == "sink"
                else colors["source_tag_text"]
            )
            self._ext_tag.setBrush(QBrush(QColor(tag_color)))

        border_width = 2.0
        if is_path_highlighted:
            border_color = PATH_HIGHLIGHT_HEX
            border_width = 3.5
        if is_selected:
            border_color = SELECTED_HIGHLIGHT_HEX
            border_width = 4.0

        self.setPen(QPen(QColor(border_color), border_width))

        has_storage = state is not None and state.stored_volume_m3 > 1e-9
        self._halo.setVisible(has_storage)

        if state is None:
            self.setToolTip(f"Nodo {self.node_id} ({self.node_type})")
        else:
            self.setToolTip(
                f"Nodo {self.node_id} ({self.node_type})\n"
                f"Entrada: {state.inflow_m3s:.4f} m³/s | Salida: {state.outflow_m3s:.4f} m³/s\n"
                f"Almacenado: {state.stored_volume_m3:.2f} m³"
            )


class ColorLegendWidget(QFrame):
    """Leyenda permanente en 2 filas compactas sin recortes horizontales."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(8, 4, 8, 4)
        self._grid.setHorizontalSpacing(12)
        self._grid.setVerticalSpacing(2)

        short_names = ["Baja", "Moderada", "Alta", "Crítica", "Excedida"]
        self._text_labels: list[QLabel] = []

        for col, (item, short_name) in enumerate(zip(get_color_scale_items(), short_names)):
            max_pct = item["max_pct"]
            range_str = (
                f"0–{int(max_pct)}%"
                if item["min_pct"] == 0.0
                else (
                    f">{int(item['min_pct'])}%"
                    if max_pct is None
                    else f">{int(item['min_pct'])}–{int(max_pct)}%"
                )
            )
            cell = QWidget()
            cell_layout = QHBoxLayout(cell)
            cell_layout.setContentsMargins(0, 0, 0, 0)
            cell_layout.setSpacing(4)

            swatch = QLabel()
            swatch.setFixedSize(12, 12)
            swatch.setStyleSheet(
                f"background-color: {item['hex']}; border-radius: 2px; border: 1px solid #334155;"
            )
            text = QLabel(f"{range_str} {short_name}")
            text.setStyleSheet("font-size: 11px;")
            self._text_labels.append(text)

            cell_layout.addWidget(swatch)
            cell_layout.addWidget(text)
            self._grid.addWidget(cell, 0, col)

        self._sym_label = QLabel(
            "● Azul: Fuente   ● Pozo de inspección   ◎ Borde naranja: Almacenamiento   ● Verde oscuro: 31 PTAR"
        )
        self._sym_label.setStyleSheet("font-size: 11px;")
        self._sym_label.setWordWrap(True)
        self._grid.addWidget(self._sym_label, 1, 0, 1, 5)

        self.apply_theme(THEME_LIGHT)

    def apply_theme(self, mode: str) -> None:
        colors = get_canvas_colors(mode)
        self.setStyleSheet(
            f"background-color: {colors['legend_bg']}; "
            f"border-top: 1px solid {colors['legend_border']};"
        )
        for lbl in self._text_labels:
            lbl.setStyleSheet(f"font-size: 11px; color: {colors['legend_text']};")
        self._sym_label.setStyleSheet(f"font-size: 11px; color: {colors['legend_text']};")


class _InteractiveGraphicsView(QGraphicsView):
    """QGraphicsView con zoom suave por rueda y paneo por arrastre."""

    def __init__(self, scene: QGraphicsScene, parent: Optional[QWidget] = None) -> None:
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)

    def wheelEvent(self, event: QWheelEvent) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1.0 / 1.15
        self.scale(factor, factor)


class NetworkCanvas(QWidget):
    """Widget principal de visualización interactiva del grafo dirigido."""

    pipe_selected = Signal(str)
    node_selected = Signal(str)

    def __init__(self, graph: DirectedGraph, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._graph: DirectedGraph = graph
        self._theme_mode: str = THEME_LIGHT
        self._initial_fit_done: bool = False

        self._scene = QGraphicsScene(0.0, 0.0, _SCENE_WIDTH, _SCENE_HEIGHT, self)
        self._view = _InteractiveGraphicsView(self._scene, self)

        self._pipe_items: HashTable[str, PipeGraphicsItem] = HashTable()
        self._node_items: HashTable[str, NodeGraphicsItem] = HashTable()

        self._last_snapshot: Optional[SimulationSnapshot] = None
        self._selected_pipe_id: Optional[str] = None
        self._selected_node_id: Optional[str] = None
        self._highlighted_nodes: set[str] = set()
        self._highlighted_edges: set[tuple[str, str]] = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._view, stretch=1)

        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(0, 0, 6, 0)
        self._legend = ColorLegendWidget(self)
        bottom_bar.addWidget(self._legend, stretch=1)

        self._fit_btn = QPushButton("Ajustar Vista")
        self._fit_btn.setProperty("secondary", True)
        self._fit_btn.clicked.connect(self.reset_view)
        bottom_bar.addWidget(self._fit_btn)
        layout.addLayout(bottom_bar)

        self.apply_theme(THEME_LIGHT)
        self.set_graph(graph)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._initial_fit_done:
            self._initial_fit_done = True
            self.reset_view()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._initial_fit_done:
            self.reset_view()

    def _to_scene_point(self, node: Node) -> QPointF:
        usable_w = _SCENE_WIDTH - 2.0 * _SCENE_PADDING
        usable_h = _SCENE_HEIGHT - 2.0 * _SCENE_PADDING
        sx = _SCENE_PADDING + node.x * usable_w
        sy = _SCENE_PADDING + node.y * usable_h
        return QPointF(sx, sy)

    def _on_pipe_clicked(self, pipe_id: str) -> None:
        self.select_pipe(pipe_id)
        self.pipe_selected.emit(pipe_id)

    def _on_node_clicked(self, node_id: str) -> None:
        self.select_node(node_id)
        self.node_selected.emit(node_id)

    def set_graph(self, graph: DirectedGraph) -> None:
        """Reconstruye la escena gráfica en QGraphicsScene sin usar networkx."""
        self._graph = graph
        self._scene.clear()
        self._pipe_items = HashTable()
        self._node_items = HashTable()
        self._last_snapshot = None
        self._selected_pipe_id = None
        self._selected_node_id = None
        self._highlighted_nodes.clear()
        self._highlighted_edges.clear()

        for node in graph.get_all_nodes():
            pt = self._to_scene_point(node)
            item = NodeGraphicsItem(
                node, pt, self._on_node_clicked, theme_mode=self._theme_mode
            )
            self._scene.addItem(item)
            self._node_items.put(node.node_id, item)

        for pipe in graph.get_all_pipes():
            u_item = self._node_items.get(pipe.from_node)
            v_item = self._node_items.get(pipe.to_node)
            if u_item is None or v_item is None:
                continue
            p_item = PipeGraphicsItem(
                pipe=pipe,
                start_pt=u_item.center,
                end_pt=v_item.center,
                start_radius=u_item.radius,
                end_radius=v_item.radius,
                on_click=self._on_pipe_clicked,
                theme_mode=self._theme_mode,
            )
            self._scene.addItem(p_item)
            self._pipe_items.put(pipe.pipe_id, p_item)

        self.reset_view()

    def _refresh_all_items(self) -> None:
        for pipe_id in self._pipe_items.keys():
            item = self._pipe_items.get(pipe_id)
            if item is None:
                continue
            state = (
                self._last_snapshot.pipe_states.get(pipe_id)
                if self._last_snapshot is not None
                else None
            )
            edge_key = (item.pipe.from_node, item.pipe.to_node)
            item.update_visual(
                state=state,
                is_selected=(pipe_id == self._selected_pipe_id),
                is_path_highlighted=(edge_key in self._highlighted_edges),
                theme_mode=self._theme_mode,
            )

        for node_id in self._node_items.keys():
            item = self._node_items.get(node_id)
            if item is None:
                continue
            state = (
                self._last_snapshot.node_states.get(node_id)
                if self._last_snapshot is not None
                else None
            )
            item.update_visual(
                state=state,
                is_selected=(node_id == self._selected_node_id),
                is_path_highlighted=(node_id in self._highlighted_nodes),
                theme_mode=self._theme_mode,
            )

    def apply_theme(self, mode: str) -> None:
        """Actualiza los colores del lienzo y leyenda para Modo Claro u Oscuro."""
        self._theme_mode = mode
        colors = get_canvas_colors(mode)
        self._view.setBackgroundBrush(QBrush(QColor(colors["canvas_bg"])))
        self._legend.apply_theme(mode)
        self._refresh_all_items()

    def update_snapshot(self, snapshot: Optional[SimulationSnapshot]) -> None:
        """Actualiza colores, grosores y halos de almacenamiento según el snapshot."""
        self._last_snapshot = snapshot
        self._refresh_all_items()

    def select_pipe(self, pipe_id: Optional[str]) -> None:
        """Resalta la tubería seleccionada y limpia selección de nodo."""
        self._selected_pipe_id = pipe_id
        if pipe_id is not None:
            self._selected_node_id = None
        self._refresh_all_items()

    def select_node(self, node_id: Optional[str]) -> None:
        """Resalta el nodo seleccionado y limpia selección de tubería."""
        self._selected_node_id = node_id
        if node_id is not None:
            self._selected_pipe_id = None
        self._refresh_all_items()

    def highlight_path(self, node_ids: list[str]) -> None:
        """Resalta los nodos y aristas de una ruta hacia '31'."""
        self._highlighted_nodes = set(node_ids)
        self._highlighted_edges = set(zip(node_ids, node_ids[1:]))
        self._refresh_all_items()

    def reset_view(self) -> None:
        """Encuadra todo el grafo dentro del visor."""
        rect = self._scene.itemsBoundingRect()
        if rect.isEmpty():
            rect = QRectF(0.0, 0.0, _SCENE_WIDTH, _SCENE_HEIGHT)
        else:
            rect = rect.adjusted(-25.0, -25.0, 25.0, 25.0)
        self._view.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    def scene_node_count(self) -> int:
        """Cantidad de nodos dibujados en la escena."""
        return len(self._node_items)

    def scene_pipe_count(self) -> int:
        """Cantidad de tuberías dibujadas en la escena."""
        return len(self._pipe_items)
