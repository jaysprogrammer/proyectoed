"""Cola de prioridad basada en montículo binario (Min-Heap o Max-Heap) propio."""

from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class PriorityQueue(Generic[T]):
    """Cola de prioridad implementada desde cero con un montículo binario.

    Complejidades principales:
        - push / pop: O(log n)
        - peek / is_empty / __len__: O(1)
    """

    def __init__(self, is_max_heap: bool = False) -> None:
        # Implementacion propia sobre arreglo indexado sin usar heapq.
        self._is_max_heap: bool = is_max_heap
        self._heap: list[tuple[float, int, T]] = []
        # Contador monotonico para desempate FIFO sin comparar objetos item.
        self._counter: int = 0

    def _has_higher_priority(self, i: int, j: int) -> bool:
        """Compara dos posiciones del heap usando desempate FIFO (_counter)."""
        p_i, c_i, _ = self._heap[i]
        p_j, c_j, _ = self._heap[j]
        if p_i != p_j:
            return p_i > p_j if self._is_max_heap else p_i < p_j
        return c_i < c_j

    def _sift_up(self, index: int) -> None:
        """Reubica hacia arriba el elemento en index hasta restaurar el heap."""
        while index > 0:
            parent = (index - 1) // 2
            if self._has_higher_priority(index, parent):
                self._heap[index], self._heap[parent] = (
                    self._heap[parent],
                    self._heap[index],
                )
                index = parent
            else:
                break

    def _sift_down(self, index: int) -> None:
        """Reubica hacia abajo el elemento en index hasta restaurar el heap."""
        size = len(self._heap)
        while True:
            best = index
            left = 2 * index + 1
            right = 2 * index + 2

            if left < size and self._has_higher_priority(left, best):
                best = left
            if right < size and self._has_higher_priority(right, best):
                best = right

            if best == index:
                break

            self._heap[index], self._heap[best] = self._heap[best], self._heap[index]
            index = best

    def push(self, priority: float, item: T) -> None:
        """Inserta un elemento con su prioridad en O(log n)."""
        self._heap.append((priority, self._counter, item))
        self._counter += 1
        self._sift_up(len(self._heap) - 1)

    def pop(self) -> tuple[float, T]:
        """Extrae y retorna (priority, item) de mayor prioridad en O(log n)."""
        if not self._heap:
            raise IndexError("La cola de prioridad está vacía.")

        top_priority, _, top_item = self._heap[0]
        last = self._heap.pop()
        if self._heap:
            self._heap[0] = last
            self._sift_down(0)
        return top_priority, top_item

    def peek(self) -> tuple[float, T]:
        """Retorna (priority, item) de mayor prioridad sin extraerlo en O(1)."""
        if not self._heap:
            raise IndexError("La cola de prioridad está vacía.")
        priority, _, item = self._heap[0]
        return priority, item

    def is_empty(self) -> bool:
        """Indica si la cola de prioridad está vacía en O(1)."""
        return len(self._heap) == 0

    def clear(self) -> None:
        """Elimina todos los elementos de la cola de prioridad en O(1)."""
        self._heap.clear()
        self._counter = 0

    def __len__(self) -> int:
        return len(self._heap)
