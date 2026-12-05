"""Estructuras de datos 100% propias para Ciudad Bicentenario SWMM."""

from __future__ import annotations

from src.structures.graph import DirectedGraph
from src.structures.hash_table import HashTable
from src.structures.linked_list import LinkedList
from src.structures.priority_queue import PriorityQueue
from src.structures.queue import Queue
from src.structures.stack import Stack

__all__ = [
    "LinkedList",
    "Queue",
    "PriorityQueue",
    "Stack",
    "HashTable",
    "DirectedGraph",
]
