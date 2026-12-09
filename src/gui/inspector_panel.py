"""Panel derecho: resumen del escenario, inspector y tabla de tuberías críticas."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.gui.theme import THEME_DARK, THEME_LIGHT, contrast_text_hex
from src.models.entities import Node, Pipe
from src.simulation.models import (
    NodeState,
    PipeState,
    SimulationResult,
    SimulationSnapshot,
)
from src.structures import DirectedGraph


class InspectorPanel(QWidget):
    """Panel de monitoreo de métricas, inspector de elementos y ranking de críticas."""

    critical_pipe_clicked = Signal(str)

    def __init__(self, graph: DirectedGraph, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._graph = graph
        self._theme_mode: str = THEME_LIGHT
        self._last_result: Optional[SimulationResult] = None
        self._last_snapshot: Optional[SimulationSnapshot] = None

        self.setMinimumWidth(370)
        self.setMaximumWidth(490)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        summary_group = QGroupBox("Resumen del Escenario")
        sum_layout = QVBoxLayout(summary_group)
        self._summary_label = QLabel("Sin simulación ejecutada.")
        self._summary_label.setWordWrap(True)
        self._summary_label.setStyleSheet("font-size: 12px;")
        sum_layout.addWidget(self._summary_label)
        root.addWidget(summary_group)

        insp_group = QGroupBox("Inspector de Elemento")
        insp_layout = QVBoxLayout(insp_group)
        self._inspector_label = QLabel(
            "Haz clic en una tubería o nodo del grafo (o en una fila de la tabla)."
        )
        self._inspector_label.setWordWrap(True)
        self._inspector_label.setTextFormat(Qt.TextFormat.RichText)
        self._inspector_label.setStyleSheet("font-size: 12px;")
        insp_layout.addWidget(self._inspector_label)
        root.addWidget(insp_group)

        crit_group = QGroupBox("Tuberías Críticas (PriorityQueue Max-Heap)")
        crit_layout = QVBoxLayout(crit_group)

        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            ["Tubería", "Tramo", "Q (m³/s)", "Qmax", "Uso (%)", "Desborde (%)", "Estado"]
        )
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(6, 54)
        self._table.cellClicked.connect(self._on_table_cell_clicked)

        crit_layout.addWidget(self._table)
        root.addWidget(crit_group, stretch=1)

    def _on_table_cell_clicked(self, row: int, _col: int) -> None:
        item = self._table.item(row, 0)
        if item is not None:
            self.critical_pipe_clicked.emit(item.text())

    def set_graph(self, graph: DirectedGraph) -> None:
        """Actualiza la referencia al grafo y limpia el inspector."""
        self._graph = graph
        self.clear_selection()

    def apply_theme(self, mode: str) -> None:
        """Refresca los colores explícitos de la tabla según el tema activo."""
        self._theme_mode = mode
        if self._last_result is not None and self._last_snapshot is not None:
            self.update_snapshot(self._last_result, self._last_snapshot)

    def update_snapshot(
        self,
        result: Optional[SimulationResult],
        snapshot: Optional[SimulationSnapshot],
    ) -> None:
        """Actualiza resumen del escenario y tabla de tuberías críticas."""
        self._last_result = result
        self._last_snapshot = snapshot

        if result is None or snapshot is None:
            self._summary_label.setText("Sin simulación ejecutada.")
            self._table.setRowCount(0)
            return

        mb = snapshot.mass_balance
        masa_txt = (
            f"Conservada (err={mb.balance_error_m3:.2e} m³)"
            if mb.is_conserved
            else f"Desbalance ({mb.balance_error_m3:.4f} m³)"
        )
        pico_pipe = result.peak_utilization_pipe_id or "-"
        self._summary_label.setText(
            f"<b>PTAR '31' Q actual:</b> {snapshot.sink_inflow_m3s:.4f} m³/s<br>"
            f"<b>Descarga acumulada '31':</b> {mb.cumulative_sink_discharge_m3:.2f} m³<br>"
            f"<b>Almacenado en pozos:</b> {snapshot.total_stored_volume_m3:.2f} m³<br>"
            f"<b>Sobrecargadas en t:</b> {snapshot.overloaded_count} tuberías<br>"
            f"<b>Pico escenario:</b> {result.peak_utilization_pct:.1f}% ({pico_pipe})<br>"
            f"<b>Masa:</b> {masa_txt}"
        )

        row_bg = "#1E293B" if self._theme_mode == THEME_DARK else "#FFFFFF"
        row_fg = "#F1F5F9" if self._theme_mode == THEME_DARK else "#0F172A"
        muted_fg = "#94A3B8" if self._theme_mode == THEME_DARK else "#64748B"
        ov_bg = "#7F1D1D" if self._theme_mode == THEME_DARK else "#FEE2E2"
        ov_fg = "#FCA5A5" if self._theme_mode == THEME_DARK else "#B91C1C"
        sq_border = "#CBD5E1" if self._theme_mode == THEME_DARK else "#334155"

        records = snapshot.critical_pipes
        self._table.blockSignals(True)
        self._table.setRowCount(len(records))
        for row, rec in enumerate(records):
            pipe_state = snapshot.pipe_states.get(rec.pipe.pipe_id)
            excess_m3 = pipe_state.excess_volume_m3 if pipe_state is not None else 0.0
            capped_pct = min(rec.utilization_pct, 100.0)
            is_ov = rec.utilization_pct > 100.0
            overflow_pct = max(0.0, rec.utilization_pct - 100.0)

            base_values = [
                rec.pipe.pipe_id,
                f"{rec.pipe.from_node}→{rec.pipe.to_node}",
                f"{rec.flow_m3s:.4f}",
                f"{rec.pipe.q_max:.4f}",
                f"{capped_pct:.1f}%",
                f"+{overflow_pct:.1f}%" if is_ov else "0.0%",
            ]
            for col, text in enumerate(base_values):
                cell = QTableWidgetItem(text)
                if col == 4:
                    cell.setBackground(QBrush(QColor(rec.color_hex)))
                    cell.setForeground(QBrush(QColor(contrast_text_hex(rec.color_hex))))
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    cell.setToolTip(
                        f"Utilización física aprovechada (tope 100%). "
                        f"Relación total Q/Qmax: {rec.utilization_pct:.1f}%"
                    )
                elif col == 5:
                    if is_ov:
                        cell.setBackground(QBrush(QColor(ov_bg)))
                        cell.setForeground(QBrush(QColor(ov_fg)))
                        bold_font = QFont()
                        bold_font.setBold(True)
                        cell.setFont(bold_font)
                    else:
                        cell.setBackground(QBrush(QColor(row_bg)))
                        cell.setForeground(QBrush(QColor(muted_fg)))
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    cell.setToolTip(
                        f"Exceso sobre Qmax: {overflow_pct:.1f}% (Total Q/Qmax: {rec.utilization_pct:.1f}%)\n"
                        f"Volumen retenido en este paso: {excess_m3:.2f} m³"
                    )
                else:
                    cell.setBackground(QBrush(QColor(row_bg)))
                    cell.setForeground(QBrush(QColor(row_fg)))
                self._table.setItem(row, col, cell)

            # Columna 6 (Estado): cuadrado centrado 14x14 con color oficial y tooltip completo.
            state_item = QTableWidgetItem("")
            state_item.setBackground(QBrush(QColor(row_bg)))
            state_item.setToolTip(rec.status_label)
            self._table.setItem(row, 6, state_item)

            pixmap = QPixmap(14, 14)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setPen(QPen(QColor(sq_border), 1))
            painter.setBrush(QBrush(QColor(rec.color_hex)))
            painter.drawRect(0, 0, 13, 13)
            painter.end()

            swatch_lbl = QLabel()
            swatch_lbl.setPixmap(pixmap)
            swatch_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            swatch_lbl.setToolTip(rec.status_label)
            swatch_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self._table.setCellWidget(row, 6, swatch_lbl)
        self._table.blockSignals(False)

    def show_pipe_details(self, pipe: Pipe, state: Optional[PipeState]) -> None:
        """Muestra los detalles estáticos y dinámicos de una tubería."""
        if state is None:
            dyn_html = "<i>Sin estado simulado para este instante.</i>"
        else:
            fg = contrast_text_hex(state.color_hex)
            dyn_html = (
                f"<b>Q demandado:</b> {state.q_demanded_m3s:.5f} m³/s<br>"
                f"<b>Q transportado:</b> {state.q_transported_m3s:.5f} m³/s<br>"
                f"<b>En tránsito:</b> {state.volume_in_transit_m3:.2f} m³<br>"
                f"<b>Exceso retenido:</b> {state.excess_volume_m3:.2f} m³<br>"
                f"<b>Utilización:</b> {state.utilization_pct:.2f}% "
                f"<span style='background-color:{state.color_hex}; color:{fg}; "
                f"padding:2px 6px; border-radius:3px;'>{state.status_label}</span>"
            )

        self._inspector_label.setText(
            f"<b>Tubería {pipe.pipe_id}</b> ({pipe.from_node} → {pipe.to_node})<br>"
            f"<b>Longitud:</b> {pipe.length_m:.2f} m | "
            f"<b>Diámetro:</b> {pipe.diameter_m:.3f} m ({pipe.diameter_in:.2f} in)<br>"
            f"<b>Pendiente S:</b> {pipe.slope:.5f} | <b>Manning n:</b> {pipe.manning_n:.4f}<br>"
            f"<b>Capacidad Qmax:</b> {pipe.q_max:.5f} m³/s<br>"
            f"<hr>{dyn_html}"
        )

    def show_node_details(
        self,
        node: Node,
        state: Optional[NodeState],
        incoming: list[Pipe],
        outgoing: list[Pipe],
    ) -> None:
        """Muestra los detalles estáticos y dinámicos de un nodo."""
        type_names = {
            "source": "Alcantarilla Fuente",
            "manhole": "Pozo de Inspección",
            "sink": "Sumidero PTAR Punta Canoa",
        }
        in_str = ", ".join(p.pipe_id for p in incoming) or "Ninguna"
        out_str = ", ".join(p.pipe_id for p in outgoing) or "Ninguna"

        if state is None:
            dyn_html = "<i>Sin estado simulado para este instante.</i>"
        else:
            extra_sink = (
                f"<br><b>Descarga acumulada:</b> {state.cumulative_discharge_m3:.2f} m³"
                if node.node_type == "sink"
                else ""
            )
            dyn_html = (
                f"<b>Caudal entrante:</b> {state.inflow_m3s:.5f} m³/s<br>"
                f"<b>Caudal saliente:</b> {state.outflow_m3s:.5f} m³/s<br>"
                f"<b>Volumen almacenado:</b> {state.stored_volume_m3:.2f} m³"
                f"{extra_sink}"
            )

        self._inspector_label.setText(
            f"<b>Nodo {node.node_id}</b> ({type_names.get(node.node_type, node.node_type)})<br>"
            f"<b>Entrantes ({len(incoming)}):</b> {in_str}<br>"
            f"<b>Salientes ({len(outgoing)}):</b> {out_str}<br>"
            f"<hr>{dyn_html}"
        )

    def clear_selection(self) -> None:
        """Restaura el texto por defecto del inspector y limpia la seleccion de tabla."""
        self._table.clearSelection()
        self._inspector_label.setText(
            "Haz clic en una tubería o nodo del grafo (o en una fila de la tabla)."
        )
