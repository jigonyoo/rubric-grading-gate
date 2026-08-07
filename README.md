# rubric-grading-gate

[![CI](https://github.com/jigonyoo/rubric-grading-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/jigonyoo/rubric-grading-gate/actions/workflows/ci.yml)

**A release gate for automatically-marked answer sheets.** It grades against the rubric, then decides which of those grades are *supported* well enough to reach a student and which have to go in front of a teacher first — and it can name the reason, the criterion, and the words on the page for every single one it holds.

> Runs offline. The demo and the gate use the **standard library only** — no model, no keys, no network, zero runtime dependencies. (CI installs pytest; nothing else.)

---

## The problem

Recognition confidence is reported per page. Grades are not earned per page.

Take `R-0001` in this repository. The scan comes back at 0.94 and looks clean, so the batch is released. But the mark for the first criterion rested on four words — `less dense than water` — and the reader was 0.44 sure of one of them. It guessed `clense`. The phrase no longer matched, the student silently lost two marks they had earned, and nothing anywhere in the pipeline is unhappy: the page was clean, the scorer ran, a number came out, and a number is what everyone downstream was expecting. It reaches a report card, and the only person who could have caught it is the one person who got skipped.

The same average hides the mirror case. `R-0003` is a genuinely messy page — 0.73 overall — and gets pulled for review even though every phrase the rubric actually cares about was read at 0.94 or better. The teacher opens it, agrees with the machine, closes it. That is not caution. That is a page-level number being asked a question about a span.

And confidence is only half of it. `light is quicker than sound` earns full marks from a keyword matcher and partial marks from a teacher. `maybe it is less dense than water` earns full marks too. A fluent, correct, cleanly-read answer written in words the rubric does not list earns zero. In all three of those the reader did its job perfectly.

## Quickstart

```bash
make demo             # the page-confidence threshold vs this gate, side by side
make sweep            # regenerate the threshold-sensitivity tables below
docker compose up     # the same demo in a container (the build needs the network)
make test             # the grading tests (pytest)
make gate             # run the gate on the classroom batch (exits non-zero = held)
make gate-clean       # the no-false-alarms case: a clean batch must exit 0
make gate-strict      # the same batch with the two flags the ablation rejected
make queue            # write the teacher review queue to queue.json
```

## What it catches (before → after)

480 answer sheets, 40 students, 12 short-answer questions, one scan. **156 of the 480 machine grades do not match the teacher key.** Both rows below use *the same scorer*; the only difference is what each is willing to release.

| | released | wrong grades released | released accuracy | held | of those, held for nothing |
|---|---|---|---|---|---|
| page confidence ≥ 0.85 | 378 | **128** | 66.14% | 102 | 74 |
| **rubric-grading-gate** | 326 | **6** | **98.16%** | 154 | **4** |

The threshold catches 28 of the 156 bad grades. The gate catches 150. The two queues are not nested: they overlap on 28 sheets, the gate adds 126 and drops 74. **Of the 126 sheets it adds, 122 are a grade that was actually wrong.** Overall, 97.4% of what a teacher opens is real work, against 27% for the threshold.

The three cases the averages hide, each a real address in `data/responses.json`:

```
R-0001  page reads 0.94 · the one deciding word was read at 0.44 and guessed
        scorer 3/5 · teacher key 5/5
        threshold  released  → a wrong grade reached the student
        gate       held      → unread_evidence

R-0002  "light is quicker than sound" — a phrasing the rubric itself calls disputable
        scorer 3/5 · teacher key 2/5
        threshold  released  → a wrong grade reached the student
        gate       held      → rubric_borderline

R-0003  page reads 0.73 · every deciding phrase read at 0.94 or better
        scorer 6/6 · teacher key 6/6
        threshold  held      → a correct grade sent to a teacher for nothing
        gate       released  → nothing to review
```

## The design, in one sentence

**A grader that returns a number can only be trusted or not trusted; a grader that returns the span its number rests on can be checked.**

So `score.py` never returns a bare score. Per criterion it returns which phrasing matched, *which token indices it matched on*, whether that phrasing is one the rubric flags as arguable, and whether a hedge or a negation sits on it. Everything else here is built on those spans:

- **A grade's confidence is the confidence of its span, not of its page.** The rest of the page is not evidence for anything. That idea has two directions, and only one of them turned out to be worth running — see below.
- **Zeros are graded too.** When a criterion fails to match, `text.find_near_span` looks for a run of the answer that differs from an accepted phrasing in exactly one token. If that token is also the one the reader was least sure of, the zero is more likely the reader's than the student's. This is the check that is easy to leave out — you audit the marks you gave, not the marks something silently deleted.

The direction that did **not** survive measurement is the obvious one: checking the confidence of the words an *awarded* mark rests on (`Response.span_confidence`, used only by `low_evidence_confidence`, which is `--strict`). In the default configuration every number below is measured under, span confidence on awarded marks is never computed at all. That is not an oversight, it is the ablation result.

## Four flags, not six

Six flags were written. **Four are on by default.** The other two are behind `--strict`, and the reason is measured rather than argued:

| flag | held | wrong grades released if this flag is dropped |
|---|---|---|
| `hedged_evidence` — a hedge or negation sits in the 4 tokens before the matched claim | 66 | 6 → **64** |
| `off_rubric` — a substantive answer matched no accepted phrasing | 44 | 6 → **37** |
| `unread_evidence` — a zero whose one breaking word was guessed | 39 | 6 → **27** |
| `rubric_borderline` — marks from a phrasing the rubric calls disputable | 26 | 6 → **27** |
| | | |
| `low_evidence_confidence` — an *awarded* mark rests on badly-read words | *strict* | — |
| `unread_span` — some word on the page was never read at all | *strict* | — |

Turning both strict flags on adds **49 sheets** to the teacher's queue and catches **zero** grades the four defaults miss — the same six escape either way. Queue precision falls from 97.4% to 73.9%, and released accuracy goes *down* slightly (98.16% → 97.83%), because the extra holds are all correct grades.

⭐ **The one in the strict set is the check anyone would build first.** *"Was the evidence for this mark read well?"* sounds like the whole problem, and on this batch it finds nothing on its own — because a phrase that was read badly but *still matched* has usually still produced the right mark. The value is almost entirely on the other side of the ledger, on the marks that were **not** awarded. Same signal, opposite direction, and only one of the two directions is worth a teacher's evening. `unread_span` is the other kind of mistake: it is a policy, not a prediction — a refusal to certify a grade over an answer that was not fully read. Defensible, and on this batch it puts 23 sheets in front of a teacher that the four defaults had not already held, of which **none** is a wrong grade. (`low_evidence_confidence` adds 31, also none.)

Keeping all six would have made the queue look thorough. The ablation is `test_every_default_flag_pays_for_itself` and `test_the_two_excluded_flags_catch_nothing_the_other_four_miss`.

## How it's verified

The verification is a **test suite**, not a claim. A clean batch must be released whole, with zero holds and zero wrong grades — a gate that cannot tell a good batch from a bad one is a stall, not a control. Every default flag must fire, and must cost the batch something measurable when removed. The threshold that ships must demonstrably miss most of what the gate catches. The grades that still escape are asserted to be *only* misreads the reader rated above the flag's floor. And the four failure modes named under *Honest limitations* each have a test that fails if they quietly get worse — an admitted limitation that nothing holds in place is just a sentence.

```
25 passed                   # pytest
156 wrong grades            # in the batch, measured against the teacher key
150 caught / 6 escaped      # gate; the threshold catches 28
97.4%                       # of the review queue is a genuinely wrong grade
0 holds on a clean batch    # no false alarms
fixtures reproducible       # CI regenerates them and fails on any diff
```

CI runs the gate both ways: a clean batch must pass, the classroom batch must be blocked. A gate that waves a bad batch through fails its own build.

### Threshold sensitivity

A control whose result depends on where you happened to put a constant is not a control. Both are swept on the same data by `make sweep`, which prints them:

| baseline `PAGE_FLOOR` | 0.75 | 0.80 | **0.85** | 0.90 | 0.95 |
|---|---|---|---|---|---|
| wrong grades released | 153 | 147 | **128** | 33 | 1 |
| sheets held | 28 | 45 | **102** | 365 | 477 |

| gate `EVIDENCE_FLOOR` | 0.55 | 0.65 | **0.75** | 0.85 | 0.95 |
|---|---|---|---|---|---|
| wrong grades released | 16 | 9 | **6** | 4 | 0 |
| sheets held | 144 | 151 | **154** | 156 | 160 |

The baseline has no good setting: between 0.85 and 0.90 it goes from releasing 128 wrong grades to holding three quarters of the class. The gate moves 16 sheets across its entire sweep, and the direction is monotone and cheap — which also means 0.75 is not the optimum, it is just the default. Read this as a property of deciding on the evidence rather than on the page, and read the first two limitations before reading it as a general result.

## Honest limitations

```
· Synthetic data: 480 generated responses over 12 questions, one rubric, one reader.
  A demonstrator of the method. Not a benchmark, and not a report on a deployment.
· ⚠️ The fixture injects damage in the same vocabulary the flags are written in — a
  hedge goes in, `hedged_evidence` comes out. So "150 of 156 caught" is partly a
  property of scripts/make_data.py and should not be quoted as a detection rate.
  What the fixture can honestly settle is narrower: that a page-confidence
  threshold does not see these failures, that two of the six flags cost more than
  they return, and where the design is blind. Those three survive the objection.
· 6 wrong grades are still released, and they are all the same thing: the reader
  misread a word and rated it above the flag's floor. Raising the floor to 0.95
  catches all six here — but only because the generator caps misread confidence at
  0.94, so that is a fact about the fixture, not a safe setting. The general case,
  a misread the reader is confident about, is not in the confidence signal at any
  threshold. A second independent read of the disagreeing span is the layer that
  catches it, and it is out of scope here.
· The scorer is a phrase matcher, deliberately. It stands in for whatever actually
  marks the paper. The claim here is about the layer above it, and that layer only
  needs the marker to report evidence spans alongside its score. A marker that
  returns a bare number cannot be gated this way at all — which is the main
  integration constraint, and worth knowing before you pick one.
· `rubric_borderline` only knows a phrasing is arguable because the rubric says so
  in `weak_of`. Writing that list is teacher work. The gate makes the disputes
  visible and routes them; it does not discover them.
· `find_near_span` is a one-token edit at word level. Two mangled words in the same
  phrase, or a phrase broken across a line, are not recovered.
· `off_rubric` requires the WHOLE answer to have matched nothing. A student who
  phrases one criterion in their own words and the rest in the rubric's loses those
  marks silently and the sheet is released. The fixture cannot produce that case,
  so the batch numbers above are blind to it; it is pinned instead by
  test_admitted_limit_partially_off_rubric_answers_are_released. This is the
  largest known hole in the design.
· `off_rubric` also fires on a substantive answer the reader simply mangled beyond
  recognition. Right call, wrong sentence in the queue.
· `hedged_evidence` looks 4 tokens back from the evidence and no further, and never
  forward. "i think that the real reason here is that ice is less dense than water"
  and "ice is less dense than water is not the reason at all" both take full marks
  and are released. Pinned by test_admitted_limit_hedges_only_count_within_the_window.
· Two mangled words in the same phrase leave no near miss, so nothing looks at their
  confidence at all — the sheet is released with the marks gone and no flag, even at
  0.15. Pinned by test_admitted_limit_a_two_word_misread_is_released_unflagged.
· Handwriting recognition is not in here and is not claimed. The input is text with
  per-token confidences. Readers that emit that shape exist; whether the one you
  have does is the first thing to check.
· It gates the release. It does not mark the paper, correct the transcription,
  annotate the image, or decide the disputed grades — it names them and hands them
  to the person whose job that is.
```

## Layout

```
rubric_grading_gate/  text.py · io.py · score.py · flags.py · gate.py
                      naive.py (the threshold that ships) · run.py (gate) · demo.py
data/                 rubric.json · responses.json · responses_clean.json
                      key.json · key_clean.json   (the teacher key, built from what
                                                   the student wrote — never from
                                                   what the scorer would say)
scripts/make_data.py  deterministic fixture generator
tests/                test_grading_gate.py
Dockerfile · docker-compose.yml · .github/workflows/ci.yml
```

MIT © 2026 Jigon Yoo
