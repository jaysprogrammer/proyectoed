"""Pila LIFO propia respaldada por LinkedList."""

from __future__ import annotations

from typing import Generic, Iterator, TypeVar

from src.structures.linked_list import LinkedList

T = TypeVar("T")


class Stack(Generic[T]):
    """Pila LIFO (Last-In, First-Out) con operaciones O(1).

    Respaldada internamente por ``LinkedList[T]``.
    """

    def __init__(self) -> None:
        self._items: LinkedList[T] = LinkedList()

    def push(self, item: T) -> None:
        """Apila un elemento en la cima en O(1)."""
        self._items.prepend(item)

    def pop(self) -> T:
        """Desapila y retorna el elemento de la cima en O(1)."""
        if self._items.is_empty():
            raise IndexError("La pila está vacía.")
        return self._items.pop_first()

    def peek(self) -> T:
        """Retorna el elemento de la cima sin desapilarlo en O(1)."""
        if self._items.is_empty():
            raise IndexError("La pila está vacía.")
        return self._items.get_first()

    def is_empty(self) -> bool:
        """Indica si la pila está vacía en O(1)."""
        return self._items.is_empty()

    def clear(self) -> None:
        """Vacía la pila en O(1)."""
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator[T]:
        return iter(self._items)
