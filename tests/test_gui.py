"""Tests de la GUI (headless, QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

from pathlib import Path

from conftest import make_pdf

from gestion_pdf.application.classify_service import ClassifyService
from gestion_pdf.application.scan_service import ScanService
from gestion_pdf.config import AppConfig, default_topics_path
from gestion_pdf.gui.main_window import MainWindow
from gestion_pdf.infrastructure.classifier.rules_classifier import RulesClassifier
from gestion_pdf.infrastructure.fs.crawler import FileCrawlerImpl
from gestion_pdf.infrastructure.ocr.tesseract_ocr import TesseractOcr
from gestion_pdf.infrastructure.pdf.mupdf_extractor import MupdfExtractor


def _make_window(tmp_path: Path) -> MainWindow:
    cfg = AppConfig(db_path=tmp_path / "gui.db", topics_path=default_topics_path())
    return MainWindow(cfg)


def test_main_window_builds(qtbot, tmp_path: Path) -> None:
    win = _make_window(tmp_path)
    qtbot.addWidget(win)
    assert "gestion-pdf" in win.windowTitle()
    assert win.table.columnCount() == 6  # Aperçu (vignette) + 5 colonnes
    assert win.topic_filter.count() == 1  # « Tous les sujets »
    assert win.dir_filter.count() == 1  # « Tous les dossiers »


def test_search_filters_and_thumbnail(qtbot, tmp_path: Path) -> None:
    """Scan → recherche → filtre par sujet → la table affiche une vignette."""
    root = tmp_path / "docs"
    make_pdf(
        root / "a.pdf",
        "Facture n° FA-1 TVA 20% montant TTC 10 euros IBAN FR76 3000 6000 0112 3456 7890 189",
    )
    make_pdf(root / "b.pdf", "Mémo interne objet réunion participants équipe")

    win = _make_window(tmp_path)
    qtbot.addWidget(win)
    scan = ScanService(
        crawler=FileCrawlerImpl(),
        extractor=MupdfExtractor(),
        ocr=TesseractOcr(),
        index=win._index,
        ocr_enabled=False,
    )
    scan.scan(root)
    ClassifyService(win._index, RulesClassifier(default_topics_path())).classify_all()

    win.search_edit.setText("facture OR mémo")
    win._search()
    assert win.table.rowCount() == 2
    # vignette présente (icône non nulle) sur la 1ʳᵉ ligne
    icon_item = win.table.item(0, 0)
    assert icon_item is not None and not icon_item.icon().isNull()

    # filtre par sujet « Facture » → 1 seule ligne
    idx = win.topic_filter.findText("Facture")
    assert idx >= 0
    win.topic_filter.setCurrentIndex(idx)
    assert win.table.rowCount() == 1
    assert "a.pdf" in win.table.item(0, 1).text()
