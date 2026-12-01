"""Application Qt (PySide6) : fenêtre principale et boucle d'événements."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def run_gui() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("gestion-pdf")
    window = MainWindow()
    window.show()
    return app.exec()
