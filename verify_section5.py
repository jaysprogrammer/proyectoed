"""Script temporal de verificación rápida para la Sección 5 (GUI PySide6)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    if "--headless" in sys.argv:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    import PySide6  # noqa: F401
    from PySide6.QtWidgets import QApplication

    root = Path(__file__).resolve().parent
    req_text = (root / "requirements.txt").read_text(encoding="utf-8")
    assert "PySide6" in req_text, "requirements.txt debe incluir PySide6"

    from src.config.constants import NODE_COORDS
    from src.gui import MainWindow
    from src.gui.theme import THEME_DARK, THEME_LIGHT, get_palette

    assert len(NODE_COORDS) == 46, f"Se esperaban 46 coordenadas, hay {len(NODE_COORDS)}"
    assert len(set(NODE_COORDS.values())) == 46, "Existen coordenadas duplicadas en NODE_COORDS"

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(get_palette(THEME_LIGHT))
    dataset_path = root / "data" / "DataSetBicentenario.xlsx"
    window = MainWindow(dataset_path=dataset_path)

    for node in window._graph.get_all_nodes():
        assert node.node_id in NODE_COORDS, f"Nodo {node.node_id} sin coordenadas"

    assert window._network_canvas.scene_node_count() == 46
    assert window._network_canvas.scene_pipe_count() == 59

    # Seleccionar Escenario 3 (30 mm/h) y ejecutar
    window._control_panel.select_scenario_by_id(3)
    window.run_current_scenario()
    assert window.current_result is not None
    assert window.current_result.scenario.scenario_id == 3
    assert window.current_result.step_count() == 60

    # Navegar hacia adelante y retroceder en la LinkedList
    window.go_to_step(25)
    assert window._current_step_index == 25
    assert window.current_result.get_snapshot(25).step_index == 25
    table = window._inspector_panel._table
    assert table.rowCount() == 59
    for col in range(5):
        cell = table.item(0, col)
        assert cell is not None and cell.text().strip() != "", (
            f"Celda vacía en fila 0, columna {col}"
        )

    # Alternar Modo Oscuro y Modo Claro en vivo
    window.apply_theme("dark")
    assert window.current_theme == "dark"
    window.apply_theme("light")
    assert window.current_theme == "light"

    window.go_to_step(5)
    assert window._current_step_index == 5
    assert window.current_result.get_snapshot(5).step_index == 5

    # Selección de tubería y nodo
    window.handle_pipe_selected("P30")
    assert "P30" in window._inspector_panel._inspector_label.text()
    window.handle_node_selected("31")
    assert "31" in window._inspector_panel._inspector_label.text()

    # Ruta BFS hacia el sumidero '31'
    window.handle_path_to_sink("1", "bfs")
    status_msg = window.statusBar().currentMessage()
    assert "1 -> C -> 31" in status_msg, f"Ruta inesperada en statusBar: {status_msg}"

    window.close()
    app.quit()

    print("=== Verificación Sección 5: OK ===")
    print("PySide6 importable y listado en requirements.txt.")
    print("Grafo en NetworkCanvas: 46 nodos, 59 tuberías.")
    print("Escenario 3 simulado (60 pasos), navegación temporal y selección verificadas.")
    print(f"Ruta BFS verificada: {status_msg}")
    print("Para abrir la aplicación visualmente, ejecuta: python main.py")


if __name__ == "__main__":
    main()
