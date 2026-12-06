"""Fixtures compartidos para la suite de pruebas pytest (alcance session y function)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.algorithms import NetworkQueryService, NetworkTraversals
from src.data.loader import DatasetLoader
from src.models.entities import NetworkDataset
from src.simulation import SimulationEngine
from src.structures import DirectedGraph


@pytest.fixture(scope="session")
def dataset_path() -> Path:
    """Ruta al archivo Excel oficial de Ciudad Bicentenario (alcance session)."""
    return Path(__file__).resolve().parents[1] / "data" / "DataSetBicentenario.xlsx"


@pytest.fixture(scope="session")
def dataset(dataset_path: Path) -> NetworkDataset:
    """Dataset inmutable cargado y limpiado una vez por sesion desde el Excel."""
    return DatasetLoader(dataset_path).load()


@pytest.fixture(scope="session")
def graph(dataset: NetworkDataset) -> DirectedGraph:
    """Grafo dirigido compartido en toda la sesion desde el dataset oficial."""
    return DirectedGraph.build_from_dataset(dataset)


@pytest.fixture
def traversals(graph: DirectedGraph) -> NetworkTraversals:
    """Instancia limpia por prueba del servicio de recorridos BFS y DFS."""
    return NetworkTraversals(graph)


@pytest.fixture
def query_service(graph: DirectedGraph) -> NetworkQueryService:
    """Instancia limpia por prueba del servicio de consultas O(1) y clasificacion."""
    return NetworkQueryService(graph)


@pytest.fixture
def engine(graph: DirectedGraph, dataset: NetworkDataset) -> SimulationEngine:
    """Instancia limpia por prueba del motor de simulacion hidraulica y temporal."""
    return SimulationEngine(graph, dataset)
