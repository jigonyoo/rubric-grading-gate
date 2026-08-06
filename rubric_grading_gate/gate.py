"""The gate: split a graded batch into what may be released and what a teacher
must see, and be able to say why for every single one.

`run()` returns a Decision per response, never a filtered list — a review queue
you cannot audit is just a second black box.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from . import flags as flagmod
from .io import Question, Response
from .score import Grade, grade as grade_one


@dataclass
class Decision:
    response_id: str
    student_id: str
    question_id: str
    score: int
    out_of: int
    released: bool
    flags: List[flagmod.Flag] = field(default_factory=list)
    rationale: List[str] = field(default_factory=list)

    @property
    def reasons(self):
        return sorted({f.kind for f in self.flags})


def run(responses: List[Response], rubric: Dict[str, Question],
        strict: bool = False) -> List[Decision]:
    out = []
    for r in responses:
        q = rubric[r.question_id]
        g: Grade = grade_one(r, q)
        fl = flagmod.evaluate(r, g, strict=strict)
        out.append(Decision(
            response_id=r.id, student_id=r.student_id, question_id=r.question_id,
            score=g.score, out_of=g.out_of, released=not fl, flags=fl,
            rationale=[a.rationale for a in g.awards],
        ))
    return out


def summarize(decisions: List[Decision]) -> dict:
    held = [d for d in decisions if not d.released]
    by_reason: Dict[str, int] = {}
    for d in held:
        for k in d.reasons:
            by_reason[k] = by_reason.get(k, 0) + 1
    return {
        "total": len(decisions),
        "released": len(decisions) - len(held),
        "held": len(held),
        "hold_rate": (len(held) / len(decisions)) if decisions else 0.0,
        "by_reason": dict(sorted(by_reason.items(), key=lambda kv: -kv[1])),
    }


def accuracy(decisions: List[Decision], key: Dict[str, int]) -> dict:
    """Measured against the teacher key — the only number that matters.

    `released_wrong` is the count this whole repository exists to drive to zero:
    grades that reached a student and were not what the answer deserved.
    """
    rel = [d for d in decisions if d.released]
    held = [d for d in decisions if not d.released]
    rel_wrong = [d for d in rel if key.get(d.response_id) != d.score]
    held_wrong = [d for d in held if key.get(d.response_id) != d.score]
    return {
        "released": len(rel),
        "released_wrong": len(rel_wrong),
        "released_accuracy": (1 - len(rel_wrong) / len(rel)) if rel else 1.0,
        "held": len(held),
        "held_wrong": len(held_wrong),
        "queue_precision": (len(held_wrong) / len(held)) if held else None,
        "total_wrong": len(rel_wrong) + len(held_wrong),
        "caught": len(held_wrong),
        "escaped": [d.response_id for d in rel_wrong],
    }
