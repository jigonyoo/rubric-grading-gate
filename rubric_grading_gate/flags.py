"""The six reasons a score is not allowed to reach a student.

Each flag names a specific way a grade can be wrong while still looking like a
grade. None of them asks whether the score is *right* — that question is not
answerable without the teacher, which is exactly the point. They ask whether the
score is **supported**, and route the unsupported ones to a human.

    low_evidence_confidence   the words the grade rests on were barely read
    unread_evidence           a criterion scored zero, and the one word that
                              broke the match is the word the reader guessed
    unread_span               part of the answer was not read at all
    rubric_borderline         the points came from a phrasing the rubric itself
                              marks as disputable
    hedged_evidence           the matched claim is negated or qualified
    off_rubric                a substantive, cleanly-read answer matched nothing

`unread_evidence` is the one that is easy to leave out, and it is the one that
costs the most. A zero is a grade too. If you only audit the points you awarded,
every point the reader silently deleted goes out on a report card unexamined.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .io import Response
from .score import Grade

EVIDENCE_FLOOR = 0.75      # below this, the deciding words are not trustworthy
UNREAD_FLOOR = 0.40        # below this, a word was not read at all
SUBSTANTIVE_TOKENS = 8     # shorter than this, a zero is just a blank answer


@dataclass
class Flag:
    response_id: str
    kind: str
    detail: str
    criterion_id: Optional[str] = None


DEFAULT = ("unread_evidence", "hedged_evidence", "rubric_borderline", "off_rubric")
STRICT = DEFAULT + ("low_evidence_confidence", "unread_span")


def evaluate(response: Response, grade: Grade, strict: bool = False) -> List[Flag]:
    enabled = set(STRICT if strict else DEFAULT)
    flags: List[Flag] = []

    # 1 · the confidence of an *awarded* mark — not the page's.  [strict]
    for a in grade.awards:
        if a.span is None or "low_evidence_confidence" not in enabled:
            continue
        conf = response.span_confidence(a.span)
        if conf < EVIDENCE_FLOOR:
            words = " ".join(response.tokens[a.span[0]:a.span[1]])
            flags.append(Flag(
                response.id, "low_evidence_confidence",
                f'{a.points}/{a.out_of} rests on "{words}", read at {conf:.2f} '
                f'(page reads {response.page_confidence:.2f})',
                a.criterion_id))

    # 2 · a zero that the reader may have caused rather than the student
    for a in grade.awards:
        if (a.span is not None or a.near_span is None
                or "unread_evidence" not in enabled):
            continue
        conf = response.confidences[a.near_token]
        if conf < EVIDENCE_FLOOR:
            near = " ".join(response.tokens[a.near_span[0]:a.near_span[1]])
            flags.append(Flag(
                response.id, "unread_evidence",
                f'0/{a.out_of}: the answer reads "{near}", one word off the accepted '
                f'"{a.near_phrase}", and that word was read at {conf:.2f} — '
                f'the zero may belong to the reader',
                a.criterion_id))

    # 3 · something on the page was never read, so no score is complete.  [strict]
    for i, c in enumerate(response.confidences):
        if c < UNREAD_FLOOR and "unread_span" in enabled:
            flags.append(Flag(
                response.id, "unread_span",
                f'token {i} "{response.tokens[i]}" read at {c:.2f} — '
                f'part of the answer is unknown',
                None))
            break

    # 4 · the rubric itself says this phrasing is arguable
    for a in grade.awards:
        if a.disputable and "rubric_borderline" in enabled:
            flags.append(Flag(
                response.id, "rubric_borderline",
                f'{a.points}/{a.out_of} awarded on "{a.matched}", which the rubric '
                f'lists as disputable — a teacher may score this partial',
                a.criterion_id))

    # 5 · the student did not actually commit to the matched claim
    for a in grade.awards:
        if a.hedge and "hedged_evidence" in enabled:
            flags.append(Flag(
                response.id, "hedged_evidence",
                f'{a.points}/{a.out_of} awarded on "{a.matched}" but the answer '
                f'qualifies it with "{a.hedge}"',
                a.criterion_id))

    # 6 · a clean, substantial answer that matched nothing is a rubric gap
    if ("off_rubric" in enabled
            and not grade.matched_any
            and len(response.tokens) >= SUBSTANTIVE_TOKENS):
        flags.append(Flag(
            response.id, "off_rubric",
            f'{len(response.tokens)} words, read at {response.page_confidence:.2f}, '
            f'matched no accepted phrasing — scoring 0 assumes the rubric is complete',
            None))

    return flags
