"""Test d'intégration du scan : vrais PDF + crawler + index + recherche."""

from __future__ import annotations

from pathlib import Path

from gestion_pdf.application.classify_service import ClassifyService
from gestion_pdf.application.scan_service import ScanService
from gestion_pdf.application.search_service import SearchService
from gestion_pdf.config import default_topics_path
from gestion_pdf.infrastructure.classifier.rules_classifier import RulesClassifier
from gestion_pdf.infrastructure.db.sqlite_index import SqliteIndex
from gestion_pdf.infrastructure.fs.crawler import FileCrawlerImpl
from gestion_pdf.infrastructure.ocr.tesseract_ocr import TesseractOcr
from gestion_pdf.infrastructure.pdf.mupdf_extractor import MupdfExtractor


def test_scan_then_search_and_classify(pdf_tree: Path, tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    events: list[object] = []
    scan = ScanService(
        crawler=FileCrawlerImpl(),
        extractor=MupdfExtractor(),
        ocr=TesseractOcr(),
        index=index,
        ocr_enabled=False,  # les PDF de test ont une couche texte
        on_event=events.append,
    )
    stats = scan.scan(pdf_tree)
    assert stats.total == 2 and stats.processed == 2 and stats.errors == 0

    hits = SearchService(index).search("facture")
    assert any("facture_edf.pdf" in str(h.path) for h in hits)

    clf = ClassifyService(index, RulesClassifier(default_topics_path(), min_confidence=0.5))
    topics = clf.classify_all()
    labels = {p.name: t.label for p, t in topics.items()}
    assert labels["facture_edf.pdf"] == "Facture"
    assert labels["memo_rh.pdf"] == "Mémo"

    # les événements de progression ont été émis
    kinds = {type(e).__name__ for e in events}
    assert {"ScanStarted", "DocumentProcessed", "ScanFinished"} <= kinds


def test_rescan_is_incremental(pdf_tree: Path, tmp_path: Path) -> None:
    """F-SCAN-07 : un 2ᵉ scan ne ré-extrait pas les fichiers inchangés."""
    index = SqliteIndex(tmp_path / "index.db")

    class CountingExtractor(MupdfExtractor):
        calls = 0

        def extract(self, path, passwords=None):  # type: ignore[no-untyped-def]
            CountingExtractor.calls += 1
            return super().extract(path, passwords=passwords)

    def make_scan() -> ScanService:
        return ScanService(
            crawler=FileCrawlerImpl(),
            extractor=CountingExtractor(),
            ocr=TesseractOcr(),
            index=index,
            ocr_enabled=False,
        )

    make_scan().scan(pdf_tree)
    assert CountingExtractor.calls == 2
    make_scan().scan(pdf_tree)  # même contenu → aucun ré-extrait
    assert CountingExtractor.calls == 2
    hits = SearchService(index).search("facture")
    assert len(hits) >= 1
