"""Service de scan : parcours → extraction → OCR si besoin → indexation."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from ..domain.entities import DocumentStatus, PdfDocument, ScanStats
from ..domain.errors import PdfExtractionError, PdfLockedError
from ..domain.events import DocumentProcessed, ScanError, ScanEvent, ScanFinished, ScanStarted
from .ports import DocumentIndex, ExtractedPdf, FileCrawler, OcrEngine, PdfExtractor

EventCallback = Callable[[ScanEvent], None]

OCR_MIN_CHARS = 50  # en dessous, on considère la page comme « scannée »


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ScanService:
    """Orchestre le scan d'une arborescence de PDF (100 % local)."""

    def __init__(
        self,
        crawler: FileCrawler,
        extractor: PdfExtractor,
        ocr: OcrEngine,
        index: DocumentIndex,
        ocr_languages: str = "fra+eng",
        ocr_enabled: bool = True,
        passwords: list[str] | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        self._crawler = crawler
        self._extractor = extractor
        self._ocr = ocr
        self._index = index
        self._ocr_languages = ocr_languages
        self._ocr_enabled = ocr_enabled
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
                self._emit(DocumentProcessed(path=path, index=i, total=stats.total, ocr=False))
                continue
            doc = self._process(path, digest)
            stats.processed += 1
            if doc.status is DocumentStatus.ERROR:
                stats.errors += 1
            elif doc.status is DocumentStatus.LOCKED:
                stats.locked += 1
            if doc.ocr_done:
                stats.ocr += 1
            self._index.upsert_document(doc)
            self._emit(DocumentProcessed(path=path, index=i, total=stats.total, ocr=doc.ocr_done))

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

        total_text = sum(len(t) for t in extracted.text_by_page.values())
        if extracted.needs_ocr or (
            self._ocr_enabled and total_text < OCR_MIN_CHARS and doc.pages > 0
        ):
            doc.ocr_done = True
            if self._ocr_enabled:
                for page_no in range(1, doc.pages + 1):
                    if not doc.text_by_page.get(page_no):
                        try:
                            doc.text_by_page[page_no] = self._ocr.ocr_page(
                                path, page_no, self._ocr_languages
                            )
                        except Exception as exc:  # noqa: BLE001 — l'OCR ne doit jamais bloquer le scan
                            self._emit(ScanError(path=path, message=f"OCR page {page_no}: {exc}"))
        return doc


def extract_to_document(extracted: ExtractedPdf, path: Path) -> PdfDocument:
    """Helper de test : convertit une extraction en PdfDocument."""
    return PdfDocument(
        path=path,
        pages=extracted.pages,
        text_by_page=extracted.text_by_page,
        title_meta=extracted.title_meta,
        author_meta=extracted.author_meta,
        created_meta=extracted.created_meta,
        modified_meta=extracted.modified_meta,
        encrypted=extracted.encrypted,
    )
