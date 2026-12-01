"""Tests de l'index SQLite FTS5 (recherche insensible aux accents)."""

from __future__ import annotations

from pathlib import Path

from gestion_pdf.domain.entities import PdfDocument, TopicLabel
from gestion_pdf.infrastructure.db.sqlite_index import SqliteIndex


def _doc(path: Path, pages: dict[int, str]) -> PdfDocument:
    return PdfDocument(path=path, sha256="abc", size=10, pages=len(pages), text_by_page=pages)


def test_search_matches_and_snippet(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    index.upsert_document(_doc(Path("/tmp/a.pdf"), {1: "Facture n° FA-1, montant TTC 100 €"}))
    hits = index.search("facture")
    assert len(hits) == 1
    assert hits[0].page == 1
    assert ">>>" in hits[0].snippet and "<<<" in hits[0].snippet


def test_search_is_accent_insensitive(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    index.upsert_document(_doc(Path("/tmp/b.pdf"), {1: "Décision actée en réunion"}))
    # « decision » (sans accent) doit retrouver « Décision »
    hits = index.search("decision")
    assert len(hits) == 1


def test_search_supports_boolean_and_phrase(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    index.upsert_document(_doc(Path("/tmp/c.pdf"), {1: "rapport annuel et contrat signé"}))
    index.upsert_document(_doc(Path("/tmp/d.pdf"), {1: "rapport mensuel seul"}))
    hits = index.search('rapport AND "contrat signé"')
    assert [h.path.name for h in hits] == ["c.pdf"]


def test_topic_roundtrip(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    p = Path("/tmp/e.pdf")
    index.upsert_document(_doc(p, {1: "texte"}))
    index.set_topic(p, TopicLabel(label="Facture", score=0.9, evidence=("TVA",)))
    topic = index.get_topic(p)
    assert topic is not None
    assert topic.label == "Facture" and topic.score == 0.9 and topic.evidence == ("TVA",)


def test_rename_log_roundtrip(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "index.db")
    index.record_rename("batch1", Path("/tmp/old.pdf"), Path("/tmp/new.pdf"))
    assert index.batch_renames("batch1") == [(Path("/tmp/old.pdf"), Path("/tmp/new.pdf"))]
