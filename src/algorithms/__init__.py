"""Algoritmos propios de recorrido, consultas y clasificación de tuberías."""

from __future__ import annotations

from src.algorithms.queries import (
    CriticalPipeRecord,
    NetworkQueryService,
    classify_utilization,
)
from src.algorithms.traversals import NetworkTraversals, TraversalResult

__all__ = [
    "TraversalResult",
    "NetworkTraversals",
    "CriticalPipeRecord",
    "NetworkQueryService",
    "classify_utilization",
]
