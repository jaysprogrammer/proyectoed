"""Grafo dirigido propio basado en HashTable y LinkedList."""

from __future__ import annotations

from typing import Optional

from src.models.entities import NetworkDataset, Node, Pipe
from src.structures.hash_table import HashTable
from src.structures.linked_list import LinkedList


class DirectedGraph:
    """Grafo dirigido ponderado para la red de alcantarillado pluvial.

    Respaldado 100% por ``HashTable`` y ``LinkedList`` propias.
    """

    def __init__(self) -> None:
        # Estructuras 100% propias; _adj_in facilita consultar convergencias en O(1).
        self._nodes: HashTable[str, Node] = HashTable()
        self._pipes: HashTable[str, Pipe] = HashTable()
        self._adj_out: HashTable[str, LinkedList[Pipe]] = HashTable()
        self._adj_in: HashTable[str, LinkedList[Pipe]] = HashTable()

    def add_node(self, node: Node) -> None:
        """Registra un nodo en O(1) promedio; si existe, actualiza sus atributos."""
        existed = self._nodes.contains(node.node_id)
        self._nodes.put(node.node_id, node)
        if not existed:
            self._adj_out.put(node.node_id, LinkedList())
            self._adj_in.put(node.node_id, LinkedList())

    def add_pipe(self, pipe: Pipe) -> None:
        """Agrega una tubería dirigida en O(1) promedio validando extremos y unicidad."""
        if not self._nodes.contains(pipe.from_node):
            raise ValueError(
                f"El nodo origen '{pipe.from_node}' de la tubería '{pipe.pipe_id}' no existe."
            )
        if not self._nodes.contains(pipe.to_node):
            raise ValueError(
                f"El nodo destino '{pipe.to_node}' de la tubería '{pipe.pipe_id}' no existe."
            )
        if self._pipes.contains(pipe.pipe_id):
            raise ValueError(f"La tubería '{pipe.pipe_id}' ya existe en el grafo.")

        self._pipes.put(pipe.pipe_id, pipe)
        out_list = self._adj_out.get(pipe.from_node)
        in_list = self._adj_in.get(pipe.to_node)
        assert out_list is not None and in_list is not None
        out_list.append(pipe)
        in_list.append(pipe)

    def has_node(self, node_id: str) -> bool:
        """Indica si el nodo existe en el grafo en O(1) promedio."""
        return self._nodes.contains(node_id)

    def has_pipe(self, pipe_id: str) -> bool:
        """Indica si la tubería existe en el grafo en O(1) promedio."""
        return self._pipes.contains(pipe_id)

    def get_node(self, node_id: str) -> Optional[Node]:
        """Retorna el nodo por ID o None si no existe en O(1) promedio."""
        return self._nodes.get(node_id)

    def get_pipe(self, pipe_id: str) -> Optional[Pipe]:
        """Retorna la tubería por ID o None si no existe en O(1) promedio."""
        return self._pipes.get(pipe_id)

    def get_outgoing_pipes(self, node_id: str) -> LinkedList[Pipe]:
        """Retorna la lista enlazada de tuberías salientes; lanza KeyError si no existe."""
        adj = self._adj_out.get(node_id)
        if adj is None:
            raise KeyError(f"Nodo no encontrado en el grafo: {node_id!r}")
        return adj

    def get_incoming_pipes(self, node_id: str) -> LinkedList[Pipe]:
        """Retorna la lista enlazada de tuberías entrantes; lanza KeyError si no existe."""
        adj = self._adj_in.get(node_id)
        if adj is None:
            raise KeyError(f"Nodo no encontrado en el grafo: {node_id!r}")
        return adj

    def get_neighbors(self, node_id: str) -> list[str]:
        """Retorna los IDs de nodos destino conectados desde node_id en orden."""
        outgoing = self.get_outgoing_pipes(node_id)
        return [pipe.to_node for pipe in outgoing]

    def get_all_nodes(self) -> list[Node]:
        """Retorna todos los nodos del grafo en O(V)."""
        return self._nodes.values()

    def get_all_pipes(self) -> list[Pipe]:
        """Retorna todas las tuberías del grafo en O(E)."""
        return self._pipes.values()

    def get_source_nodes(self) -> list[Node]:
        """Retorna los nodos clasificados como fuente ('source') en O(V)."""
        return [node for node in self._nodes.values() if node.node_type == "source"]

    def get_sink_nodes(self) -> list[Node]:
        """Retorna los nodos clasificados como sumidero ('sink') en O(V)."""
        return [node for node in self._nodes.values() if node.node_type == "sink"]

    def node_count(self) -> int:
        """Retorna el número total de nodos en O(1)."""
        return len(self._nodes)

    def pipe_count(self) -> int:
        """Retorna el número total de tuberías en O(1)."""
        return len(self._pipes)

    def in_degree(self, node_id: str) -> int:
        """Retorna el grado de entrada de node_id en O(1) promedio."""
        return len(self.get_incoming_pipes(node_id))

    def out_degree(self, node_id: str) -> int:
        """Retorna el grado de salida de node_id en O(1) promedio."""
        return len(self.get_outgoing_pipes(node_id))

    @classmethod
    def build_from_dataset(cls, dataset: NetworkDataset) -> DirectedGraph:
        """Construye un DirectedGraph completo a partir de un NetworkDataset."""
        graph = cls()
        for node in dataset.nodes:
            graph.add_node(node)
        for pipe in dataset.pipes:
            graph.add_pipe(pipe)
        return graph
