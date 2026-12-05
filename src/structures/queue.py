"""Cola FIFO propia respaldada por LinkedList."""

from __future__ import annotations

from typing import Generic, Iterator, TypeVar

from src.structures.linked_list import LinkedList

T = TypeVar("T")


class Queue(Generic[T]):
    """Cola FIFO (First-In, First-Out) con operaciones O(1).

    Respaldada internamente por ``LinkedList[T]``.
    """

    def __init__(self) -> None:
        self._items: LinkedList[T] = LinkedList()

    def enqueue(self, item: T) -> None:
        """Inserta un elemento al final de la cola en O(1)."""
        self._items.append(item)

    def dequeue(self) -> T:
        """Extrae y retorna el elemento al frente de la cola en O(1)."""
        if self._items.is_empty():
            raise IndexError("La cola está vacía.")
        return self._items.pop_first()

    def peek(self) -> T:
        """Retorna el elemento al frente sin extraerlo en O(1)."""
        if self._items.is_empty():
            raise IndexError("La cola está vacía.")
        return self._items.get_first()

    def is_empty(self) -> bool:
        """Indica si la cola está vacía en O(1)."""
        return self._items.is_empty()

    def clear(self) -> None:
        """Vacía la cola en O(1)."""
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator[T]:
        return iter(self._items)
