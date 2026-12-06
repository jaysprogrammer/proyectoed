"""Generador de reportes técnicos exportables en Markdown (.md) y CSV (.csv)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.reporting.comparator import ScenarioComparisonRow, ScenarioComparisonSummary
from src.simulation.models import SimulationResult, SimulationSnapshot


def _fmt_opt(val: Optional[float], decimals: int = 1) -> str:
    """Formatea un flotante opcional sin lanzar TypeError si es None."""
    if val is None:
        return "N/A"
    return f"{val:.{decimals}f}"


class ReportGenerator:
    """Genera reportes comparativos y series temporales en Markdown y CSV."""

    def __init__(self, output_dir: str | Path = "reports") -> None:
        self.output_dir = Path(output_dir)

    def _resolve_path(
        self, filepath: Optional[str | Path], default_prefix: str, ext: str
    ) -> Path:
        if filepath is not None:
            target = Path(filepath)
        else:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            target = self.output_dir / f"{default_prefix}_{ts}.{ext}"
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def export_markdown(
        self,
        summary: ScenarioComparisonSummary,
        filepath: Optional[str | Path] = None,
    ) -> Path:
        """Exporta el reporte técnico completo de los 5 escenarios en Markdown UTF-8."""
        target = self._resolve_path(filepath, "reporte_bicentenario", "md")
        cfg = summary.config
        rain_str = (
            f"Continua ({cfg.duration_minutes} min)"
            if cfg.rain_duration_minutes is None
            else f"{cfg.rain_duration_minutes} min"
        )

        lines: list[str] = [
            "# Reporte Técnico Hidráulico — Ciudad Bicentenario (SWMM)",
            "",
            f"- **Fecha de generación:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "- **Punto de descarga:** Sumidero `'31'` — PTAR Punta Canoa",
            f"- **Duración de simulación:** {cfg.duration_minutes} min (Δt = {cfg.time_step_minutes} min)",
            f"- **Duración de lluvia:** {rain_str}",
            f"- **Distribución en fuentes:** `{cfg.source_distribution_mode}`",
            f"- **Distribución en bifurcaciones:** `{cfg.bifurcation_mode}`",
            "",
            "## 1. Tabla Comparativa de los 5 Escenarios",
            "",
            "| Esc. | Condición | Intensidad (mm/h) | Entrada (m³) | Descarga PTAR '31' (m³) | "
            "Pico Q '31' (m³/s) | Almac. Pozos (m³) | Pico Uso (%) | Tubería Pico | "
            "Sobrecargadas (hist.) | 1ra Sobrecarga (min) | Llegada '31' (min) | Masa |",
            "| :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | :---: |",
        ]

        most_row: Optional[ScenarioComparisonRow] = None
        for r in summary.rows:
            if r.scenario_id == summary.most_demanding_scenario_id:
                most_row = r
            pipe_peak = r.peak_utilization_pipe_id or "N/A"
            masa = "OK" if r.is_mass_conserved else f"Err {r.max_mass_balance_error_m3:.2e}"
            lines.append(
                f"| {r.scenario_id} | {r.condition} | {r.intensity_mm_h:.1f} | "
                f"{r.total_inflow_volume_m3:.2f} | {r.total_sink_discharge_m3:.2f} | "
                f"{r.peak_sink_inflow_m3s:.4f} | {r.final_stored_volume_m3:.2f} | "
                f"{r.peak_utilization_pct:.2f}% | {pipe_peak} | "
                f"{r.total_ever_overloaded_pipes} | {_fmt_opt(r.first_overload_time_min)} | "
                f"{_fmt_opt(r.first_sink_arrival_time_min)} | {masa} |"
            )

        lines.extend(["", "## 2. Escenario de Mayor Exigencia", ""])
        if most_row is not None:
            lines.extend(
                [
                    f"- **Escenario más crítico:** Escenario {most_row.scenario_id} — "
                    f"**{most_row.condition}** ({most_row.intensity_mm_h:.1f} mm/h).",
                    f"- **Pico máximo de utilización:** {most_row.peak_utilization_pct:.2f}% "
                    f"(tubería `{most_row.peak_utilization_pipe_id or 'N/A'}`).",
                    f"- **Volumen acumulado en pozos por sobrecarga:** {most_row.final_stored_volume_m3:.2f} m³ "
                    f"de un total de entrada de {most_row.total_inflow_volume_m3:.2f} m³.",
                    f"- **Tuberías sobrecargadas (>100%):** {most_row.total_ever_overloaded_pipes} "
                    f"(máximo simultáneo: {most_row.max_overloaded_simultaneous}).",
                    f"- **Descarga total en PTAR '31':** {most_row.total_sink_discharge_m3:.2f} m³.",
                ]
            )

        lines.extend(["", "## 3. Top Tuberías Críticas Globales", ""])
        lines.extend(
            [
                "| Puesto | Tubería | Máx. Utilización (%) | Escenarios Sobrecargada |",
                "| :---: | :---: | ---: | ---: |",
            ]
        )
        for idx, (pid, max_pct, ov_cnt) in enumerate(summary.most_critical_pipes_overall, start=1):
            lines.append(f"| {idx} | {pid} | {max_pct:.2f}% | {ov_cnt} |")

        # Detalle en el paso de mayor sobrecarga del escenario más exigente
        most_result = summary.results_by_scenario.get(summary.most_demanding_scenario_id)
        if most_result is not None and most_result.step_count() > 0:
            peak_snap: Optional[SimulationSnapshot] = None
            for snap in most_result.history:
                if peak_snap is None or snap.overloaded_count > peak_snap.overloaded_count:
                    peak_snap = snap
            if peak_snap is not None:
                lines.extend(
                    [
                        "",
                        f"### Detalle en el paso de mayor sobrecarga (Escenario {summary.most_demanding_scenario_id}, "
                        f"t = {peak_snap.time_minutes:.1f} min, {peak_snap.overloaded_count} sobrecargadas)",
                        "",
                        "| Tubería | Tramo | Caudal (m³/s) | Qmax (m³/s) | Utilización (%) | Estado |",
                        "| :---: | :---: | ---: | ---: | ---: | :--- |",
                    ]
                )
                for rec in peak_snap.critical_pipes[:15]:
                    lines.append(
                        f"| {rec.pipe.pipe_id} | {rec.pipe.from_node}→{rec.pipe.to_node} | "
                        f"{rec.flow_m3s:.4f} | {rec.pipe.q_max:.4f} | "
                        f"{rec.utilization_pct:.2f}% | {rec.status_label} |"
                    )

        lines.extend(["", "## 4. Supuestos del Modelo Hidráulico", ""])
        for key, desc in summary.assumptions.items():
            lines.append(f"- **{key}:** {desc}")

        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return target

    def export_csv(
        self,
        summary: ScenarioComparisonSummary,
        filepath: Optional[str | Path] = None,
    ) -> Path:
        """Exporta la tabla comparativa de los escenarios en CSV (utf-8-sig)."""
        target = self._resolve_path(filepath, "comparativa_escenarios", "csv")
        headers = [
            "scenario_id",
            "condition",
            "intensity_mm_h",
            "total_inflow_volume_m3",
            "total_sink_discharge_m3",
            "peak_sink_inflow_m3s",
            "final_stored_volume_m3",
            "final_in_transit_volume_m3",
            "peak_utilization_pct",
            "peak_utilization_pipe_id",
            "max_overloaded_simultaneous",
            "total_ever_overloaded_pipes",
            "first_overload_time_min",
            "first_sink_arrival_time_min",
            "max_mass_balance_error_m3",
            "is_mass_conserved",
        ]
        # utf-8-sig agrega BOM para compatibilidad directa de tildes con Excel en Windows.
        with target.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(headers)
            for r in summary.rows:
                writer.writerow(
                    [
                        r.scenario_id,
                        r.condition,
                        f"{r.intensity_mm_h:.2f}",
                        f"{r.total_inflow_volume_m3:.4f}",
                        f"{r.total_sink_discharge_m3:.4f}",
                        f"{r.peak_sink_inflow_m3s:.6f}",
                        f"{r.final_stored_volume_m3:.4f}",
                        f"{r.final_in_transit_volume_m3:.4f}",
                        f"{r.peak_utilization_pct:.4f}",
                        r.peak_utilization_pipe_id or "N/A",
                        r.max_overloaded_simultaneous,
                        r.total_ever_overloaded_pipes,
                        _fmt_opt(r.first_overload_time_min),
                        _fmt_opt(r.first_sink_arrival_time_min),
                        f"{r.max_mass_balance_error_m3:.6e}",
                        r.is_mass_conserved,
                    ]
                )
        return target

    def export_single_scenario_csv(
        self,
        result: SimulationResult,
        filepath: Optional[str | Path] = None,
    ) -> Path:
        """Exporta la serie temporal paso a paso de un escenario en CSV (utf-8-sig)."""
        target = self._resolve_path(
            filepath, f"serie_escenario_{result.scenario.scenario_id}", "csv"
        )
        headers = [
            "step_index",
            "time_minutes",
            "active_rain_intensity_mm_h",
            "sink_inflow_m3s",
            "total_stored_volume_m3",
            "overloaded_count",
            "cumulative_inflow_m3",
            "cumulative_sink_discharge_m3",
            "balance_error_m3",
        ]
        # utf-8-sig agrega BOM para compatibilidad directa de tildes con Excel en Windows.
        with target.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(headers)
            for snap in result.history:
                mb = snap.mass_balance
                writer.writerow(
                    [
                        snap.step_index,
                        f"{snap.time_minutes:.2f}",
                        f"{snap.active_rain_intensity_mm_h:.2f}",
                        f"{snap.sink_inflow_m3s:.6f}",
                        f"{snap.total_stored_volume_m3:.4f}",
                        snap.overloaded_count,
                        f"{mb.cumulative_inflow_m3:.4f}",
                        f"{mb.cumulative_sink_discharge_m3:.4f}",
                        f"{mb.balance_error_m3:.6e}",
                    ]
                )
        return target
