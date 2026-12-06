"""Pruebas unitarias para el comparador de 5 escenarios y generador de reportes (Seccion 6)."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from src.models.entities import NetworkDataset
from src.reporting import ReportGenerator, ScenarioComparator
from src.simulation import SimulationConfig, SimulationEngine


def test_scenario_comparator_all_five_scenarios(
    engine: SimulationEngine, dataset: NetworkDataset
) -> None:
    """Valida comparativa de 5 escenarios, deteccion del mas exigente y ranking global."""
    comparator = ScenarioComparator(engine)
    with pytest.raises(ValueError):
        comparator.compare_all([])

    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    summary = comparator.compare_all(dataset.scenarios, cfg)

    assert len(summary.rows) == 5
    assert all(r.is_mass_conserved for r in summary.rows)
    assert summary.rows[0].first_overload_time_min is None
    assert summary.most_demanding_scenario_id == 5

    crit = summary.most_critical_pipes_overall
    assert len(crit) > 0
    for a, b in zip(crit, crit[1:]):
        assert a[1] >= b[1]


def test_report_generator_markdown_and_csv_exports(
    engine: SimulationEngine, dataset: NetworkDataset, tmp_path: Path
) -> None:
    """Valida exportacion a Markdown y CSV en tmp_path con conteo exacto de filas."""
    cfg = SimulationConfig(duration_minutes=60, time_step_minutes=1)
    summary = ScenarioComparator(engine).compare_all(dataset.scenarios, cfg)

    gen = ReportGenerator(output_dir=tmp_path)
    md_path = gen.export_markdown(summary)
    csv_comp_path = gen.export_csv(summary)
    res5 = summary.results_by_scenario.get(5)
    assert res5 is not None
    csv_series_path = gen.export_single_scenario_csv(res5)

    for p in (md_path, csv_comp_path, csv_series_path):
        assert p.exists() and p.stat().st_size > 0

    md_text = md_path.read_text(encoding="utf-8")
    for kw in ("Punta Canoa", "31", "Supuestos del Modelo Hidráulico", "Dry weather", "Extreme rain"):
        assert kw in md_text

    with csv_comp_path.open("r", encoding="utf-8-sig", newline="") as fh:
        comp_rows = list(csv.DictReader(fh))
    assert len(comp_rows) == 5

    with csv_series_path.open("r", encoding="utf-8-sig", newline="") as fh:
        series_rows = list(csv.DictReader(fh))
    assert len(series_rows) == 60
