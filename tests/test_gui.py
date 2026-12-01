"""Test smoke de la GUI (headless, QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

from gestion_pdf.gui.main_window import MainWindow


def test_main_window_builds(qtbot) -> None:
    win = MainWindow()
    qtbot.addWidget(win)
    assert "gestion-pdf" in win.windowTitle()
    assert win.table.columnCount() == 5
