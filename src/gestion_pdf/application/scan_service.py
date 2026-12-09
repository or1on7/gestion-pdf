"""Service de scan : parcours → extraction texte → indexation (PDF texte uniquement)."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from ..domain.entities import DocumentStatus, PdfDocument, ScanStats
from ..domain.errors import PdfExtractionError, PdfLockedError
from ..domain.events import DocumentProcessed, ScanError, ScanEvent, ScanFinished, ScanStarted
from .ports import DocumentIndex, FileCrawler, PdfExtractor

EventCallback = Callable[[ScanEvent], None]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ScanService:
    """Orchestre le scan d'une arborescence de PDF (100 % local, sans OCR)."""

    def __init__(
        self,
        crawler: FileCrawler,
        extractor: PdfExtractor,
        index: DocumentIndex,
        passwords: list[str] | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        self._crawler = crawler
        self._extractor = extractor
        self._index = index
        self._passwords = passwords or []
        self._on_event = on_event
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def _emit(self, event: ScanEvent) -> None:
        if self._on_event is not None:
            self._on_event(event)

    def scan(self, root: Path) -> ScanStats:
        """Scanne `root` récursivement. Ne modifie jamais les fichiers."""
        self._cancelled = False
        paths = list(self._crawler.iter_pdfs(root))
        stats = ScanStats(total=len(paths))
        self._emit(ScanStarted(root=root, total=stats.total))

        for i, path in enumerate(paths, start=1):
            if self._cancelled:
                break
            # F-SCAN-07 : scan incrémental — fichier inchangé (même hash) et déjà
            # indexé avec du texte → on saute la ré-extraction.
            digest = sha256_of(path)
            if digest and digest == self._index.file_hash(path) and self._index.has_text(path):
                stats.processed += 1
                self._emit(DocumentProcessed(path=path, index=i, total=stats.total))
                continue
            doc = self._process(path, digest)
            stats.processed += 1
            if doc.status is DocumentStatus.ERROR:
                stats.errors += 1
            elif doc.status is DocumentStatus.LOCKED:
                stats.locked += 1
            self._index.upsert_document(doc)
            self._emit(DocumentProcessed(path=path, index=i, total=stats.total))

        self._emit(ScanFinished(stats=stats))
        return stats

    def _process(self, path: Path, digest: str) -> PdfDocument:
        doc = PdfDocument(path=path, size=path.stat().st_size, sha256=digest)
        try:
            extracted = self._extractor.extract(path, passwords=self._passwords)
        except PdfLockedError:
            doc.status = DocumentStatus.LOCKED
            doc.encrypted = True
            self._emit(ScanError(path=path, message="document verrouillé"))
            return doc
        except PdfExtractionError as exc:
            doc.status = DocumentStatus.ERROR
            self._emit(ScanError(path=path, message=str(exc)))
            return doc

        doc.pages = extracted.pages
        doc.text_by_page = extracted.text_by_page
        doc.thumbnail = extracted.thumbnail
        doc.encrypted = extracted.encrypted
        doc.title_meta = extracted.title_meta
        doc.author_meta = extracted.author_meta
        doc.created_meta = extracted.created_meta
        doc.modified_meta = extracted.modified_meta
        return doc
