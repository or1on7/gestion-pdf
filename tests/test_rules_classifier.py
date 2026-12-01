"""Tests du classifieur par règles (taxonomie par défaut)."""

from __future__ import annotations

from gestion_pdf.config import default_topics_path
from gestion_pdf.infrastructure.classifier.rules_classifier import RulesClassifier

FACTURE = (
    "FACTURE n° FA-2026-0142\nÉmetteur : ACME SAS\nMontant HT 100,42 €\nTVA 20 %\n"
    "Montant TTC 120,50 €\nIBAN FR76 3000 6000 0112 3456 7890 189\nNet à payer : 120,50 €"
)
CONTRAT = (
    "CONTRAT DE PRESTATION\nEntre les soussignés : A et B\nArticle 1 : objet\n"
    "Article 2 : durée\nFait à Paris, signé le 01/02/2026"
)
RAPPORT = "RAPPORT ANNUEL 2025\nSommaire\nIntroduction\nConclusion\nAnnexe"


def test_classify_facture() -> None:
    clf = RulesClassifier(default_topics_path(), min_confidence=0.5)
    label = clf.classify(FACTURE)
    assert label.label == "Facture"
    assert label.score >= 0.5
    assert label.evidence


def test_classify_contrat() -> None:
    clf = RulesClassifier(default_topics_path(), min_confidence=0.5)
    assert clf.classify(CONTRAT).label == "Contrat"


def test_classify_rapport() -> None:
    clf = RulesClassifier(default_topics_path(), min_confidence=0.5)
    assert clf.classify(RAPPORT).label == "Rapport"


def test_unknown_text_is_incertain() -> None:
    clf = RulesClassifier(default_topics_path(), min_confidence=0.5)
    label = clf.classify("lorem ipsum dolor sit amet, rien de particulier ici")
    assert label.label == "incertain"
