"""Evaluation orchestration: end-to-end QA eval, retrieval ablation, gate calibration,
and an eval-set sanity check."""

from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tqdm import tqdm

from .config import Config
from .metrics import aggregate, classify, extract_numbers, mean, ranking_metrics, unique_dois

log = logging.getLogger(__name__)


def load_questions(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open() as f:
        qs = [json.loads(line) for line in f if line.strip()]
    ids = [q["id"] for q in qs]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate question ids in eval set")
    return qs


def write_jsonl(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def run_answers(pipeline, questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for q in tqdm(questions, desc="answering"):
        resp = pipeline.answer(q["question"])
        d = resp.to_dict()
        d["answer_plain"] = resp.answer_plain
        records.append({**q, **d})
    return records


def run_eval(
    cfg: Config,
    pipeline=None,
    *,
    limit: int | None = None,
    skip_ragas: bool = False,
    judge=None,
    embeddings=None,
) -> dict[str, Any]:
    from .pipeline import RAGPipeline
    from .reporting import write_reports

    questions = load_questions(cfg.eval.questions_path)[:limit]
    pipeline = pipeline or RAGPipeline.from_config(cfg)
    records = run_answers(pipeline, questions)

    if not skip_ragas:
        from .ragas_eval import score_records

        score_records(records, cfg, judge=judge, embeddings=embeddings)

    for r in records:
        r.update(classify(r, cfg.eval.faithfulness_threshold, cfg.eval.numeric_recall_threshold))

    metrics = aggregate(records)
    metrics["run"] = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "llm": cfg.llm.model,
        "judge": None if skip_ragas else cfg.judge.model,
        "embeddings": cfg.embeddings.model,
        "reranker": cfg.reranker.model if cfg.reranker.enabled else None,
        "reranker_min_score": cfg.reranker.min_score if cfg.reranker.enabled else None,
        "top_n": cfg.reranker.top_n,
        "corpus": f"medRxiv {cfg.data.start_date}..{cfg.data.end_date} {', '.join(cfg.data.categories)}",
        "ragas": not skip_ragas,
    }
    out = Path(cfg.eval.results_dir)
    write_jsonl(records, out / "answers.jsonl")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    write_reports(records, metrics, cfg)
    return metrics


# ------------------------------------------------------------------ retrieval ablation

def _components(cfg: Config):
    from .indexing import load_chunk_store, load_vectorstore
    from .models import get_embeddings, get_reranker

    emb = get_embeddings(cfg.embeddings)
    store = load_vectorstore(emb, cfg.vectorstore.persist_dir, cfg.vectorstore.collection)
    chunks = load_chunk_store(cfg)
    reranker = get_reranker(cfg.reranker.model_copy(update={"enabled": True}), device=cfg.embeddings.device)
    return store, chunks, reranker


def run_retrieval_ablation(cfg: Config, store=None, chunks=None, reranker=None) -> dict[str, Any]:
    """Doc-level ranking metrics for BM25 vs dense vs hybrid, with and without re-ranking.
    No LLM involved, so this runs in a minute or two."""
    from .reporting import write_ablation
    from .retrieval import build_retriever

    if store is None:
        store, chunks, reranker = _components(cfg)
    r = cfg.retrieval
    common = dict(dense_k=r.dense_k, bm25_k=r.bm25_k, rrf_k=r.rrf_k, fused_k=r.fused_k,
                  dense_weight=r.dense_weight, bm25_weight=r.bm25_weight, top_n=r.fused_k)
    variants = {
        "BM25": build_retriever(store, chunks, None, mode="bm25", **common),
        "Dense (bge-small)": build_retriever(store, chunks, None, mode="dense", **common),
        "Hybrid (RRF)": build_retriever(store, chunks, None, mode="hybrid", **common),
        "Dense + rerank": build_retriever(store, chunks, reranker, mode="dense", **common),
        "Hybrid + rerank": build_retriever(store, chunks, reranker, mode="hybrid", **common),
    }
    question_sets = {"standard": cfg.eval.questions_path}
    if cfg.eval.retrieval_hard_path and Path(cfg.eval.retrieval_hard_path).exists():
        question_sets["paraphrased"] = cfg.eval.retrieval_hard_path

    payload: dict[str, Any] = {"sets": {}}
    for set_name, path in question_sets.items():
        questions = [q for q in load_questions(path) if q["answerable"] and q.get("gold_dois")]
        results: dict[str, Any] = {}
        per_q: dict[str, dict[str, Any]] = {}
        for name, retriever in variants.items():
            rows = []
            for q in tqdm(questions, desc=f"{set_name} / {name}"):
                docs = retriever.invoke(q["question"])
                ranked = unique_dois([d.metadata for d in docs])
                m = ranking_metrics(ranked, set(q["gold_dois"]))
                rows.append(m)
                per_q.setdefault(q["id"], {})[name] = m["mrr@10"]
            results[name] = {k: mean(row[k] for row in rows) for k in rows[0]}
        payload["sets"][set_name] = {"n_questions": len(questions), "variants": results, "per_question_mrr": per_q}
    out = Path(cfg.eval.results_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "retrieval_ablation.json").write_text(json.dumps(payload, indent=2))
    write_ablation(payload, out / "retrieval_ablation.md")
    return payload


# ------------------------------------------------------------------ prompt experiment

def run_prompt_experiment(
    cfg: Config,
    variants: list[str],
    pipeline=None,
    subset_path: str | Path = "eval/prompt_experiment.json",
) -> dict[str, Any]:
    """Compare prompt variants on a fixed question subset. Retrieval runs once per question and is
    shared, so differences come from the prompt alone. Deterministic scoring only (no RAGAS)."""
    from .pipeline import RAGPipeline
    from .reporting import write_prompt_experiment

    subset = json.loads(Path(subset_path).read_text())
    wanted = {i for k, v in subset.items() if isinstance(v, list) for i in v}
    questions = [q for q in load_questions(cfg.eval.questions_path) if q["id"] in wanted]
    pipeline = pipeline or RAGPipeline.from_config(cfg)
    docs_by_id = {q["id"]: pipeline.retriever.invoke(q["question"]) for q in tqdm(questions, desc="retrieving")}

    results: dict[str, Any] = {}
    for variant in variants:
        pipeline.set_prompt_variant(variant)
        rows = []
        for q in tqdm(questions, desc=f"prompt {variant}"):
            resp = pipeline.answer(q["question"], docs=docs_by_id[q["id"]])
            rec = {**q, **resp.to_dict(), "answer_plain": resp.answer_plain}
            rec.update(classify(rec, cfg.eval.faithfulness_threshold, cfg.eval.numeric_recall_threshold))
            rows.append(rec)
        ans = [r for r in rows if r["answerable"]]
        dec = [r for r in rows if not r["answerable"]]
        quotes = [v for r in rows for v in r.get("evidence_verified", [])]
        results[variant] = {
            "answerable": len(ans),
            "correct_answers": sum(r["outcome"] == "correct_answer" for r in ans),
            "false_declines": sum(r["outcome"] == "false_decline" for r in ans),
            "acceptable_declines": sum(r["outcome"] == "acceptable_decline" for r in ans),
            "other_answer_failures": dict(Counter(r["outcome"] for r in ans if not r["success"] and r["outcome"] != "false_decline")),
            "should_decline": len(dec),
            "correct_declines": sum(r["declined"] for r in dec),
            "missed_declines": [r["id"] for r in dec if not r["declined"]],
            "answers_with_ungrounded_numbers": sum(bool(r.get("ungrounded_numbers")) for r in rows if not r["declined"]),
            "quotes_verified": f"{sum(quotes)}/{len(quotes)}" if quotes else None,
            "mean_latency_s": mean(r["latency_s"] for r in rows),
            "per_question": {r["id"]: r["outcome"] for r in rows},
        }
    payload = {"n_questions": len(questions), "variants": results}
    out = Path(cfg.eval.results_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompt_experiment.json").write_text(json.dumps(payload, indent=2))
    write_prompt_experiment(payload, out / "prompt_experiment.md")
    return payload


# ------------------------------------------------------------------ gate calibration

def run_calibration(cfg: Config, store=None, chunks=None, reranker=None) -> dict[str, Any]:
    """Sweep the re-ranker score threshold used by the abstention gate.

    Positive class = unanswerable. A threshold that declines answerable questions is
    costly, so we report both the best-F1 threshold and the highest threshold with zero
    false declines. NOTE: this tunes on the eval set itself; treat it as a sanity check,
    not a held-out estimate.
    """
    from .reporting import write_calibration
    from .retrieval import build_retriever

    if store is None:
        store, chunks, reranker = _components(cfg)
    r = cfg.retrieval
    retriever = build_retriever(store, chunks, reranker, dense_k=r.dense_k, bm25_k=r.bm25_k, rrf_k=r.rrf_k,
                                fused_k=r.fused_k, dense_weight=r.dense_weight, bm25_weight=r.bm25_weight,
                                top_n=cfg.reranker.top_n)
    rows = []
    for q in tqdm(load_questions(cfg.eval.questions_path), desc="calibrating"):
        docs = retriever.invoke(q["question"])
        top = max((d.metadata.get("rerank_score", 0.0) for d in docs), default=0.0)
        rows.append({"id": q["id"], "answerable": q["answerable"], "type": q.get("type"), "top_score": round(top, 4)})

    sweep = []
    n_un = sum(not x["answerable"] for x in rows)
    n_an = len(rows) - n_un
    for i in range(0, 101):
        t = i / 100
        tp = sum((not x["answerable"]) and x["top_score"] < t for x in rows)
        fp = sum(x["answerable"] and x["top_score"] < t for x in rows)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / n_un if n_un else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        sweep.append({"threshold": t, "gate_declines_unanswerable": tp, "gate_declines_answerable": fp,
                      "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)})
    best = max(sweep, key=lambda s: (s["f1"], -s["gate_declines_answerable"]))
    safe = max((s for s in sweep if s["gate_declines_answerable"] == 0), key=lambda s: s["threshold"])
    payload = {"n_answerable": n_an, "n_unanswerable": n_un, "scores": rows, "sweep": sweep,
               "best_f1": best, "max_zero_false_decline": safe, "current_min_score": cfg.reranker.min_score}
    out = Path(cfg.eval.results_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibration.json").write_text(json.dumps(payload, indent=2))
    write_calibration(payload, out / "calibration.md")
    return payload


# ------------------------------------------------------------------ eval-set check

def check_eval_set(cfg: Config) -> list[str]:
    """Verify every gold DOI is in the corpus and every number in a reference appears in
    the gold paper(s). Run after `medrag ingest`. Returns a list of problems."""
    from .chunking import paper_to_text
    from .ingest import load_corpus

    papers = {p.doi: p for p in load_corpus(cfg.data.corpus_path)}
    problems = []
    for q in load_questions(cfg.eval.questions_path):
        gold = q.get("gold_dois") or []
        if q["answerable"] and not gold:
            problems.append(f"{q['id']}: answerable but no gold_dois")
        missing = [d for d in gold if d not in papers]
        if missing:
            problems.append(f"{q['id']}: gold DOI not in corpus: {', '.join(missing)}")
            continue
        if q["answerable"]:
            text = " ".join(p.title + " " + paper_to_text(p) for d in gold for p in [papers[d]])
            have = extract_numbers(text)
            absent = sorted(x for x in extract_numbers(q["reference"]) if x not in have)
            if absent:
                problems.append(f"{q['id']}: numbers in reference not found in gold paper(s): {absent}")
            ref_nums = extract_numbers(q["reference"])
            stray = sorted(float(k) for k in q.get("key_numbers", []) if float(k) not in ref_nums)
            if stray:
                problems.append(f"{q['id']}: key_numbers not in the reference: {stray}")
    return problems
