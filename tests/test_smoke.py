"""Test smoke : vérifie que l'environnement conteneurisé est fonctionnel."""

import gestion_pdf


def test_version():
    assert gestion_pdf.__version__ == "0.1.0"


def test_infrastructure_imports():
    import pymupdf  # noqa: F401  (remplace l'alias déprécié `fitz`)
    import PySide6  # noqa: F401
    import pytesseract  # noqa: F401
    import yaml  # noqa: F401
