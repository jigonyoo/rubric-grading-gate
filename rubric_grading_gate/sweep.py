"""Threshold sensitivity, printed as the two tables in the README.

A control whose result depends on where you happened to put a constant is not a
control, so the constants get swept and the sweep ships with the repo rather than
living in whatever notebook produced the number.

    python -m rubric_grading_gate.sweep
"""
from __future__ import annotations

import os

from . import flags, gate, naive
from .io import load_key, load_responses, load_rubric

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")

PAGE_POINTS = (0.75, 0.80, 0.85, 0.90, 0.95)
EVIDENCE_POINTS = (0.55, 0.65, 0.75, 0.85, 0.95)


def _table(title, points, default, rows):
    head = "".join(f"{('**' + f'{p:.2f}' + '**') if p == default else f'{p:.2f}':>10}"
                   for p in points)
    print(f"\n  {title:<34}{head}")
    for label, values in rows:
        print(f"  {label:<34}" + "".join(f"{v:>10,}" for v in values))


def main() -> None:
    rubric = load_rubric(os.path.join(D, "rubric.json"))
    shipped = load_responses(os.path.join(D, "responses.json"))
    key = load_key(os.path.join(D, "key.json"))

    page_default, evidence_default = naive.PAGE_FLOOR, flags.EVIDENCE_FLOOR
    try:
        wrong, held = [], []
        for t in PAGE_POINTS:
            naive.PAGE_FLOOR = t
            a = gate.accuracy(naive.run(shipped, rubric), key)
            wrong.append(a["released_wrong"])
            held.append(a["held"])
        _table("baseline PAGE_FLOOR", PAGE_POINTS, page_default,
               [("wrong grades released", wrong), ("sheets held", held)])

        wrong, held = [], []
        for t in EVIDENCE_POINTS:
            flags.EVIDENCE_FLOOR = t
            a = gate.accuracy(gate.run(shipped, rubric), key)
            wrong.append(a["released_wrong"])
            held.append(a["held"])
        _table("gate EVIDENCE_FLOOR", EVIDENCE_POINTS, evidence_default,
               [("wrong grades released", wrong), ("sheets held", held)])
    finally:
        naive.PAGE_FLOOR, flags.EVIDENCE_FLOOR = page_default, evidence_default

    print("\n  The baseline has no good setting. The gate's whole sweep moves 16 sheets,")
    print("  which also means the default is not an optimum — just a default.\n")


if __name__ == "__main__":
    main()
