"""RAGAS scoring with a local Ollama judge.

Two passes:
  * generation metrics (faithfulness, answer relevancy) on answerable questions the
    pipeline actually answered;
  * retrieval metrics (context precision / recall against the reference) on every
    answerable question, including ones it declined, so a decline caused by bad retrieval
    still shows up as low recall.
"""

from __future__ import annotations

import logging
import math
import warnings
from typing import Any

from .config import Config

log = logging.getLogger(__name__)

GENERATION_METRICS = ("faithfulness", "answer_relevancy")
RETRIEVAL_METRICS = ("context_precision", "context_recall")


def _build(cfg: Config, judge=None, embeddings=None):
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy

    from .models import get_embeddings, get_judge

    llm = LangchainLLMWrapper(judge or get_judge(cfg))
    emb = LangchainEmbeddingsWrapper(embeddings or get_embeddings(cfg.embeddings))
    gen = {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": ResponseRelevancy(llm=llm, embeddings=emb),
    }
    ret = {
        "context_precision": LLMContextPrecisionWithReference(llm=llm),
        "context_recall": LLMContextRecall(llm=llm),
    }
    return gen, ret


def _clean(v: Any) -> float | None:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else round(v, 4)


def _evaluate(rows: list[dict[str, Any]], metrics: dict[str, Any], cfg: Config, with_response: bool) -> list[dict]:
    from ragas import EvaluationDataset, evaluate
    from ragas.dataset_schema import SingleTurnSample
    from ragas.run_config import RunConfig

    if not rows:
        return []
    samples = [
        SingleTurnSample(
            user_input=r["question"],
            response=r["answer_plain"] if with_response else r["reference"],
            retrieved_contexts=r["contexts"] or [""],
            reference=r["reference"],
        )
        for r in rows
    ]
    result = evaluate(
        EvaluationDataset(samples=samples),
        metrics=list(metrics.values()),
        run_config=RunConfig(
            timeout=cfg.eval.ragas_timeout_s,
            max_workers=cfg.eval.ragas_max_workers,
            max_retries=3,
        ),
        raise_exceptions=False,
        show_progress=True,
    )
    df = result.to_pandas()
    out = []
    for i in range(len(rows)):
        scores = {}
        for key, metric in metrics.items():
            col = metric.name if metric.name in df.columns else key
            scores[key] = _clean(df.iloc[i][col]) if col in df.columns else None
        out.append(scores)
    return out


def score_records(records: list[dict[str, Any]], cfg: Config, judge=None, embeddings=None) -> None:
    """Adds rec['ragas'] = {metric: score|None} in place."""
    gen_m, ret_m = _build(cfg, judge, embeddings)

    answered = [r for r in records if r["answerable"] and not r["declined"]]
    log.info("RAGAS generation metrics on %d answered questions", len(answered))
    for r, s in zip(answered, _evaluate(answered, gen_m, cfg, with_response=True)):
        r.setdefault("ragas", {}).update(s)

    answerable = [r for r in records if r["answerable"]]
    log.info("RAGAS retrieval metrics on %d answerable questions", len(answerable))
    for r, s in zip(answerable, _evaluate(answerable, ret_m, cfg, with_response=False)):
        r.setdefault("ragas", {}).update(s)
