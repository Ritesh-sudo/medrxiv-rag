import csv
import json
from pathlib import Path

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from medrag.config import Config
from medrag.evaluation import check_eval_set, load_questions, run_calibration, run_eval, run_retrieval_ablation
from medrag.ingest import save_corpus
from medrag.metrics import aggregate, classify, extract_numbers, numeric_recall, ranking_metrics
from medrag.pipeline import RAGPipeline
from medrag.reporting import END, START, update_readme
from medrag.retrieval import build_retriever

ROOT = Path(__file__).resolve().parents[1]


def test_extract_numbers_ignores_ci_label():
    assert extract_numbers("OR 2.12 (95% CI 1.43–3.16) in 1,816 people") == {2.12, 1.43, 3.16, 1816.0}


def test_numeric_recall():
    assert numeric_recall("51.8% at 4 weeks and 90.0% at 8 weeks", "90% at 8 weeks") == 0.5  # {51.8, 4, 90, 8} -> {90, 8} found
    assert numeric_recall("no numbers", "anything") is None


def _rec(**kw):
    base = dict(answerable=True, declined=False, gold_dois=["g"], cited_dois=["g"], reference="x 5", answer="y 5",
                ragas={"faithfulness": 0.9}, decline_reason=None, type="single", latency_s=1.0, invalid_citations=[])
    base.update(kw)
    return base


def test_classify_outcomes():
    assert classify(_rec())["outcome"] == "correct_answer"
    assert classify(_rec(cited_dois=["other"]))["outcome"] == "wrong_citation"
    assert classify(_rec(ragas={"faithfulness": 0.2}))["outcome"] == "unfaithful"
    assert classify(_rec(answer="y 6"))["outcome"] == "missing_key_facts"
    assert classify(_rec(declined=True))["outcome"] == "false_decline"
    assert classify(_rec(answerable=False, declined=True))["success"] is True
    assert classify(_rec(answerable=False))["outcome"] == "missed_decline"
    assert classify(_rec(ragas={"faithfulness": None}))["outcome"] == "correct_answer"  # judge failure is not penalized


def test_aggregate_abstention():
    recs = [_rec(), _rec(declined=True, decline_reason="llm_abstained"),
            _rec(answerable=False, declined=True, decline_reason="low_retrieval_score"), _rec(answerable=False)]
    for r in recs:
        r.update(classify(r))
    m = aggregate(recs)
    a = m["abstention"]
    assert (a["correct_declines"], a["missed_declines"], a["false_declines"]) == (1, 1, 1)
    assert a["decline_precision"] == 0.5 and a["decline_recall"] == 0.5
    assert m["n_success"] == 2 and m["ragas"]["faithfulness"]["n_scored"] == 4


def test_ranking_metrics():
    m = ranking_metrics(["a", "g", "b"], {"g"})
    assert m["hit@1"] == 0.0 and m["hit@3"] == 1.0 and m["mrr@10"] == 0.5


def test_shipped_hard_set_matches_eval_set():
    base = {q["id"]: q for q in load_questions(ROOT / "eval/questions.jsonl")}
    hard = load_questions(ROOT / "eval/retrieval_hard.jsonl")
    assert len(hard) == sum(q["answerable"] for q in base.values())
    for h in hard:
        src = base[h["source_id"]]
        assert h["gold_dois"] == src["gold_dois"] and h["question"] != src["question"]


def test_shipped_eval_set_is_consistent():
    qs = load_questions(ROOT / "eval/questions.jsonl")
    with open(ROOT / "data/eval_papers.csv") as f:
        listed = {row["doi"] for row in csv.DictReader(f)}
    assert len(qs) >= 30
    assert sum(not q["answerable"] for q in qs) >= 8
    for q in qs:
        assert set(q["gold_dois"]) <= listed, q["id"]
        if q["answerable"]:
            assert q["gold_dois"] and extract_numbers(q["reference"]), q["id"]


def _cfg(tmp_path, papers, questions):
    corpus = tmp_path / "papers.jsonl"
    save_corpus(papers, corpus)
    qpath = tmp_path / "q.jsonl"
    qpath.write_text("\n".join(json.dumps(q) for q in questions))
    return Config.model_validate({
        "data": {"corpus_path": str(corpus)},
        "eval": {"questions_path": str(qpath), "results_dir": str(tmp_path / "results"), "retrieval_hard_path": None},
        "reranker": {"min_score": 0.2},
    })


QUESTIONS = [
    {"id": "q1", "question": "What share of nOPV2 newborns had stool neutralization at 8 weeks?",
     "reference": "90.0% at 8 weeks", "answerable": True, "gold_dois": ["10.1101/2025.03.05.25323405"], "type": "single"},
    {"id": "q2", "question": "How much did the hierarchical model beat the baseline for influenza?",
     "reference": "44% for influenza", "answerable": True, "gold_dois": ["10.1101/2025.03.03.25323259"], "type": "single"},
    {"id": "q3", "question": "What is the amoxicillin dose for otitis media?", "reference": "decline",
     "answerable": False, "gold_dois": [], "type": "out_of_scope"},
]


def test_run_eval_end_to_end_without_ragas(tmp_path, papers, vectorstore, chunks, reranker):
    cfg = _cfg(tmp_path, papers, QUESTIONS)
    llm = FakeListChatModel(responses=["Neutralization was 90.0% at 8 weeks [1].", "It was 40% better [2]."])
    pipe = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3), llm, min_score=0.2)
    m = run_eval(cfg, pipeline=pipe, skip_ragas=True)
    assert m["n_questions"] == 3
    assert m["outcomes"]["correct_decline"] == 1  # q3 hits the score gate
    out = tmp_path / "results"
    for f in ("answers.jsonl", "metrics.json", "summary.md", "successful_answers.md", "failed_answers.md"):
        assert (out / f).exists(), f
    assert "Diagnosis" in (out / "failed_answers.md").read_text()  # q2 cites the wrong number

    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{START}\nold\n{END}\nouter")
    assert update_readme(cfg, readme)
    text = readme.read_text()
    assert "\nold\n" not in text and "Headline" in text and text.endswith("outer")


def test_ablation_and_calibration(tmp_path, papers, vectorstore, chunks, reranker):
    cfg = _cfg(tmp_path, papers, QUESTIONS)
    hard = tmp_path / "hard.jsonl"
    hard.write_text(json.dumps({**QUESTIONS[0], "id": "q1p", "question": "gut immunity after type 2 polio drops in babies"}))
    cfg.eval.retrieval_hard_path = str(hard)
    abl = run_retrieval_ablation(cfg, vectorstore, chunks, reranker)
    std = abl["sets"]["standard"]
    assert std["n_questions"] == 2 and std["variants"]["Hybrid + rerank"]["hit@1"] == 1.0
    assert abl["sets"]["paraphrased"]["n_questions"] == 1
    assert "Paraphrased questions" in (tmp_path / "results" / "retrieval_ablation.md").read_text()
    cal = run_calibration(cfg, vectorstore, chunks, reranker)
    assert cal["n_unanswerable"] == 1 and len(cal["sweep"]) == 101
    assert (tmp_path / "results" / "calibration.md").exists()


def test_check_eval_set(tmp_path, papers):
    bad = QUESTIONS + [{"id": "q4", "question": "?", "reference": "123 cases", "answerable": True,
                        "gold_dois": ["10.1101/2025.03.05.25323405"], "type": "single"},
                       {"id": "q5", "question": "?", "reference": "1", "answerable": True,
                        "gold_dois": ["10.9999/missing"], "type": "single"}]
    problems = check_eval_set(_cfg(tmp_path, papers, bad))
    assert any(p.startswith("q4: numbers") for p in problems)
    assert any(p.startswith("q5: gold DOI not in corpus") for p in problems)
    assert not any(p.startswith(("q1", "q2", "q3")) for p in problems)


def test_extract_numbers_handles_medrxiv_artifacts():
    assert extract_numbers("91{middle dot}5% (95% CI 78{middle dot}9, 96{middle dot}6)") == {91.5, 78.9, 96.6}
    assert extract_numbers("13·6M cases") == {13.6}
    assert extract_numbers("85.5% (95% CI: 83.5%-87.4%)") == {85.5, 83.5, 87.4}
    assert extract_numbers("the 2022-2023 season") == {2022.0, 2023.0}
