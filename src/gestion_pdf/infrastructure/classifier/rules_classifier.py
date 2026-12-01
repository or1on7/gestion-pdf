"""Classifieur par règles pondérées (YAML), 100 % local, sans modèle ML requis."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ...domain.entities import TopicLabel


@dataclass(frozen=True)
class Rule:
    pattern: str
    is_regex: bool
    weight: int
    _compiled: re.Pattern[str]

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Rule:
        pattern = str(d["pattern"])
        is_regex = d.get("type", "word") == "regex"
        if not is_regex:
            pattern = r"\b" + re.escape(pattern) + r"\b"
        return cls(
            pattern=pattern,
            is_regex=is_regex,
            weight=int(d.get("weight", 1)),
            _compiled=re.compile(pattern, re.IGNORECASE | re.UNICODE),
        )


@dataclass(frozen=True)
class TopicDef:
    key: str
    label: str
    rules: tuple[Rule, ...]
    max_weight: int


class RulesClassifier:
    """Score = somme des poids des règles déclenchées, normalisé sur le max du sujet."""

    def __init__(self, topics_path: Path, min_confidence: float = 0.5) -> None:
        self._min_confidence = min_confidence
        data = yaml.safe_load(topics_path.read_text(encoding="utf-8"))
        self._fallback_label = str(data.get("fallback", {}).get("label", "incertain"))
        self._topics: list[TopicDef] = []
        for key, spec in (data.get("topics") or {}).items():
            rules = tuple(Rule.from_dict(r) for r in spec.get("rules", []))
            self._topics.append(
                TopicDef(
                    key=str(key),
                    label=str(spec.get("label", key)),
                    rules=rules,
                    max_weight=max(1, sum(r.weight for r in rules)),
                )
            )

    def classify(self, text: str) -> TopicLabel:
        if not text.strip():
            return TopicLabel(label=self._fallback_label, score=0.0, evidence=())
        best: TopicDef | None = None
        best_score = 0.0
        best_evidence: tuple[str, ...] = ()
        for topic in self._topics:
            score = 0.0
            evidence: list[str] = []
            for rule in topic.rules:
                m = rule._compiled.search(text)
                if m:
                    score += rule.weight
                    ctx = text[max(0, m.start() - 30) : m.end() + 50].replace("\n", " ").strip()
                    evidence.append(f"[{rule.pattern}] …{ctx}…")
            score = min(1.0, score / topic.max_weight * 1.5)  # 1.5x : un bon matchatteint ~1
            if score > best_score:
                best, best_score, best_evidence = topic, score, tuple(evidence[:5])
        if best is None or best_score < self._min_confidence:
            return TopicLabel(
                label=self._fallback_label, score=round(best_score, 3), evidence=best_evidence
            )
        return TopicLabel(label=best.label, score=round(best_score, 3), evidence=best_evidence)
