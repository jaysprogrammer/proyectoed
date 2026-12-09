"""Panel izquierdo de control de escenarios, parámetros temporales y búsqueda."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.gui.theme import THEME_DARK, THEME_LIGHT
from src.models.entities import PrecipitationScenario
from src.simulation.models import SimulationConfig


class ControlPanel(QWidget):
    """Panel de control para configurar y reproducir la simulación temporal."""

    scenario_changed = Signal(int)
    run_requested = Signal()
    play_pause_toggled = Signal(bool)
    reset_requested = Signal()
    step_changed = Signal(int)
    speed_changed = Signal(float)
    search_submitted = Signal(str)
    path_to_sink_requested = Signal(str, str)
    clear_highlights_requested = Signal()
    compare_scenarios_requested = Signal()
    theme_toggle_requested = Signal()

    def __init__(
        self,
        scenarios: list[PrecipitationScenario],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._is_playing = False
        self._has_started = False
        self._total_steps = 0

        self.setMinimumWidth(315)
        self.setMaximumWidth(370)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # Botón superior de cambio de tema (Modo Claro / Oscuro)
        self._theme_btn = QPushButton("Modo Oscuro")
        self._theme_btn.setProperty("secondary", True)
        self._theme_btn.clicked.connect(self.theme_toggle_requested.emit)
        root.addWidget(self._theme_btn)

        # 1. Escenario y parámetros
        cfg_group = QGroupBox("Escenario y Parámetros")
        form = QFormLayout(cfg_group)
        form.setSpacing(6)

        self._scenario_combo = QComboBox()
        self._scenario_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self._scenario_combo.setMinimumContentsLength(22)
        self._scenario_combo.currentIndexChanged.connect(self._on_scenario_index_changed)
        form.addRow("Escenario:", self._scenario_combo)

        self._duration_spin = QSpinBox()
        self._duration_spin.setRange(5, 240)
        self._duration_spin.setValue(60)
        self._duration_spin.setSuffix(" min")
        self._duration_spin.valueChanged.connect(lambda _: self.run_requested.emit())
        form.addRow("Duración total:", self._duration_spin)

        self._dt_spin = QSpinBox()
        self._dt_spin.setRange(1, 10)
        self._dt_spin.setValue(1)
        self._dt_spin.setSuffix(" min")
        self._dt_spin.valueChanged.connect(lambda _: self.run_requested.emit())
        form.addRow("Intervalo Δt:", self._dt_spin)

        self._rain_dur_spin = QSpinBox()
        self._rain_dur_spin.setRange(0, 240)
        self._rain_dur_spin.setValue(0)
        self._rain_dur_spin.setSpecialValueText("Toda la sim.")
        self._rain_dur_spin.setSuffix(" min")
        self._rain_dur_spin.valueChanged.connect(lambda _: self.run_requested.emit())
        form.addRow("Duración lluvia:", self._rain_dur_spin)

        self._bifurcation_combo = QComboBox()
        self._bifurcation_combo.addItem("Proporcional a Qmax", "proportional_qmax")
        self._bifurcation_combo.addItem("Equitativa", "equal")
        self._bifurcation_combo.currentIndexChanged.connect(lambda _: self.run_requested.emit())
        form.addRow("Bifurcación:", self._bifurcation_combo)

        self._sim_btn = QPushButton("Simular")
        self._sim_btn.clicked.connect(self.run_requested.emit)
        form.addRow(self._sim_btn)
        root.addWidget(cfg_group)

        # 2. Reproducción temporal
        play_group = QGroupBox("Control Temporal")
        play_layout = QVBoxLayout(play_group)
        play_layout.setSpacing(6)

        btn_row = QHBoxLayout()
        self._play_btn = QPushButton("Iniciar")
        self._play_btn.clicked.connect(self._on_play_clicked)
        self._reset_btn = QPushButton("Reiniciar")
        self._reset_btn.setProperty("secondary", True)
        self._reset_btn.clicked.connect(self.reset_requested.emit)
        btn_row.addWidget(self._play_btn)
        btn_row.addWidget(self._reset_btn)
        play_layout.addLayout(btn_row)

        speed_row = QHBoxLayout()
        speed_row.addWidget(QLabel("Velocidad:"))
        self._speed_combo = QComboBox()
        for label, mult in [("0.5x", 0.5), ("1x", 1.0), ("2x", 2.0), ("4x", 4.0)]:
            self._speed_combo.addItem(label, mult)
        self._speed_combo.setCurrentIndex(1)
        self._speed_combo.currentIndexChanged.connect(self._on_speed_changed)
        speed_row.addWidget(self._speed_combo)
        play_layout.addLayout(speed_row)

        self._time_label = QLabel("Tiempo: 0.0 / 60.0 min | Paso 0/0 | Lluvia: 0.0 mm/h")
        self._time_label.setWordWrap(True)
        self._time_label.setStyleSheet("font-size: 11px; font-weight: 600;")
        play_layout.addWidget(self._time_label)

        slider_row = QHBoxLayout()
        self._prev_btn = QPushButton("◀")
        self._prev_btn.setFixedWidth(32)
        self._prev_btn.setProperty("secondary", True)
        self._prev_btn.clicked.connect(self._on_prev_step)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 0)
        self._slider.valueChanged.connect(self.step_changed.emit)

        self._next_btn = QPushButton("▶")
        self._next_btn.setFixedWidth(32)
        self._next_btn.setProperty("secondary", True)
        self._next_btn.clicked.connect(self._on_next_step)

        slider_row.addWidget(self._prev_btn)
        slider_row.addWidget(self._slider, stretch=1)
        slider_row.addWidget(self._next_btn)
        play_layout.addLayout(slider_row)
        root.addWidget(play_group)

        # 3. Búsqueda y rutas hacia sumidero 31
        search_group = QGroupBox("Consulta y Rutas hacia '31'")
        search_layout = QVBoxLayout(search_group)
        search_layout.setSpacing(6)

        input_row = QHBoxLayout()
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("ID nodo o tubería (ej. P30, 9)")
        self._search_input.returnPressed.connect(self._on_search)
        self._search_btn = QPushButton("Buscar")
        self._search_btn.clicked.connect(self._on_search)
        input_row.addWidget(self._search_input, stretch=1)
        input_row.addWidget(self._search_btn)
        search_layout.addLayout(input_row)

        path_row = QHBoxLayout()
        self._bfs_btn = QPushButton("Ruta BFS → 31")
        self._bfs_btn.setProperty("secondary", True)
        self._bfs_btn.clicked.connect(lambda: self._on_path_requested("bfs"))
        self._dfs_btn = QPushButton("Ruta DFS → 31")
        self._dfs_btn.setProperty("secondary", True)
        self._dfs_btn.clicked.connect(lambda: self._on_path_requested("dfs"))
        path_row.addWidget(self._bfs_btn)
        path_row.addWidget(self._dfs_btn)
        search_layout.addLayout(path_row)

        self._clear_highlights_btn = QPushButton("Limpiar selección y ruta")
        self._clear_highlights_btn.setProperty("secondary", True)
        self._clear_highlights_btn.clicked.connect(self.clear_highlights_requested.emit)
        search_layout.addWidget(self._clear_highlights_btn)
        root.addWidget(search_group)

        # 4. Comparador de escenarios (hook Sección 6)
        self._compare_btn = QPushButton("Comparar 5 Escenarios")
        self._compare_btn.clicked.connect(self.compare_scenarios_requested.emit)
        root.addWidget(self._compare_btn)

        root.addStretch()
        self.set_scenarios(scenarios)

    def _on_scenario_index_changed(self, idx: int) -> None:
        if idx < 0:
            return
        sid = self._scenario_combo.itemData(idx)
        if sid is not None:
            self.scenario_changed.emit(int(sid))

    def _on_play_clicked(self) -> None:
        self.play_pause_toggled.emit(not self._is_playing)

    def _on_speed_changed(self) -> None:
        mult = self._speed_combo.currentData()
        if mult is not None:
            self.speed_changed.emit(float(mult))

    def _on_prev_step(self) -> None:
        val = self._slider.value()
        if val > self._slider.minimum():
            self._slider.setValue(val - 1)

    def _on_next_step(self) -> None:
        val = self._slider.value()
        if val < self._slider.maximum():
            self._slider.setValue(val + 1)

    def _on_search(self) -> None:
        query = self._search_input.text().strip()
        if query:
            self.search_submitted.emit(query)

    def _on_path_requested(self, method: str) -> None:
        node_id = self._search_input.text().strip() or "1"
        self.path_to_sink_requested.emit(node_id, method)

    def set_scenarios(self, scenarios: list[PrecipitationScenario]) -> None:
        """Puebla el selector con los escenarios del dataset."""
        self._scenario_combo.blockSignals(True)
        self._scenario_combo.clear()
        for sc in scenarios:
            label = f"Esc. {sc.scenario_id}: {sc.intensity_mm_h:g} mm/h ({sc.condition})"
            self._scenario_combo.addItem(label, sc.scenario_id)
        self._scenario_combo.blockSignals(False)

    def get_selected_scenario_id(self) -> int:
        """Retorna el ID del escenario seleccionado."""
        data = self._scenario_combo.currentData()
        return int(data) if data is not None else 1

    def select_scenario_by_id(self, scenario_id: int) -> None:
        """Selecciona un escenario programáticamente sin disparar doble evento."""
        for i in range(self._scenario_combo.count()):
            if self._scenario_combo.itemData(i) == scenario_id:
                self._scenario_combo.setCurrentIndex(i)
                return

    def get_simulation_config(self) -> SimulationConfig:
        """Construye un SimulationConfig con los valores actuales del panel."""
        rain_val = self._rain_dur_spin.value()
        return SimulationConfig(
            duration_minutes=self._duration_spin.value(),
            time_step_minutes=self._dt_spin.value(),
            rain_duration_minutes=None if rain_val == 0 else rain_val,
            bifurcation_mode=str(self._bifurcation_combo.currentData()),
        )

    def configure_timeline(self, total_steps: int) -> None:
        """Configura el rango de la línea de tiempo según la cantidad de pasos."""
        self._total_steps = max(0, total_steps)
        self._has_started = False
        self._slider.blockSignals(True)
        self._slider.setRange(0, max(0, self._total_steps - 1))
        self._slider.setValue(0)
        self._slider.blockSignals(False)

    def set_current_step(
        self,
        step_index: int,
        time_minutes: float,
        total_minutes: float,
        active_intensity: float,
    ) -> None:
        """Actualiza el slider y el texto de tiempo sin provocar bucles."""
        # Bloquear senales evita disparar step_changed al mover el slider por codigo.
        self._slider.blockSignals(True)
        self._slider.setValue(step_index)
        self._slider.blockSignals(False)

        if step_index > 0:
            self._has_started = True
        max_idx = max(0, self._total_steps - 1)
        self._time_label.setText(
            f"Tiempo: {time_minutes:.1f} / {total_minutes:.1f} min | "
            f"Paso {step_index}/{max_idx} | Lluvia: {active_intensity:.1f} mm/h"
        )

    def set_playing_state(self, is_playing: bool) -> None:
        """Actualiza la etiqueta del botón Iniciar/Pausar/Reanudar."""
        self._is_playing = is_playing
        if is_playing:
            self._has_started = True
            self._play_btn.setText("Pausar")
        else:
            self._play_btn.setText("Reanudar" if self._has_started else "Iniciar")

    def set_theme_mode(self, mode: str) -> None:
        """Actualiza el texto del botón de cambio de tema."""
        if mode == THEME_DARK:
            self._theme_btn.setText("Modo Claro")
        else:
            self._theme_btn.setText("Modo Oscuro")
