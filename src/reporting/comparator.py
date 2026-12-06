"""Comparador automático de los 5 escenarios de precipitación."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.models.entities import PrecipitationScenario
from src.simulation.engine import SimulationEngine
from src.simulation.models import SimulationConfig, SimulationResult
from src.structures import HashTable, PriorityQueue


@dataclass
class ScenarioComparisonRow:
    """Métricas resumidas de un escenario de lluvia para comparación."""

    scenario_id: int
    condition: str
    intensity_mm_h: float
    total_inflow_volume_m3: float
    total_sink_discharge_m3: float
    peak_sink_inflow_m3s: float
    final_stored_volume_m3: float
    final_in_transit_volume_m3: float
    peak_utilization_pct: float
    peak_utilization_pipe_id: Optional[str]
    max_overloaded_simultaneous: int
    total_ever_overloaded_pipes: int
    first_overload_time_min: Optional[float]
    first_sink_arrival_time_min: Optional[float]
    max_mass_balance_error_m3: float
    is_mass_conserved: bool


@dataclass
class ScenarioComparisonSummary:
    """Resumen comparativo completo de todos los escenarios simulados."""

    config: SimulationConfig
    rows: list[ScenarioComparisonRow]
    results_by_scenario: HashTable[int, SimulationResult]
    most_demanding_scenario_id: int
    most_critical_pipes_overall: list[tuple[str, float, int]]
    assumptions: dict[str, str]


class ScenarioComparator:
    """Ejecuta y compara múltiples escenarios de precipitación usando estructuras propias."""

    def __init__(self, engine: SimulationEngine) -> None:
        self.engine = engine

    def compare_all(
        self,
        scenarios: list[PrecipitationScenario],
        config: Optional[SimulationConfig] = None,
        top_critical_n: int = 10,
    ) -> ScenarioComparisonSummary:
        """Simula todos los escenarios y construye la comparativa global."""
        if not scenarios:
            raise ValueError("La lista de escenarios no puede estar vacía.")

        cfg = config if config is not None else SimulationConfig()
        results_by_scenario: HashTable[int, SimulationResult] = HashTable()
        rows: list[ScenarioComparisonRow] = []

        max_util_by_pipe: HashTable[str, float] = HashTable()
        overloaded_count_by_pipe: HashTable[str, int] = HashTable()

        ordered_scenarios = sorted(scenarios, key=lambda s: s.scenario_id)

        for scenario in ordered_scenarios:
            result = self.engine.run(scenario, cfg)
            results_by_scenario.put(scenario.scenario_id, result)

            first_overload_min: Optional[float] = None
            first_sink_arrival_min: Optional[float] = None

            for snap in result.history:
                if first_overload_min is None and snap.overloaded_count > 0:
                    first_overload_min = snap.time_minutes
                if first_sink_arrival_min is None and snap.sink_inflow_m3s > 0.0:
                    first_sink_arrival_min = snap.time_minutes

                for pipe_id in snap.pipe_states.keys():
                    p_state = snap.pipe_states.get(pipe_id)
                    if p_state is None:
                        continue
                    prev_max = max_util_by_pipe.get(pipe_id, 0.0) or 0.0
                    if p_state.utilization_pct >= prev_max:
                        max_util_by_pipe.put(pipe_id, p_state.utilization_pct)

            for pipe_id in result.ever_overloaded_pipe_ids:
                prev_cnt = overloaded_count_by_pipe.get(pipe_id, 0) or 0
                overloaded_count_by_pipe.put(pipe_id, prev_cnt + 1)

            rows.append(
                ScenarioComparisonRow(
                    scenario_id=scenario.scenario_id,
                    condition=scenario.condition,
                    intensity_mm_h=scenario.intensity_mm_h,
                    total_inflow_volume_m3=result.total_inflow_volume_m3,
                    total_sink_discharge_m3=result.total_sink_discharge_m3,
                    peak_sink_inflow_m3s=result.peak_sink_inflow_m3s,
                    final_stored_volume_m3=result.final_stored_volume_m3,
                    final_in_transit_volume_m3=result.final_in_transit_volume_m3,
                    peak_utilization_pct=result.peak_utilization_pct,
                    peak_utilization_pipe_id=result.peak_utilization_pipe_id,
                    max_overloaded_simultaneous=result.max_overloaded_pipes_simultaneous,
                    total_ever_overloaded_pipes=len(result.ever_overloaded_pipe_ids),
                    first_overload_time_min=first_overload_min,
                    first_sink_arrival_time_min=first_sink_arrival_min,
                    max_mass_balance_error_m3=result.max_mass_balance_error_m3,
                    is_mass_conserved=result.max_mass_balance_error_m3 <= 1e-6,
                )
            )

        # Ranking global de tuberías críticas usando PriorityQueue Max-Heap propia
        pq: PriorityQueue[tuple[str, float, int]] = PriorityQueue(is_max_heap=True)
        for pipe_id in max_util_by_pipe.keys():
            max_pct = max_util_by_pipe.get(pipe_id, 0.0) or 0.0
            ov_count = overloaded_count_by_pipe.get(pipe_id, 0) or 0
            pq.push(max_pct, (pipe_id, max_pct, ov_count))

        most_critical_pipes_overall: list[tuple[str, float, int]] = []
        limit = max(0, top_critical_n)
        while not pq.is_empty() and len(most_critical_pipes_overall) < limit:
            _, item = pq.pop()
            most_critical_pipes_overall.append(item)

        # Selecciona el escenario de mayor exigencia por pico de uso, almacenamiento y entrada.
        most_demanding_row = max(
            rows,
            key=lambda r: (
                r.peak_utilization_pct,
                r.final_stored_volume_m3,
                r.total_inflow_volume_m3,
            ),
        )

        return ScenarioComparisonSummary(
            config=cfg,
            rows=rows,
            results_by_scenario=results_by_scenario,
            most_demanding_scenario_id=most_demanding_row.scenario_id,
            most_critical_pipes_overall=most_critical_pipes_overall,
            assumptions=self.engine.get_model_assumptions(cfg),
        )
