"""Script temporal de verificación rápida para la Sección 1."""

from __future__ import annotations

from pathlib import Path

from src.config.constants import NODE_COORDS
from src.data.loader import DatasetLoader


def main() -> None:
    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    loader = DatasetLoader(dataset_path)
    dataset = loader.load()

    expected_sources = {"1", "6", "9", "17", "18", "19", "20", "27"}
    assert len(dataset.source_ids) == 8, f"Se esperaban 8 fuentes, hay {len(dataset.source_ids)}"
    assert set(dataset.source_ids) == expected_sources, (
        f"Fuentes inesperadas: {dataset.source_ids}"
    )

    assert dataset.sink_ids == ["31"], f"Sumideros inesperados: {dataset.sink_ids}"

    assert len(dataset.pipes) == 59, f"Se esperaban 59 tuberías, hay {len(dataset.pipes)}"
    pipe_ids = [p.pipe_id for p in dataset.pipes]
    assert len(set(pipe_ids)) == 59, "Existen IDs de tubería duplicados"
    assert set(pipe_ids) == {f"P{i}" for i in range(1, 60)}, (
        "Los IDs de tubería no corresponden exactamente a P1..P59"
    )

    assert len(dataset.nodes) == 46, f"Se esperaban 46 nodos, hay {len(dataset.nodes)}"
    valid_types = {"source", "sink", "manhole"}
    for node in dataset.nodes:
        assert node.node_type in valid_types, f"Tipo inválido en {node.node_id}: {node.node_type}"
        assert node.node_id in NODE_COORDS, f"Nodo {node.node_id} sin coordenadas en NODE_COORDS"

    assert dataset.basin.runoff_coefficient == 0.75, (
        f"C inesperado: {dataset.basin.runoff_coefficient}"
    )
    assert dataset.basin.area_ha == 388.0, f"Área inesperada: {dataset.basin.area_ha}"

    assert len(dataset.scenarios) == 5, f"Se esperaban 5 escenarios, hay {len(dataset.scenarios)}"
    intensities = [s.intensity_mm_h for s in dataset.scenarios]
    assert intensities == [0.0, 10.0, 30.0, 60.0, 100.0], (
        f"Intensidades inesperadas: {intensities}"
    )

    first_pipe = next(p for p in dataset.pipes if p.pipe_id == "P1")
    last_pipe = next(p for p in dataset.pipes if p.pipe_id == "P59")

    print("=== Verificación Sección 1: OK ===")
    print(f"Fuentes ({len(dataset.source_ids)}): {dataset.source_ids}")
    print(f"Sumideros ({len(dataset.sink_ids)}): {dataset.sink_ids}")
    print(f"Nodos totales: {len(dataset.nodes)}")
    print(f"Tuberías totales: {len(dataset.pipes)}")
    print(f"Cuenca: C={dataset.basin.runoff_coefficient}, Area={dataset.basin.area_ha} ha")
    print(f"Escenarios ({len(dataset.scenarios)}): {intensities}")
    print(
        f"Primera tubería ({first_pipe.pipe_id}): "
        f"{first_pipe.from_node} -> {first_pipe.to_node}, "
        f"q_max={first_pipe.q_max} m3/s, length_m={first_pipe.length_m} m"
    )
    print(
        f"Última tubería ({last_pipe.pipe_id}): "
        f"{last_pipe.from_node} -> {last_pipe.to_node}, "
        f"q_max={last_pipe.q_max} m3/s, length_m={last_pipe.length_m} m"
    )


if __name__ == "__main__":
    main()
