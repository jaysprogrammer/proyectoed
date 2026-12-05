"""Modelos de datos y estado temporal para el motor de simulación hidráulica."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.algorithms.queries import CriticalPipeRecord
from src.config.constants import (
    DEFAULT_DRY_WEATHER_FLOW_M3S,
    DEFAULT_DURATION_MINUTES,
    DEFAULT_TIME_STEP_MINUTES,
)
from src.models.entities import PrecipitationScenario
from src.structures import HashTable, LinkedList


@dataclass
class SimulationConfig:
    """Parámetros de configuración de una corrida de simulación."""

    duration_minutes: int = DEFAULT_DURATION_MINUTES
    time_step_minutes: int = DEFAULT_TIME_STEP_MINUTES
    rain_duration_minutes: Optional[int] = None
    source_distribution_mode: str = "equal"
    bifurcation_mode: str = "proportional_qmax"
    reference_velocity_override_ms: Optional[float] = None
    dry_weather_flow_per_source_m3s: float = DEFAULT_DRY_WEATHER_FLOW_M3S


@dataclass
class FlowEvent:
    """Evento cronológico de llegada de un volumen de agua al nodo destino."""

    arrival_step: int
    pipe_id: str
    from_node: str
    target_node: str
    volume_m3: float


@dataclass
class PipeState:
    """Estado hidráulico de una tubería en un instante de simulación."""

    pipe_id: str
    q_demanded_m3s: float
    q_transported_m3s: float
    q_max_m3s: float
    utilization_pct: float
    excess_volume_m3: float
    volume_in_transit_m3: float
    color_name: str
    color_hex: str
    status_label: str
    is_overloaded: bool


@dataclass
class NodeState:
    """Estado de flujo y almacenamiento temporal de un nodo en un instante."""

    node_id: str
    node_type: str
    inflow_m3s: float
    outflow_m3s: float
    stored_volume_m3: float
    cumulative_discharge_m3: float


@dataclass
class MassBalanceCheck:
    """Verificación de conservación de masa en un paso de tiempo."""

    cumulative_inflow_m3: float
    cumulative_sink_discharge_m3: float
    total_stored_volume_m3: float
    total_in_transit_volume_m3: float
    balance_error_m3: float
    is_conserved: bool


@dataclass
class SimulationSnapshot:
    """Fotografía completa del estado de la red en el paso step_index."""

    step_index: int
    time_minutes: float
    active_rain_intensity_mm_h: float
    pipe_states: HashTable[str, PipeState]
    node_states: HashTable[str, NodeState]
    critical_pipes: list[CriticalPipeRecord]
    overloaded_count: int
    sink_inflow_m3s: float
    total_stored_volume_m3: float
    mass_balance: MassBalanceCheck


@dataclass
class SimulationResult:
    """Resultado completo e historial de una simulación de escenario."""

    scenario: PrecipitationScenario
    config: SimulationConfig
    history: LinkedList[SimulationSnapshot]
    peak_utilization_pct: float
    peak_utilization_pipe_id: Optional[str]
    max_overloaded_pipes_simultaneous: int
    ever_overloaded_pipe_ids: list[str]
    peak_sink_inflow_m3s: float
    total_inflow_volume_m3: float
    total_sink_discharge_m3: float
    final_stored_volume_m3: float
    final_in_transit_volume_m3: float
    max_mass_balance_error_m3: float
    assumptions: dict[str, str]

    def get_snapshot(self, step_index: int) -> SimulationSnapshot:
        """Retorna el snapshot del paso indicado usando LinkedList.get_at."""
        return self.history.get_at(step_index)

    def step_count(self) -> int:
        """Retorna la cantidad total de pasos almacenados en el historial."""
        return len(self.history)
