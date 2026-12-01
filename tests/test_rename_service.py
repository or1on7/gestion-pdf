"""Tests du service de renommage : sanitisation, planification, apply/undo."""

from __future__ import annotations

from pathlib import Path

from gestion_pdf.application.rename_service import RenameService, sanitize_filename
from gestion_pdf.domain.entities import PdfDocument, ProposalStatus, TopicLabel
from gestion_pdf.infrastructure.db.sqlite_index import SqliteIndex


def test_sanitize_windows_illegal_chars() -> None:
    assert sanitize_filename('a<b>c:d"e/f\\g|h?i*j') == "a_b_c_d_e_f_g_h_i_j"
    assert sanitize_filename("nom. ") == "nom"
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("") == "document"


def test_build_name_from_content(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "i.db")
    svc = RenameService(index)
    doc = PdfDocument(
        path=tmp_path / "scan_001.pdf",
        sha256="x",
        text_by_page={1: "Facture n° FA-2026-0142\nACME SAS\nDate : 14/03/2026\nTVA 20%"},
    )
    name = svc.build_name(doc, TopicLabel(label="Facture", score=0.9))
    assert name.endswith(".pdf")
    assert "2026-03-14" in name
    assert "facture" in name
    assert "FA-2026-0142" in name
    assert '"' not in name and ":" not in name


def test_plan_conflict_gets_suffix_and_apply_undo(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "i.db")
    svc = RenameService(index)
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4 contenu A")
    doc = PdfDocument(
        path=tmp_path / "a.pdf",
        sha256="hashA",
        text_by_page={1: "Facture n° FA-2026-0142\nACME SAS\n14/03/2026"},
    )
    topic = TopicLabel(label="Facture", score=1.0)
    # un fichier portant déjà le nom cible existe avec un contenu différent
    target = tmp_path / svc.build_name(doc, topic)
    target.write_bytes(b"%PDF-1.4 contenu different")
    index.upsert_document(doc)
    index.upsert_document(PdfDocument(path=target, sha256="hashB", text_by_page={1: "autre"}))

    proposals = svc.plan([doc], {doc.path: topic})
    assert len(proposals) == 1
    p = proposals[0]
    assert p.status == ProposalStatus.CONFLICT
    assert p.new_path.name.endswith("-2.pdf")

    batch = svc.apply(proposals)
    assert p.path.exists() is False
    assert p.new_path.exists() is True
    assert index.batch_renames(batch) == [(tmp_path / "a.pdf", p.new_path)]

    restored = svc.undo_batch(batch)
    assert restored == 1
    assert (tmp_path / "a.pdf").exists()
    assert p.new_path.exists() is False


def test_plan_refuses_when_name_already_correct(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "i.db")
    svc = RenameService(index, pattern="{sujet}")
    doc = PdfDocument(path=tmp_path / "facture.pdf", sha256="h", text_by_page={1: "Facture n° X1"})
    index.upsert_document(doc)
    proposals = svc.plan([doc], {doc.path: TopicLabel(label="Facture", score=1.0)})
    assert proposals[0].status == ProposalStatus.REFUSED
