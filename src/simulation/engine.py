"""Motor discreto de simulación hidráulica y temporal."""

from __future__ import annotations

import math
from typing import Optional

from src.algorithms.queries import NetworkQueryService, classify_utilization
from src.config.constants import SINK_NODE_ID
from src.models.entities import NetworkDataset, Node, PrecipitationScenario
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
from src.structures import DirectedGraph, HashTable, LinkedList, PriorityQueue

_VALID_SOURCE_MODES = frozenset({"equal", "proportional_capacity"})
_VALID_BIFURCATION_MODES = frozenset({"proportional_qmax", "equal"})


class SimulationEngine:
    """Motor de simulación por pasos discretos con conservación exacta de masa."""

    def __init__(self, graph: DirectedGraph, dataset: NetworkDataset) -> None:
        self._graph = graph
        self._dataset = dataset
        self._query_service = NetworkQueryService(graph)

    @staticmethod
    def _validate_config(config: SimulationConfig) -> None:
        """Valida los parámetros de configuración de simulación."""
        if config.duration_minutes <= 0:
            raise ValueError("duration_minutes debe ser > 0.")
        if config.time_step_minutes <= 0:
            raise ValueError("time_step_minutes debe ser > 0.")
        if config.rain_duration_minutes is not None and config.rain_duration_minutes < 0:
            raise ValueError("rain_duration_minutes debe ser >= 0 o None.")
        if config.dry_weather_flow_per_source_m3s < 0:
            raise ValueError("dry_weather_flow_per_source_m3s debe ser >= 0.")
        if config.source_distribution_mode not in _VALID_SOURCE_MODES:
            raise ValueError(
                f"source_distribution_mode inválido: {config.source_distribution_mode!r}"
            )
        if config.bifurcation_mode not in _VALID_BIFURCATION_MODES:
            raise ValueError(
                f"bifurcation_mode inválido: {config.bifurcation_mode!r}"
            )
        if (
            config.reference_velocity_override_ms is not None
            and config.reference_velocity_override_ms <= 0
        ):
            raise ValueError("reference_velocity_override_ms debe ser > 0 o None.")

    def get_model_assumptions(self, config: SimulationConfig) -> dict[str, str]:
        """Documenta los supuestos hidráulicos y numéricos del modelo."""
        rain_desc = (
            f"Continua durante {config.duration_minutes} min"
            if config.rain_duration_minutes is None
            else f"Activa para 0 <= t < {config.rain_duration_minutes} min"
        )
        vel_desc = (
            f"Fija en {config.reference_velocity_override_ms:.3f} m/s"
            if config.reference_velocity_override_ms is not None
            else "V_i = Q_max,i / A_i (a tubo lleno sin recalcular Manning)"
        )
        return {
            "metodo_escorrentia": "Método Racional Q = 0.00278 * C * I * A",
            "reparto_fuentes": f"Modo '{config.source_distribution_mode}' entre las fuentes",
            "velocidad_referencia": vel_desc,
            "transito_discreto": (
                f"Pasos discretos >= 1 (dt = {config.time_step_minutes} min) "
                "mediante PriorityQueue Min-Heap"
            ),
            "bifurcaciones": f"Reparto '{config.bifurcation_mode}' entre tuberías salientes",
            "sobrecarga": (
                "Caudal transportado limitado a Q_max; exceso retenido temporalmente "
                "en el pozo origen sin pérdida de masa"
            ),
            "lluvia": rain_desc,
        }

    def run(
        self,
        scenario: PrecipitationScenario,
        config: Optional[SimulationConfig] = None,
    ) -> SimulationResult:
        """Ejecuta una simulación determinista completa para un escenario."""
        cfg = config if config is not None else SimulationConfig()
        self._validate_config(cfg)

        ordered_nodes: list[Node] = sorted(
            self._graph.get_all_nodes(), key=lambda n: n.node_id
        )
        source_nodes: list[Node] = sorted(
            self._graph.get_source_nodes(), key=lambda n: n.node_id
        )
        all_pipes = self._graph.get_all_pipes()

        transit_steps: HashTable[str, int] = HashTable()
        for pipe in all_pipes:
            steps = HydraulicCalculator.compute_transit_steps(
                pipe,
                cfg.time_step_minutes,
                velocity_override_ms=cfg.reference_velocity_override_ms,
            )
            transit_steps.put(pipe.pipe_id, steps)

        bifurcation_weights: HashTable[str, HashTable[str, float]] = HashTable()
        for node in ordered_nodes:
            if node.node_type != "sink":
                outgoing = self._graph.get_outgoing_pipes(node.node_id)
                weights = HydraulicCalculator.compute_bifurcation_weights(
                    outgoing, mode=cfg.bifurcation_mode
                )
                bifurcation_weights.put(node.node_id, weights)

        event_queue: PriorityQueue[FlowEvent] = PriorityQueue(is_max_heap=False)
        stored_by_node: HashTable[str, float] = HashTable()
        for node in ordered_nodes:
            stored_by_node.put(node.node_id, 0.0)

        in_transit_by_pipe: HashTable[str, float] = HashTable()
        for pipe in all_pipes:
            in_transit_by_pipe.put(pipe.pipe_id, 0.0)

        cumulative_inflow_m3 = 0.0
        cumulative_sink_discharge_m3 = 0.0
        total_in_transit_volume_m3 = 0.0

        history: LinkedList[SimulationSnapshot] = LinkedList()
        peak_utilization_pct = 0.0
        peak_utilization_pipe_id: Optional[str] = None
        max_overloaded_pipes_simultaneous = 0
        ever_overloaded_set: HashTable[str, bool] = HashTable()
        ever_overloaded_pipe_ids: list[str] = []
        peak_sink_inflow_m3s = 0.0
        max_mass_balance_error_m3 = 0.0
        final_stored_volume_m3 = 0.0

        num_steps = math.ceil(cfg.duration_minutes / cfg.time_step_minutes)
        dt_sec = cfg.time_step_minutes * 60.0

        for k in range(num_steps):
            t_k = float(k * cfg.time_step_minutes)
            arrivals_by_node: HashTable[str, float] = HashTable()
            for node in ordered_nodes:
                arrivals_by_node.put(node.node_id, 0.0)

            # 1. Llegadas desde la PriorityQueue propia (Min-Heap por arrival_step);
            # acumula volumenes de multiples tuberias en convergencias.
            while not event_queue.is_empty() and event_queue.peek()[0] <= k:
                _, event = event_queue.pop()
                prev_arr = arrivals_by_node.get(event.target_node, 0.0) or 0.0
                arrivals_by_node.put(event.target_node, prev_arr + event.volume_m3)

                prev_pipe_transit = in_transit_by_pipe.get(event.pipe_id, 0.0) or 0.0
                in_transit_by_pipe.put(
                    event.pipe_id, max(0.0, prev_pipe_transit - event.volume_m3)
                )
                total_in_transit_volume_m3 = max(
                    0.0, total_in_transit_volume_m3 - event.volume_m3
                )

            # 2. Inyección de caudales en fuentes
            rain_active = (
                cfg.rain_duration_minutes is None or t_k < cfg.rain_duration_minutes
            )
            active_intensity = scenario.intensity_mm_h if rain_active else 0.0

            total_runoff_m3s = HydraulicCalculator.compute_rational_runoff(
                self._dataset.basin.runoff_coefficient,
                active_intensity,
                self._dataset.basin.area_ha,
            )
            source_flows = HydraulicCalculator.distribute_to_sources(
                total_runoff_m3s,
                source_nodes,
                self._graph,
                mode=cfg.source_distribution_mode,
                dry_weather_per_source_m3s=cfg.dry_weather_flow_per_source_m3s,
            )
            for src in source_nodes:
                q_s = source_flows.get(src.node_id, 0.0) or 0.0
                v_in = q_s * dt_sec
                prev_arr = arrivals_by_node.get(src.node_id, 0.0) or 0.0
                arrivals_by_node.put(src.node_id, prev_arr + v_in)
                cumulative_inflow_m3 += v_in

            # 3. Procesamiento de cada nodo en orden determinista
            pipe_states: HashTable[str, PipeState] = HashTable()
            node_states: HashTable[str, NodeState] = HashTable()
            pipe_demanded_flows: HashTable[str, float] = HashTable()
            sink_inflow_m3s = 0.0
            step_overloaded_count = 0

            for node in ordered_nodes:
                u = node.node_id
                v_arrival = arrivals_by_node.get(u, 0.0) or 0.0
                v_stored_prev = stored_by_node.get(u, 0.0) or 0.0
                v_avail = v_stored_prev + v_arrival
                stored_by_node.put(u, 0.0)

                if node.node_type == "sink":
                    cumulative_sink_discharge_m3 += v_avail
                    q_sink = v_avail / dt_sec
                    if u == SINK_NODE_ID or sink_inflow_m3s == 0.0:
                        sink_inflow_m3s += q_sink
                    node_states.put(
                        u,
                        NodeState(
                            node_id=u,
                            node_type=node.node_type,
                            inflow_m3s=q_sink,
                            outflow_m3s=q_sink,
                            stored_volume_m3=0.0,
                            cumulative_discharge_m3=cumulative_sink_discharge_m3,
                        ),
                    )
                    continue

                outgoing = self._graph.get_outgoing_pipes(u)
                weights = bifurcation_weights.get(u)
                v_sent_total = 0.0

                for pipe in outgoing:
                    w = (
                        (weights.get(pipe.pipe_id, 0.0) or 0.0)
                        if weights is not None
                        else 0.0
                    )
                    v_demanded = v_avail * w
                    q_demanded = v_demanded / dt_sec
                    v_max = pipe.q_max * dt_sec

                    if v_demanded > v_max:
                        # Sobrecarga (> 100%): la tuberia transporta hasta Q_max y el exceso
                        # se retiene en el pozo origen para conservar exactamente la masa.
                        v_sent = v_max
                        v_excess = v_demanded - v_max
                        prev_stored = stored_by_node.get(u, 0.0) or 0.0
                        stored_by_node.put(u, prev_stored + v_excess)
                    else:
                        v_sent = v_demanded
                        v_excess = 0.0

                    q_transported = v_sent / dt_sec
                    v_sent_total += v_sent

                    utilization_pct = HydraulicCalculator.compute_utilization_pct(
                        q_demanded, pipe.q_max
                    )
                    category = classify_utilization(utilization_pct)
                    is_overloaded = utilization_pct > 100.0

                    if is_overloaded:
                        step_overloaded_count += 1
                        if not ever_overloaded_set.contains(pipe.pipe_id):
                            ever_overloaded_set.put(pipe.pipe_id, True)
                            ever_overloaded_pipe_ids.append(pipe.pipe_id)

                    if utilization_pct > peak_utilization_pct:
                        peak_utilization_pct = utilization_pct
                        peak_utilization_pipe_id = pipe.pipe_id

                    if v_sent > 0.0:
                        t_steps = transit_steps.get(pipe.pipe_id, 1) or 1
                        arrival_step = k + t_steps
                        event_queue.push(
                            float(arrival_step),
                            FlowEvent(
                                arrival_step=arrival_step,
                                pipe_id=pipe.pipe_id,
                                from_node=u,
                                target_node=pipe.to_node,
                                volume_m3=v_sent,
                            ),
                        )
                        prev_tr = in_transit_by_pipe.get(pipe.pipe_id, 0.0) or 0.0
                        in_transit_by_pipe.put(pipe.pipe_id, prev_tr + v_sent)
                        total_in_transit_volume_m3 += v_sent

                    pipe_demanded_flows.put(pipe.pipe_id, q_demanded)
                    pipe_states.put(
                        pipe.pipe_id,
                        PipeState(
                            pipe_id=pipe.pipe_id,
                            q_demanded_m3s=q_demanded,
                            q_transported_m3s=q_transported,
                            q_max_m3s=pipe.q_max,
                            utilization_pct=utilization_pct,
                            excess_volume_m3=v_excess,
                            volume_in_transit_m3=(
                                in_transit_by_pipe.get(pipe.pipe_id, 0.0) or 0.0
                            ),
                            color_name=category["name"],
                            color_hex=category["hex"],
                            status_label=category["label"],
                            is_overloaded=is_overloaded,
                        ),
                    )

                new_stored = stored_by_node.get(u, 0.0) or 0.0
                node_states.put(
                    u,
                    NodeState(
                        node_id=u,
                        node_type=node.node_type,
                        inflow_m3s=v_avail / dt_sec,
                        outflow_m3s=v_sent_total / dt_sec,
                        stored_volume_m3=new_stored,
                        cumulative_discharge_m3=0.0,
                    ),
                )

            # 4. Clasificacion de criticas, chequeo de masa e historial en LinkedList propia
            critical_pipes = self._query_service.classify_critical_pipes(
                pipe_demanded_flows
            )
            total_stored_volume_m3 = sum(
                stored_by_node.get(n.node_id, 0.0) or 0.0 for n in ordered_nodes
            )
            accounted = (
                cumulative_sink_discharge_m3
                + total_stored_volume_m3
                + total_in_transit_volume_m3
            )
            balance_error_m3 = abs(cumulative_inflow_m3 - accounted)
            mass_balance = MassBalanceCheck(
                cumulative_inflow_m3=cumulative_inflow_m3,
                cumulative_sink_discharge_m3=cumulative_sink_discharge_m3,
                total_stored_volume_m3=total_stored_volume_m3,
                total_in_transit_volume_m3=total_in_transit_volume_m3,
                balance_error_m3=balance_error_m3,
                is_conserved=balance_error_m3 <= 1e-6,
            )

            if step_overloaded_count > max_overloaded_pipes_simultaneous:
                max_overloaded_pipes_simultaneous = step_overloaded_count
            if sink_inflow_m3s > peak_sink_inflow_m3s:
                peak_sink_inflow_m3s = sink_inflow_m3s
            if balance_error_m3 > max_mass_balance_error_m3:
                max_mass_balance_error_m3 = balance_error_m3
            final_stored_volume_m3 = total_stored_volume_m3

            history.append(
                SimulationSnapshot(
                    step_index=k,
                    time_minutes=t_k,
                    active_rain_intensity_mm_h=active_intensity,
                    pipe_states=pipe_states,
                    node_states=node_states,
                    critical_pipes=critical_pipes,
                    overloaded_count=step_overloaded_count,
                    sink_inflow_m3s=sink_inflow_m3s,
                    total_stored_volume_m3=total_stored_volume_m3,
                    mass_balance=mass_balance,
                )
            )

        return SimulationResult(
            scenario=scenario,
            config=cfg,
            history=history,
            peak_utilization_pct=peak_utilization_pct,
            peak_utilization_pipe_id=peak_utilization_pipe_id,
            max_overloaded_pipes_simultaneous=max_overloaded_pipes_simultaneous,
            ever_overloaded_pipe_ids=ever_overloaded_pipe_ids,
            peak_sink_inflow_m3s=peak_sink_inflow_m3s,
            total_inflow_volume_m3=cumulative_inflow_m3,
            total_sink_discharge_m3=cumulative_sink_discharge_m3,
            final_stored_volume_m3=final_stored_volume_m3,
            final_in_transit_volume_m3=total_in_transit_volume_m3,
            max_mass_balance_error_m3=max_mass_balance_error_m3,
            assumptions=self.get_model_assumptions(cfg),
        )
