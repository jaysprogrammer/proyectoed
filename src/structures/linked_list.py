"""Lista doblemente enlazada propia con inserción y extracción O(1) en ambos extremos."""

from __future__ import annotations

from typing import Callable, Generic, Iterator, Optional, TypeVar

T = TypeVar("T")


class _ListNode(Generic[T]):
    """Nodo interno de la lista doblemente enlazada."""

    __slots__ = ("value", "next", "prev")

    def __init__(
        self,
        value: T,
        next_node: Optional[_ListNode[T]] = None,
        prev_node: Optional[_ListNode[T]] = None,
    ) -> None:
        self.value: T = value
        self.next: Optional[_ListNode[T]] = next_node
        self.prev: Optional[_ListNode[T]] = prev_node


class LinkedList(Generic[T]):
    """Lista doblemente enlazada genérica.

    Complejidades principales:
        - append / prepend / pop_first / pop_last / get_first / get_last: O(1)
        - get_at / find / remove / __contains__: O(n)
    """

    def __init__(self) -> None:
        # Punteros head y tail permiten insercion y extraccion O(1) en ambos extremos.
        self._head: Optional[_ListNode[T]] = None
        self._tail: Optional[_ListNode[T]] = None
        self._size: int = 0

    def append(self, value: T) -> None:
        """Agrega un elemento al final de la lista en O(1)."""
        node = _ListNode(value, prev_node=self._tail)
        if self._tail is None:
            self._head = node
            self._tail = node
        else:
            self._tail.next = node
            self._tail = node
        self._size += 1

    def prepend(self, value: T) -> None:
        """Agrega un elemento al inicio de la lista en O(1)."""
        node = _ListNode(value, next_node=self._head)
        if self._head is None:
            self._head = node
            self._tail = node
        else:
            self._head.prev = node
            self._head = node
        self._size += 1

    def pop_first(self) -> T:
        """Extrae y retorna el primer elemento en O(1)."""
        if self._head is None:
            raise IndexError("La lista enlazada está vacía.")
        value = self._head.value
        self._head = self._head.next
        if self._head is None:
            self._tail = None
        else:
            self._head.prev = None
        self._size -= 1
        return value

    def pop_last(self) -> T:
        """Extrae y retorna el último elemento en O(1)."""
        if self._tail is None:
            raise IndexError("La lista enlazada está vacía.")
        value = self._tail.value
        self._tail = self._tail.prev
        if self._tail is None:
            self._head = None
        else:
            self._tail.next = None
        self._size -= 1
        return value

    def get_first(self) -> T:
        """Retorna el primer elemento sin extraerlo en O(1)."""
        if self._head is None:
            raise IndexError("La lista enlazada está vacía.")
        return self._head.value

    def get_last(self) -> T:
        """Retorna el último elemento sin extraerlo en O(1)."""
        if self._tail is None:
            raise IndexError("La lista enlazada está vacía.")
        return self._tail.value

    def get_at(self, index: int) -> T:
        """Retorna el elemento en la posición dada en O(n) (soporta índices negativos)."""
        if index < 0:
            index += self._size
        if index < 0 or index >= self._size:
            raise IndexError(f"Índice fuera de rango: {index}")

        if index < self._size // 2:
            current = self._head
            for _ in range(index):
                assert current is not None
                current = current.next
        else:
            current = self._tail
            for _ in range(self._size - 1 - index):
                assert current is not None
                current = current.prev

        assert current is not None
        return current.value

    def find(self, predicate: Callable[[T], bool]) -> Optional[T]:
        """Busca y retorna el primer elemento que cumpla el predicado en O(n)."""
        current = self._head
        while current is not None:
            if predicate(current.value):
                return current.value
            current = current.next
        return None

    def remove(self, value: T) -> bool:
        """Elimina la primera ocurrencia de value en O(n). Retorna True si existía."""
        current = self._head
        while current is not None:
            if current.value == value:
                if current.prev is not None:
                    current.prev.next = current.next
                else:
                    self._head = current.next

                if current.next is not None:
                    current.next.prev = current.prev
                else:
                    self._tail = current.prev

                self._size -= 1
                return True
            current = current.next
        return False

    def to_list(self) -> list[T]:
        """Convierte la lista enlazada a una lista estándar de Python en O(n)."""
        result: list[T] = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result

    def is_empty(self) -> bool:
        """Indica si la lista está vacía en O(1)."""
        return self._size == 0

    def clear(self) -> None:
        """Elimina todos los elementos de la lista en O(1)."""
        self._head = None
        self._tail = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        current = self._head
        while current is not None:
            yield current.value
            current = current.next

    def __contains__(self, value: object) -> bool:
        current = self._head
        while current is not None:
            if current.value == value:
                return True
            current = current.next
        return False
