"""Fixtures compartidos para la suite de pruebas pytest."""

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
    """Ruta al archivo Excel oficial de Ciudad Bicentenario."""
    return Path(__file__).resolve().parents[1] / "data" / "DataSetBicentenario.xlsx"


@pytest.fixture(scope="session")
def dataset(dataset_path: Path) -> NetworkDataset:
    """Dataset cargado y limpiado desde el archivo Excel."""
    return DatasetLoader(dataset_path).load()


@pytest.fixture(scope="session")
def graph(dataset: NetworkDataset) -> DirectedGraph:
    """Grafo dirigido construido desde el dataset oficial."""
    return DirectedGraph.build_from_dataset(dataset)


@pytest.fixture
def traversals(graph: DirectedGraph) -> NetworkTraversals:
    """Servicio de recorridos BFS/DFS sobre el grafo."""
    return NetworkTraversals(graph)


@pytest.fixture
def query_service(graph: DirectedGraph) -> NetworkQueryService:
    """Servicio de consultas O(1) y clasificación de tuberías."""
    return NetworkQueryService(graph)


@pytest.fixture
def engine(graph: DirectedGraph, dataset: NetworkDataset) -> SimulationEngine:
    """Motor de simulación hidráulica y temporal."""
    return SimulationEngine(graph, dataset)
