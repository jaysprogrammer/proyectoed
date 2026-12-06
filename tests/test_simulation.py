"""Pruebas unitarias y de integracion del motor de simulacion y conservacion de masa (Seccion 4)."""

from __future__ import annotations

import pytest

from src.models.entities import (
    DrainageBasin,
    NetworkDataset,
    Node,
    Pipe,
    PrecipitationScenario,
)
from src.simulation import HydraulicCalculator, SimulationConfig, SimulationEngine
from src.structures import DirectedGraph


def _build_synthetic_engine(
    nodes: list[Node],
    pipes: list[Pipe],
    basin: DrainageBasin,
) -> SimulationEngine:
    """Construye un motor de simulacion aislado para micro-redes sinteticas."""
    sources = [n.node_id for n in nodes if n.node_type == "source"]
    sinks = [n.node_id for n in nodes if n.node_type == "sink"]
    ds = NetworkDataset(
        nodes=nodes,
        pipes=pipes,
        source_ids=sources,
        sink_ids=sinks,
        basin=basin,
        scenarios=[],
    )
    g = DirectedGraph.build_from_dataset(ds)
    return SimulationEngine(g, ds)


def test_rational_method_exact() -> None:
    """Valida Q = 0.00278 * C * I * A para los 5 escenarios del dataset."""
    expected = [0.0, 8.0898, 24.2694, 48.5388, 80.898]
    for intensity, exp in zip([0.0, 10.0, 30.0, 60.0, 100.0], expected):
        q = HydraulicCalculator.compute_rational_runoff(0.75, intensity, 388.0)
        assert q == pytest.approx(exp, abs=1e-9)


def test_transit_time_and_steps_never_zero(graph: DirectedGraph) -> None:
    """Verifica V_i = Q_max / A_i, t_i = L_i / V_i y pasos discretos >= 1 en las 59 tuberias."""
    for pipe in graph.get_all_pipes():
        area = HydraulicCalculator.compute_pipe_area_m2(pipe.diameter_m)
        vel = HydraulicCalculator.compute_reference_velocity(pipe)
        assert vel == pytest.approx(pipe.q_max / area)
        t_sec = HydraulicCalculator.compute_transit_time_seconds(pipe, vel)
        assert t_sec == pytest.approx(pipe.length_m / vel)
        assert HydraulicCalculator.compute_transit_steps(pipe, 1) >= 1


def test_utilization_and_weights_sum_to_one(graph: DirectedGraph) -> None:
    """Comprueba calculo de utilizacion y que los pesos de reparto sumen exactamente 1.0."""
    assert HydraulicCalculator.compute_utilization_pct(0.25, 0.5) == pytest.approx(50.0)

    sources = graph.get_source_nodes()
    for mode in ("equal", "proportional_capacity"):
        alloc = HydraulicCalculator.distribute_to_sources(10.0, sources, graph, mode=mode)
        assert sum(alloc.values()) == pytest.approx(10.0, rel=1e-9)

    for node in graph.get_all_nodes():
        if node.node_type != "sink":
            out = graph.get_outgoing_pipes(node.node_id)
            for bmode in ("proportional_qmax", "equal"):
                weights = HydraulicCalculator.compute_bifurcation_weights(out, mode=bmode)
                assert sum(weights.values()) == pytest.approx(1.0, rel=1e-9)


def test_synthetic_series_transit_delay_and_mass_balance() -> None:
    """Topologia S -> M -> T en serie: valida retardo de 4 pasos y balance de masa <= 1e-9."""
    nodes = [Node("S", "source"), Node("M", "manhole"), Node("T", "sink")]
    # Velocidad override 1.0 m/s, longitud 120 m => 2 pasos de transito por tramo.
    pipes = [
        Pipe("P1", "S", "M", 12.0, 0.3, 0.013, 0.01, 1.0, 120.0),
        Pipe("P2", "M", "T", 12.0, 0.3, 0.013, 0.01, 1.0, 120.0),
    ]
    basin = DrainageBasin(runoff_coefficient=1.0, area_ha=10.0)
    eng = _build_synthetic_engine(nodes, pipes, basin)
    sc = PrecipitationScenario(1, 10.0, "10 mm/h", "Test")
    cfg = SimulationConfig(
        duration_minutes=10,
        time_step_minutes=1,
        reference_velocity_override_ms=1.0,
    )
    res = eng.run(sc, cfg)

    # S->M toma 2 pasos y M->T toma 2 pasos => llega a T en paso k=4
    for k in range(4):
        assert res.get_snapshot(k).sink_inflow_m3s == 0.0
    assert res.get_snapshot(4).sink_inflow_m3s > 0.0
    assert res.max_mass_balance_error_m3 <= 1e-9


def test_synthetic_convergence_and_surcharge_storage() -> None:
    """Topologia S1,S2 -> M -> T: valida convergencia con sobrecarga (> 100%) y retencion en M."""
    nodes = [
        Node("S1", "source"),
        Node("S2", "source"),
        Node("M", "manhole"),
        Node("T", "sink"),
    ]
    pipes = [
        Pipe("P1", "S1", "M", 12.0, 0.3, 0.013, 0.01, 2.0, 60.0),
        Pipe("P2", "S2", "M", 12.0, 0.3, 0.013, 0.01, 2.0, 60.0),
        Pipe("P3", "M", "T", 8.0, 0.2, 0.013, 0.01, 0.1, 60.0),
    ]
    basin = DrainageBasin(runoff_coefficient=1.0, area_ha=36.0)
    eng = _build_synthetic_engine(nodes, pipes, basin)
    sc = PrecipitationScenario(1, 10.0, "10 mm/h", "Conv")
    cfg = SimulationConfig(
        duration_minutes=5,
        time_step_minutes=1,
        reference_velocity_override_ms=1.0,
    )
    res = eng.run(sc, cfg)

    snap1 = res.get_snapshot(1)
    p3_state = snap1.pipe_states.get("P3")
    m_state = snap1.node_states.get("M")
    assert p3_state is not None and m_state is not None
    assert p3_state.utilization_pct > 100.0
    assert p3_state.is_overloaded is True
    assert p3_state.color_hex == "#8B0000"
    assert m_state.stored_volume_m3 > 0.0
    assert res.max_mass_balance_error_m3 <= 1e-9


def test_synthetic_bifurcation_proportional_and_equal() -> None:
    """Topologia S -> M -> (T1, T2): valida reparto proportional_qmax (75/25) y equal (50/50)."""
    nodes = [
        Node("S", "source"),
        Node("M", "manhole"),
        Node("T1", "sink"),
        Node("T2", "sink"),
    ]
    pipes = [
        Pipe("P1", "S", "M", 12.0, 0.3, 0.013, 0.01, 5.0, 60.0),
        Pipe("P2", "M", "T1", 12.0, 0.3, 0.013, 0.01, 0.3, 60.0),
        Pipe("P3", "M", "T2", 8.0, 0.2, 0.013, 0.01, 0.1, 60.0),
    ]
    basin = DrainageBasin(runoff_coefficient=1.0, area_ha=5.0)
    eng = _build_synthetic_engine(nodes, pipes, basin)
    sc = PrecipitationScenario(1, 10.0, "10 mm/h", "Bif")

    res_prop = eng.run(
        sc,
        SimulationConfig(
            duration_minutes=4,
            time_step_minutes=1,
            bifurcation_mode="proportional_qmax",
            reference_velocity_override_ms=1.0,
        ),
    )
    snap1_p = res_prop.get_snapshot(1)
    q_p2 = snap1_p.pipe_states.get("P2").q_demanded_m3s  # type: ignore[union-attr]
    q_p3 = snap1_p.pipe_states.get("P3").q_demanded_m3s  # type: ignore[union-attr]
    assert q_p2 / (q_p2 + q_p3) == pytest.approx(0.75, rel=1e-9)
    assert res_prop.max_mass_balance_error_m3 <= 1e-9

    res_eq = eng.run(
        sc,
        SimulationConfig(
            duration_minutes=4,
            time_step_minutes=1,
            bifurcation_mode="equal",
            reference_velocity_override_ms=1.0,
        ),
    )
    snap1_e = res_eq.get_snapshot(1)
    q_p2_e = snap1_e.pipe_states.get("P2").q_demanded_m3s  # type: ignore[union-attr]
    q_p3_e = snap1_e.pipe_states.get("P3").q_demanded_m3s  # type: ignore[union-attr]
    assert q_p2_e == pytest.approx(q_p3_e, rel=1e-9)
    assert res_eq.max_mass_balance_error_m3 <= 1e-9


def test_synthetic_recession_drains_stored_water() -> None:
    """Valida que al cesar la lluvia el pozo M drena volumen almacenado conservando masa."""
    nodes = [Node("S", "source"), Node("M", "manhole"), Node("T", "sink")]
    pipes = [
        Pipe("P1", "S", "M", 12.0, 0.3, 0.013, 0.01, 5.0, 60.0),
        Pipe("P2", "M", "T", 8.0, 0.2, 0.013, 0.01, 0.2, 60.0),
    ]
    basin = DrainageBasin(runoff_coefficient=1.0, area_ha=20.0)
    eng = _build_synthetic_engine(nodes, pipes, basin)
    sc = PrecipitationScenario(1, 30.0, "30 mm/h", "Recession")
    cfg = SimulationConfig(
        duration_minutes=20,
        time_step_minutes=1,
        rain_duration_minutes=3,
        reference_velocity_override_ms=1.0,
    )
    res = eng.run(sc, cfg)

    stored_at_rain_end = res.get_snapshot(3).total_stored_volume_m3
    stored_at_end = res.get_snapshot(19).total_stored_volume_m3
    assert stored_at_rain_end > 0.0
    assert stored_at_end < stored_at_rain_end
    assert res.total_sink_discharge_m3 > 0.0
    assert all(s.mass_balance.is_conserved for s in res.history)


def test_dry_weather_scenario_zero_flow(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Valida escenario seco (0 mm/h): caudal nulo, 0 sobrecargas y 59 tuberias en Verde."""
    res = engine.run(dataset.scenarios[0], SimulationConfig(duration_minutes=60, time_step_minutes=1))
    assert res.total_inflow_volume_m3 == 0.0
    assert res.max_overloaded_pipes_simultaneous == 0
    assert res.max_mass_balance_error_m3 <= 1e-6
    for ps in res.get_snapshot(59).pipe_states.values():
        assert ps.color_name == "Verde"
        assert ps.utilization_pct == 0.0


def test_all_five_scenarios_mass_conservation_every_step(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Verifica conservacion de masa (error <= 1e-6) en los 60 pasos de los 5 escenarios."""
    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    for sc in dataset.scenarios:
        res = engine.run(sc, cfg)
        assert res.step_count() == 60
        for snap in res.history:
            assert snap.mass_balance.is_conserved is True
            assert snap.mass_balance.balance_error_m3 <= 1e-6


def test_no_instant_arrival_and_ptar_discharge_occurs(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Confirma que en t=0 no llega caudal a 31 y que hay descarga acumulada al final."""
    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    for sc in dataset.scenarios[1:]:
        res = engine.run(sc, cfg)
        assert res.get_snapshot(0).sink_inflow_m3s == 0.0
        assert res.total_sink_discharge_m3 > 0.0


def test_reproducibility_consistency(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Valida determinismo exacto al ejecutar el Escenario 3 (30 mm/h) dos veces."""
    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    sc3 = dataset.scenarios[2]
    r1 = engine.run(sc3, cfg)
    r2 = engine.run(sc3, cfg)
    assert r1.peak_utilization_pct == r2.peak_utilization_pct
    assert r1.total_sink_discharge_m3 == r2.total_sink_discharge_m3
    assert r1.final_stored_volume_m3 == r2.final_stored_volume_m3
    for s1, s2 in zip(r1.history, r2.history):
        assert s1.sink_inflow_m3s == s2.sink_inflow_m3s
        assert s1.total_stored_volume_m3 == s2.total_stored_volume_m3


def test_monotonic_severity_across_scenarios(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Verifica crecimiento monotonico de entrada y almacenamiento al subir la intensidad."""
    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    results = [engine.run(sc, cfg) for sc in dataset.scenarios]
    for a, b in zip(results, results[1:]):
        assert b.total_inflow_volume_m3 > a.total_inflow_volume_m3
        assert b.final_stored_volume_m3 > a.final_stored_volume_m3


@pytest.mark.parametrize(
    "bad_cfg",
    [
        SimulationConfig(duration_minutes=0),
        SimulationConfig(time_step_minutes=0),
        SimulationConfig(rain_duration_minutes=-1),
        SimulationConfig(source_distribution_mode="invalido"),
        SimulationConfig(bifurcation_mode="invalido"),
    ],
)
def test_invalid_simulation_config_raises(
    engine: SimulationEngine,
    dataset: NetworkDataset,
    bad_cfg: SimulationConfig,
) -> None:
    """Confirma que configuraciones invalidas (duracion, dt o modos) lanzan ValueError."""
    with pytest.raises(ValueError):
        engine.run(dataset.scenarios[0], bad_cfg)
