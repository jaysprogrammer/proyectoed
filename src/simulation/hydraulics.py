"""Cálculos hidráulicos (método racional, velocidades, tránsito y repartos)."""

from __future__ import annotations

import math
from typing import Optional

from src.config.constants import RATIONAL_COEFFICIENT
from src.models.entities import Node, Pipe
from src.structures import DirectedGraph, HashTable, LinkedList

_VALID_SOURCE_MODES = frozenset({"equal", "proportional_capacity"})
_VALID_BIFURCATION_MODES = frozenset({"proportional_qmax", "equal"})


class HydraulicCalculator:
    """Colección de métodos estáticos para cálculos hidráulicos del modelo."""

    @staticmethod
    def compute_rational_runoff(
        runoff_coeff: float, intensity_mm_h: float, area_ha: float
    ) -> float:
        """Calcula Q = 0.00278 * C * I * A en m3/s."""
        if runoff_coeff < 0 or intensity_mm_h < 0 or area_ha < 0:
            raise ValueError(
                "Los parámetros C, I y A del método racional deben ser >= 0."
            )
        return RATIONAL_COEFFICIENT * runoff_coeff * intensity_mm_h * area_ha

    @staticmethod
    def compute_pipe_area_m2(diameter_m: float) -> float:
        """Calcula el área transversal circular pi * (D / 2)^2 en m2."""
        if diameter_m <= 0:
            raise ValueError(f"El diámetro debe ser > 0, se recibió {diameter_m}.")
        radius = diameter_m / 2.0
        return math.pi * radius * radius

    @staticmethod
    def compute_reference_velocity(
        pipe: Pipe, override_ms: Optional[float] = None
    ) -> float:
        """Obtiene la velocidad de referencia V = Q_max / A_pipe sin recalcular Manning."""
        if override_ms is not None:
            if override_ms <= 0:
                raise ValueError(
                    f"reference_velocity_override_ms debe ser > 0, se recibió {override_ms}."
                )
            return override_ms

        area_m2 = HydraulicCalculator.compute_pipe_area_m2(pipe.diameter_m)
        if pipe.q_max <= 0:
            raise ValueError(
                f"La tubería '{pipe.pipe_id}' tiene q_max <= 0 ({pipe.q_max})."
            )
        return pipe.q_max / area_m2

    @staticmethod
    def compute_transit_time_seconds(pipe: Pipe, velocity_ms: float) -> float:
        """Calcula el tiempo de tránsito t = L / V en segundos."""
        if velocity_ms <= 0:
            raise ValueError(f"La velocidad debe ser > 0, se recibió {velocity_ms}.")
        if pipe.length_m <= 0:
            raise ValueError(
                f"La longitud de '{pipe.pipe_id}' debe ser > 0 ({pipe.length_m})."
            )
        return pipe.length_m / velocity_ms

    @staticmethod
    def compute_transit_steps(
        pipe: Pipe,
        time_step_minutes: int,
        velocity_override_ms: Optional[float] = None,
    ) -> int:
        """Convierte el tiempo de tránsito a pasos discretos (>= 1)."""
        if time_step_minutes <= 0:
            raise ValueError("time_step_minutes debe ser > 0.")
        velocity_ms = HydraulicCalculator.compute_reference_velocity(
            pipe, override_ms=velocity_override_ms
        )
        transit_sec = HydraulicCalculator.compute_transit_time_seconds(
            pipe, velocity_ms
        )
        # Tiempo discreto >= 1 paso para garantizar que el agua nunca llegue instantaneamente.
        dt_sec = time_step_minutes * 60.0
        return max(1, round(transit_sec / dt_sec))

    @staticmethod
    def compute_utilization_pct(q_current_m3s: float, q_max_m3s: float) -> float:
        """Calcula el porcentaje de utilización (Q_current / Q_max) * 100."""
        if q_current_m3s < 0:
            raise ValueError(
                f"El caudal actual no puede ser negativo: {q_current_m3s}"
            )
        if q_max_m3s <= 0:
            raise ValueError(f"q_max_m3s debe ser > 0, se recibió {q_max_m3s}.")
        return (q_current_m3s / q_max_m3s) * 100.0

    @staticmethod
    def distribute_to_sources(
        total_runoff_m3s: float,
        source_nodes: list[Node],
        graph: DirectedGraph,
        mode: str = "equal",
        dry_weather_per_source_m3s: float = 0.0,
    ) -> HashTable[str, float]:
        """Reparte la escorrentía total entre las fuentes según el modo indicado."""
        if total_runoff_m3s < 0:
            raise ValueError("total_runoff_m3s debe ser >= 0.")
        if dry_weather_per_source_m3s < 0:
            raise ValueError("dry_weather_per_source_m3s debe ser >= 0.")
        if mode not in _VALID_SOURCE_MODES:
            raise ValueError(
                f"source_distribution_mode inválido: {mode!r}. "
                f"Válidos: {sorted(_VALID_SOURCE_MODES)}"
            )
        if not source_nodes:
            raise ValueError("La lista de nodos fuente no puede estar vacía.")

        allocation: HashTable[str, float] = HashTable()

        if mode == "equal":
            share = total_runoff_m3s / len(source_nodes)
            for node in source_nodes:
                allocation.put(node.node_id, share + dry_weather_per_source_m3s)
            return allocation

        # Modo "proportional_capacity": ponderado por suma de q_max de tuberías salientes
        capacities: list[float] = []
        total_cap = 0.0
        for node in source_nodes:
            cap = sum(p.q_max for p in graph.get_outgoing_pipes(node.node_id))
            capacities.append(cap)
            total_cap += cap

        if total_cap <= 0:
            share = total_runoff_m3s / len(source_nodes)
            for node in source_nodes:
                allocation.put(node.node_id, share + dry_weather_per_source_m3s)
            return allocation

        for node, cap in zip(source_nodes, capacities):
            share = total_runoff_m3s * (cap / total_cap)
            allocation.put(node.node_id, share + dry_weather_per_source_m3s)
        return allocation

    @staticmethod
    def compute_bifurcation_weights(
        outgoing_pipes: LinkedList[Pipe], mode: str = "proportional_qmax"
    ) -> HashTable[str, float]:
        """Calcula los pesos de reparto (suma == 1.0) para tuberías salientes."""
        if mode not in _VALID_BIFURCATION_MODES:
            raise ValueError(
                f"bifurcation_mode inválido: {mode!r}. "
                f"Válidos: {sorted(_VALID_BIFURCATION_MODES)}"
            )

        pipes = outgoing_pipes.to_list()
        weights: HashTable[str, float] = HashTable()
        if not pipes:
            return weights

        if mode == "equal":
            w = 1.0 / len(pipes)
            for pipe in pipes:
                weights.put(pipe.pipe_id, w)
            return weights

        # En bifurcaciones, proportional_qmax reparte segun capacidad relativa Q_max,i / sum(Q_max).
        total_qmax = sum(p.q_max for p in pipes)
        if total_qmax <= 0:
            w = 1.0 / len(pipes)
            for pipe in pipes:
                weights.put(pipe.pipe_id, w)
            return weights

        for pipe in pipes:
            weights.put(pipe.pipe_id, pipe.q_max / total_qmax)
        return weights
