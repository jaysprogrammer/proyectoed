"""Pruebas unitarias de las 6 estructuras propias y auditoria sin librerias prohibidas (Seccion 2)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.models.entities import NetworkDataset, Node, Pipe
from src.structures import (
    DirectedGraph,
    HashTable,
    LinkedList,
    PriorityQueue,
    Queue,
    Stack,
)


def test_linked_list_operations() -> None:
    """Valida operaciones O(1) en extremos, acceso por indice y errores en lista vacia."""
    ll: LinkedList[int] = LinkedList()
    assert ll.is_empty()
    with pytest.raises(IndexError):
        ll.pop_first()
    with pytest.raises(IndexError):
        ll.pop_last()
    with pytest.raises(IndexError):
        ll.get_first()
    with pytest.raises(IndexError):
        ll.get_last()

    ll.append(20)
    ll.prepend(10)
    ll.append(30)
    ll.append(40)

    assert len(ll) == 4
    assert ll.get_first() == 10
    assert ll.get_last() == 40
    assert ll.get_at(0) == 10
    assert ll.get_at(2) == 30
    assert ll.get_at(-1) == 40
    with pytest.raises(IndexError):
        ll.get_at(4)

    assert ll.find(lambda x: x > 25) == 30
    assert ll.remove(20) is True
    assert ll.remove(999) is False
    assert list(ll) == [10, 30, 40]
    assert 30 in ll

    assert ll.pop_first() == 10
    assert ll.pop_last() == 40
    assert ll.pop_first() == 30
    assert ll.is_empty()

    ll.append(1)
    ll.clear()
    assert ll.is_empty()


def test_queue_fifo_and_errors() -> None:
    """Verifica orden estricto FIFO, peek, clear e IndexError en cola vacia."""
    q: Queue[str] = Queue()
    with pytest.raises(IndexError):
        q.dequeue()
    with pytest.raises(IndexError):
        q.peek()

    q.enqueue("A")
    q.enqueue("B")
    q.enqueue("C")
    assert q.peek() == "A"
    assert len(q) == 3
    assert [q.dequeue(), q.dequeue(), q.dequeue()] == ["A", "B", "C"]
    assert q.is_empty()

    q.enqueue("X")
    q.clear()
    assert q.is_empty()


def test_stack_lifo_and_errors() -> None:
    """Verifica orden estricto LIFO, peek, clear e IndexError en pila vacia."""
    s: Stack[str] = Stack()
    with pytest.raises(IndexError):
        s.pop()
    with pytest.raises(IndexError):
        s.peek()

    s.push("A")
    s.push("B")
    s.push("C")
    assert s.peek() == "C"
    assert len(s) == 3
    assert [s.pop(), s.pop(), s.pop()] == ["C", "B", "A"]
    assert s.is_empty()

    s.push("X")
    s.clear()
    assert s.is_empty()


def test_priority_queue_min_max_and_fifo_tie_breaker() -> None:
    """Valida Min-Heap, Max-Heap y desempate FIFO estable con objetos Pipe no comparables."""
    p1 = Pipe("P1", "1", "C", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)
    p2 = Pipe("P2", "C", "B", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)
    p3 = Pipe("P3", "C", "31", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)

    min_pq: PriorityQueue[Pipe] = PriorityQueue(is_max_heap=False)
    with pytest.raises(IndexError):
        min_pq.pop()
    with pytest.raises(IndexError):
        min_pq.peek()

    min_pq.push(5.0, p1)
    min_pq.push(5.0, p2)
    min_pq.push(2.0, p3)
    assert min_pq.peek() == (2.0, p3)
    assert min_pq.pop() == (2.0, p3)
    assert min_pq.pop() == (5.0, p1)
    assert min_pq.pop() == (5.0, p2)

    max_pq: PriorityQueue[Pipe] = PriorityQueue(is_max_heap=True)
    max_pq.push(100.0, p1)
    max_pq.push(100.0, p2)
    max_pq.push(150.0, p3)
    assert max_pq.pop() == (150.0, p3)
    assert max_pq.pop() == (100.0, p1)
    assert max_pq.pop() == (100.0, p2)


def test_hash_table_rehash_stress_and_errors() -> None:
    """Prueba estres de rehash desde capacidad 4 con 120 claves y KeyError al eliminar faltante."""
    ht: HashTable[str, int] = HashTable(initial_capacity=4)
    for i in range(120):
        ht.put(f"clave_{i}", i * 10)

    assert len(ht) == 120
    for i in range(120):
        assert ht.get(f"clave_{i}") == i * 10
        assert f"clave_{i}" in ht

    ht.put("clave_10", -1)
    assert ht.get("clave_10") == -1
    assert ht.remove("clave_10") == -1
    assert len(ht) == 119
    assert not ht.contains("clave_10")

    with pytest.raises(KeyError):
        ht.remove("clave_inexistente")


def test_directed_graph_structure_and_validation(
    graph: DirectedGraph, dataset: NetworkDataset
) -> None:
    """Valida topologia del grafo (46 nodos, 59 tuberias) y excepciones ante entradas invalidas."""
    assert graph.node_count() == 46
    assert graph.pipe_count() == 59
    assert graph.out_degree("31") == 0
    assert graph.in_degree("31") == 2

    for src in graph.get_source_nodes():
        assert graph.in_degree(src.node_id) == 0

    g_copy = DirectedGraph.build_from_dataset(dataset)
    dup_pipe = dataset.pipes[0]
    with pytest.raises(ValueError):
        g_copy.add_pipe(dup_pipe)

    bad_pipe = Pipe("P999", "NO_EXISTE", "31", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)
    with pytest.raises(ValueError):
        g_copy.add_pipe(bad_pipe)

    with pytest.raises(KeyError):
        g_copy.get_outgoing_pipes("NO_EXISTE")
    with pytest.raises(KeyError):
        g_copy.get_incoming_pipes("NO_EXISTE")


def test_no_forbidden_libraries_in_core_modules() -> None:
    """Audita con AST que estructuras, algoritmos y simulacion no usen librerias prohibidas."""
    root = Path(__file__).resolve().parents[1]
    forbidden_modules = {"networkx", "heapq", "queue"}
    core_dirs = [
        root / "src" / "structures",
        root / "src" / "algorithms",
        root / "src" / "simulation",
    ]

    for directory in core_dirs:
        for py_file in directory.glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert alias.name not in forbidden_modules, (
                            f"Importación prohibida '{alias.name}' en {py_file}"
                        )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    assert mod not in forbidden_modules, (
                        f"Importación prohibida '{mod}' en {py_file}"
                    )
                    if mod == "collections":
                        imported = {a.name for a in node.names}
                        assert "deque" not in imported, (
                            f"collections.deque prohibido en {py_file}"
                        )
