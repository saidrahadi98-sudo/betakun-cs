"""Make a blind A/B comparison of two evaluation runs.

Usage (from the project folder):
    python eval/blind_compare.py norm tone1

Picks 10 questions that both runs answered, shuffles which answer is shown first,
and writes two files in eval/results/:
    blind_test.csv  - questions and two unlabeled answers, for the people who judge them
    blind_key.csv   - which answer came from which run (do not open until they are done)
"""

import csv
import random
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RES = BASE / "eval" / "results"
a, b = sys.argv[1], sys.argv[2]


def load(label):
    with open(RES / f"full_{label}.csv", newline="", encoding="utf-8") as fh:
        return {r["id"]: r for r in csv.DictReader(fh)}


A, B = load(a), load(b)
ids = [i for i in A if i in B and A[i]["handoff"] == "False" and B[i]["handoff"] == "False"]
rng = random.Random(5)
pick = rng.sample(ids, min(10, len(ids)))

with open(RES / "blind_test.csv", "w", newline="", encoding="utf-8") as t, \
        open(RES / "blind_key.csv", "w", newline="", encoding="utf-8") as k:
    wt, wk = csv.writer(t), csv.writer(k)
    wt.writerow(["no", "question", "answer_1", "answer_2", "which_sounds_more_natural (1 or 2)"])
    wk.writerow(["no", "answer_1_is", "answer_2_is"])
    for n, i in enumerate(pick, 1):
        pair = [(a, A[i]["answer"]), (b, B[i]["answer"])]
        rng.shuffle(pair)
        wt.writerow([n, A[i]["question"], pair[0][1], pair[1][1], ""])
        wk.writerow([n, pair[0][0], pair[1][0]])
print(f"Wrote {len(pick)} questions to blind_test.csv and blind_key.csv.")