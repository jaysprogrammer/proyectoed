"""Pruebas unitarias de algoritmos propios (BFS, DFS, DAG, consultas O(1) y escala de colores)."""

from __future__ import annotations

import pytest

from src.algorithms import (
    NetworkQueryService,
    NetworkTraversals,
    classify_utilization,
)
from src.structures import DirectedGraph, HashTable


def test_network_is_dag(traversals: NetworkTraversals) -> None:
    """Verifica con Kahn que la red por gravedad hacia 31 no tiene ciclos (DAG)."""
    assert traversals.has_cycle() is False


def test_all_sources_reach_ptar_31(traversals: NetworkTraversals) -> None:
    """Confirma que las 8 alcantarillas fuente alcanzan el sumidero 31."""
    assert traversals.all_sources_reach_sink("31") is True


def test_bfs_and_dfs_valid_paths_for_all_sources(
    graph: DirectedGraph, traversals: NetworkTraversals
) -> None:
    """Valida rutas dirigidas BFS y DFS desde cada fuente hasta 31."""
    for src in graph.get_source_nodes():
        for method in ("bfs", "dfs"):
            path = traversals.find_path_to_sink(src.node_id, "31", method=method)
            assert path and path[0] == src.node_id and path[-1] == "31"
            for u, v in zip(path, path[1:]):
                assert v in graph.get_neighbors(u)

    assert traversals.find_path_to_sink("1", "31", method="bfs") == ["1", "C", "31"]


def test_unreachable_path_returns_empty(traversals: NetworkTraversals) -> None:
    """Verifica que consultar camino inverso desde el sumidero 31 retorna lista vacia."""
    assert traversals.find_path_to_sink("31", "1", method="bfs") == []
    assert traversals.find_path_to_sink("31", "1", method="dfs") == []


def test_multi_source_levels(
    graph: DirectedGraph, traversals: NetworkTraversals
) -> None:
    """Valida que el BFS multi-fuente asigne nivel 0 a las fuentes y nivel > 0 a 31."""
    levels = traversals.compute_levels_from_sources()
    for src in graph.get_source_nodes():
        assert levels.get(src.node_id) == 0
    sink_level = levels.get("31")
    assert sink_level is not None and sink_level > 0


def test_query_service_id_lookup_and_connected_pipes(
    query_service: NetworkQueryService,
) -> None:
    """Verifica consultas normalizadas O(1) de nodos, tuberias y conexiones de 31."""
    node_31 = query_service.find_node(" 31 ")
    assert node_31 is not None and node_31.node_id == "31"

    pipe_p30 = query_service.find_pipe("p30")
    assert pipe_p30 is not None and pipe_p30.pipe_id == "P30"

    assert len(query_service.get_nodes_by_type("source")) == 8
    assert len(query_service.get_nodes_by_type("sink")) == 1
    assert len(query_service.get_nodes_by_type("manhole")) == 37

    inc, out = query_service.get_connected_pipes("31")
    assert {p.pipe_id for p in inc} == {"P3", "P30"}
    assert out == []


@pytest.mark.parametrize(
    ("pct", "expected_hex", "expected_label"),
    [
        (0.0, "#2ECC71", "Baja utilización"),
        (25.0, "#2ECC71", "Baja utilización"),
        (25.001, "#F1C40F", "Utilización moderada"),
        (50.0, "#F1C40F", "Utilización moderada"),
        (50.001, "#E67E22", "Utilización alta"),
        (75.0, "#E67E22", "Utilización alta"),
        (75.001, "#E74C3C", "Cercana a la capacidad máxima"),
        (100.0, "#E74C3C", "Cercana a la capacidad máxima"),
        (100.001, "#8B0000", "Capacidad excedida"),
    ],
)
def test_color_scale_exact_boundaries(
    pct: float, expected_hex: str, expected_label: str
) -> None:
    """Valida las fronteras exactas de los 5 niveles de color (0, 25, 50, 75, 100, >100)."""
    cat = classify_utilization(pct)
    assert cat["hex"] == expected_hex
    assert cat["label"] == expected_label


def test_classify_utilization_negative_raises() -> None:
    """Confirma que un porcentaje negativo lanza ValueError."""
    with pytest.raises(ValueError):
        classify_utilization(-0.1)


def test_critical_pipes_ranking_and_overloaded_filter(
    query_service: NetworkQueryService,
) -> None:
    """Valida ranking descendente en PriorityQueue, umbral estricto > 100% y conteo por color."""
    flows: HashTable[str, float] = HashTable()
    p1 = query_service.find_pipe("P1")
    p2 = query_service.find_pipe("P2")
    p3 = query_service.find_pipe("P3")
    p30 = query_service.find_pipe("P30")
    assert p1 and p2 and p3 and p30

    flows.put("P1", p1.q_max * 0.50)   # 50% (Amarillo)
    flows.put("P2", p2.q_max * 1.00)   # 100.0% (Rojo, NO sobrecargada)
    flows.put("P3", p3.q_max * 1.001)  # 100.1% (Rojo oscuro, sobrecargada)
    flows.put("P30", p30.q_max * 1.50) # 150.0% (Rojo oscuro, sobrecargada)

    top3 = query_service.classify_critical_pipes(flows, top_n=3)
    assert len(top3) == 3
    assert [r.pipe.pipe_id for r in top3] == ["P30", "P3", "P2"]
    assert top3[2].is_overloaded is False

    overloaded = query_service.get_overloaded_pipes(flows)
    assert [r.pipe.pipe_id for r in overloaded] == ["P30", "P3"]
    assert all(r.is_overloaded for r in overloaded)

    counts = query_service.count_by_color_category(flows)
    assert counts.get("Capacidad excedida") == 2
    assert counts.get("Cercana a la capacidad máxima") == 1
    assert counts.get("Utilización moderada") == 1
