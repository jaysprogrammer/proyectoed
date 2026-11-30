"""Script temporal de verificación rápida para la Sección 2."""

from __future__ import annotations

from pathlib import Path

from src.data.loader import DatasetLoader
from src.models.entities import Pipe
from src.structures import (
    DirectedGraph,
    HashTable,
    LinkedList,
    PriorityQueue,
    Queue,
    Stack,
)


def _assert_raises(exc_type: type[Exception], fn, *args) -> None:
    try:
        fn(*args)
    except exc_type:
        return
    raise AssertionError(f"Se esperaba {exc_type.__name__} al ejecutar {fn.__name__}")


def verify_linked_list() -> None:
    ll: LinkedList[int] = LinkedList()
    assert ll.is_empty()
    _assert_raises(IndexError, ll.pop_first)
    _assert_raises(IndexError, ll.pop_last)

    ll.append(20)
    ll.prepend(10)
    ll.append(30)
    ll.append(40)
    assert len(ll) == 4
    assert list(ll) == [10, 20, 30, 40]
    assert ll.get_at(0) == 10
    assert ll.get_at(2) == 30
    assert ll.get_at(-1) == 40
    _assert_raises(IndexError, ll.get_at, 4)

    assert ll.remove(20) is True
    assert ll.remove(999) is False
    assert ll.to_list() == [10, 30, 40]
    assert ll.pop_first() == 10
    assert ll.pop_last() == 40
    assert ll.pop_first() == 30
    assert ll.is_empty()


def verify_queue_and_stack() -> None:
    q: Queue[str] = Queue()
    _assert_raises(IndexError, q.dequeue)
    _assert_raises(IndexError, q.peek)
    q.enqueue("A")
    q.enqueue("B")
    q.enqueue("C")
    assert q.peek() == "A"
    assert [q.dequeue(), q.dequeue(), q.dequeue()] == ["A", "B", "C"]
    assert q.is_empty()

    s: Stack[str] = Stack()
    _assert_raises(IndexError, s.pop)
    _assert_raises(IndexError, s.peek)
    s.push("A")
    s.push("B")
    s.push("C")
    assert s.peek() == "C"
    assert [s.pop(), s.pop(), s.pop()] == ["C", "B", "A"]
    assert s.is_empty()


def verify_priority_queue() -> None:
    p1 = Pipe("P1", "1", "C", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)
    p2 = Pipe("P2", "C", "B", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)
    p3 = Pipe("P3", "C", "31", 8.0, 0.2, 0.013, 0.005, 0.05, 100.0)

    min_pq: PriorityQueue[Pipe] = PriorityQueue(is_max_heap=False)
    _assert_raises(IndexError, min_pq.pop)
    min_pq.push(5.0, p1)
    min_pq.push(5.0, p2)
    min_pq.push(2.0, p3)
    assert min_pq.pop() == (2.0, p3)
    assert min_pq.pop() == (5.0, p1)
    assert min_pq.pop() == (5.0, p2)

    max_pq: PriorityQueue[Pipe] = PriorityQueue(is_max_heap=True)
    max_pq.push(100.0, p1)
    max_pq.push(100.0, p2)
    max_pq.push(125.0, p3)
    assert max_pq.peek() == (125.0, p3)
    assert max_pq.pop() == (125.0, p3)
    assert max_pq.pop() == (100.0, p1)
    assert max_pq.pop() == (100.0, p2)


def verify_hash_table() -> None:
    ht: HashTable[str, int] = HashTable(initial_capacity=4)
    for i in range(100):
        ht.put(f"key_{i}", i)

    assert len(ht) == 100
    for i in range(100):
        assert ht.get(f"key_{i}") == i
        assert f"key_{i}" in ht

    ht.put("key_50", 9999)
    assert ht.get("key_50") == 9999
    assert ht.remove("key_50") == 9999
    assert len(ht) == 99
    assert not ht.contains("key_50")
    _assert_raises(KeyError, ht.remove, "key_50")


def verify_graph() -> None:
    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    dataset = DatasetLoader(dataset_path).load()
    graph = DirectedGraph.build_from_dataset(dataset)

    assert graph.node_count() == 46, f"Nodos esperados 46, hay {graph.node_count()}"
    assert graph.pipe_count() == 59, f"Tuberías esperadas 59, hay {graph.pipe_count()}"

    sources = graph.get_source_nodes()
    sinks = graph.get_sink_nodes()
    assert len(sources) == 8
    assert len(sinks) == 1 and sinks[0].node_id == "31"

    for src in sources:
        assert graph.in_degree(src.node_id) == 0, f"Fuente {src.node_id} con in_degree > 0"

    assert graph.out_degree("31") == 0
    assert graph.in_degree("31") == 2
    incoming_31 = {p.pipe_id for p in graph.get_incoming_pipes("31")}
    assert incoming_31 == {"P3", "P30"}, f"Entrantes a 31 inesperadas: {incoming_31}"

    pipe_p1 = graph.get_pipe("P1")
    assert pipe_p1 is not None
    assert pipe_p1.from_node == "1" and pipe_p1.to_node == "C"

    node_31 = graph.get_node("31")
    assert node_31 is not None and node_31.node_type == "sink"

    _assert_raises(KeyError, graph.get_outgoing_pipes, "INEXISTENTE")

    print("=== Verificación Sección 2: OK ===")
    print(f"Grafo construido: {graph.node_count()} nodos, {graph.pipe_count()} tuberías")
    print(f"Fuentes ({len(sources)}): {[n.node_id for n in sources]}")
    print(f"Sumidero ('31'): in_degree={graph.in_degree('31')} ({sorted(incoming_31)}), out_degree={graph.out_degree('31')}")
    print(f"Consulta O(1) P1: {pipe_p1.from_node} -> {pipe_p1.to_node}, q_max={pipe_p1.q_max}")


def main() -> None:
    verify_linked_list()
    verify_queue_and_stack()
    verify_priority_queue()
    verify_hash_table()
    verify_graph()


if __name__ == "__main__":
    main()
