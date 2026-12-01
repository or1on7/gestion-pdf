"""Fixtures communes : arborescence temporaire avec de vrais PDF générés."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest


def make_pdf(path: Path, text: str, title: str | None = None) -> Path:
    """Crée un vrai PDF avec une couche texte (via PyMuPDF)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    if title:
        doc.set_metadata({"title": title, "author": "Tests"})
    doc.save(path)
    doc.close()
    return path


@pytest.fixture()
def pdf_tree(tmp_path: Path) -> Path:
    """Arborescence de test : 2 PDF + 1 fichier texte + un dossier .git ignoré."""
    root = tmp_path / "docs"
    facture_txt = (
        "Facture n° FA-2026-0142\nMontant TTC 120,50 €\nTVA 20%\n"
        "IBAN FR76 3000 6000 0112 3456 7890 189\nDate : 14/03/2026"
    )
    make_pdf(root / "facture_edf.pdf", facture_txt)
    make_pdf(
        root / "sub" / "memo_rh.pdf",
        "Mémo interne\nObjet : réunion du lundi\nParticipants : équipe RH",
        title="Mémo RH",
    )
    (root / "notes.txt").write_text(
        "ceci n'est pas un pdf mais contient %PDF- dans le texte", encoding="utf-8"
    )
    (root / ".git" / "ignored.pdf").parent.mkdir(parents=True, exist_ok=True)
    make_pdf(root / ".git" / "ignored.pdf", "ne doit pas être scanné")
    return root
