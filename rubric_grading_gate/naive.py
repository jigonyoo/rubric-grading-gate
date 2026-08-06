"""The check that actually ships: threshold the page confidence.

If you take the reader's page-level confidence as the signal, this is the review
rule it invites: hold the messy scans, release the clean ones. It is not a
strawman — it is the reasonable thing to do with that signal, which is why it is
the baseline worth beating rather than a made-up one.

It is also wrong in both directions at once, which is the finding this repo
exists to show: it releases a crisp page whose one deciding phrase was guessed,
and it holds a messy page whose deciding phrase was read perfectly.
"""
from __future__ import annotations

from typing import Dict, List

from .gate import Decision
from .io import Question, Response
from .score import grade as grade_one

PAGE_FLOOR = 0.85


def run(responses: List[Response], rubric: Dict[str, Question]) -> List[Decision]:
    out = []
    for r in responses:
        g = grade_one(r, rubric[r.question_id])
        ok = r.page_confidence >= PAGE_FLOOR
        out.append(Decision(
            response_id=r.id, student_id=r.student_id, question_id=r.question_id,
            score=g.score, out_of=g.out_of, released=ok, flags=[],
            rationale=[a.rationale for a in g.awards],
        ))
    return out
