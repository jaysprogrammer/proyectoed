"""Script temporal de verificación rápida para la Sección 4."""

from __future__ import annotations

from pathlib import Path

from src.data.loader import DatasetLoader
from src.simulation import HydraulicCalculator, SimulationConfig, SimulationEngine
from src.structures import DirectedGraph


def main() -> None:
    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    dataset = DatasetLoader(dataset_path).load()
    graph = DirectedGraph.build_from_dataset(dataset)
    engine = SimulationEngine(graph, dataset)
    config = SimulationConfig(duration_minutes=60, time_step_minutes=1)

    # 1. Fórmula racional exacta
    q_rat = HydraulicCalculator.compute_rational_runoff(0.75, 10.0, 388.0)
    assert abs(q_rat - 8.0898) <= 1e-9, f"Q racional inesperado: {q_rat}"

    # 2. Tiempos de tránsito y velocidades de referencia
    for pipe in graph.get_all_pipes():
        vel = HydraulicCalculator.compute_reference_velocity(pipe)
        steps = HydraulicCalculator.compute_transit_steps(pipe, 1)
        assert vel > 0.0
        assert steps >= 1

    # Ejecutar los 5 escenarios
    results = [engine.run(scenario, config) for scenario in dataset.scenarios]

    # 3. Escenario 1 (0 mm/h)
    res1 = results[0]
    assert res1.step_count() == 60
    assert res1.peak_utilization_pct == 0.0
    assert res1.total_inflow_volume_m3 == 0.0
    assert res1.max_overloaded_pipes_simultaneous == 0
    assert res1.max_mass_balance_error_m3 <= 1e-6
    last_snap1 = res1.get_snapshot(59)
    assert all(
        ps.color_name == "Verde" and ps.status_label == "Baja utilización"
        for ps in last_snap1.pipe_states.values()
    )

    # 4. Escenario 3 (30 mm/h)
    res3 = results[2]
    assert res3.get_snapshot(0).sink_inflow_m3s == 0.0, (
        "El agua no debe llegar instantáneamente a '31' en t=0"
    )
    assert res3.total_sink_discharge_m3 > 0.0
    assert len(res3.ever_overloaded_pipe_ids) > 0
    assert res3.final_stored_volume_m3 > 0.0
    assert res3.max_mass_balance_error_m3 <= 1e-6
    assert all(s.mass_balance.is_conserved for s in res3.history)

    # Consistencia / reproducibilidad
    res3_repeat = engine.run(dataset.scenarios[2], config)
    assert res3.peak_utilization_pct == res3_repeat.peak_utilization_pct
    assert res3.total_sink_discharge_m3 == res3_repeat.total_sink_discharge_m3
    assert res3.final_stored_volume_m3 == res3_repeat.final_stored_volume_m3

    # 5. Escenario 5 (100 mm/h) vs Escenario 2 (10 mm/h)
    res2 = results[1]
    res5 = results[4]
    assert res5.total_inflow_volume_m3 > res2.total_inflow_volume_m3
    assert res5.final_stored_volume_m3 > res2.final_stored_volume_m3
    assert res5.peak_utilization_pct > res2.peak_utilization_pct
    for res in results:
        assert res.max_mass_balance_error_m3 <= 1e-6

    print("=== Verificación Sección 4: OK ===")
    header = (
        f"{'Esc':<4} {'I(mm/h)':<8} {'Inflow(m3)':>13} {'PTAR 31(m3)':>13} "
        f"{'Almac.(m3)':>13} {'Pico(%)':>10} {'ErrMasa(m3)':>12}"
    )
    print(header)
    print("-" * len(header))
    for res in results:
        print(
            f"{res.scenario.scenario_id:<4} "
            f"{res.scenario.intensity_mm_h:<8.1f} "
            f"{res.total_inflow_volume_m3:>13.2f} "
            f"{res.total_sink_discharge_m3:>13.2f} "
            f"{res.final_stored_volume_m3:>13.2f} "
            f"{res.peak_utilization_pct:>10.2f} "
            f"{res.max_mass_balance_error_m3:>12.2e}"
        )


if __name__ == "__main__":
    main()
