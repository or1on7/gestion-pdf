"""Erreurs métier de gestion-pdf."""

from __future__ import annotations

from pathlib import Path


class GestionPdfError(Exception):
    """Erreur de base du domaine."""


class PdfExtractionError(GestionPdfError):
    """Extraction impossible (fichier corrompu, etc.)."""

    def __init__(self, path: Path, message: str) -> None:
        super().__init__(f"{path}: {message}")
        self.path = path


class PdfLockedError(GestionPdfError):
    """PDF protégé par mot de passe, aucun mot de passe fourni ne fonctionne."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"{path}: document verrouillé par mot de passe")
        self.path = path


class SearchQueryError(GestionPdfError):
    """Requête FTS5 invalide."""
