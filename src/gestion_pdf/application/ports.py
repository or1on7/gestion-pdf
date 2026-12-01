"""Ports (interfaces) de la couche application, implémentés par l'infrastructure."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol

from ..domain.entities import PdfDocument, RenameProposal, SearchHit, TopicLabel


@dataclass(frozen=True)
class ExtractedPdf:
    """Résultat d'extraction d'un PDF."""

    pages: int
    text_by_page: dict[int, str]
    title_meta: str | None
    author_meta: str | None
    created_meta: str | None
    modified_meta: str | None
    encrypted: bool
    needs_ocr: bool
    thumbnail: bytes | None = None  # PNG de la 1ʳᵉ page


class FileCrawler(Protocol):
    """Parcours d'une arborescence à la recherche de PDF."""

    def iter_pdfs(self, root: Path) -> Iterator[Path]: ...


class PdfExtractor(Protocol):
    """Extraction du contenu d'un PDF."""

    def extract(self, path: Path, passwords: list[str] | None = None) -> ExtractedPdf: ...


class OcrEngine(Protocol):
    """OCR d'une page de PDF."""

    def ocr_page(self, path: Path, page_number: int, languages: str) -> str: ...


class DocumentIndex(Protocol):
    """Index persistant (SQLite FTS5) + journal de renommage."""

    def upsert_document(self, doc: PdfDocument) -> None: ...

    def search(self, query: str, limit: int = 200) -> list[SearchHit]: ...

    def set_topic(self, path: Path, topic: TopicLabel) -> None: ...

    def get_topic(self, path: Path) -> TopicLabel | None: ...

    def iter_documents(self) -> Iterator[PdfDocument]: ...

    def file_hash(self, path: Path) -> str | None: ...

    def has_text(self, path: Path) -> bool: ...

    def get_thumbnail(self, path: Path) -> bytes | None: ...

    def list_topics(self) -> list[str]: ...

    def record_rename(self, batch_id: str, old_path: Path, new_path: Path) -> None: ...

    def batch_renames(self, batch_id: str) -> list[tuple[Path, Path]]: ...


class TopicClassifier(Protocol):
    """Classification d'un texte en sujet."""

    def classify(self, text: str) -> TopicLabel: ...


class RenamePlanner(Protocol):
    """Génération des propositions de renommage."""

    def plan(
        self, docs: list[PdfDocument], topics: dict[Path, TopicLabel]
    ) -> list[RenameProposal]: ...
