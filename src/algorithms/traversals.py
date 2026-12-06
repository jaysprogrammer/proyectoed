"""Algoritmos propios de recorrido (BFS, DFS iterativo, caminos y DAG)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.config.constants import SINK_NODE_ID
from src.structures import DirectedGraph, HashTable, Queue, Stack


@dataclass
class TraversalResult:
    """Resultado de un recorrido BFS o DFS sobre la red."""

    start_node: str
    visit_order: list[str]
    parents: HashTable[str, Optional[str]]
    levels: HashTable[str, int]


class NetworkTraversals:
    """Implementa recorridos y análisis topológico usando estructuras propias."""

    def __init__(self, graph: DirectedGraph) -> None:
        self._graph = graph

    def bfs(self, start_id: str) -> TraversalResult:
        """Recorrido en anchura (BFS) en O(V + E) usando Queue y HashTable propias."""
        if not self._graph.has_node(start_id):
            raise KeyError(f"El nodo inicial '{start_id}' no existe en el grafo.")

        queue: Queue[str] = Queue()
        visited: HashTable[str, bool] = HashTable()
        parents: HashTable[str, Optional[str]] = HashTable()
        levels: HashTable[str, int] = HashTable()
        visit_order: list[str] = []

        visited.put(start_id, True)
        parents.put(start_id, None)
        levels.put(start_id, 0)
        queue.enqueue(start_id)

        while not queue.is_empty():
            current = queue.dequeue()
            visit_order.append(current)
            current_level = levels.get(current, 0) or 0

            for pipe in self._graph.get_outgoing_pipes(current):
                neighbor = pipe.to_node
                if not visited.contains(neighbor):
                    visited.put(neighbor, True)
                    parents.put(neighbor, current)
                    levels.put(neighbor, current_level + 1)
                    queue.enqueue(neighbor)

        return TraversalResult(
            start_node=start_id,
            visit_order=visit_order,
            parents=parents,
            levels=levels,
        )

    def dfs(self, start_id: str) -> TraversalResult:
        """Recorrido en profundidad iterativo (DFS) en O(V + E) usando Stack propia."""
        if not self._graph.has_node(start_id):
            raise KeyError(f"El nodo inicial '{start_id}' no existe en el grafo.")

        stack: Stack[str] = Stack()
        visited: HashTable[str, bool] = HashTable()
        parents: HashTable[str, Optional[str]] = HashTable()
        levels: HashTable[str, int] = HashTable()
        visit_order: list[str] = []

        parents.put(start_id, None)
        levels.put(start_id, 0)
        stack.push(start_id)

        while not stack.is_empty():
            current = stack.pop()
            if visited.contains(current):
                continue

            visited.put(current, True)
            visit_order.append(current)
            current_level = levels.get(current, 0) or 0

            # Apilar en orden inverso para visitar vecinos en el orden natural de adyacencia.
            outgoing = self._graph.get_outgoing_pipes(current).to_list()
            for idx in range(len(outgoing) - 1, -1, -1):
                neighbor = outgoing[idx].to_node
                if not visited.contains(neighbor):
                    parents.put(neighbor, current)
                    levels.put(neighbor, current_level + 1)
                    stack.push(neighbor)

        return TraversalResult(
            start_node=start_id,
            visit_order=visit_order,
            parents=parents,
            levels=levels,
        )

    def reconstruct_path(
        self,
        parents: HashTable[str, Optional[str]],
        start_id: str,
        target_id: str,
    ) -> list[str]:
        """Reconstruye el camino desde start_id hasta target_id usando Stack propia."""
        if not parents.contains(target_id) or not parents.contains(start_id):
            return []

        if start_id == target_id:
            return [start_id]

        # Retrocede desde el destino hasta el origen; la pila invierte el orden.
        stack: Stack[str] = Stack()
        seen: HashTable[str, bool] = HashTable()
        current: Optional[str] = target_id

        while current is not None:
            if seen.contains(current):
                return []
            seen.put(current, True)
            stack.push(current)
            if current == start_id:
                break
            current = parents.get(current)

        if stack.is_empty() or stack.peek() != start_id:
            return []

        path: list[str] = []
        while not stack.is_empty():
            path.append(stack.pop())
        return path

    def find_path_to_sink(
        self,
        start_id: str,
        sink_id: str = SINK_NODE_ID,
        method: str = "bfs",
    ) -> list[str]:
        """Encuentra un camino dirigido desde start_id hasta sink_id ('bfs' o 'dfs')."""
        method_norm = method.strip().lower()
        if method_norm == "bfs":
            result = self.bfs(start_id)
        elif method_norm == "dfs":
            result = self.dfs(start_id)
        else:
            raise ValueError(f"Método inválido: {method!r}. Use 'bfs' o 'dfs'.")

        return self.reconstruct_path(result.parents, start_id, sink_id)

    def all_sources_reach_sink(self, sink_id: str = SINK_NODE_ID) -> bool:
        """Verifica mediante BFS que todas las fuentes alcanzan el sumidero."""
        if not self._graph.has_node(sink_id):
            return False
        sources = self._graph.get_source_nodes()
        if not sources:
            return False
        for src in sources:
            if not self.find_path_to_sink(src.node_id, sink_id, method="bfs"):
                return False
        return True

    def compute_levels_from_sources(self) -> HashTable[str, int]:
        """Calcula la distancia mínima en aristas desde todas las fuentes (BFS multi-fuente)."""
        queue: Queue[str] = Queue()
        visited: HashTable[str, bool] = HashTable()
        levels: HashTable[str, int] = HashTable()

        for src in self._graph.get_source_nodes():
            visited.put(src.node_id, True)
            levels.put(src.node_id, 0)
            queue.enqueue(src.node_id)

        while not queue.is_empty():
            current = queue.dequeue()
            current_level = levels.get(current, 0) or 0
            for pipe in self._graph.get_outgoing_pipes(current):
                neighbor = pipe.to_node
                if not visited.contains(neighbor):
                    visited.put(neighbor, True)
                    levels.put(neighbor, current_level + 1)
                    queue.enqueue(neighbor)

        return levels

    def has_cycle(self) -> bool:
        """Detecta ciclos en O(V + E) con el algoritmo de Kahn (HashTable y Queue)."""
        in_degrees: HashTable[str, int] = HashTable()
        queue: Queue[str] = Queue()

        for node in self._graph.get_all_nodes():
            deg = self._graph.in_degree(node.node_id)
            in_degrees.put(node.node_id, deg)
            if deg == 0:
                queue.enqueue(node.node_id)

        processed = 0
        while not queue.is_empty():
            current = queue.dequeue()
            processed += 1
            for pipe in self._graph.get_outgoing_pipes(current):
                neighbor = pipe.to_node
                new_deg = (in_degrees.get(neighbor, 0) or 0) - 1
                in_degrees.put(neighbor, new_deg)
                if new_deg == 0:
                    queue.enqueue(neighbor)

        return processed != self._graph.node_count()
