"""Ventana principal de la aplicación PySide6 para Ciudad Bicentenario SWMM."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
)

from src.algorithms import NetworkQueryService, NetworkTraversals
from src.config.constants import SINK_NODE_ID
from src.data.loader import DatasetLoadError, DatasetLoader
from src.gui.comparison_window import ComparisonWindow
from src.gui.control_panel import ControlPanel
from src.gui.inspector_panel import InspectorPanel
from src.gui.network_canvas import NetworkCanvas
from src.gui.theme import (
    THEME_DARK,
    THEME_LIGHT,
    get_app_stylesheet,
    get_palette,
)
from src.models.entities import NetworkDataset
from src.reporting import ReportGenerator, ScenarioComparator
from src.simulation import SimulationEngine, SimulationResult
from src.structures import DirectedGraph


class MainWindow(QMainWindow):
    """Ventana principal que orquesta grafo, simulación, controles e inspector."""

    _BASE_INTERVAL_MS = 450

    def __init__(
        self,
        dataset_path: Optional[str | Path] = None,
        parent: Optional[QMainWindow] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ciudad Bicentenario SWMM — Simulador Hidráulico")
        self.setMinimumSize(1280, 760)
        self.current_theme: str = THEME_LIGHT

        self._dataset: Optional[NetworkDataset] = None
        self._graph: DirectedGraph = DirectedGraph()
        self._traversals: Optional[NetworkTraversals] = None
        self._query_service: Optional[NetworkQueryService] = None
        self._engine: Optional[SimulationEngine] = None

        self.current_result: Optional[SimulationResult] = None
        self._current_step_index: int = 0
        self._active_pipe_id: Optional[str] = None
        self._active_node_id: Optional[str] = None
        self._speed_multiplier: float = 1.0

        self._timer = QTimer(self)
        self._timer.setInterval(self._BASE_INTERVAL_MS)
        self._timer.timeout.connect(self._on_timer_tick)

        self._control_panel = ControlPanel([], self)
        self._network_canvas = NetworkCanvas(self._graph, self)
        self._inspector_panel = InspectorPanel(self._graph, self)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.addWidget(self._control_panel)
        splitter.addWidget(self._network_canvas)
        splitter.addWidget(self._inspector_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        self.setCentralWidget(splitter)

        self._build_menus()
        self._connect_signals()
        self.apply_theme(self.current_theme)
        self.statusBar().showMessage("Listo.")

        default_path = (
            Path(dataset_path)
            if dataset_path is not None
            else Path(__file__).resolve().parents[2] / "data" / "DataSetBicentenario.xlsx"
        )
        if default_path.exists():
            self.load_dataset(default_path)

    def _build_menus(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("Archivo")
        load_action = QAction("Cargar Dataset (.xlsx)...", self)
        load_action.triggered.connect(self._prompt_load_dataset)
        exit_action = QAction("Salir", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(load_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)

        analysis_menu = menu_bar.addMenu("Análisis")
        compare_action = QAction("Comparar 5 Escenarios...", self)
        compare_action.triggered.connect(self.open_comparison_window)
        export_csv_action = QAction("Exportar Serie Temporal Actual (.csv)...", self)
        export_csv_action.triggered.connect(self.export_current_scenario_csv)
        analysis_menu.addAction(compare_action)
        analysis_menu.addAction(export_csv_action)

        view_menu = menu_bar.addMenu("Vista")
        fit_action = QAction("Ajustar Grafo", self)
        fit_action.triggered.connect(self._network_canvas.reset_view)
        clear_path_action = QAction("Limpiar Selección y Ruta", self)
        clear_path_action.triggered.connect(self.clear_selection_and_path)
        theme_action = QAction("Alternar Modo Claro / Oscuro", self)
        theme_action.triggered.connect(self.toggle_theme)
        view_menu.addAction(fit_action)
        view_menu.addAction(clear_path_action)
        view_menu.addSeparator()
        view_menu.addAction(theme_action)

    def _connect_signals(self) -> None:
        self._control_panel.scenario_changed.connect(lambda _: self.run_current_scenario())
        self._control_panel.run_requested.connect(self.run_current_scenario)
        self._control_panel.play_pause_toggled.connect(self.toggle_playback)
        self._control_panel.reset_requested.connect(self.reset_simulation)
        self._control_panel.step_changed.connect(self.go_to_step)
        self._control_panel.speed_changed.connect(self.set_playback_speed)
        self._control_panel.search_submitted.connect(self.handle_search)
        self._control_panel.path_to_sink_requested.connect(self.handle_path_to_sink)
        self._control_panel.clear_highlights_requested.connect(
            self.clear_selection_and_path
        )
        self._control_panel.compare_scenarios_requested.connect(self.open_comparison_window)
        self._control_panel.theme_toggle_requested.connect(self.toggle_theme)

        self._network_canvas.pipe_selected.connect(self.handle_pipe_selected)
        self._network_canvas.node_selected.connect(self.handle_node_selected)
        self._inspector_panel.critical_pipe_clicked.connect(self.handle_pipe_selected)

    def _prompt_load_dataset(self) -> None:
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo Excel del dataset",
            "",
            "Archivos Excel (*.xlsx)",
        )
        if filepath:
            self.load_dataset(filepath)

    def load_dataset(self, filepath: str | Path) -> None:
        """Carga el dataset Excel y actualiza grafo, paneles y simulación."""
        try:
            dataset = DatasetLoader(filepath).load()
        except DatasetLoadError as exc:
            QMessageBox.critical(self, "Error al cargar dataset", str(exc))
            self.statusBar().showMessage(f"Error al cargar dataset: {exc}")
            return

        self._stop_playback()
        self._dataset = dataset
        self._graph = DirectedGraph.build_from_dataset(dataset)
        self._traversals = NetworkTraversals(self._graph)
        self._query_service = NetworkQueryService(self._graph)
        self._engine = SimulationEngine(self._graph, dataset)

        self._active_pipe_id = None
        self._active_node_id = None
        self._network_canvas.set_graph(self._graph)
        self._inspector_panel.set_graph(self._graph)
        self._control_panel.set_scenarios(dataset.scenarios)

        self.run_current_scenario()
        self.statusBar().showMessage(
            f"Dataset cargado: {self._graph.node_count()} nodos, "
            f"{self._graph.pipe_count()} tuberías."
        )

    def _stop_playback(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self._control_panel.set_playing_state(False)

    def _on_timer_tick(self) -> None:
        if self.current_result is None:
            self._stop_playback()
            return
        next_step = self._current_step_index + 1
        if next_step >= self.current_result.step_count():
            self._stop_playback()
            self.statusBar().showMessage("Simulación finalizada.")
            return
        self.go_to_step(next_step)

    def run_current_scenario(self) -> None:
        """Ejecuta la simulación para el escenario y configuración actuales."""
        if self._engine is None or self._dataset is None:
            return

        self._stop_playback()
        scenario_id = self._control_panel.get_selected_scenario_id()
        scenario = next(
            (s for s in self._dataset.scenarios if s.scenario_id == scenario_id),
            self._dataset.scenarios[0],
        )
        config = self._control_panel.get_simulation_config()

        self.current_result = self._engine.run(scenario, config)
        self._control_panel.configure_timeline(self.current_result.step_count())
        self.go_to_step(0)
        self.statusBar().showMessage(
            f"Simulación lista: Escenario {scenario.scenario_id} "
            f"({scenario.intensity_mm_h:g} mm/h, {self.current_result.step_count()} pasos)."
        )

    def go_to_step(self, step_index: int) -> None:
        """Muestra el snapshot del paso indicado desde LinkedList."""
        if self.current_result is None or self.current_result.step_count() == 0:
            return

        clamped = max(0, min(step_index, self.current_result.step_count() - 1))
        self._current_step_index = clamped
        snapshot = self.current_result.get_snapshot(clamped)

        self._network_canvas.update_snapshot(snapshot)
        self._inspector_panel.update_snapshot(self.current_result, snapshot)
        self._control_panel.set_current_step(
            step_index=clamped,
            time_minutes=snapshot.time_minutes,
            total_minutes=float(self.current_result.config.duration_minutes),
            active_intensity=snapshot.active_rain_intensity_mm_h,
        )
        self._refresh_active_inspector(snapshot)

    def _refresh_active_inspector(self, snapshot) -> None:
        if self._active_pipe_id is not None:
            pipe = self._graph.get_pipe(self._active_pipe_id)
            if pipe is not None:
                p_state = (
                    snapshot.pipe_states.get(pipe.pipe_id)
                    if snapshot is not None
                    else None
                )
                self._inspector_panel.show_pipe_details(pipe, p_state)
        elif self._active_node_id is not None:
            node = self._graph.get_node(self._active_node_id)
            if node is not None and self._query_service is not None:
                n_state = (
                    snapshot.node_states.get(node.node_id)
                    if snapshot is not None
                    else None
                )
                inc, out = self._query_service.get_connected_pipes(node.node_id)
                self._inspector_panel.show_node_details(node, n_state, inc, out)

    def toggle_playback(self, play: bool) -> None:
        """Inicia, pausa o reanuda el QTimer de reproducción."""
        if self.current_result is None or self.current_result.step_count() == 0:
            return
        if play:
            if self._current_step_index >= self.current_result.step_count() - 1:
                self.go_to_step(0)
            self._timer.start()
            self._control_panel.set_playing_state(True)
        else:
            self._stop_playback()

    def reset_simulation(self) -> None:
        """Detiene la reproducción y regresa al paso 0."""
        self._stop_playback()
        self.go_to_step(0)

    def set_playback_speed(self, multiplier: float) -> None:
        """Ajusta la velocidad del QTimer."""
        if multiplier <= 0:
            return
        self._speed_multiplier = multiplier
        self._timer.setInterval(max(40, int(round(self._BASE_INTERVAL_MS / multiplier))))

    def handle_pipe_selected(self, pipe_id: str) -> None:
        """Selecciona una tubería en el canvas y actualiza el inspector."""
        pipe = self._graph.get_pipe(pipe_id)
        if pipe is None:
            return
        self._active_pipe_id = pipe.pipe_id
        self._active_node_id = None
        self._network_canvas.select_pipe(pipe.pipe_id)

        snapshot = (
            self.current_result.get_snapshot(self._current_step_index)
            if self.current_result is not None
            else None
        )
        p_state = snapshot.pipe_states.get(pipe.pipe_id) if snapshot is not None else None
        self._inspector_panel.show_pipe_details(pipe, p_state)
        self.statusBar().showMessage(
            f"Tubería seleccionada: {pipe.pipe_id} ({pipe.from_node} -> {pipe.to_node})"
        )

    def handle_node_selected(self, node_id: str) -> None:
        """Selecciona un nodo en el canvas y actualiza el inspector."""
        node = self._graph.get_node(node_id)
        if node is None or self._query_service is None:
            return
        self._active_node_id = node.node_id
        self._active_pipe_id = None
        self._network_canvas.select_node(node.node_id)

        snapshot = (
            self.current_result.get_snapshot(self._current_step_index)
            if self.current_result is not None
            else None
        )
        n_state = snapshot.node_states.get(node.node_id) if snapshot is not None else None
        inc, out = self._query_service.get_connected_pipes(node.node_id)
        self._inspector_panel.show_node_details(node, n_state, inc, out)
        self.statusBar().showMessage(f"Nodo seleccionado: {node.node_id} ({node.node_type})")

    def handle_search(self, query_id: str) -> None:
        """Busca una tubería o nodo en O(1) usando NetworkQueryService."""
        if self._query_service is None:
            return
        pipe = self._query_service.find_pipe(query_id)
        if pipe is not None:
            self.handle_pipe_selected(pipe.pipe_id)
            return
        node = self._query_service.find_node(query_id)
        if node is not None:
            self.handle_node_selected(node.node_id)
            return
        self.statusBar().showMessage(f"No se encontró nodo ni tubería con ID '{query_id}'.")

    def handle_path_to_sink(self, start_node_id: str, method: str) -> None:
        """Calcula y resalta una ruta BFS/DFS hacia el sumidero '31'."""
        if self._traversals is None or self._query_service is None:
            return
        node = self._query_service.find_node(start_node_id)
        if node is None:
            self.statusBar().showMessage(f"Nodo origen no encontrado: '{start_node_id}'.")
            return

        path = self._traversals.find_path_to_sink(node.node_id, SINK_NODE_ID, method=method)
        self._network_canvas.highlight_path(path)
        if not path:
            self.statusBar().showMessage(
                f"No existe ruta {method.upper()} desde '{node.node_id}' hasta '{SINK_NODE_ID}'."
            )
            return
        self.statusBar().showMessage(
            f"Ruta {method.upper()} ({len(path) - 1} saltos): {' -> '.join(path)}"
        )

    def clear_selection_and_path(self) -> None:
        """Limpia ruta resaltada y seleccion activa, restaurando colores reales."""
        self._active_pipe_id = None
        self._active_node_id = None
        self._network_canvas.highlight_path([])
        self._network_canvas.select_pipe(None)
        self._network_canvas.select_node(None)
        self._inspector_panel.clear_selection()

        snapshot = (
            self.current_result.get_snapshot(self._current_step_index)
            if self.current_result is not None
            else None
        )
        self._network_canvas.update_snapshot(snapshot)
        self.statusBar().showMessage("Selección y ruta limpiadas.")

    def toggle_theme(self) -> None:
        """Alterna entre Modo Claro y Modo Oscuro sin perder la simulación."""
        next_mode = THEME_DARK if self.current_theme == THEME_LIGHT else THEME_LIGHT
        self.apply_theme(next_mode)

    def apply_theme(self, mode: str) -> None:
        """Aplica paleta, QSS y tema de lienzo/paneles en vivo."""
        self.current_theme = mode
        app = QApplication.instance()
        qss = get_app_stylesheet(mode)
        if app is not None:
            app.setPalette(get_palette(mode))
            app.setStyleSheet(qss)
        self.setStyleSheet(qss)
        self._network_canvas.apply_theme(mode)
        self._inspector_panel.apply_theme(mode)
        self._control_panel.set_theme_mode(mode)

    def open_comparison_window(self) -> None:
        """Ejecuta el comparador de los 5 escenarios y abre ComparisonWindow."""
        if self._engine is None or self._dataset is None:
            QMessageBox.information(
                self,
                "Sin dataset cargado",
                "Carga primero un archivo Excel válido para comparar los escenarios.",
            )
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            config = self._control_panel.get_simulation_config()
            summary = ScenarioComparator(self._engine).compare_all(
                self._dataset.scenarios, config
            )
        finally:
            QApplication.restoreOverrideCursor()

        dialog = ComparisonWindow(
            summary, theme_mode=self.current_theme, parent=self
        )
        dialog.exec()

    def export_current_scenario_csv(self) -> None:
        """Exporta la serie temporal del escenario actualmente simulado a CSV."""
        if self.current_result is None:
            QMessageBox.information(
                self,
                "Sin simulación",
                "Ejecuta primero un escenario para exportar su serie temporal.",
            )
            return

        default_name = (
            f"reports/serie_escenario_{self.current_result.scenario.scenario_id}.csv"
        )
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Serie Temporal Actual",
            default_name,
            "CSV (*.csv)",
        )
        if not filepath:
            return
        try:
            saved = ReportGenerator().export_single_scenario_csv(
                self.current_result, filepath
            )
        except OSError as exc:
            QMessageBox.critical(
                self, "Error al exportar", f"No se pudo guardar el CSV:\n{exc}"
            )
            return
        QMessageBox.information(
            self, "Serie Exportada", f"Serie temporal guardada en:\n{saved}"
        )
