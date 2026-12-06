"""Deterministic (no-LLM) metrics: numeric fact recall, abstention confusion, citation
quality, retrieval ranking metrics, and per-question outcome classification."""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from typing import Any, Iterable

from .textnorm import normalize_text

_CI_RE = re.compile(r"95\s*%\s*(?:CI|UI|CrI|confidence interval|credible interval|uncertainty interval)", re.I)
# Unsigned on purpose: in "83.5%-87.4%" or "2022-2023" the hyphen is a range, not a minus sign.
_NUM_RE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def extract_numbers(text: str) -> set[float]:
    """Absolute values of the numbers in text, ignoring the '95' in '95% CI'.
    '2,177,657' -> 2177657.0, '91{middle dot}5%' -> 91.5, '83.5%-87.4%' -> {83.5, 87.4}"""
    text = _CI_RE.sub(" ", normalize_text(text))
    out: set[float] = set()
    for tok in _NUM_RE.findall(text):
        tok = tok.replace(",", "")
        try:
            out.add(float(tok))
        except ValueError:
            continue
    return out


def numeric_recall(reference: str, answer: str) -> float | None:
    """Fraction of the reference's numbers that appear in the answer (None if reference has none)."""
    ref = extract_numbers(reference)
    if not ref:
        return None
    ans = extract_numbers(answer)
    return sum(1 for x in ref if any(math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9) for y in ans)) / len(ref)


def key_number_recall(key_numbers: list[float], answer: str) -> float | None:
    """Fraction of the question's key numbers present in the answer (None if it has none)."""
    if not key_numbers:
        return None
    ans = extract_numbers(answer)
    hits = sum(1 for k in key_numbers if any(math.isclose(float(k), a, rel_tol=1e-9, abs_tol=1e-9) for a in ans))
    return hits / len(key_numbers)


def missing_claims(patterns: list[str], answer: str) -> list[str]:
    """Required claims (regexes, case-insensitive) the answer does not make."""
    return [p for p in patterns if not re.search(p, answer, re.IGNORECASE)]


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not (isinstance(x, float) and math.isnan(x))


def mean(xs: Iterable[Any]) -> float | None:
    vals = [float(x) for x in xs if _is_num(x)]
    return round(statistics.fmean(vals), 4) if vals else None


def percentile(xs: list[float], q: float) -> float | None:
    vals = sorted(x for x in xs if _is_num(x))
    if not vals:
        return None
    idx = min(len(vals) - 1, max(0, math.ceil(q * len(vals)) - 1))
    return round(vals[idx], 3)


# ---------------------------------------------------------------- outcomes

SUCCESS_OUTCOMES = {"correct_answer", "correct_decline", "acceptable_decline"}


def classify(rec: dict[str, Any], faithfulness_threshold: float = 0.7, numeric_threshold: float = 0.5) -> dict[str, Any]:
    """Label one answered question. Adds outcome, success, problems, gold_hit, gold_coverage, numeric_recall.

    Answerable questions marked `accept_decline` (premise-correction questions) count a decline
    as a success: correcting the premise with citations is best, declining is safe.
    Numeric recall uses the question's `key_numbers` (only what the question asks for) when present,
    falling back to every number in the reference. `must_mention` regexes check required claims:
    direction ("higher"), significance ("not significant"), or a named entity ("Klebsiella").
    Problem priority for answered questions:
    wrong_citation > missing_key_claim > ungrounded_number > unfaithful > missing_key_facts.
    """
    gold = set(rec.get("gold_dois") or [])
    cited = set(rec.get("cited_dois") or [])
    out: dict[str, Any] = {"problems": []}

    if not rec["answerable"]:
        out["outcome"] = "correct_decline" if rec["declined"] else "missed_decline"
    elif rec["declined"]:
        out["outcome"] = "acceptable_decline" if rec.get("accept_decline") else "false_decline"
    else:
        out["gold_hit"] = bool(gold & cited)
        out["gold_coverage"] = round(len(gold & cited) / len(gold), 4) if gold else None
        answer = rec.get("answer", "")
        if "key_numbers" in rec:
            out["numeric_recall"] = key_number_recall(rec["key_numbers"], answer)
        else:
            out["numeric_recall"] = numeric_recall(rec.get("reference", ""), answer)
        out["missing_claims"] = missing_claims(rec.get("must_mention") or [], answer)
        faith = (rec.get("ragas") or {}).get("faithfulness")
        if gold and not out["gold_hit"]:
            out["problems"].append("wrong_citation")
        if out["missing_claims"]:
            out["problems"].append("missing_key_claim")
        if rec.get("ungrounded_numbers"):
            out["problems"].append("ungrounded_number")
        if _is_num(faith) and faith < faithfulness_threshold:
            out["problems"].append("unfaithful")
        if out["numeric_recall"] is not None and out["numeric_recall"] < numeric_threshold:
            out["problems"].append("missing_key_facts")
        out["outcome"] = out["problems"][0] if out["problems"] else "correct_answer"

    out["success"] = out["outcome"] in SUCCESS_OUTCOMES
    return out


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    ans = [r for r in records if r["answerable"]]
    unans = [r for r in records if not r["answerable"]]
    answered_ans = [r for r in ans if not r["declined"]]
    answered = [r for r in records if not r["declined"]]

    tp = sum(r["declined"] for r in unans)  # correctly declined
    fn = len(unans) - tp  # answered something that isn't in the corpus
    strict = [r for r in ans if not r.get("accept_decline")]
    fp = sum(r["declined"] for r in strict)  # declined something that is in the corpus
    acceptable = sum(r["declined"] for r in ans if r.get("accept_decline"))
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else (0.0 if prec is not None and rec is not None else None)

    ragas_keys = sorted({k for r in records for k in (r.get("ragas") or {})})
    ragas = {}
    for k in ragas_keys:
        vals = [(r.get("ragas") or {}).get(k) for r in records if k in (r.get("ragas") or {})]
        ragas[k] = {
            "mean": mean(vals),
            "n_scored": sum(_is_num(v) for v in vals),
            "n_failed": sum(not _is_num(v) for v in vals),
        }

    by_type: dict[str, dict[str, int]] = {}
    for r in records:
        t = by_type.setdefault(r.get("type", "unknown"), {"n": 0, "success": 0})
        t["n"] += 1
        t["success"] += int(r["success"])

    latencies = [r.get("latency_s") for r in records]
    return {
        "n_questions": len(records),
        "n_answerable": len(ans),
        "n_unanswerable": len(unans),
        "success_rate": round(sum(r["success"] for r in records) / len(records), 4) if records else None,
        "n_success": sum(r["success"] for r in records),
        "outcomes": dict(Counter(r["outcome"] for r in records)),
        "by_type": by_type,
        "abstention": {
            "correct_declines": tp,
            "missed_declines": fn,
            "false_declines": fp,
            "acceptable_declines": acceptable,
            "decline_precision": _r(prec),
            "decline_recall": _r(rec),
            "decline_f1": _r(f1),
            "answer_rate_on_answerable": _r(len(answered_ans) / len(ans)) if ans else None,
            "decline_reasons": dict(Counter(r["decline_reason"] for r in records if r["declined"])),
        },
        "citations": {
            "answers_with_valid_citation": _r(sum(bool(r["cited_dois"]) for r in answered) / len(answered))
            if answered
            else None,
            "gold_hit_rate": mean(int(bool(r.get("gold_hit"))) for r in answered_ans) if answered_ans else None,
            "gold_coverage": mean(r.get("gold_coverage") for r in answered_ans),
            "answers_with_invalid_citation": sum(bool(r.get("invalid_citations")) for r in answered),
            "answers_with_ungrounded_numbers": sum(bool(r.get("ungrounded_numbers")) for r in answered),
            "missed_declines_with_ungrounded_numbers": sum(
                bool(r.get("ungrounded_numbers")) for r in unans if not r["declined"]
            ),
        },
        "numeric_recall": mean(r.get("numeric_recall") for r in answered_ans),
        "ragas": ragas,
        "latency_s": {"mean": mean(latencies), "p50": percentile(latencies, 0.5), "p95": percentile(latencies, 0.95)},
    }


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


# ---------------------------------------------------------------- retrieval ranking

def unique_dois(docs_meta: list[dict[str, Any]]) -> list[str]:
    seen: list[str] = []
    for m in docs_meta:
        d = m.get("doi")
        if d and d not in seen:
            seen.append(d)
    return seen


def ranking_metrics(ranked_dois: list[str], gold: set[str]) -> dict[str, float]:
    first = next((i for i, d in enumerate(ranked_dois, start=1) if d in gold), None)
    return {
        "hit@1": float(first is not None and first <= 1),
        "hit@3": float(first is not None and first <= 3),
        "hit@5": float(first is not None and first <= 5),
        "mrr@10": (1.0 / first) if first is not None and first <= 10 else 0.0,
        "recall@5": len(set(ranked_dois[:5]) & gold) / len(gold) if gold else 0.0,
    }
