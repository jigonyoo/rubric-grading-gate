"""Loading. JSON in, plain dataclasses out — no network, no client, no keys.

`Response.tokens` carries a per-token recognition confidence because that is the
only shape in which the upstream reader's uncertainty survives to the point where
it matters. A single page-level score has already thrown the information away.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class Criterion:
    id: str
    points: int
    description: str
    any_of: List[str]                       # phrasings the rubric accepts outright
    weak_of: List[str] = field(default_factory=list)   # accepted-but-disputable


@dataclass
class Question:
    id: str
    prompt: str
    criteria: List[Criterion]

    @property
    def max_points(self) -> int:
        return sum(c.points for c in self.criteria)


@dataclass
class Response:
    id: str
    student_id: str
    question_id: str
    tokens: List[str]
    confidences: List[float]

    @property
    def page_confidence(self) -> float:
        """The number a reader hands you: the mean over the whole answer."""
        return sum(self.confidences) / len(self.confidences) if self.confidences else 1.0

    def span_confidence(self, span: Tuple[int, int]) -> float:
        """The weakest token in a span. A phrase is read as well as its worst word."""
        lo, hi = span
        window = self.confidences[lo:hi]
        return min(window) if window else 1.0


def load_rubric(path: str) -> Dict[str, Question]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    out = {}
    for q in raw["questions"]:
        out[q["id"]] = Question(
            id=q["id"], prompt=q["prompt"],
            criteria=[Criterion(**c) for c in q["criteria"]],
        )
    return out


def load_responses(path: str) -> List[Response]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    return [
        Response(
            id=r["response_id"], student_id=r["student_id"], question_id=r["question_id"],
            tokens=[t["t"] for t in r["tokens"]],
            confidences=[float(t["c"]) for t in r["tokens"]],
        )
        for r in raw["responses"]
    ]


def load_key(path: str) -> Dict[str, int]:
    with open(path, encoding="utf-8") as fh:
        return {k: int(v) for k, v in json.load(fh)["scores"].items()}
