"""CLI gate: grade the batch, hold what is not supported, exit non-zero if
anything is held. A batch that clears the gate is a batch that can be released
to students without a teacher reading it first — so the sign-off is a command,
not a feeling.

    python -m rubric_grading_gate.run \\
        --rubric data/rubric.json --responses data/responses.json --key data/key.json
"""
from __future__ import annotations

import argparse
import json
import sys

from . import gate
from .io import load_key, load_responses, load_rubric


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rubric-grading-gate")
    p.add_argument("--rubric", required=True)
    p.add_argument("--responses", required=True)
    p.add_argument("--key", default=None, help="teacher key, for measuring released accuracy")
    p.add_argument("--queue", default=None, help="write the teacher review queue as JSON")
    p.add_argument("--strict", action="store_true",
                   help="add the two flags the ablation says do not pay for themselves")
    args = p.parse_args(argv)

    rubric = load_rubric(args.rubric)
    responses = load_responses(args.responses)
    decisions = gate.run(responses, rubric, strict=args.strict)
    s = gate.summarize(decisions)

    print(f"\n  {s['total']:,} responses · {len(rubric)} questions")
    print(f"  released: {s['released']:,}   held for teacher review: {s['held']:,} "
          f"({s['hold_rate']:.1%})")
    for kind, count in s["by_reason"].items():
        print(f"    - {kind}: {count}")

    held = [d for d in decisions if not d.released]
    for d in held[:4]:
        print(f"\n    {d.response_id} ({d.student_id}, {d.question_id}) "
              f"scored {d.score}/{d.out_of} — NOT released")
        for f in d.flags:
            print(f"      · {f.kind}: {f.detail}")
    if len(held) > 4:
        print(f"\n    … +{len(held) - 4} more in the queue")

    if args.key:
        key = load_key(args.key)
        a = gate.accuracy(decisions, key)
        print("\n  against the teacher key:")
        print(f"    grades released to students: {a['released']:,}, "
              f"of which wrong: {a['released_wrong']} ({a['released_accuracy']:.2%} correct)")
        print(f"    wrong grades caught by the gate: {a['caught']} of {a['total_wrong']}")
        if a["queue_precision"] is not None:
            print(f"    review queue precision: {a['queue_precision']:.1%} "
                  f"({a['held_wrong']} of {a['held']} held grades were actually wrong)")
        else:
            print("    review queue precision: n/a — the queue is empty")
        if a["escaped"]:
            print(f"    still escaped: {', '.join(a['escaped'][:6])}"
                  + (" …" if len(a["escaped"]) > 6 else ""))

    if args.queue:
        with open(args.queue, "w", encoding="utf-8") as fh:
            json.dump({"summary": s, "queue": [
                {"response_id": d.response_id, "student_id": d.student_id,
                 "question_id": d.question_id,
                 "prompt": rubric[d.question_id].prompt,
                 "provisional_score": d.score,
                 "out_of": d.out_of, "reasons": d.reasons,
                 "flags": [f.__dict__ for f in d.flags], "rationale": d.rationale}
                for d in held]}, fh, indent=2, ensure_ascii=False)
        print(f"\n  queue -> {args.queue}")

    ok = s["held"] == 0
    print(f"\n  GATE: {'PASS ✅ (batch may be released)' if ok else 'HOLD ⛔ (teacher review required)'}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
