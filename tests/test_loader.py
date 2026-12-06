"""Pruebas unitarias de carga, validacion y limpieza del dataset Excel (Seccion 1)."""

from __future__ import annotations

import re
from pathlib import Path

import openpyxl
import pytest

from src.config.constants import NODE_COORDS
from src.data.loader import DatasetLoader, DatasetLoadError
from src.models.entities import NetworkDataset


def test_load_bicentenario_counts(dataset: NetworkDataset) -> None:
    """Valida el conteo exacto de 8 fuentes, 1 sumidero (31), 59 tuberias y 46 nodos."""
    expected_sources = {"1", "6", "9", "17", "18", "19", "20", "27"}
    assert len(dataset.source_ids) == 8
    assert set(dataset.source_ids) == expected_sources
    assert dataset.sink_ids == ["31"]
    assert len(dataset.pipes) == 59
    assert {p.pipe_id for p in dataset.pipes} == {f"P{i}" for i in range(1, 60)}
    assert len(dataset.nodes) == 46


def test_no_garbage_rows_or_urls_loaded(dataset: NetworkDataset) -> None:
    """Verifica el descarte de filas basura al final de Pipe(s) (totales, vacias y URLs)."""
    pipe_id_re = re.compile(r"^P\d+$")
    for pipe in dataset.pipes:
        assert pipe_id_re.fullmatch(pipe.pipe_id)
        assert "HTTP" not in pipe.pipe_id and "SOURCE" not in pipe.pipe_id
        assert "HTTP" not in pipe.from_node and "HTTP" not in pipe.to_node
        assert pipe.length_m > 0
        assert pipe.q_max > 0
        assert pipe.length_m != 19163.57

    node_ids = {n.node_id for n in dataset.nodes}
    assert "NODE(S)" not in node_ids
    assert "PIPES" not in node_ids
    assert "" not in node_ids


def test_typo_lenght_column_and_qmax_preserved(dataset: NetworkDataset) -> None:
    """Valida lectura de columna Lenght (m) y preservacion exacta de Q_max sin recalcular Manning."""
    by_id = {p.pipe_id: p for p in dataset.pipes}

    p1 = by_id["P1"]
    assert p1.length_m == pytest.approx(1149.04)
    assert p1.q_max == pytest.approx(0.053766925794931711, rel=1e-12)

    p30 = by_id["P30"]
    assert p30.from_node == "29"
    assert p30.to_node == "31"
    assert p30.q_max == pytest.approx(0.34139869827188296, rel=1e-12)

    p59 = by_id["P59"]
    assert p59.length_m == pytest.approx(252.59)


def test_basin_and_scenarios_parsed(dataset: NetworkDataset) -> None:
    """Verifica el parseo de C, A y las 5 intensidades limpias desde texto con unidad."""
    assert dataset.basin.runoff_coefficient == pytest.approx(0.75)
    assert dataset.basin.area_ha == pytest.approx(388.0)
    assert len(dataset.scenarios) == 5
    assert [s.intensity_mm_h for s in dataset.scenarios] == [0.0, 10.0, 30.0, 60.0, 100.0]


def test_all_nodes_have_unique_anexo2_coordinates(dataset: NetworkDataset) -> None:
    """Confirma que los 46 nodos tienen coordenadas unicas en [0.0, 1.0] segun Anexo 2."""
    assert len(NODE_COORDS) == 46
    assert len(set(NODE_COORDS.values())) == 46
    for node in dataset.nodes:
        assert node.node_id in NODE_COORDS
        x, y = NODE_COORDS[node.node_id]
        assert 0.0 <= x <= 1.0
        assert 0.0 <= y <= 1.0


def test_missing_or_invalid_file_raises_dataset_load_error(tmp_path: Path) -> None:
    """Valida que archivos inexistentes o sin hojas requeridas lancen DatasetLoadError."""
    missing_file = tmp_path / "no_existe.xlsx"
    with pytest.raises(DatasetLoadError):
        DatasetLoader(missing_file).load()

    empty_xlsx = tmp_path / "vacio.xlsx"
    wb = openpyxl.Workbook()
    wb.save(empty_xlsx)
    wb.close()
    with pytest.raises(DatasetLoadError):
        DatasetLoader(empty_xlsx).load()
