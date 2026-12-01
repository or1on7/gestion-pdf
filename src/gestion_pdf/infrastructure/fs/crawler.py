"""Parcours d'arborescences à la recherche de fichiers PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

PDF_SIGNATURE = b"%PDF-"
DEFAULT_EXCLUDES = {".git", ".svn", ".hg", "node_modules", "__pycache__", ".DS_Store"}


class FileCrawlerImpl:
    """Détecte les PDF par extension ET par signature binaire `%PDF-`."""

    def __init__(
        self,
        excludes: set[str] | None = None,
        follow_symlinks: bool = False,
        include_hidden: bool = False,
    ) -> None:
        self._excludes = excludes if excludes is not None else set(DEFAULT_EXCLUDES)
        self._follow_symlinks = follow_symlinks
        self._include_hidden = include_hidden

    def _is_pdf(self, path: Path) -> bool:
        if path.suffix.lower() == ".pdf":
            return True
        try:
            with path.open("rb") as f:
                return f.read(5) == PDF_SIGNATURE
        except OSError:
            return False

    def iter_pdfs(self, root: Path) -> Iterator[Path]:
        root = root.resolve()
        for dirpath, dirnames, filenames in root.walk(follow_symlinks=self._follow_symlinks):
            dirnames[:] = [
                d
                for d in dirnames
                if d not in self._excludes and (self._include_hidden or not d.startswith("."))
            ]
            for fname in sorted(filenames):
                p = dirpath / fname
                if self._is_pdf(p):
                    yield p
