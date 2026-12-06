"""Tabla hash propia con encadenamiento separado y rehashing automático."""

from __future__ import annotations

from typing import Generic, Iterator, Optional, TypeVar

from src.structures.linked_list import LinkedList

K = TypeVar("K")
V = TypeVar("V")


class _HashEntry(Generic[K, V]):
    """Par clave-valor almacenado en un bucket de HashTable."""

    __slots__ = ("key", "value")

    def __init__(self, key: K, value: V) -> None:
        self.key: K = key
        self.value: V = value


class HashTable(Generic[K, V]):
    """Tabla hash propia con encadenamiento separado usando LinkedList.

    Complejidades promedio:
        - put / get / remove / contains: O(1) amortizado
        - _rehash / keys / values / items: O(n + m)
    """

    def __init__(
        self, initial_capacity: int = 64, load_factor_threshold: float = 0.75
    ) -> None:
        if initial_capacity < 1:
            raise ValueError("initial_capacity debe ser al menos 1.")
        if not (0.0 < load_factor_threshold <= 1.0):
            raise ValueError("load_factor_threshold debe estar en (0.0, 1.0].")

        self._capacity: int = initial_capacity
        self._load_factor_threshold: float = load_factor_threshold
        # Arreglo de buckets con encadenamiento separado usando LinkedList propia (sin dict).
        self._buckets: list[LinkedList[_HashEntry[K, V]]] = [
            LinkedList() for _ in range(self._capacity)
        ]
        self._size: int = 0

    def _hash(self, key: K) -> int:
        """Calcula el índice de bucket de forma determinista sin usar dict."""
        if isinstance(key, int) and not isinstance(key, bool):
            h = (key * 2654435761) & 0xFFFFFFFF
            return h % self._capacity

        text = key if isinstance(key, str) else repr(key)
        h = 0
        for ch in text:
            h = (h * 31 + ord(ch)) & 0xFFFFFFFF
        return h % self._capacity

    def _rehash(self) -> None:
        """Duplica la capacidad de la tabla y reinserta todas las entradas."""
        old_buckets = self._buckets
        self._capacity *= 2
        self._buckets = [LinkedList() for _ in range(self._capacity)]
        self._size = 0

        for bucket in old_buckets:
            for entry in bucket:
                idx = self._hash(entry.key)
                self._buckets[idx].append(_HashEntry(entry.key, entry.value))
                self._size += 1

    def put(self, key: K, value: V) -> None:
        """Inserta o actualiza una pareja clave-valor en O(1) promedio."""
        idx = self._hash(key)
        bucket = self._buckets[idx]
        existing = bucket.find(lambda entry: entry.key == key)
        if existing is not None:
            existing.value = value
            return

        bucket.append(_HashEntry(key, value))
        self._size += 1

        # Duplica capacidad cuando el factor de carga supera el umbral para mantener O(1).
        if self._size / self._capacity > self._load_factor_threshold:
            self._rehash()

    def get(self, key: K, default: Optional[V] = None) -> Optional[V]:
        """Obtiene el valor asociado a key, o default si no existe, en O(1) promedio."""
        idx = self._hash(key)
        entry = self._buckets[idx].find(lambda item: item.key == key)
        return entry.value if entry is not None else default

    def remove(self, key: K) -> V:
        """Elimina y retorna el valor asociado a key; lanza KeyError si no existe."""
        idx = self._hash(key)
        bucket = self._buckets[idx]
        entry = bucket.find(lambda item: item.key == key)
        if entry is None:
            raise KeyError(f"Clave no encontrada en HashTable: {key!r}")
        bucket.remove(entry)
        self._size -= 1
        return entry.value

    def contains(self, key: K) -> bool:
        """Indica si key existe en la tabla en O(1) promedio."""
        idx = self._hash(key)
        return self._buckets[idx].find(lambda item: item.key == key) is not None

    def keys(self) -> list[K]:
        """Retorna una lista con todas las claves almacenadas."""
        result: list[K] = []
        for bucket in self._buckets:
            for entry in bucket:
                result.append(entry.key)
        return result

    def values(self) -> list[V]:
        """Retorna una lista con todos los valores almacenados."""
        result: list[V] = []
        for bucket in self._buckets:
            for entry in bucket:
                result.append(entry.value)
        return result

    def items(self) -> list[tuple[K, V]]:
        """Retorna una lista de tuplas (key, value)."""
        result: list[tuple[K, V]] = []
        for bucket in self._buckets:
            for entry in bucket:
                result.append((entry.key, entry.value))
        return result

    def is_empty(self) -> bool:
        """Indica si la tabla está vacía en O(1)."""
        return self._size == 0

    def clear(self) -> None:
        """Elimina todas las entradas manteniendo la capacidad actual."""
        self._buckets = [LinkedList() for _ in range(self._capacity)]
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: object) -> bool:
        return self.contains(key)  # type: ignore[arg-type]

    def __iter__(self) -> Iterator[K]:
        for bucket in self._buckets:
            for entry in bucket:
                yield entry.key
