"""Entidades de dominio para la red de alcantarillado pluvial."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Node:
    """Representa un nodo (fuente, sumidero o cámara de inspección) de la red."""

    node_id: str
    node_type: str  # "source", "sink", "manhole"
    x: float = 0.0
    y: float = 0.0


@dataclass
class Pipe:
    """Representa un tramo de tubería entre dos nodos.

    Nota: q_max se toma directamente del Excel sin recalcular Manning.
    """

    pipe_id: str
    from_node: str
    to_node: str
    diameter_in: float
    diameter_m: float
    manning_n: float
    slope: float
    q_max: float
    length_m: float
    status_ok: str = "OK"
    note: str = ""


@dataclass
class DrainageBasin:
    """Parámetros globales de la cuenca de drenaje para Q = 0.00278 * C * I * A."""

    runoff_coefficient: float
    area_ha: float


@dataclass
class PrecipitationScenario:
    """Escenario de precipitación con intensidad limpia y descripción."""

    scenario_id: int
    intensity_mm_h: float
    intensity_raw: str
    condition: str


@dataclass
class NetworkDataset:
    """Conjunto completo de datos limpios de la red hidráulica."""

    nodes: list[Node]
    pipes: list[Pipe]
    source_ids: list[str]
    sink_ids: list[str]
    basin: DrainageBasin
    scenarios: list[PrecipitationScenario]
