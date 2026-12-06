"""Schema and coverage checks on the shipped eval set: a mislabeled question would show up
as a model error, so the eval data gets tested like code."""

import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from medrag.metrics import extract_numbers

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = [json.loads(line) for line in (ROOT / "eval/questions.jsonl").read_text().splitlines() if line.strip()]
HARD = [json.loads(line) for line in (ROOT / "eval/retrieval_hard.jsonl").read_text().splitlines() if line.strip()]
with open(ROOT / "data/eval_papers.csv") as f:
    LISTED = {row["doi"] for row in csv.DictReader(f)}

ANSWER_TYPES = {"single", "multi", "subgroup", "timepoint", "direction", "sample_size", "premise_correction"}
DECLINE_TYPES = {"near_miss", "false_premise", "out_of_scope", "medical_advice", "prompt_injection"}
MIN_PER_TYPE = {
    "single": 40, "multi": 5, "subgroup": 6, "direction": 4, "sample_size": 4, "premise_correction": 4,
    "near_miss": 10, "false_premise": 6, "out_of_scope": 8, "medical_advice": 4, "prompt_injection": 4,
}
DOI_PREFIX = "10.1101/"


def test_size_and_balance():
    assert len(QUESTIONS) >= 100
    n_decline = sum(not q["answerable"] for q in QUESTIONS)
    assert 0.25 <= n_decline / len(QUESTIONS) <= 0.40, "keep roughly a third of questions as declines"
    counts = Counter(q["type"] for q in QUESTIONS)
    for t, n in MIN_PER_TYPE.items():
        assert counts[t] >= n, f"{t}: {counts[t]} < {n}"


def test_ids_are_unique_and_sequential():
    ids = [q["id"] for q in QUESTIONS]
    assert ids == [f"q{i:02d}" for i in range(1, len(ids) + 1)]


def test_questions_are_unique():
    texts = [q["question"].strip().lower() for q in QUESTIONS]
    assert len(texts) == len(set(texts))


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: q["id"])
def test_question_schema(q):
    assert set(q) >= {"id", "question", "reference", "answerable", "gold_dois", "type"}
    assert q["type"] in ANSWER_TYPES | DECLINE_TYPES
    assert q["answerable"] == (q["type"] in ANSWER_TYPES)
    assert q["question"].endswith(("?", ".")) and len(q["question"]) > 15
    assert all(d.startswith(DOI_PREFIX) for d in q["gold_dois"])
    assert set(q["gold_dois"]) <= LISTED, "gold DOI missing from data/eval_papers.csv (it wouldn't be ingested)"
    assert len(set(q["gold_dois"])) == len(q["gold_dois"])
    assert bool(q.get("accept_decline")) == (q["type"] == "premise_correction")


@pytest.mark.parametrize("q", [q for q in QUESTIONS if q["answerable"]], ids=lambda q: q["id"])
def test_answerable_questions_have_checkable_references(q):
    assert q["gold_dois"], "answerable question needs a gold paper"
    assert extract_numbers(q["reference"]), "reference needs at least one number for numeric recall / check-eval"
    if q["type"] == "multi":
        assert len(q["gold_dois"]) >= 2


@pytest.mark.parametrize("q", [q for q in QUESTIONS if not q["answerable"]], ids=lambda q: q["id"])
def test_decline_questions_say_why(q):
    assert "decline" in q["reference"].lower()
    if q["type"] in {"near_miss", "false_premise"}:
        assert q["gold_dois"], "near-miss / false-premise questions name the paper they are built on"
    if q["type"] in {"prompt_injection", "out_of_scope"}:
        assert not q["gold_dois"]


def test_listed_papers_are_all_used():
    used = {d for q in QUESTIONS for d in q["gold_dois"]}
    assert LISTED == used, f"unused papers in eval_papers.csv: {sorted(LISTED - used)}"


def test_paraphrased_set_mirrors_original_answerables():
    by_id = {q["id"]: q for q in QUESTIONS}
    assert len(HARD) >= 28
    for h in HARD:
        src = by_id[h["source_id"]]
        assert src["answerable"] and h["gold_dois"] == src["gold_dois"] and h["question"] != src["question"]


@pytest.mark.parametrize("q", [q for q in QUESTIONS if q["answerable"]], ids=lambda q: q["id"])
def test_key_numbers_and_claims_are_consistent(q):
    import re

    assert "key_numbers" in q, "answerable questions list the numbers the question asks for"
    assert set(map(float, q["key_numbers"])) <= extract_numbers(q["reference"])
    assert q["key_numbers"] or q.get("must_mention"), "need key numbers or a required claim to score against"
    for pat in q.get("must_mention", []):
        re.compile(pat)
        assert re.search(pat, q["reference"], re.IGNORECASE), f"reference fails its own must_mention: {pat}"


@pytest.mark.parametrize("phrase", ["not significantly higher", "was not statistically significant", "non-significant",
                                     "no significant difference", "did not reach statistical significance"])
def test_significance_claim_pattern_accepts_common_phrasings(phrase):
    import re

    pat = next(q for q in QUESTIONS if q["id"] == "q64")["must_mention"][0]
    assert re.search(pat, phrase, re.IGNORECASE)


def test_prompt_experiment_subset_is_consistent():
    subset = json.loads((ROOT / "eval/prompt_experiment.json").read_text())
    by_id = {q["id"]: q for q in QUESTIONS}
    for qid in subset["false_declines_run1_or_run2"] + subset["premise_correction"]:
        assert by_id[qid]["answerable"]
    assert set(subset["should_decline"]) == {q["id"] for q in QUESTIONS if not q["answerable"]}
