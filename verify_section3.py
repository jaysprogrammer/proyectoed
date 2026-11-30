"""Script temporal de verificación rápida para la Sección 3."""

from __future__ import annotations

from pathlib import Path

from src.algorithms import (
    NetworkQueryService,
    NetworkTraversals,
    classify_utilization,
)
from src.data.loader import DatasetLoader
from src.structures import DirectedGraph, HashTable


def _is_valid_directed_path(
    graph: DirectedGraph, path: list[str], start: str, end: str
) -> bool:
    if not path or path[0] != start or path[-1] != end:
        return False
    for u, v in zip(path, path[1:]):
        if v not in graph.get_neighbors(u):
            return False
    return True


def main() -> None:
    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    dataset = DatasetLoader(dataset_path).load()
    graph = DirectedGraph.build_from_dataset(dataset)

    traversals = NetworkTraversals(graph)
    assert traversals.has_cycle() is False, "La red debe ser un DAG sin ciclos"
    assert traversals.all_sources_reach_sink("31") is True, (
        "Todas las fuentes deben alcanzar el sumidero '31'"
    )

    expected_sources = ["1", "6", "9", "17", "18", "19", "20", "27"]
    sample_bfs_path: list[str] = []
    for src in expected_sources:
        bfs_path = traversals.find_path_to_sink(src, "31", method="bfs")
        dfs_path = traversals.find_path_to_sink(src, "31", method="dfs")
        assert _is_valid_directed_path(graph, bfs_path, src, "31"), (
            f"Ruta BFS inválida desde {src}: {bfs_path}"
        )
        assert _is_valid_directed_path(graph, dfs_path, src, "31"), (
            f"Ruta DFS inválida desde {src}: {dfs_path}"
        )
        if src == "1":
            sample_bfs_path = bfs_path

    assert traversals.find_path_to_sink("31", "1") == [], (
        "No debe existir camino desde el sumidero '31' hacia una fuente"
    )

    query_service = NetworkQueryService(graph)
    node_31 = query_service.find_node(" 31 ")
    pipe_p1 = query_service.find_pipe("p1")
    assert node_31 is not None and node_31.node_id == "31"
    assert pipe_p1 is not None and pipe_p1.pipe_id == "P1"

    assert classify_utilization(0.0)["name"] == "Verde"
    assert classify_utilization(25.0)["name"] == "Verde"
    assert classify_utilization(25.0001)["name"] == "Amarillo"
    assert classify_utilization(50.0)["name"] == "Amarillo"
    assert classify_utilization(50.0001)["name"] == "Naranja"
    assert classify_utilization(75.0)["name"] == "Naranja"
    assert classify_utilization(75.0001)["name"] == "Rojo"
    assert classify_utilization(100.0)["name"] == "Rojo"
    assert classify_utilization(100.0001)["name"] == "Rojo oscuro"
    assert classify_utilization(100.1)["name"] == "Rojo oscuro"

    # Flujos sintéticos cubriendo las 5 categorías y 2 tuberías sobrecargadas (> 100%)
    flows: HashTable[str, float] = HashTable()
    test_pcts = [
        ("P1", 10.0),   # Verde
        ("P2", 40.0),   # Amarillo
        ("P4", 65.0),   # Naranja
        ("P5", 90.0),   # Rojo
        ("P3", 115.0),  # Rojo oscuro (sobrecargada)
        ("P30", 140.0), # Rojo oscuro (sobrecargada)
    ]
    for pid, pct in test_pcts:
        pipe = query_service.find_pipe(pid)
        assert pipe is not None
        flows.put(pid, pipe.q_max * (pct / 100.0))

    top5 = query_service.classify_critical_pipes(flows, top_n=5)
    assert len(top5) == 5
    for a, b in zip(top5, top5[1:]):
        assert a.utilization_pct >= b.utilization_pct

    overloaded = query_service.get_overloaded_pipes(flows)
    assert len(overloaded) == 2
    assert [r.pipe.pipe_id for r in overloaded] == ["P30", "P3"]
    assert all(r.is_overloaded for r in overloaded)

    counts = query_service.count_by_color_category(flows)
    assert counts.get("Capacidad excedida") == 2

    print("=== Verificación Sección 3: OK ===")
    print(f"¿Tiene ciclos?: {traversals.has_cycle()}")
    print(f"¿Todas las fuentes llegan a '31'?: {traversals.all_sources_reach_sink('31')}")
    print(f"Ejemplo ruta BFS (1 -> 31): {' -> '.join(sample_bfs_path)}")
    print("Top 5 tuberías críticas (prueba sintética):")
    for idx, rec in enumerate(top5, start=1):
        print(
            f"  {idx}. {rec.pipe.pipe_id} ({rec.pipe.from_node}->{rec.pipe.to_node}): "
            f"{rec.utilization_pct:.1f}% [{rec.color_name} - {rec.status_label}]"
        )


if __name__ == "__main__":
    main()
