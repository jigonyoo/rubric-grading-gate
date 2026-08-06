"""The scorer — deliberately the least interesting file here.

It walks each criterion, looks for the phrasings the rubric accepts, awards the
points, and writes one sentence saying why. It is a stand-in: swap in a model and
every signature below is unchanged, because what the layer above consumes is not
the score but the **evidence** — which criterion, which span, which phrasing.

That is the whole design claim. A grader that returns a number can only be
trusted or not trusted. A grader that returns the span its number rests on can be
*checked*.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from .io import Question, Response
from .text import find_near_span, find_span, norm_all

HEDGES = {"maybe", "perhaps", "probably", "think", "guess", "unsure", "might", "possibly"}
NEGATIONS = {"not", "isnt", "arent", "never", "dont", "doesnt", "no"}
HEDGE_WINDOW = 4          # tokens before the evidence that can undercut it


@dataclass
class Award:
    criterion_id: str
    points: int              # awarded
    out_of: int
    matched: Optional[str]   # the phrasing that earned it, verbatim from the rubric
    disputable: bool         # matched only via a `weak_of` phrasing
    span: Optional[Tuple[int, int]]
    hedge: Optional[str]     # the hedging or negating word sitting on the evidence
    rationale: str
    # when nothing was awarded: where the answer came closest, and the single
    # token that broke the match. A zero with a near miss behind it is a
    # different object from a zero with silence behind it.
    near_span: Optional[Tuple[int, int]] = None
    near_token: Optional[int] = None
    near_phrase: Optional[str] = None


@dataclass
class Grade:
    response_id: str
    question_id: str
    score: int
    out_of: int
    awards: List[Award]

    @property
    def matched_any(self) -> bool:
        return any(a.span is not None for a in self.awards)


def _hedge_before(tokens_norm, span) -> Optional[str]:
    lo = span[0]
    for i in range(max(0, lo - HEDGE_WINDOW), lo):
        if tokens_norm[i] in HEDGES or tokens_norm[i] in NEGATIONS:
            return tokens_norm[i]
    return None


def grade(response: Response, question: Question) -> Grade:
    tn = norm_all(response.tokens)
    awards: List[Award] = []

    for c in question.criteria:
        span = matched = None
        disputable = False

        for phrase in c.any_of:
            span = find_span(tn, phrase)
            if span:
                matched = phrase
                break
        if span is None:
            for phrase in c.weak_of:
                span = find_span(tn, phrase)
                if span:
                    matched, disputable = phrase, True
                    break

        if span is None:
            near = None
            for phrase in list(c.any_of) + list(c.weak_of):
                near = find_near_span(tn, phrase)
                if near:
                    near_phrase = phrase
                    break
            if near:
                (ns, nt) = near
                why = (f"0/{c.points} — {c.description}: no accepted phrasing found; "
                       f'closest is "{" ".join(response.tokens[ns[0]:ns[1]])}", '
                       f'one word off "{near_phrase}"')
                awards.append(Award(c.id, 0, c.points, None, False, None, None, why,
                                    ns, nt, near_phrase))
            else:
                awards.append(Award(c.id, 0, c.points, None, False, None, None,
                                    f"0/{c.points} — {c.description}: no accepted phrasing found"))
            continue

        hedge = _hedge_before(tn, span)
        why = f'{c.points}/{c.points} — {c.description}: matched "{matched}"'
        if disputable:
            why += " (rubric lists this as a disputable phrasing)"
        if hedge:
            why += f' but the claim is qualified by "{hedge}"'
        awards.append(Award(c.id, c.points, c.points, matched, disputable, span, hedge, why))

    return Grade(response.id, question.id, sum(a.points for a in awards),
                 question.max_points, awards)
