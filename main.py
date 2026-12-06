"""Punto de entrada principal de la aplicación Ciudad Bicentenario SWMM."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "ERROR: PySide6 no está instalado.\n"
            "Por favor ejecuta en la terminal de Python:\n"
            "  pip install -r requirements.txt\n"
            "para poder visualizar la interfaz gráfica de la aplicación."
        )
        return 1

    from src.gui import MainWindow
    from src.gui.theme import THEME_LIGHT, get_app_stylesheet, get_palette

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(get_palette(THEME_LIGHT))
    app.setStyleSheet(get_app_stylesheet(THEME_LIGHT))

    dataset_path = Path(__file__).resolve().parent / "data" / "DataSetBicentenario.xlsx"
    window = MainWindow(dataset_path=dataset_path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
