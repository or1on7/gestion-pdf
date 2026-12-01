"""Chargement de la configuration (TOML utilisateur + taxonomie YAML)."""

from __future__ import annotations

import os
import shutil
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

APP_NAME = "gestion-pdf"


def user_config_dir() -> Path:
    """Dossier de config utilisateur (multi-plateforme)."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP_NAME


def default_topics_path() -> Path:
    """Taxonomie par défaut embarquée (dans l'AppImage : usr/share/gestion-pdf/config)."""
    candidates = [
        Path(__file__).resolve().parents[2]
        / "config"
        / "default_topics.yaml",  # dépôt (src/gestion_pdf/config.py → racine)
        Path("/usr/share/gestion-pdf/config/default_topics.yaml"),  # AppImage
        Path(os.environ.get("APPDIR", "")) / "usr/share/gestion-pdf/config/default_topics.yaml",
    ]
    for c in candidates:
        if c and c.is_file():
            return c
    raise FileNotFoundError("default_topics.yaml introuvable")


@dataclass
class AppConfig:
    """Configuration applicative."""

    db_path: Path
    topics_path: Path
    ocr_languages: str = "fra+eng"
    ocr_enabled: bool = True
    min_confidence: float = 0.5
    rename_pattern: str = "{date}_{sujet}_{emetteur}_{numero}"
    excludes: set[str] = field(default_factory=lambda: {".git", "node_modules", "__pycache__"})
    include_hidden: bool = False
    follow_symlinks: bool = False
    passwords: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, config_file: Path | None = None) -> AppConfig:
        cfg_dir = user_config_dir()
        cfg_dir.mkdir(parents=True, exist_ok=True)
        # copie la taxonomie par défaut dans le profil utilisateur (éditable)
        user_topics = cfg_dir / "topics.yaml"
        if not user_topics.exists():
            try:
                shutil.copy(default_topics_path(), user_topics)
            except FileNotFoundError:
                user_topics = default_topics_path()

        data: dict[str, Any] = {}
        path = config_file or (cfg_dir / "config.toml")
        if path.is_file():
            with path.open("rb") as f:
                data = tomllib.load(f)

        scan = cast(dict[str, Any], data.get("scan", {}))
        ocr = cast(dict[str, Any], data.get("ocr", {}))
        rename = cast(dict[str, Any], data.get("rename", {}))
        general = cast(dict[str, Any], data.get("general", {}))
        return cls(
            db_path=Path(str(general.get("db_path", cfg_dir / "index.db"))),
            topics_path=user_topics,
            ocr_languages=str(ocr.get("languages", "fra+eng")),
            ocr_enabled=bool(ocr.get("enabled", True)),
            min_confidence=float(rename.get("min_confidence", 0.5)),
            rename_pattern=str(rename.get("pattern", "{date}_{sujet}_{emetteur}_{numero}")),
            excludes=set(
                str(x) for x in scan.get("excludes", [".git", "node_modules", "__pycache__"])
            ),
            include_hidden=bool(scan.get("include_hidden", False)),
            follow_symlinks=bool(scan.get("follow_symlinks", False)),
            passwords=[str(p) for p in general.get("passwords", [])],
        )
