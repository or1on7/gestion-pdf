"""Événements émis pendant un scan (bus interne, consommés par la GUI/CLI)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .entities import ScanStats


@dataclass(frozen=True)
class ScanStarted:
    root: Path
    total: int


@dataclass(frozen=True)
class DocumentProcessed:
    path: Path
    index: int
    total: int
    ocr: bool = False


@dataclass(frozen=True)
class ScanFinished:
    stats: ScanStats


@dataclass(frozen=True)
class ScanError:
    path: Path
    message: str


ScanEvent = ScanStarted | DocumentProcessed | ScanFinished | ScanError
