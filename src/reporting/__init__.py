"""Módulo de comparación de escenarios y generación de reportes."""

from __future__ import annotations

from src.reporting.comparator import (
    ScenarioComparator,
    ScenarioComparisonRow,
    ScenarioComparisonSummary,
)
from src.reporting.report_generator import ReportGenerator

__all__ = [
    "ScenarioComparisonRow",
    "ScenarioComparisonSummary",
    "ScenarioComparator",
    "ReportGenerator",
]
