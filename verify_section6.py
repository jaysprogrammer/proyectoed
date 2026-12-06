"""Script temporal de verificación rápida para la Sección 6."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


def main() -> None:
    if "--headless" in sys.argv:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    from src.data.loader import DatasetLoader
    from src.gui.comparison_window import ComparisonWindow
    from src.gui.theme import THEME_DARK, THEME_LIGHT, get_palette
    from src.reporting import ReportGenerator, ScenarioComparator
    from src.simulation import SimulationConfig, SimulationEngine
    from src.structures import DirectedGraph

    root = Path(__file__).resolve().parent
    dataset = DatasetLoader(root / "data" / "DataSetBicentenario.xlsx").load()
    graph = DirectedGraph.build_from_dataset(dataset)
    engine = SimulationEngine(graph, dataset)
    config = SimulationConfig(duration_minutes=60, time_step_minutes=1)

    # 1. Comparador de los 5 escenarios
    summary = ScenarioComparator(engine).compare_all(dataset.scenarios, config)
    assert len(summary.rows) == 5
    assert [r.scenario_id for r in summary.rows] == [1, 2, 3, 4, 5]
    assert all(r.is_mass_conserved and r.max_mass_balance_error_m3 <= 1e-6 for r in summary.rows)

    row1 = summary.rows[0]
    assert row1.first_overload_time_min is None
    assert row1.total_ever_overloaded_pipes == 0
    assert row1.peak_utilization_pct == 0.0
    assert summary.most_demanding_scenario_id == 5

    crit = summary.most_critical_pipes_overall
    assert len(crit) > 0
    for a, b in zip(crit, crit[1:]):
        assert a[1] >= b[1], "most_critical_pipes_overall debe estar ordenado descendente"

    # 2. Generador de reportes (.md y .csv)
    with tempfile.TemporaryDirectory() as tmp_dir:
        gen = ReportGenerator(output_dir=tmp_dir)
        md_path = gen.export_markdown(summary)
        csv_comp_path = gen.export_csv(summary)
        res5 = summary.results_by_scenario.get(5)
        assert res5 is not None
        csv_series_path = gen.export_single_scenario_csv(res5)

        for p in (md_path, csv_comp_path, csv_series_path):
            assert p.exists() and p.stat().st_size > 0, f"Archivo vacío o faltante: {p}"

        md_text = md_path.read_text(encoding="utf-8")
        for kw in ("Punta Canoa", "31", "100", "Dry weather", "Extreme rain"):
            assert kw in md_text, f"Falta palabra clave {kw!r} en reporte Markdown"

    # 3. Ventana comparativa (Light y Dark)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(get_palette(THEME_LIGHT))

    dlg = ComparisonWindow(summary, theme_mode=THEME_LIGHT)
    dlg.apply_theme(THEME_DARK)
    assert dlg._comp_table.rowCount() == 5
    for r_i in range(5):
        for c_i in range(dlg._comp_table.columnCount()):
            item = dlg._comp_table.item(r_i, c_i)
            assert item is not None and item.text().strip() != ""
    dlg.close()
    app.quit()

    print("=== Verificación Sección 6: OK ===")
    print(f"Escenario más exigente: {summary.most_demanding_scenario_id} (100 mm/h)")
    print(f"Top 3 tuberías globales: {crit[:3]}")
    print("Reportes .md / .csv y ComparisonWindow (Light/Dark + Matplotlib) verificados.")


if __name__ == "__main__":
    main()
