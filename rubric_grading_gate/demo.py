"""Side by side: the page-confidence threshold that ships, this gate, and this
gate with the two flags the ablation rejected.

All three grade the same batch with the same scorer. They differ only in what
they are willing to let through, and the tables are the whole argument.
"""
from __future__ import annotations

import os

from . import flags as flagmod
from . import gate, naive
from .io import load_key, load_responses, load_rubric

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")


def _row(label, dec, key):
    a = gate.accuracy(dec, key)
    return (f"  {label:<32} {a['released']:>8,} {a['released_wrong']:>7} "
            f"{a['released_accuracy']:>10.2%} {a['held']:>6,} "
            f"{a['held'] - a['held_wrong']:>8}")


def main() -> None:
    rubric = load_rubric(os.path.join(D, "rubric.json"))
    shipped = load_responses(os.path.join(D, "responses.json"))
    key = load_key(os.path.join(D, "key.json"))

    n_dec = naive.run(shipped, rubric)
    g_dec = gate.run(shipped, rubric)
    s_dec = gate.run(shipped, rubric, strict=True)

    total_wrong = gate.accuracy(g_dec, key)["total_wrong"]
    print(f"\n  {len(shipped):,} answer sheets, one scan, one rubric, one scorer.")
    print(f"  {total_wrong} of the {len(shipped):,} machine grades do not match the teacher key.\n")
    print(f"  {'':<32} {'released':>8} {'  wrong':>7} {'   correct':>10} "
          f"{'  held':>6} {'  wasted':>8}")
    print(f"  {'-' * 74}")
    print(_row(f"page confidence >= {naive.PAGE_FLOOR}", n_dec, key))
    print(_row("rubric-grading-gate", g_dec, key))
    print(_row("  … --strict (6 flags)", s_dec, key))
    print("\n  'wasted' = correct grades sent to a teacher who had nothing to change.\n")

    print("  the three cases the averages hide:\n")
    idx_n = {d.response_id: d for d in n_dec}
    idx_g = {d.response_id: d for d in g_dec}
    by_id = {r.id: r for r in shipped}
    notes = {
        "R-0001": "crisp page, the one deciding word guessed",
        "R-0002": "full marks awarded on a phrasing the rubric calls disputable",
        "R-0003": "badly scanned page, every deciding phrase read cleanly",
    }
    for rid, note in notes.items():
        n, g, r = idx_n[rid], idx_g[rid], by_id[rid]
        true = key[rid]
        print(f"    {rid} · {note}  (page reads {r.page_confidence:.2f})")
        print(f"      scorer says {g.score}/{g.out_of}, teacher key {true}/{g.out_of}")
        verdict_n = "released" if n.released else "held"
        note_n = ("← a wrong grade reached the student" if n.released and n.score != true
                  else "← a correct grade sent to a teacher for nothing"
                  if not n.released and n.score == true else "")
        print(f"      threshold: {verdict_n:<8} {note_n}")
        print(f"      gate:      {'released' if g.released else 'held':<8} "
              f"{'← ' + ', '.join(g.reasons) if not g.released else '← nothing to review'}\n")

    print("  what each flag is worth — drop it, and see what gets released:\n")
    base = gate.accuracy(g_dec, key)
    print(f"    {'flag':<26}{'held':>6}{'extra wrong if dropped':>25}")
    for kind in flagmod.DEFAULT:
        held = extra = 0
        for d in g_dec:
            keep = [f for f in d.flags if f.kind != kind]
            if keep:
                held += 1
            elif key[d.response_id] != d.score:
                extra += 1
        n_hit = sum(1 for d in g_dec if kind in d.reasons)
        print(f"    {kind:<26}{n_hit:>6}{extra - base['released_wrong']:>25}")
    st = gate.accuracy(s_dec, key)
    print(f"\n    the two --strict flags add {st['held'] - base['held']} sheets to the queue and "
          f"catch {len(set(base['escaped']) - set(st['escaped']))} errors the four above miss.")
    print("    That is why they are off by default.\n")

    if base["escaped"]:
        print(f"  and what still gets past: {len(base['escaped'])} grades "
              f"({', '.join(base['escaped'])}) — every one a word the\n"
              f"  reader misread and then rated above the flag's floor "
              f"({flagmod.EVIDENCE_FLOOR}).\n"
              f"  Raising that floor catches them here, but only because this fixture's\n"
              f"  misread confidences stop at 0.94 — that is a property of the generator,\n"
              f"  not a safe setting. The general failure, a misread the reader is\n"
              f"  confident about, is not in the confidence signal at all. It needs a\n"
              f"  second independent read, and that is out of scope. See the README.\n")


if __name__ == "__main__":
    main()
