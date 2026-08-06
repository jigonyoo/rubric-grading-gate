"""Token normalisation and phrase location.

The whole gate rests on one idea: a grade is not supported by a page, it is
supported by a *span*. So every match has to come back with the token indices it
matched on, never just a boolean — those indices are what the confidence layer
and the rationale are both built from.
"""
from __future__ import annotations

import re

_STRIP = re.compile(r"[^a-z0-9]+")


def norm(token: str) -> str:
    """Lowercase, drop punctuation. Empty string if nothing survives."""
    return _STRIP.sub("", token.lower())


def norm_all(tokens):
    return [norm(t) for t in tokens]


def find_span(haystack_norm, phrase: str):
    """Locate `phrase` as a contiguous run of normalised tokens.

    Returns (start, end_exclusive) of the first occurrence, or None. Contiguity
    matters: "less dense than water" and "less water than dense" are not the
    same claim, and a bag-of-words matcher cannot tell them apart.
    """
    needle = [n for n in norm_all(phrase.split()) if n]
    if not needle:
        return None
    n = len(needle)
    for i in range(len(haystack_norm) - n + 1):
        if haystack_norm[i:i + n] == needle:
            return (i, i + n)
    return None


MIN_NEAR = 3   # a one-word miss in a two-word phrase is not a near miss


def find_near_span(haystack_norm, phrase):
    """Locate a run that differs from `phrase` in exactly one token.

    This is the counterpart nobody builds. A grader that finds nothing reports a
    zero, and the zero looks identical whether the student left the claim out or
    the reader mangled one word of it. Returning *where the answer came closest*
    is what lets the next layer ask which of the two happened.

    Returns (span, index_of_the_one_differing_token) or None.
    """
    needle = [n for n in norm_all(phrase.split()) if n]
    n = len(needle)
    if n < MIN_NEAR:
        return None
    for i in range(len(haystack_norm) - n + 1):
        diff = [k for k in range(n) if haystack_norm[i + k] != needle[k]]
        if len(diff) == 1:
            return (i, i + n), i + diff[0]
    return None
