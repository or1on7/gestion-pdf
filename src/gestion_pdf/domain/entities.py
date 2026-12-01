"""Entités métier de gestion-pdf."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from pathlib import Path


class DocumentStatus(str, enum.Enum):
    """Statut d'extraction d'un document."""

    OK = "ok"
    ERROR = "error"
    LOCKED = "locked"  # protégé par mot de passe
    SKIPPED = "skipped"


class ProposalStatus(str, enum.Enum):
    """Statut d'une proposition de renommage."""

    OK = "ok"
    CONFLICT = "conflict"  # nom cible déjà pris (suffixe proposé)
    REFUSED = "refused"  # cible existe avec un contenu différent
    APPLIED = "applied"


@dataclass
class PdfDocument:
    """Un fichier PDF découvert et/ou extrait."""

    path: Path
    sha256: str = ""
    size: int = 0
    pages: int = 0
    status: DocumentStatus = DocumentStatus.OK
    encrypted: bool = False
    ocr_done: bool = False
    title_meta: str | None = None
    author_meta: str | None = None
    created_meta: str | None = None
    modified_meta: str | None = None
    text_by_page: dict[int, str] = field(default_factory=dict)
    thumbnail: bytes | None = None  # PNG de la 1ʳᵉ page (vignette)

    @property
    def full_text(self) -> str:
        return "\n".join(self.text_by_page.get(p, "") for p in sorted(self.text_by_page))


@dataclass(frozen=True)
class SearchHit:
    """Une occurrence trouvée dans l'index."""

    path: Path
    page: int
    snippet: str
    rank: float


@dataclass(frozen=True)
class TopicLabel:
    """Classification d'un document par sujet, avec score et preuves."""

    label: str
    score: float  # 0..1
    evidence: tuple[str, ...] = ()


@dataclass
class RenameProposal:
    """Proposition de renommage d'un fichier."""

    path: Path
    new_path: Path
    status: ProposalStatus = ProposalStatus.OK
    reason: str = ""


@dataclass
class ScanStats:
    """Statistiques d'un scan."""

    total: int = 0
    processed: int = 0
    errors: int = 0
    locked: int = 0
    ocr: int = 0
