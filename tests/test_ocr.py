"""Test d'intégration OCR : un PDF scanné (image sans couche texte) est reconnu."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from PIL import Image, ImageDraw

from gestion_pdf.application.scan_service import ScanService
from gestion_pdf.application.search_service import SearchService
from gestion_pdf.infrastructure.db.sqlite_index import SqliteIndex
from gestion_pdf.infrastructure.fs.crawler import FileCrawlerImpl
from gestion_pdf.infrastructure.ocr.tesseract_ocr import TesseractOcr
from gestion_pdf.infrastructure.pdf.mupdf_extractor import MupdfExtractor

pytestmark = pytest.mark.skipif(
    not Path("/usr/bin/tesseract").exists(), reason="tesseract non installé (hors conteneur)"
)


def _make_scanned_pdf(path: Path, text: str) -> Path:
    """PDF 'scanné' : le texte est rendu dans une image, pas de couche texte."""
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1200, 400), "white")
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), text, fill="black")
    img_path = path.with_suffix(".png")
    img.save(img_path)
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(pymupdf.Rect(50, 50, 545, 300), filename=str(img_path))
    doc.save(path)
    doc.close()
    img_path.unlink()
    return path


def test_ocr_recovers_text_from_scanned_pdf(tmp_path: Path) -> None:
    root = tmp_path / "scannes"
    _make_scanned_pdf(
        root / "scan_facture.pdf",
        "Facture numero ABC123 montant TTC 99 euros TVA 20 pourcent",
    )
    index = SqliteIndex(tmp_path / "index.db")
    scan = ScanService(
        crawler=FileCrawlerImpl(),
        extractor=MupdfExtractor(),
        ocr=TesseractOcr(),
        index=index,
        ocr_languages="eng",
        ocr_enabled=True,
    )
    stats = scan.scan(root)
    assert stats.ocr == 1
    hits = SearchService(index).search("ABC123")
    assert hits, "l'OCR doit retrouver le numéro de facture dans le PDF scanné"
