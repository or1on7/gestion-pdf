"""Extracteur PDF basé sur PyMuPDF (`import pymupdf`)."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from ...application.ports import ExtractedPdf
from ...domain.errors import PdfExtractionError, PdfLockedError


class MupdfExtractor:
    """Extrait texte par page, métadonnées et vignette de la 1ʳᵉ page."""

    def extract(self, path: Path, passwords: list[str] | None = None) -> ExtractedPdf:
        try:
            doc = pymupdf.open(path)
        except Exception as exc:
            raise PdfExtractionError(path, f"ouverture impossible: {exc}") from exc
        try:
            if doc.needs_pass:
                unlocked = False
                for pwd in passwords or [""]:
                    if doc.authenticate(pwd):
                        unlocked = True
                        break
                if not unlocked:
                    raise PdfLockedError(path)
            text_by_page: dict[int, str] = {}
            for i in range(doc.page_count):
                page: pymupdf.Page = doc[i]
                text_by_page[i + 1] = page.get_text("text")
            meta = doc.metadata or {}
            pages = doc.page_count
            thumbnail: bytes | None = None
            if pages > 0:
                pix = doc[0].get_pixmap(dpi=40)
                thumbnail = pix.tobytes("png")
            return ExtractedPdf(
                pages=pages,
                text_by_page=text_by_page,
                title_meta=meta.get("title") or None,
                author_meta=meta.get("author") or None,
                created_meta=meta.get("creationDate") or None,
                modified_meta=meta.get("modDate") or None,
                encrypted=doc.needs_pass,
                thumbnail=thumbnail,
            )
        except (PdfLockedError, PdfExtractionError):
            raise
        except Exception as exc:
            raise PdfExtractionError(path, str(exc)) from exc
        finally:
            doc.close()
