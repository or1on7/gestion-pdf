"""Tests du crawler de fichiers."""

from __future__ import annotations

from pathlib import Path

from conftest import make_pdf

from gestion_pdf.infrastructure.fs.crawler import FileCrawlerImpl


def test_iter_pdfs_finds_pdfs_and_excludes_git(pdf_tree: Path) -> None:
    crawler = FileCrawlerImpl()
    found = sorted(p.name for p in crawler.iter_pdfs(pdf_tree))
    assert found == ["facture_edf.pdf", "memo_rh.pdf"]


def test_detects_pdf_by_signature_without_extension(tmp_path: Path) -> None:
    weird = make_pdf(
        tmp_path / "rapport_sans_extension", "Rapport annuel 2025\nsommaire\nconclusion"
    )
    crawler = FileCrawlerImpl()
    found = list(crawler.iter_pdfs(tmp_path))
    assert weird in found


def test_detects_pdf_by_signature_even_with_txt_extension(tmp_path: Path) -> None:
    # F-SCAN-02 : détection par signature binaire, quelle que soit l'extension
    f = tmp_path / "fichier_renomme.txt"
    f.write_bytes(b"%PDF-1.4 ...")
    crawler = FileCrawlerImpl()
    assert list(crawler.iter_pdfs(tmp_path)) == [f]
