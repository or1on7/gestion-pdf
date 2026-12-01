"""Service de proposition et d'application des renommages (sûr et réversible)."""

from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..domain.entities import PdfDocument, ProposalStatus, RenameProposal, TopicLabel
from .ports import DocumentIndex

# Caractères interdits dans un nom de fichier Windows
_ILLEGAL_CHARS = '<>:"/\\|?*'
_CONTROL_CHARS = re.compile(r"[\x00-\x1f]")
# Noms réservés Windows
_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

_DATE_PATTERNS = [
    re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"),  # ISO
    re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b"),  # JJ/MM/AAAA
]
_NUM_PATTERNS = [
    re.compile(
        r"n[o°]\s*(?:de\s+)?(?:facture|devis|contrat|rapport)?\s*[:\-]?\s*([A-Z0-9][\w/-]*)",
        re.IGNORECASE,
    ),
    re.compile(r"(?:facture|devis|contrat)\s*n[o°]\s*([A-Z0-9][\w/-]*)", re.IGNORECASE),
]

DEFAULT_PATTERN = "{date}_{sujet}_{emetteur}_{numero}"


def sanitize_filename(name: str, max_length: int = 120) -> str:
    """Rend un nom de fichier sûr pour Linux ET Windows."""
    name = _CONTROL_CHARS.sub("", name)
    name = "".join("_" if c in _ILLEGAL_CHARS else c for c in name)
    name = re.sub(r"\s+", " ", name).strip()
    name = name.rstrip(" .")  # Windows interdit les points/espaces finales
    stem = name.rsplit(".", 1)[0] if name.endswith(".pdf") else name.split(".")[0]
    if stem.upper() in _RESERVED:
        name = f"_{name}"
    if len(name.encode("utf-8")) > max_length:
        name = name.encode("utf-8")[:max_length].decode("utf-8", errors="ignore").rstrip(" .")
    return name or "document"


def _extract_date(text: str) -> str | None:
    for pat in _DATE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        if pat is _DATE_PATTERNS[0]:
            y, mo, d = m.group(1), m.group(2), m.group(3)
        else:
            d, mo, y = m.group(1), m.group(2), m.group(3)
        try:
            return datetime(int(y), int(mo), int(d)).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _extract_numero(text: str) -> str | None:
    for pat in _NUM_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(1).strip()
    return None


_COMPANY_HINT = re.compile(
    r"\b(sas|sarl|sa|eurl|sci|association|inc\.?|ltd|gmbh|srl)\b", re.IGNORECASE
)


def _extract_emetteur(doc: PdfDocument) -> str | None:
    if doc.author_meta:
        return doc.author_meta.strip()[:40]
    lines = [ln.strip() for ln in doc.full_text.splitlines() if ln.strip()]
    # préfère une ligne ressemblant à une raison sociale, sinon la 1ʳᵉ ligne
    for ln in lines[:5]:
        if _COMPANY_HINT.search(ln) and 2 <= len(ln) <= 60:
            return ln[:40]
    return lines[0][:40] if lines and 2 <= len(lines[0]) <= 60 else None


class RenameService:
    """Génère, simule, applique et annule des renommages de PDF."""

    def __init__(self, index: DocumentIndex, pattern: str = DEFAULT_PATTERN) -> None:
        self._index = index
        self._pattern = pattern

    def build_name(self, doc: PdfDocument, topic: TopicLabel | None) -> str:
        """Construit le nouveau nom à partir du contenu (déterministe)."""
        text = doc.full_text
        fields = {
            "date": _extract_date(text) or (doc.created_meta or "")[:10] or "",
            "sujet": (topic.label if topic else "document").lower().replace(" ", "_"),
            "emetteur": _extract_emetteur(doc) or "",
            "numero": _extract_numero(text) or "",
            "titre": (doc.title_meta or "").strip()[:40],
        }
        name = self._pattern
        for key, value in fields.items():
            name = name.replace("{" + key + "}", sanitize_filename(value, 40) if value else "")
        name = name.replace(" ", "_")  # séparateur uniforme dans le nom final
        name = re.sub(r"_+", "_", name).strip("_")
        if not name:
            name = "document"
        return sanitize_filename(name + ".pdf")

    def plan(self, docs: list[PdfDocument], topics: dict[Path, TopicLabel]) -> list[RenameProposal]:
        """Dry-run : calcule les propositions sans toucher au disque."""
        proposals: list[RenameProposal] = []
        used: set[Path] = set()
        for doc in sorted(docs, key=lambda d: str(d.path)):
            new_name = self.build_name(doc, topics.get(doc.path))
            new_path = doc.path.with_name(new_name)
            status = ProposalStatus.OK
            reason = ""
            if new_path == doc.path:
                status = ProposalStatus.REFUSED
                reason = "nom déjà conforme"
            elif new_path.exists() or new_path in used:
                existing_hash = self._index.file_hash(new_path) if new_path.exists() else None
                if new_path.exists() and existing_hash == doc.sha256:
                    status = ProposalStatus.REFUSED
                    reason = "doublon : cible identique"
                else:
                    status = ProposalStatus.CONFLICT
                    new_path = self._suffixed(doc.path.parent, new_name, used)
                    reason = "conflit de nom, suffixe ajouté"
            used.add(new_path)
            proposals.append(
                RenameProposal(path=doc.path, new_path=new_path, status=status, reason=reason)
            )
        return proposals

    def _suffixed(self, original_dir: Path, name: str, used: set[Path]) -> Path:
        stem, suffix = name[:-4], name[-4:]  # .pdf
        i = 2
        candidate = original_dir / f"{stem}-{i}{suffix}"
        while candidate.exists() or candidate in used:
            i += 1
            candidate = original_dir / f"{stem}-{i}{suffix}"
        return candidate

    def apply(self, proposals: list[RenameProposal]) -> str:
        """Applique les propositions OK/CONFLICT. Retourne l'id du lot (undo)."""
        batch_id = uuid.uuid4().hex[:12]
        for p in proposals:
            if p.status not in (ProposalStatus.OK, ProposalStatus.CONFLICT):
                continue
            if p.new_path.exists() and self._index.file_hash(p.new_path) != self._index.file_hash(
                p.path
            ):
                p.status = ProposalStatus.REFUSED
                p.reason = "cible existante différente : jamais d'écrasement"
                continue
            os.rename(p.path, p.new_path)
            self._index.record_rename(batch_id, p.path, p.new_path)
            p.status = ProposalStatus.APPLIED
        return batch_id

    def undo_batch(self, batch_id: str, base_dir: Path | None = None) -> int:
        """Annule un lot de renommages (restaure les noms d'origine)."""
        restored = 0
        for old_path, new_path in self._index.batch_renames(batch_id):
            if base_dir is not None:
                old_path = base_dir / old_path.name
                new_path = base_dir / new_path.name
            if new_path.exists() and not old_path.exists():
                os.rename(new_path, old_path)
                restored += 1
        return restored


def new_batch_id() -> str:
    return uuid.uuid4().hex[:12]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
