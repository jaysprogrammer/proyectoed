"""Ventana comparativa de los 5 escenarios con tablas, gráficas Matplotlib y exportación."""

from __future__ import annotations

from typing import Optional

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.gui.theme import THEME_DARK, THEME_LIGHT, get_app_stylesheet
from src.reporting.comparator import ScenarioComparisonSummary
from src.reporting.report_generator import ReportGenerator


class ComparisonWindow(QDialog):
    """Diálogo interactivo para comparar los 5 escenarios de precipitación."""

    def __init__(
        self,
        summary: ScenarioComparisonSummary,
        theme_mode: str = THEME_LIGHT,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._summary = summary
        self._theme_mode = theme_mode
        self._report_gen = ReportGenerator()

        self.setWindowTitle("Comparador de los 5 Escenarios — Ciudad Bicentenario SWMM")
        self.setMinimumSize(1100, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # 1. Encabezado resumen
        header_box = QGroupBox("Resumen Comparativo Global")
        header_layout = QVBoxLayout(header_box)
        self._header_label = QLabel()
        self._header_label.setWordWrap(True)
        self._header_label.setStyleSheet("font-size: 13px; font-weight: 600;")
        header_layout.addWidget(self._header_label)
        root.addWidget(header_box)

        # 2. Pestañas
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, stretch=1)

        # Pestaña 1: Tabla Comparativa
        self._comp_table = QTableWidget(0, 12)
        self._comp_table.setHorizontalHeaderLabels(
            [
                "Escenario",
                "Condición",
                "Intensidad (mm/h)",
                "Vol. Entrada (m³)",
                "Descarga PTAR '31' (m³)",
                "Pico Q '31' (m³/s)",
                "Almac. Pozos (m³)",
                "Pico Uso (%)",
                "Tubería Pico",
                "Sobrecargadas",
                "Llegada '31' (min)",
                "Masa",
            ]
        )
        self._comp_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._comp_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._comp_table.verticalHeader().setVisible(False)
        self._comp_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self._comp_table.horizontalHeader().setStretchLastSection(True)
        self._tabs.addTab(self._comp_table, "Tabla Comparativa")

        # Pestaña 2: Gráficas Comparativas (Matplotlib embebido sin pyplot.show)
        charts_widget = QWidget()
        charts_layout = QVBoxLayout(charts_widget)
        self._figure = Figure(figsize=(10, 6), dpi=100)
        self._canvas = FigureCanvasQTAgg(self._figure)
        charts_layout.addWidget(self._canvas)
        self._tabs.addTab(charts_widget, "Gráficas Comparativas")

        # Pestaña 3: Tuberías Críticas y Supuestos
        crit_widget = QWidget()
        crit_layout = QVBoxLayout(crit_widget)

        self._crit_table = QTableWidget(0, 4)
        self._crit_table.setHorizontalHeaderLabels(
            ["Puesto", "Tubería", "Máx. Utilización (%)", "Escenarios Sobrecargada"]
        )
        self._crit_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._crit_table.verticalHeader().setVisible(False)
        self._crit_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        crit_layout.addWidget(self._crit_table, stretch=2)

        assump_box = QGroupBox("Supuestos del Modelo Hidráulico")
        assump_layout = QVBoxLayout(assump_box)
        self._assumptions_edit = QTextEdit()
        self._assumptions_edit.setReadOnly(True)
        assump_layout.addWidget(self._assumptions_edit)
        crit_layout.addWidget(assump_box, stretch=1)

        self._tabs.addTab(crit_widget, "Tuberías Críticas y Supuestos")

        # 3. Barra inferior de exportación
        btn_row = QHBoxLayout()
        self._export_md_btn = QPushButton("Exportar Reporte (.md)")
        self._export_md_btn.clicked.connect(self._on_export_md)
        self._export_csv_btn = QPushButton("Exportar Comparativa (.csv)")
        self._export_csv_btn.clicked.connect(self._on_export_csv)
        self._close_btn = QPushButton("Cerrar")
        self._close_btn.setProperty("secondary", True)
        self._close_btn.clicked.connect(self.close)

        btn_row.addWidget(self._export_md_btn)
        btn_row.addWidget(self._export_csv_btn)
        btn_row.addStretch()
        btn_row.addWidget(self._close_btn)
        root.addLayout(btn_row)

        self._populate_header()
        self._populate_assumptions()
        self.apply_theme(theme_mode)

    def _populate_header(self) -> None:
        most_row = next(
            (r for r in self._summary.rows if r.scenario_id == self._summary.most_demanding_scenario_id),
            self._summary.rows[-1],
        )
        all_conserved = all(r.is_mass_conserved for r in self._summary.rows)
        masa_txt = "Conservada en los 5 escenarios" if all_conserved else "Con desbalance"
        self._header_label.setText(
            f"Escenario más exigente: Escenario {most_row.scenario_id} ({most_row.condition}, "
            f"{most_row.intensity_mm_h:.1f} mm/h) | Pico global: {most_row.peak_utilization_pct:.1f}% "
            f"({most_row.peak_utilization_pipe_id or 'N/A'}) | Masa: {masa_txt}"
        )

    def _populate_tables(self) -> None:
        is_dark = self._theme_mode == THEME_DARK
        bg_norm = "#1E293B" if is_dark else "#FFFFFF"
        fg_norm = "#F1F5F9" if is_dark else "#0F172A"
        bg_most = "#1E3A8A" if is_dark else "#FEF3C7"
        fg_most = "#FFFFFF" if is_dark else "#0F172A"

        self._comp_table.setRowCount(len(self._summary.rows))
        for row_idx, r in enumerate(self._summary.rows):
            is_most = r.scenario_id == self._summary.most_demanding_scenario_id
            bg = QBrush(QColor(bg_most if is_most else bg_norm))
            fg = QBrush(QColor(fg_most if is_most else fg_norm))

            arrival_str = (
                f"{r.first_sink_arrival_time_min:.1f}"
                if r.first_sink_arrival_time_min is not None
                else "N/A"
            )
            values = [
                f"Esc. {r.scenario_id}",
                r.condition,
                f"{r.intensity_mm_h:.1f}",
                f"{r.total_inflow_volume_m3:.2f}",
                f"{r.total_sink_discharge_m3:.2f}",
                f"{r.peak_sink_inflow_m3s:.4f}",
                f"{r.final_stored_volume_m3:.2f}",
                f"{r.peak_utilization_pct:.1f}%",
                r.peak_utilization_pipe_id or "N/A",
                str(r.total_ever_overloaded_pipes),
                arrival_str,
                "OK" if r.is_mass_conserved else f"Err {r.max_mass_balance_error_m3:.2e}",
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setBackground(bg)
                item.setForeground(fg)
                if col_idx in (0, 2, 7, 9, 10, 11):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._comp_table.setItem(row_idx, col_idx, item)

        top_pipes = self._summary.most_critical_pipes_overall
        self._crit_table.setRowCount(len(top_pipes))
        for row_idx, (pid, max_pct, ov_cnt) in enumerate(top_pipes):
            values = [str(row_idx + 1), pid, f"{max_pct:.2f}%", str(ov_cnt)]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setBackground(QBrush(QColor(bg_norm)))
                item.setForeground(QBrush(QColor(fg_norm)))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._crit_table.setItem(row_idx, col_idx, item)

    def _populate_assumptions(self) -> None:
        lines = [f"• {k}: {v}" for k, v in self._summary.assumptions.items()]
        self._assumptions_edit.setPlainText("\n".join(lines))

    def _render_charts(self) -> None:
        is_dark = self._theme_mode == THEME_DARK
        fig_bg = "#0F172A" if is_dark else "#FFFFFF"
        ax_bg = "#1E293B" if is_dark else "#F8FAFC"
        fg = "#F1F5F9" if is_dark else "#0F172A"
        grid_col = "#334155" if is_dark else "#CBD5E1"

        self._figure.clear()
        self._figure.patch.set_facecolor(fig_bg)

        ax1 = self._figure.add_subplot(2, 2, 1)
        ax2 = self._figure.add_subplot(2, 2, 2)
        ax3 = self._figure.add_subplot(2, 1, 2)

        palette_lines = ["#2ECC71", "#3B82F6", "#F1C40F", "#E67E22", "#E74C3C"]
        line_styles = ["-", "-", "--", "-.", ":"]
        line_widths = [2.2, 4.0, 3.0, 2.4, 2.0]

        for idx, row in enumerate(self._summary.rows):
            res = self._summary.results_by_scenario.get(row.scenario_id)
            if res is None:
                continue
            times = [s.time_minutes for s in res.history]
            q_sink = [s.sink_inflow_m3s for s in res.history]
            stored = [s.total_stored_volume_m3 for s in res.history]
            col = palette_lines[idx % len(palette_lines)]
            ls = line_styles[idx % len(line_styles)]
            lw = line_widths[idx % len(line_widths)]
            label = f"Esc.{row.scenario_id} ({row.intensity_mm_h:g} mm/h)"

            ax1.plot(times, q_sink, label=label, color=col, linestyle=ls, linewidth=lw)
            ax2.plot(times, stored, label=label, color=col, linewidth=2.0)

        ax1.set_title("Caudal en PTAR '31' (m³/s)", color=fg, fontsize=10, fontweight="bold", pad=18)
        ax1.set_xlabel("Tiempo (min)", color=fg, fontsize=9)
        ax1.set_ylabel("Q (m³/s)", color=fg, fontsize=9)
        max_q = max((r.peak_sink_inflow_m3s for r in self._summary.rows), default=0.1)
        ax1.set_ylim(-0.02, max(0.1, max_q) * 1.15)

        # Subtítulo sutil sobre el eje si los escenarios lluviosos saturan con el mismo pico
        rainy_peaks = [r.peak_sink_inflow_m3s for r in self._summary.rows if r.intensity_mm_h > 0]
        if len(rainy_peaks) >= 2 and (max(rainy_peaks) - min(rainy_peaks)) < 1e-5:
            ax1.text(
                0.5,
                1.02,
                "Nota: Esc. 2–5 coinciden por saturación de Qmax en cabecera",
                transform=ax1.transAxes,
                ha="center",
                va="bottom",
                fontsize=7.5,
                color=fg,
            )

        ax2.set_title("Volumen Almacenado en Pozos (m³)", color=fg, fontsize=10, fontweight="bold", pad=8)
        ax2.set_xlabel("Tiempo (min)", color=fg, fontsize=9)
        ax2.set_ylabel("Volumen (m³)", color=fg, fontsize=9)

        labels_bar = [f"Esc.{r.scenario_id}\n({r.intensity_mm_h:g} mm/h)" for r in self._summary.rows]
        x_pos = list(range(len(labels_bar)))
        overloaded_vals = [r.total_ever_overloaded_pipes for r in self._summary.rows]
        stored_k_vals = [r.final_stored_volume_m3 / 1000.0 for r in self._summary.rows]

        bars = ax3.bar(
            x_pos,
            overloaded_vals,
            width=0.52,
            color=palette_lines[: len(labels_bar)],
            label="Tuberías sobrecargadas (>100%)",
            zorder=2,
        )
        ax3.set_xticks(x_pos)
        ax3.set_xticklabels(labels_bar)
        max_count = max(overloaded_vals) if overloaded_vals else 0
        ax3.set_ylim(0, max_count * 1.35 + 1)
        ax3.set_title(
            "Tuberías Sobrecargadas (>100%) y Volumen Excedente en Pozos por Escenario",
            color=fg,
            fontsize=10,
            fontweight="bold",
            pad=12,
        )
        ax3.set_ylabel("Tuberías sobrecargadas", color=fg, fontsize=9)

        for bar, val in zip(bars, overloaded_vals):
            if val > 0:
                ax3.text(
                    bar.get_x() + bar.get_width() * 0.25,
                    bar.get_height() + max(0.3, max_count * 0.02),
                    str(val),
                    ha="center",
                    va="bottom",
                    color=fg,
                    fontsize=9,
                    fontweight="bold",
                )
            else:
                ax3.text(
                    bar.get_x() + bar.get_width() * 0.25,
                    0.35,
                    "0",
                    ha="center",
                    va="bottom",
                    color=fg,
                    fontsize=9,
                    fontweight="bold",
                )

        ax3_right = ax3.twinx()
        line_color = "#38BDF8" if is_dark else "#0F172A"
        ax3_right.plot(
            x_pos,
            stored_k_vals,
            color=line_color,
            marker="o",
            markersize=6.5,
            linewidth=2.2,
            label="Volumen excedente (miles m³)",
            zorder=4,
        )
        max_stored_k = max(stored_k_vals) if stored_k_vals else 0.0
        ax3_right.set_ylim(0, max_stored_k * 1.32 + 10)
        ax3_right.set_ylabel("Almacenado (miles m³)", color=line_color, fontsize=9)
        ax3_right.tick_params(axis="y", colors=line_color, labelsize=8)
        for spine in ax3_right.spines.values():
            spine.set_color(grid_col)

        for x_i, y_k in zip(x_pos, stored_k_vals):
            ax3_right.annotate(
                f"{y_k:.1f}k",
                (x_i, y_k),
                textcoords="offset points",
                xytext=(0, 8),
                ha="center",
                fontsize=8,
                fontweight="bold",
                color=line_color,
            )

        for ax in (ax1, ax2, ax3):
            ax.set_facecolor(ax_bg)
            ax.tick_params(colors=fg, labelsize=8)
            ax.grid(True, linestyle="--", alpha=0.5, color=grid_col)
            for spine in ax.spines.values():
                spine.set_color(grid_col)

        for ax in (ax1, ax2):
            leg = ax.legend(fontsize=7.5, facecolor=ax_bg, edgecolor=grid_col)
            for text in leg.get_texts():
                text.set_color(fg)

        h1, l1 = ax3.get_legend_handles_labels()
        h2, l2 = ax3_right.get_legend_handles_labels()
        leg3 = ax3.legend(
            h1 + h2,
            l1 + l2,
            loc="upper left",
            fontsize=7.5,
            facecolor=ax_bg,
            edgecolor=grid_col,
        )
        for text in leg3.get_texts():
            text.set_color(fg)

        self._figure.tight_layout(pad=2.0)
        self._canvas.draw()

    def apply_theme(self, mode: str) -> None:
        """Adapta tabla, texto de supuestos y gráficas de Matplotlib al modo activo."""
        self._theme_mode = mode
        self.setStyleSheet(get_app_stylesheet(mode))
        is_dark = mode == THEME_DARK
        edit_bg = "#1E293B" if is_dark else "#FFFFFF"
        edit_fg = "#F1F5F9" if is_dark else "#0F172A"
        border = "#334155" if is_dark else "#CBD5E1"
        self._assumptions_edit.setStyleSheet(
            f"background-color: {edit_bg}; color: {edit_fg}; border: 1px solid {border};"
        )
        self._populate_tables()
        self._render_charts()

    def _on_export_md(self) -> None:
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Reporte Técnico en Markdown",
            "reports/reporte_bicentenario.md",
            "Markdown (*.md)",
        )
        if not filepath:
            return
        try:
            saved = self._report_gen.export_markdown(self._summary, filepath)
        except OSError as exc:
            QMessageBox.critical(self, "Error al exportar", f"No se pudo guardar el reporte:\n{exc}")
            return
        QMessageBox.information(self, "Reporte Exportado", f"Reporte guardado en:\n{saved}")

    def _on_export_csv(self) -> None:
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Comparativa en CSV",
            "reports/comparativa_escenarios.csv",
            "CSV (*.csv)",
        )
        if not filepath:
            return
        try:
            saved = self._report_gen.export_csv(self._summary, filepath)
        except OSError as exc:
            QMessageBox.critical(self, "Error al exportar", f"No se pudo guardar el CSV:\n{exc}")
            return
        QMessageBox.information(self, "CSV Exportado", f"Comparativa guardada en:\n{saved}")
