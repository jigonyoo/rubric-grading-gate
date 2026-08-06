"""Deterministic fixture generator — 40 students, 12 questions, two scans.

Everything here is seeded and byte-reproducible; CI regenerates and fails on any
diff. The teacher key is built from what the student wrote, never from what the
scorer would say, so the scorer is free to be wrong and it is, in both directions.

⚠️ Read this before quoting any number the fixture produces. The damage injected
here is described in the same vocabulary the flags are written in — a hedge goes
in, `hedged_evidence` comes out. That makes the catch rate a property of this
file as much as of the gate, and it is why README calls the numbers a
demonstration and not a benchmark. What the fixture can honestly settle is
narrower and still worth settling: whether a page-level confidence threshold sees
these failures (it does not), whether each flag costs more teacher time than it
saves (two of them do), and where the design is blind (a confident misread).

    python scripts/make_data.py
"""
from __future__ import annotations

import json
import math
import os
import random

SEED = 20260806
N_STUDENTS = 40
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# --------------------------------------------------------------------------
# The unit. `paraphrase` never contains an accepted phrasing — it is how a
# student can be right in words the rubric does not list.
# --------------------------------------------------------------------------
BANK = [
    ("Q1", "Explain why ice floats on water.", [
        ("Q1C1", 2, "ice is less dense than liquid water",
         ["less dense than water", "lower density than water", "not as dense as water"],
         ["lighter than water"],
         "one lump of it weighs less for the room it takes up"),
        ("Q1C2", 2, "the open hydrogen-bonded structure of ice",
         ["open crystal lattice", "hydrogen bonds hold the molecules apart",
          "molecules are spaced further apart"],
         [],
         "freezing locks the molecules into a roomier arrangement"),
        ("Q1C3", 1, "and so it floats",
         ["so it floats", "it stays on the surface"],
         [],
         "which is why you see it sitting up top"),
    ]),
    ("Q2", "Why do you see lightning before you hear thunder?", [
        ("Q2C1", 2, "light travels much faster than sound",
         ["light travels faster than sound", "light is much faster than sound"],
         ["light is quicker than sound"],
         "the flash gets to you at a speed the bang cannot come close to"),
        ("Q2C2", 2, "the actual speeds",
         ["sound travels about 343 metres per second",
          "light travels about 300 million metres per second"],
         [],
         "one covers a kilometre in three seconds and the other in a blink"),
        ("Q2C3", 1, "so the flash arrives first",
         ["so the flash arrives first", "the sound arrives later"],
         [],
         "the order you notice them is just the order they land"),
    ]),
    ("Q3", "Describe what happens in photosynthesis.", [
        ("Q3C1", 2, "the inputs",
         ["carbon dioxide and water"],
         ["air and water"],
         "the gas the plant takes in through its leaves plus what it draws up the stem"),
        ("Q3C2", 2, "the energy source",
         ["energy from sunlight", "light energy from the sun"],
         [],
         "the plant runs the whole thing on daylight"),
        ("Q3C3", 2, "the outputs",
         ["glucose and oxygen", "sugar and oxygen"],
         [],
         "it ends up with food for itself and the gas we breathe"),
    ]),
    ("Q4", "A metal spoon and a wooden spoon are in the same drawer. Why does the metal one feel colder?", [
        ("Q4C1", 3, "metal conducts heat away from the hand faster",
         ["metal is a better conductor of heat", "metal conducts heat away from your hand faster"],
         ["heat moves out of your hand quickly"],
         "your fingers lose warmth into it much more readily"),
        ("Q4C2", 2, "both are at the same temperature",
         ["they are both at the same temperature", "the temperature is the same for both"],
         [],
         "neither one is actually any colder than the other"),
    ]),
    ("Q5", "What causes the seasons?", [
        ("Q5C1", 3, "the tilt of the earth's axis",
         ["the earth is tilted on its axis", "the axis of the earth is tilted"],
         ["the earth leans over"],
         "our planet does not sit upright as it goes round"),
        ("Q5C2", 2, "not the distance from the sun",
         ["distance from the sun is not the cause",
          "it is not because of the distance from the sun"],
         [],
         "how far away we are has almost nothing to do with it"),
    ]),
    ("Q6", "Why does a balloon stick to a wall after you rub it on your hair?", [
        ("Q6C1", 2, "the balloon gains electrons and a negative charge",
         ["rubbing transfers electrons to the balloon", "it becomes negatively charged"],
         ["it gets static on it"],
         "the rubbing leaves it holding an extra helping of tiny negative bits"),
        ("Q6C2", 2, "it induces the opposite charge in the wall",
         ["induces an opposite charge in the wall",
          "it pushes electrons away leaving a positive surface"],
         [],
         "the surface it meets ends up with the reverse arrangement"),
        ("Q6C3", 1, "opposite charges attract",
         ["opposite charges attract"],
         [],
         "and those two then pull towards each other"),
    ]),
    ("Q7", "Why is the sky blue?", [
        ("Q7C1", 3, "short wavelengths scatter more",
         ["blue light scatters more than red light",
          "shorter wavelengths are scattered more by the air"],
         ["blue bounces around more"],
         "the bluer end of daylight gets knocked off course by the atmosphere far more"),
        ("Q7C2", 2, "so it reaches the eye from every direction",
         ["scattered blue light reaches your eyes from every direction"],
         [],
         "so it seems to come at you from the whole dome overhead"),
    ]),
    ("Q8", "Why does the sea have tides?", [
        ("Q8C1", 3, "the moon's gravitational pull on the ocean",
         ["the gravitational pull of the moon", "the moon's gravity pulls on the ocean"],
         ["the moon pulls the sea"],
         "our satellite tugs on the water as it goes round"),
        ("Q8C2", 2, "two bulges, two high tides a day",
         ["there are two bulges so there are two high tides a day"],
         [],
         "the water piles up on both sides at once which is why it comes in twice"),
    ]),
    ("Q9", "Why does a moving bicycle stay upright when a stationary one falls over?", [
        ("Q9C1", 3, "steering into the lean recovers the balance",
         ["the rider steers into the lean to correct it",
          "steering into the fall moves the wheels back under the centre of mass"],
         ["you balance it by turning"],
         "you keep catching the fall by aiming the front wheel where you are toppling"),
        ("Q9C2", 2, "the gyroscopic effect is not the whole story",
         ["gyroscopic effect alone is not enough to explain it"],
         [],
         "the spinning-wheel explanation on its own does not survive testing"),
    ]),
    ("Q10", "What is the difference between mass and weight?", [
        ("Q10C1", 2, "mass is the quantity of matter",
         ["mass is the amount of matter in an object"],
         [],
         "one of them is simply how much stuff there is"),
        ("Q10C2", 2, "weight is the gravitational force on that mass",
         ["weight is the force of gravity on that mass"],
         ["weight is how heavy it is"],
         "the other is the pull the planet puts on that stuff"),
        ("Q10C3", 1, "different units",
         ["mass is measured in kilograms and weight in newtons"],
         [],
         "and the two are not even recorded in the same units"),
    ]),
    ("Q11", "Why does bread dough rise?", [
        ("Q11C1", 2, "yeast produces carbon dioxide",
         ["yeast produces carbon dioxide"],
         ["the yeast makes gas"],
         "the living culture in it gives off bubbles as it feeds"),
        ("Q11C2", 2, "gluten traps the gas",
         ["gluten traps the gas in the dough"],
         [],
         "the stretchy network in the flour holds those bubbles in"),
        ("Q11C3", 1, "the oven expands it further",
         ["the heat of the oven expands the gas"],
         [],
         "and baking pushes it up further still"),
    ]),
    ("Q12", "Why does the moon go through phases?", [
        ("Q12C1", 2, "half of it is always lit",
         ["half the moon is always lit by the sun"],
         [],
         "one side of it is in daylight the entire time"),
        ("Q12C2", 3, "we see a changing fraction of the lit half",
         ["we see different fractions of the lit half as it orbits the earth"],
         ["the angle changes as it goes round"],
         "how much of that daylit side faces us shifts through the month"),
    ]),
]

LEADS = ["this happens because", "the reason is that", "it is because", "my answer is that"]
JOINS = ["and", "and also", "as well as this", "in addition"]
BLANKS = ["i dont know", "not sure sorry", "no idea", "i left this one"]
HEDGES = ["maybe", "i think", "probably", "possibly"]

# realistic reader confusions, applied to the first character that matches
CONFUSE = {"d": "cl", "m": "rn", "n": "ri", "o": "0", "l": "1", "s": "5",
           "e": "c", "a": "o", "t": "f", "h": "b", "g": "q", "u": "v",
           "w": "vv", "i": "l", "r": "v", "c": "e"}


def garble(word: str) -> str:
    for i, ch in enumerate(word):
        if ch in CONFUSE:
            return word[:i] + CONFUSE[ch] + word[i + 1:]
    return word + "l"


def partial(points: int) -> int:
    """What a teacher gives for a right-idea-wrong-commitment answer."""
    return int(math.ceil(points / 2))


# --------------------------------------------------------------------------


class Builder:
    """Accumulates tokens while remembering which indices each phrase occupies."""

    def __init__(self):
        self.tokens = []
        self.spans = {}          # criterion_id -> (lo, hi)

    def add(self, text, cid=None):
        words = text.split()
        lo = len(self.tokens)
        self.tokens.extend(words)
        if cid:
            self.spans[cid] = (lo, lo + len(words))


def build(plan, rng):
    """plan: list of (criterion, mode) where mode in clear|weak|hedge|paraphrase."""
    b = Builder()
    if not plan:
        b.add(rng.choice(BLANKS))
        return b, 0

    b.add(rng.choice(LEADS))
    key = 0
    for i, (c, mode) in enumerate(plan):
        if i:
            b.add(rng.choice(JOINS))
        cid, points, _desc, any_of, weak_of, para = c
        if mode == "paraphrase":
            b.add(para)
            key += points
        elif mode == "weak":
            b.add(rng.choice(weak_of), cid)
            key += partial(points)
        elif mode == "hedge":
            b.add(rng.choice(HEDGES))
            b.add(rng.choice(any_of), cid)
            key += partial(points)
        else:
            b.add(rng.choice(any_of), cid)
            key += points
    return b, key


def confs(n, rng, lo=0.90, hi=0.99):
    return [round(rng.uniform(lo, hi), 2) for _ in range(n)]


def response(rid, sid, qid, tokens, cs):
    return {"response_id": rid, "student_id": sid, "question_id": qid,
            "tokens": [{"t": t, "c": c} for t, c in zip(tokens, cs)]}


def generate():
    rng = random.Random(SEED)
    rubric = {"questions": [
        {"id": qid, "prompt": prompt,
         "criteria": [{"id": c[0], "points": c[1], "description": c[2],
                       "any_of": list(c[3]), "weak_of": list(c[4])} for c in crits]}
        for qid, prompt, crits in BANK]}

    clean, shipped, key_clean, key_shipped = [], [], {}, {}
    n = 0
    for s in range(N_STUDENTS):
        sid = f"S-{s + 1:03d}"
        for qid, _prompt, crits in BANK:
            n += 1
            rid = f"R-{n:04d}"

            # --- what this student actually demonstrated -------------------
            known = [c for c in crits if rng.random() < 0.62]

            # --- the control scan: clear phrasings, crisp read -------------
            cb, ckey = build([(c, "clear") for c in known], rng)
            clean.append(response(rid, sid, qid, cb.tokens, confs(len(cb.tokens), rng)))
            key_clean[rid] = ckey

            # --- the classroom scan ---------------------------------------
            roll = rng.random()
            if known and roll < 0.05:
                plan = [(c, "paraphrase") for c in known]          # off-rubric
            else:
                plan = []
                for c in known:
                    r2 = rng.random()
                    if c[4] and r2 < 0.09 and c[1] >= 2:
                        plan.append((c, "weak"))
                    elif r2 < 0.15 and c[1] >= 2:
                        plan.append((c, "hedge"))
                    else:
                        plan.append((c, "clear"))
            sb, skey = build(plan, rng)
            toks, cs = list(sb.tokens), confs(len(sb.tokens), rng, 0.80, 0.99)

            # --- what the reader did to it --------------------------------
            # What the reader did to it. The confidence a misread word gets is
            # drawn across the whole range on purpose: a reader that was only
            # ever unsure when it was wrong would make this problem easy, and
            # thresholds tuned against a gap in the data prove nothing.
            spans = list(sb.spans.values())
            roll = rng.random()
            if spans and roll < 0.14:                              # a word misread
                lo, hi = spans[rng.randrange(len(spans))]
                j = rng.randrange(lo, hi)
                toks[j] = garble(toks[j])
                cs[j] = round(rng.uniform(0.28, 0.94), 2)
            elif spans and roll < 0.22:                            # read right, unsure
                lo, hi = spans[rng.randrange(len(spans))]
                for k in range(lo, hi):
                    cs[k] = round(rng.uniform(0.45, 0.79), 2)
            elif roll < 0.27:                                      # a word never read
                cs[rng.randrange(len(cs))] = round(rng.uniform(0.12, 0.38), 2)
            elif spans and roll < 0.38:                            # messy page, crisp evidence
                inside = {k for lo, hi in spans for k in range(lo, hi)}
                for k in range(len(cs)):
                    cs[k] = (round(rng.uniform(0.93, 0.99), 2) if k in inside
                             else round(rng.uniform(0.44, 0.70), 2))

            shipped.append(response(rid, sid, qid, toks, cs))
            key_shipped[rid] = skey

    _showcase(clean, shipped, key_clean, key_shipped)
    return rubric, clean, shipped, key_clean, key_shipped


def _showcase(clean, shipped, key_clean, key_shipped):
    """Three hand-built cases, so the README's claims have named addresses.

    R-0001  crisp page, one deciding phrase guessed   -> gate holds, naive releases
    R-0002  points earned on a disputable phrasing    -> gate holds, naive releases
    R-0003  messy page, deciding phrases read cleanly -> gate releases, naive holds
    """
    rng = random.Random(SEED + 1)

    # R-0001 · Q1, a full 5/5 answer with "dense" misread at 0.44
    b = Builder()
    b.add("it is because ice is")
    b.add("less dense than water", "Q1C1")
    b.add("and")
    b.add("molecules are spaced further apart", "Q1C2")
    b.add("and")
    b.add("so it floats", "Q1C3")
    toks, cs = list(b.tokens), confs(len(b.tokens), rng, 0.94, 0.99)
    clean[0] = response("R-0001", "S-001", "Q1", toks, list(cs))
    key_clean["R-0001"] = 5
    lo, _hi = b.spans["Q1C1"]
    t2 = list(toks)
    t2[lo + 1] = garble(t2[lo + 1])
    cs[lo + 1] = 0.44
    shipped[0] = response("R-0001", "S-001", "Q1", t2, cs)
    key_shipped["R-0001"] = 5

    # R-0002 · Q2, "light is quicker than sound" — full marks from a keyword matcher
    b = Builder()
    b.add("the reason is that")
    b.add("light travels faster than sound", "Q2C1")
    b.add("and")
    b.add("the sound arrives later", "Q2C3")
    clean[1] = response("R-0002", "S-001", "Q2", b.tokens, confs(len(b.tokens), rng))
    key_clean["R-0002"] = 3
    b = Builder()
    b.add("the reason is that")
    b.add("light is quicker than sound", "Q2C1")
    b.add("and")
    b.add("the sound arrives later", "Q2C3")
    shipped[1] = response("R-0002", "S-001", "Q2", b.tokens,
                          confs(len(b.tokens), rng, 0.95, 0.99))
    key_shipped["R-0002"] = 2

    # R-0003 · Q3, a badly scanned page whose evidence survived intact
    b = Builder()
    b.add("my answer is that the plant uses")
    b.add("carbon dioxide and water", "Q3C1")
    b.add("with")
    b.add("energy from sunlight", "Q3C2")
    b.add("in order to make")
    b.add("glucose and oxygen", "Q3C3")
    clean[2] = response("R-0003", "S-001", "Q3", b.tokens, confs(len(b.tokens), rng))
    key_clean["R-0003"] = 6
    inside = {k for lo, hi in b.spans.values() for k in range(lo, hi)}
    cs = [round(rng.uniform(0.94, 0.99), 2) if k in inside else round(rng.uniform(0.44, 0.58), 2)
          for k in range(len(b.tokens))]
    shipped[2] = response("R-0003", "S-001", "Q3", b.tokens, cs)
    key_shipped["R-0003"] = 6


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False, sort_keys=True)
        fh.write("\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    rubric, clean, shipped, kc, ks = generate()
    dump(os.path.join(OUT, "rubric.json"), rubric)
    dump(os.path.join(OUT, "responses_clean.json"), {"responses": clean})
    dump(os.path.join(OUT, "responses.json"), {"responses": shipped})
    dump(os.path.join(OUT, "key_clean.json"), {"scores": kc})
    dump(os.path.join(OUT, "key.json"), {"scores": ks})
    print(f"  wrote {len(shipped):,} responses over {len(rubric['questions'])} questions -> {OUT}")


if __name__ == "__main__":
    main()
