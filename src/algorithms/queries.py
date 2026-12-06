"""Consultas O(1) y clasificación/ranking de tuberías críticas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.config.constants import COLOR_SCALE
from src.models.entities import Node, Pipe
from src.structures import DirectedGraph, HashTable, PriorityQueue

_VALID_NODE_TYPES = frozenset({"source", "sink", "manhole"})


def classify_utilization(utilization_pct: float) -> dict:
    """Retorna la entrada de COLOR_SCALE correspondiente al porcentaje de utilización."""
    if utilization_pct < 0.0:
        raise ValueError(
            f"El porcentaje de utilización no puede ser negativo: {utilization_pct}"
        )

    # Evalua de forma ascendente los 5 umbrales oficiales (<=25, <=50, <=75, <=100, >100).
    for level in COLOR_SCALE:
        max_pct = level["max_pct"]
        if max_pct is None or utilization_pct <= max_pct:
            return level

    return COLOR_SCALE[-1]


@dataclass
class CriticalPipeRecord:
    """Registro de estado hidráulico y criticidad de una tubería."""

    pipe: Pipe
    flow_m3s: float
    utilization_pct: float
    color_name: str
    color_hex: str
    status_label: str
    is_overloaded: bool


class NetworkQueryService:
    """Servicio de consultas O(1) y clasificación por prioridad de tuberías."""

    def __init__(self, graph: DirectedGraph) -> None:
        self._graph = graph

    def find_node(self, node_id: str) -> Optional[Node]:
        """Normaliza el ID y consulta un nodo en O(1) promedio."""
        normalized = node_id.strip().upper()
        if not normalized:
            return None
        return self._graph.get_node(normalized)

    def find_pipe(self, pipe_id: str) -> Optional[Pipe]:
        """Normaliza el ID y consulta una tubería en O(1) promedio."""
        normalized = pipe_id.strip().upper()
        if not normalized:
            return None
        return self._graph.get_pipe(normalized)

    def get_nodes_by_type(self, node_type: str) -> list[Node]:
        """Retorna los nodos filtrados por tipo ('source', 'sink', 'manhole')."""
        normalized = node_type.strip().lower()
        if normalized not in _VALID_NODE_TYPES:
            raise ValueError(
                f"Tipo de nodo inválido: {node_type!r}. "
                f"Valores válidos: {sorted(_VALID_NODE_TYPES)}"
            )
        return [
            node
            for node in self._graph.get_all_nodes()
            if node.node_type == normalized
        ]

    def get_connected_pipes(self, node_id: str) -> tuple[list[Pipe], list[Pipe]]:
        """Retorna (incoming_pipes, outgoing_pipes) para un nodo existente."""
        incoming = self._graph.get_incoming_pipes(node_id).to_list()
        outgoing = self._graph.get_outgoing_pipes(node_id).to_list()
        return incoming, outgoing

    def _build_record(
        self, pipe: Pipe, pipe_flows: HashTable[str, float]
    ) -> CriticalPipeRecord:
        """Construye un CriticalPipeRecord validando q_max > 0."""
        if pipe.q_max <= 0:
            raise ValueError(
                f"La tubería '{pipe.pipe_id}' tiene q_max <= 0 ({pipe.q_max})."
            )
        flow_m3s = pipe_flows.get(pipe.pipe_id, 0.0)
        if flow_m3s is None:
            flow_m3s = 0.0
        utilization_pct = (flow_m3s / pipe.q_max) * 100.0
        category = classify_utilization(utilization_pct)
        return CriticalPipeRecord(
            pipe=pipe,
            flow_m3s=flow_m3s,
            utilization_pct=utilization_pct,
            color_name=category["name"],
            color_hex=category["hex"],
            status_label=category["label"],
            is_overloaded=utilization_pct > 100.0,
        )

    def classify_critical_pipes(
        self,
        pipe_flows: HashTable[str, float],
        top_n: Optional[int] = None,
        min_utilization_pct: float = 0.0,
    ) -> list[CriticalPipeRecord]:
        """Clasifica tuberías en orden descendente de utilización con Max-Heap propio."""
        if top_n is not None and top_n <= 0:
            return []

        # Max-Heap propio para ordenar descendentemente por porcentaje de utilizacion.
        max_heap: PriorityQueue[CriticalPipeRecord] = PriorityQueue(is_max_heap=True)
        for pipe in self._graph.get_all_pipes():
            record = self._build_record(pipe, pipe_flows)
            if record.utilization_pct >= min_utilization_pct:
                max_heap.push(record.utilization_pct, record)

        ranked: list[CriticalPipeRecord] = []
        while not max_heap.is_empty():
            if top_n is not None and len(ranked) >= top_n:
                break
            _, record = max_heap.pop()
            ranked.append(record)
        return ranked

    def get_overloaded_pipes(
        self, pipe_flows: HashTable[str, float]
    ) -> list[CriticalPipeRecord]:
        """Retorna las tuberías con utilización > 100% ordenadas de mayor a menor."""
        # Max-Heap propio para ordenar descendentemente por porcentaje de utilizacion.
        max_heap: PriorityQueue[CriticalPipeRecord] = PriorityQueue(is_max_heap=True)
        for pipe in self._graph.get_all_pipes():
            record = self._build_record(pipe, pipe_flows)
            if record.is_overloaded:
                max_heap.push(record.utilization_pct, record)

        overloaded: list[CriticalPipeRecord] = []
        while not max_heap.is_empty():
            _, record = max_heap.pop()
            overloaded.append(record)
        return overloaded

    def count_by_color_category(
        self, pipe_flows: HashTable[str, float]
    ) -> HashTable[str, int]:
        """Cuenta cuántas tuberías caen en cada categoría de COLOR_SCALE."""
        counts: HashTable[str, int] = HashTable()
        for level in COLOR_SCALE:
            counts.put(level["label"], 0)

        for pipe in self._graph.get_all_pipes():
            record = self._build_record(pipe, pipe_flows)
            current = counts.get(record.status_label, 0) or 0
            counts.put(record.status_label, current + 1)

        return counts
