"""Punto de entrada principal de la aplicación Ciudad Bicentenario SWMM."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path


def _check_dependencies() -> list[str]:
    """Verifica que PySide6, openpyxl y matplotlib estén disponibles."""
    missing: list[str] = []
    for pkg in ("PySide6", "openpyxl", "matplotlib"):
        try:
            importlib.import_module(pkg)
        except ImportError:
            missing.append(pkg)
    return missing


def main() -> int:
    # Validar dependencias antes de importar la GUI para dar un mensaje claro si faltan.
    missing = _check_dependencies()
    if missing:
        print(
            f"ERROR: Faltan dependencias obligatorias: {', '.join(missing)}.\n"
            "Por favor ejecuta en la terminal de Python:\n"
            "  python -m pip install -r requirements.txt\n"
            "para poder ejecutar y visualizar la aplicación."
        )
        return 1

    from PySide6.QtWidgets import QApplication

    from src.gui import MainWindow
    from src.gui.theme import THEME_LIGHT, get_app_stylesheet, get_palette

    app = QApplication(sys.argv)
    # Forzar estilo Fusion para evitar herencia de paleta oscura del sistema operativo.
    app.setStyle("Fusion")
    app.setPalette(get_palette(THEME_LIGHT))
    app.setStyleSheet(get_app_stylesheet(THEME_LIGHT))

    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    window = MainWindow(dataset_path=dataset_path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
