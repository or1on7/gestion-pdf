"""Service de recherche plein texte."""

from __future__ import annotations

from ..domain.entities import SearchHit
from ..domain.errors import SearchQueryError
from .ports import DocumentIndex


class SearchService:
    """Recherche par mot clé dans l'index (FTS5, insensible casse/accents)."""

    def __init__(self, index: DocumentIndex) -> None:
        self._index = index

    def search(self, query: str, limit: int = 200) -> list[SearchHit]:
        query = query.strip()
        if not query:
            return []
        try:
            return self._index.search(query, limit=limit)
        except Exception as exc:
            raise SearchQueryError(f"Requête invalide : {exc}") from exc
