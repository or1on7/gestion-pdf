"""Service de classification par sujet."""

from __future__ import annotations

from pathlib import Path

from ..domain.entities import TopicLabel
from .ports import DocumentIndex, TopicClassifier


class ClassifyService:
    """Classifie les documents indexés et stocke le sujet + la confiance."""

    def __init__(self, index: DocumentIndex, classifier: TopicClassifier) -> None:
        self._index = index
        self._classifier = classifier

    def classify_all(self) -> dict[Path, TopicLabel]:
        """Classifie tous les documents de l'index. Retourne path → label."""
        result: dict[Path, TopicLabel] = {}
        for doc in self._index.iter_documents():
            if not doc.full_text.strip():
                continue
            topic = self._classifier.classify(doc.full_text)
            self._index.set_topic(doc.path, topic)
            result[doc.path] = topic
        return result

    def classify_one(self, path: Path) -> TopicLabel | None:
        for doc in self._index.iter_documents():
            if doc.path == path:
                topic = self._classifier.classify(doc.full_text)
                self._index.set_topic(path, topic)
                return topic
        return None
