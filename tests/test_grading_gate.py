"""The sign-off, as tests. Standard library only, offline, no keys.

Green means: a clean batch is released untouched, each of the four default flags
is caught individually, the page-confidence threshold that ships demonstrably
misses most of what they catch, the two flags kept out of the default set are
held to the ablation that excluded them, and the grades that still escape are
exactly the ones this design says it cannot catch — asserted, not promised.
"""
import os

import pytest

from rubric_grading_gate import flags as flagmod, gate, naive
from rubric_grading_gate.io import load_key, load_responses, load_rubric
from rubric_grading_gate.score import grade as grade_one

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

RUBRIC = load_rubric(os.path.join(D, "rubric.json"))
CLEAN = load_responses(os.path.join(D, "responses_clean.json"))
SHIPPED = load_responses(os.path.join(D, "responses.json"))
KEY_CLEAN = load_key(os.path.join(D, "key_clean.json"))
KEY = load_key(os.path.join(D, "key.json"))

CLEAN_DEC = gate.run(CLEAN, RUBRIC)
DEC = gate.run(SHIPPED, RUBRIC)
STRICT_DEC = gate.run(SHIPPED, RUBRIC, strict=True)
NAIVE_DEC = naive.run(SHIPPED, RUBRIC)

BY_ID = {d.response_id: d for d in DEC}
BY_ID_NAIVE = {d.response_id: d for d in NAIVE_DEC}


def _reasons(rid):
    return set(BY_ID[rid].reasons)


# --- no false alarms -------------------------------------------------------

def test_clean_batch_is_released_whole():
    # a crisply scanned batch of unambiguous answers must cost a teacher nothing
    assert gate.summarize(CLEAN_DEC)["held"] == 0


def test_clean_batch_scores_match_the_key_exactly():
    # and the scorer must be right on it, or holding nothing would mean nothing
    assert gate.accuracy(CLEAN_DEC, KEY_CLEAN)["released_wrong"] == 0


# --- the check that ships --------------------------------------------------

def test_page_confidence_threshold_releases_most_of_the_wrong_grades():
    a = gate.accuracy(NAIVE_DEC, KEY)
    assert a["released_wrong"] > 90            # ~1 in 5 released grades is wrong
    assert a["released_accuracy"] < 0.80


def test_the_gate_releases_far_fewer_wrong_grades():
    n = gate.accuracy(NAIVE_DEC, KEY)
    g = gate.accuracy(DEC, KEY)
    assert g["released_wrong"] <= 10
    assert g["released_accuracy"] > 0.97
    assert g["released_wrong"] < n["released_wrong"] / 10


def test_the_queue_is_worth_a_teachers_time():
    # holding everything would also score 100% released accuracy; the queue has
    # to be mostly real work or the gate is just a way of doing nothing
    a = gate.accuracy(DEC, KEY)
    assert a["queue_precision"] > 0.95
    assert gate.summarize(DEC)["hold_rate"] < 0.35


# --- the three named cases -------------------------------------------------

def test_1_crisp_page_with_one_guessed_word_is_held():
    d = BY_ID["R-0001"]
    r = next(x for x in SHIPPED if x.id == "R-0001")
    assert r.page_confidence > 0.85            # the page looks fine
    assert BY_ID_NAIVE["R-0001"].released      # so the threshold ships the grade
    assert d.score != KEY["R-0001"]            # and the grade is wrong
    assert "unread_evidence" in _reasons("R-0001")


def test_2_disputable_phrasing_earns_full_marks_and_is_held():
    d = BY_ID["R-0002"]
    assert BY_ID_NAIVE["R-0002"].released
    assert d.score == 3 and KEY["R-0002"] == 2
    assert "rubric_borderline" in _reasons("R-0002")


def test_3_messy_page_with_crisp_evidence_is_released():
    # the mirror image, and the reason a page-level threshold is not conservative
    # but simply aimed at the wrong thing
    r = next(x for x in SHIPPED if x.id == "R-0003")
    assert r.page_confidence < naive.PAGE_FLOOR
    assert not BY_ID_NAIVE["R-0003"].released  # threshold sends it to a teacher
    assert BY_ID["R-0003"].released            # gate does not
    assert BY_ID["R-0003"].score == KEY["R-0003"]


# --- every flag fires, and each one earns its place ------------------------

@pytest.mark.parametrize("kind", flagmod.DEFAULT)
def test_every_default_flag_fires_on_the_batch(kind):
    assert any(kind in d.reasons for d in DEC), f"{kind} never fired"


@pytest.mark.parametrize("kind", set(flagmod.STRICT) - set(flagmod.DEFAULT))
def test_the_strict_flags_still_work_when_asked_for(kind):
    # they were excluded for what they cost, not because they are broken
    assert any(kind in d.reasons for d in STRICT_DEC), f"{kind} never fired"


def test_every_default_flag_pays_for_itself():
    # ablation: drop one flag, and the batch must get measurably worse. A flag
    # that changes nothing when removed is decoration on a review queue that
    # somebody has to read.
    base = gate.accuracy(DEC, KEY)
    for kind in flagmod.DEFAULT:
        rel_wrong = held = 0
        for d in DEC:
            keep = [f for f in d.flags if f.kind != kind]
            if keep:
                held += 1
            elif KEY[d.response_id] != d.score:
                rel_wrong += 1
        assert rel_wrong > base["released_wrong"], (
            f"dropping {kind} releases no extra wrong grades — it is not earning its place")
        assert held < base["held"]


def test_the_two_excluded_flags_catch_nothing_the_other_four_miss():
    # this is why they are off by default, and it is measured, not asserted by
    # taste: strict holds 49 more sheets and releases exactly the same errors.
    strict = gate.accuracy(STRICT_DEC, KEY)
    base = gate.accuracy(DEC, KEY)
    assert set(strict["escaped"]) == set(base["escaped"])
    assert strict["held"] > base["held"] + 40
    assert strict["queue_precision"] < base["queue_precision"] - 0.20


def test_the_zero_side_flag_is_the_one_that_pays():
    # the check anyone writes first — "was the evidence for this mark read well?"
    # — is in the strict set precisely because a badly-read phrase that still
    # matched has usually still produced the right mark. The same signal aimed at
    # the marks that were *not* awarded is where the errors are.
    per = {}
    for d in STRICT_DEC:
        if d.released:
            continue
        wrong = KEY[d.response_id] != d.score
        for k in d.reasons:
            hit = per.setdefault(k, [0, 0])
            hit[0] += 1
            hit[1] += int(wrong)
    awarded_side = per["low_evidence_confidence"]
    zero_side = per["unread_evidence"]
    assert zero_side[1] / zero_side[0] > 0.90
    assert awarded_side[1] / awarded_side[0] < 0.40


def test_off_rubric_does_not_fire_on_blank_answers():
    # a student who wrote "i dont know" scores 0 and needs no teacher
    blanks = [r for r in SHIPPED if len(r.tokens) < flagmod.SUBSTANTIVE_TOKENS]
    assert blanks
    for r in blanks:
        assert "off_rubric" not in BY_ID[r.id].reasons


def test_every_held_response_can_say_why_per_criterion():
    for d in DEC:
        if d.released:
            continue
        assert d.flags and all(f.detail for f in d.flags)
        assert len(d.rationale) == len(RUBRIC[d.question_id].criteria)


# --- the stated limit, asserted rather than promised -----------------------

def test_what_escapes_is_only_ever_a_misread_rated_above_the_floor():
    a = gate.accuracy(DEC, KEY)
    for rid in a["escaped"]:
        r = next(x for x in SHIPPED if x.id == rid)
        d = BY_ID[rid]
        g = grade_one(r, RUBRIC[r.question_id])
        near = [x for x in g.awards if x.span is None and x.near_span is not None]
        assert near, f"{rid} escaped for a reason this design did not predict"
        # the word that broke the match was rated above the floor, so the flag
        # could not fire. Note what this does and does not show: on this fixture
        # a higher floor would catch all six, because the generator caps misread
        # confidence at 0.94. The real failure — a misread the reader is sure
        # about — is not in the confidence signal at any threshold.
        assert all(r.confidences[x.near_token] >= flagmod.EVIDENCE_FLOOR for x in near)
        assert d.released


# --- the gate as a command -------------------------------------------------

def test_exit_codes():
    from rubric_grading_gate.run import main
    clean = ["--rubric", os.path.join(D, "rubric.json"),
             "--responses", os.path.join(D, "responses_clean.json")]
    shipped = ["--rubric", os.path.join(D, "rubric.json"),
               "--responses", os.path.join(D, "responses.json")]
    assert main(clean) == 0
    assert main(clean + ["--strict"]) == 0
    assert main(shipped) != 0


# --- the failure modes the README admits to, pinned so they stay true ------

def _synthetic(text, conf=0.96, lows=(), qid="Q1"):
    """A hand-built response, for probing behaviour the fixture cannot produce."""
    from rubric_grading_gate.io import Response
    toks = text.split()
    cs = [lows.get(i, conf) if isinstance(lows, dict) else conf for i in range(len(toks))]
    return Response("X-0001", "S-000", qid, toks, cs)


def _decide(resp):
    from rubric_grading_gate import flags as fl
    from rubric_grading_gate.score import grade as g
    gr = g(resp, RUBRIC[resp.question_id])
    return gr, fl.evaluate(resp, gr)


def test_negations_are_detected_and_not_only_hedges():
    # NEGATIONS has no coverage in the fixture; without this it is dead code
    # advertising behaviour nobody checked.
    grade, fl = _decide(_synthetic("it is not less dense than water"))
    assert "hedged_evidence" in {f.kind for f in fl}


def test_admitted_limit_partially_off_rubric_answers_are_released():
    # off_rubric requires the WHOLE answer to match nothing. A student who
    # phrases one criterion in their own words loses those marks silently.
    # This is in the README's limitations; asserted here so it cannot quietly
    # become false or quietly get worse.
    grade, fl = _decide(_synthetic(
        "it is because ice is less dense than water and freezing locks the "
        "molecules into a roomier arrangement which is why you see it sitting up top"))
    assert grade.score == 2 and grade.out_of == 5     # 3 marks lost to phrasing
    assert fl == []                                   # and nothing flags it


def test_admitted_limit_hedges_only_count_within_the_window_before_the_span():
    from rubric_grading_gate.score import HEDGE_WINDOW
    assert HEDGE_WINDOW == 4
    far = _synthetic("i think that the real reason here is that ice is less dense than water")
    after = _synthetic("ice is less dense than water is not the reason at all")
    for r in (far, after):
        _, fl = _decide(r)
        assert "hedged_evidence" not in {f.kind for f in fl}


def test_admitted_limit_a_two_word_misread_is_released_unflagged():
    # find_near_span recovers a one-token edit. Two mangled words in the same
    # phrase leave no near miss, so nothing looks at the 0.15 confidences.
    r = _synthetic("the reason is that yeast prodvces earbon dioxide and also the "
                   "heat of the oven expands the gas",
                   lows={4: 0.15, 5: 0.15}, qid="Q11")
    grade, fl = _decide(r)
    assert grade.score == 1 and grade.out_of == 5   # 2 marks lost to the reader
    assert fl == []                                 # nothing looked at the 0.15s
