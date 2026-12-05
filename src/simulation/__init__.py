"""Motor de simulación hidráulica y temporal para Ciudad Bicentenario SWMM."""

from __future__ import annotations

from src.simulation.engine import SimulationEngine
from src.simulation.hydraulics import HydraulicCalculator
from src.simulation.models import (
    FlowEvent,
    MassBalanceCheck,
    NodeState,
    PipeState,
    SimulationConfig,
    SimulationResult,
    SimulationSnapshot,
)

__all__ = [
    "SimulationConfig",
    "FlowEvent",
    "PipeState",
    "NodeState",
    "MassBalanceCheck",
    "SimulationSnapshot",
    "SimulationResult",
    "HydraulicCalculator",
    "SimulationEngine",
]
