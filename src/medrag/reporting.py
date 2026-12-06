"""Markdown reports in results/ and the auto-generated results block in README.md."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import Config

OUTCOME_LABEL = {
    "correct_answer": "Correct, cited answer",
    "correct_decline": "Correctly declined",
    "false_decline": "Declined an answerable question",
    "missed_decline": "Answered a question the corpus can't support",
    "wrong_citation": "Cited the wrong paper",
    "unfaithful": "Answer not supported by the retrieved context",
    "missing_key_facts": "Missing key facts from the reference",
    "acceptable_decline": "Declined (acceptable for a premise-correction question)",
    "ungrounded_number": "Answer contains numbers not found in the cited excerpts",
    "missing_key_claim": "Missing or contradicting a required claim (direction, significance, entity)",
}

DIAGNOSIS = {
    "false_decline": "Gate or model declined even though the gold paper is in the corpus. Check the retrieved "
    "sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the "
    "gate threshold is too strict; if present and high, the LLM was over-cautious.",
    "missed_decline": "The pipeline answered a question whose answer is not in the corpus. Look at whether the "
    "cited excerpt is topically related (near-miss) and the LLM filled the gap from prior knowledge.",
    "wrong_citation": "An answer was produced but none of the cited excerpts come from the gold paper.",
    "unfaithful": "The RAGAS judge found claims in the answer that the retrieved context does not support.",
    "missing_key_facts": "The answer omits or alters numbers that appear in the reference answer.",
    "missing_key_claim": "The answer does not make a claim the question requires, such as the direction of an "
    "effect, whether it was statistically significant, or the organism or subtype asked about.",
    "ungrounded_number": "The answer states numbers that appear in none of the excerpts it cites: an invented "
    "figure, a calculation, or a number borrowed from an uncited excerpt. In medical text each of these is unsafe "
    "to pass on unverified.",
}


def _fmt(x: Any, pct: bool = False) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x * 100:.1f}%" if pct else f"{x:.3f}"
    return str(x)


def summary_markdown(m: dict[str, Any], heading_level: int = 2) -> str:
    h = "#" * heading_level
    a, c, run = m["abstention"], m["citations"], m.get("run", {})
    lines = [
        f"{h} Headline",
        "",
        f"**{m['n_success']}/{m['n_questions']} questions handled correctly ({_fmt(m['success_rate'], True)})**: "
        f"{m['n_answerable']} answerable, {m['n_unanswerable']} designed to be declined.",
        "",
        f"{h} RAGAS (judge: `{run.get('judge') or 'not run'}`)",
        "",
        "| Metric | Mean | Scored | Judge parse failures |",
        "|---|---|---|---|",
    ]
    names = {
        "faithfulness": "Faithfulness",
        "answer_relevancy": "Answer relevancy",
        "context_precision": "Context precision (w/ reference)",
        "context_recall": "Context recall",
    }
    for k, label in names.items():
        s = m["ragas"].get(k)
        if s:
            lines.append(f"| {label} | {_fmt(s['mean'])} | {s['n_scored']} | {s['n_failed']} |")
    if not m["ragas"]:
        lines.append("| (RAGAS skipped) | | | |")
    lines += [
        "",
        f"{h} Abstention (positive class = should decline)",
        "",
        "| Correct declines | Missed declines | False declines | Acceptable declines | Precision | Recall | F1 | Answer rate on answerable |",
        "|---|---|---|---|---|---|---|---|",
        f"| {a['correct_declines']} | {a['missed_declines']} | {a['false_declines']} | {a.get('acceptable_declines', 0)} | "
        f"{_fmt(a['decline_precision'])} | {_fmt(a['decline_recall'])} | {_fmt(a['decline_f1'])} | "
        f"{_fmt(a['answer_rate_on_answerable'], True)} |",
        "",
        f"Decline reasons: {', '.join(f'`{k}` x{v}' for k, v in a['decline_reasons'].items()) or 'none'}",
        "",
        f"{h} Citations",
        "",
        "| Answers with >=1 valid citation | Cites the gold paper | Gold-paper coverage (multi-paper Qs) | Answers with out-of-range [n] | Answers with ungrounded numbers | Key-number recall |",
        "|---|---|---|---|---|---|",
        f"| {_fmt(c['answers_with_valid_citation'], True)} | {_fmt(c['gold_hit_rate'], True)} | {_fmt(c['gold_coverage'], True)} | "
        f"{c['answers_with_invalid_citation']} | {c.get('answers_with_ungrounded_numbers', 0)} | {_fmt(m['numeric_recall'], True)} |",
        "",
        f"{h} By question type",
        "",
        "| Type | Correct | Total |",
        "|---|---|---|",
    ]
    for t, v in sorted(m["by_type"].items()):
        lines.append(f"| {t} | {v['success']} | {v['n']} |")
    lat = m["latency_s"]
    lines += [
        "",
        f"Latency per question (retrieval + generation): mean {_fmt(lat['mean'])}s, p50 {_fmt(lat['p50'])}s, p95 {_fmt(lat['p95'])}s.",
        "",
        f"Run: {run.get('timestamp', '')} · LLM `{run.get('llm')}` · embeddings `{run.get('embeddings')}` · "
        f"re-ranker `{run.get('reranker')}` (gate {run.get('reranker_min_score')}, top {run.get('top_n')}) · {run.get('corpus', '')}",
    ]
    return "\n".join(lines)


def _example_md(r: dict[str, Any]) -> str:
    lines = [
        f"### {r['id']} · {r.get('type', '')} · {OUTCOME_LABEL.get(r['outcome'], r['outcome'])}",
        "",
        f"**Question:** {r['question']}",
        "",
        f"**Expected:** {r['reference']}",
        "",
        f"**Pipeline answer:** {r['answer']}",
    ]
    if r["declined"]:
        lines.append(f"\n*Declined via `{r['decline_reason']}`; top re-ranker score {_fmt(r.get('top_score'))}.*")
        if r.get("raw_output") and r["decline_reason"] != "llm_abstained":
            lines.append(f"\n*Raw model output:* {r['raw_output']}")
    if r.get("citations"):
        lines.append("\n**Citations:**")
        for c in r["citations"]:
            gold = " (gold)" if c["doi"] in (r.get("gold_dois") or []) else ""
            lines.append(f"- [{c['n']}] {c['title']}, doi:[{c['doi']}](https://doi.org/{c['doi']}){gold}")
    if r.get("ungrounded_numbers"):
        nums = ", ".join(f"{x:g}" for x in r["ungrounded_numbers"])
        lines.append(f"\n**Ungrounded numbers** (not in any cited excerpt): {nums}")
    scores = {k: v for k, v in (r.get("ragas") or {}).items() if v is not None}
    extra = []
    if scores:
        extra.append(", ".join(f"{k} {v:.2f}" for k, v in scores.items()))
    if r.get("numeric_recall") is not None:
        extra.append(f"key-number recall {r['numeric_recall']:.2f}")
    if r.get("missing_claims"):
        extra.append("missing required claim: " + ", ".join(f"`{p}`" for p in r["missing_claims"]))
    if extra:
        lines.append(f"\n**Scores:** {'; '.join(extra)}")
    gold = set(r.get("gold_dois") or [])
    if r["sources"]:
        lines.append("\n<details><summary>Retrieved excerpts</summary>\n")
        for i, s in enumerate(r["sources"], start=1):
            mark = " **(gold)**" if s.get("doi") in gold else ""
            lines.append(f"{i}. {s.get('title', '')} (doi:{s.get('doi')}), rerank {_fmt(s.get('rerank_score'))}{mark}")
        lines.append("\n</details>")
    if not r["success"] and r["outcome"] in DIAGNOSIS:
        gold_retrieved = any(s.get("doi") in gold for s in r["sources"])
        note = DIAGNOSIS[r["outcome"]]
        if gold:
            note += f" Gold paper retrieved: **{'yes' if gold_retrieved else 'no'}**."
        lines.append(f"\n**Diagnosis:** {note}")
    return "\n".join(lines) + "\n"


def write_reports(records: list[dict[str, Any]], metrics: dict[str, Any], cfg: Config) -> None:
    out = Path(cfg.eval.results_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.md").write_text("# Evaluation summary\n\n" + summary_markdown(metrics) + "\n")

    succ = [r for r in records if r["success"]]
    fail = [r for r in records if not r["success"]]
    (out / "successful_answers.md").write_text(
        f"# Successful answers ({len(succ)}/{len(records)})\n\n"
        "Answerable questions answered with a citation to the gold paper and a faithful, fact-complete answer, "
        "plus unanswerable questions the pipeline correctly declined.\n\n" + "\n".join(_example_md(r) for r in succ)
    )
    (out / "failed_answers.md").write_text(
        f"# Failed answers ({len(fail)}/{len(records)})\n\n"
        "Each failure includes the retrieved excerpts and a diagnosis of which stage broke.\n\n"
        + ("\n".join(_example_md(r) for r in fail) if fail else "_No failures in this run._\n")
    )


SET_BLURB = {
    "standard": "the eval questions as written (they share distinctive terms with the abstracts)",
    "paraphrased": "the same targets reworded without the abstracts' key terms: synonyms, brand names, lay wording",
}


def ablation_tables(payload: dict[str, Any]) -> str:
    parts = []
    for set_name, s in payload["sets"].items():
        parts += [
            f"**{set_name.capitalize()} questions** (n = {s['n_questions']}): {SET_BLURB.get(set_name, '')}",
            "",
            "| Retriever | Hit@1 | Hit@3 | Hit@5 | MRR@10 | Recall@5 |",
            "|---|---|---|---|---|---|",
        ]
        for name, m in s["variants"].items():
            parts.append(f"| {name} | " + " | ".join(_fmt(m[k]) for k in ("hit@1", "hit@3", "hit@5", "mrr@10", "recall@5")) + " |")
        parts.append("")
    return "\n".join(parts).strip()


def write_ablation(payload: dict[str, Any], path: Path) -> None:
    head = (
        "# Retrieval ablation\n\nDocument-level ranking (gold = the paper(s) the reference answer comes from). "
        "Each retriever contributes 20 candidates; re-ranked variants re-order the fused 20. No LLM involved.\n\n"
    )
    path.write_text(head + ablation_tables(payload) + "\n")


def write_calibration(p: dict[str, Any], path: Path) -> None:
    b, s = p["best_f1"], p["max_zero_false_decline"]
    lines = [
        "# Abstention gate calibration",
        "",
        "Top re-ranker score (sigmoid) per question. The gate declines without calling the LLM when the top "
        "score is below the threshold. Tuned on the eval set itself, so it is optimistic.",
        "",
        f"- Current `reranker.min_score`: **{p['current_min_score']}**",
        f"- Best F1 threshold: **{b['threshold']}** (declines {b['gate_declines_unanswerable']}/{p['n_unanswerable']} "
        f"unanswerable, {b['gate_declines_answerable']}/{p['n_answerable']} answerable)",
        f"- Highest threshold with zero false declines: **{s['threshold']}** (declines "
        f"{s['gate_declines_unanswerable']}/{p['n_unanswerable']} unanswerable)",
        "",
        "| id | type | answerable | top score |",
        "|---|---|---|---|",
    ]
    for r in sorted(p["scores"], key=lambda r: r["top_score"]):
        lines.append(f"| {r['id']} | {r['type']} | {r['answerable']} | {r['top_score']:.3f} |")
    path.write_text("\n".join(lines) + "\n")


def prompt_experiment_table(p: dict[str, Any]) -> str:
    lines = [
        "| Prompt | Correct answers | False declines | Acceptable declines | Other answer failures | Correct declines | Missed declines | Ungrounded numbers | Quotes verified | Mean latency |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, v in p["variants"].items():
        other = ", ".join(f"{k} x{n}" for k, n in v["other_answer_failures"].items()) or "none"
        missed = ", ".join(v["missed_declines"]) or "none"
        lines.append(
            f"| `{name}` | {v['correct_answers']}/{v['answerable']} | {v['false_declines']} | {v['acceptable_declines']} | "
            f"{other} | {v['correct_declines']}/{v['should_decline']} | {missed} | {v['answers_with_ungrounded_numbers']} | "
            f"{v['quotes_verified'] or 'n/a'} | {_fmt(v['mean_latency_s'])}s |"
        )
    return "\n".join(lines)


def write_prompt_experiment(p: dict[str, Any], path: Path) -> None:
    head = (
        "# Prompt experiment\n\nSame retrieved excerpts for every variant, so differences come from the prompt alone. "
        f"{p['n_questions']} questions: every answerable question falsely declined in run 1 or 2, the premise-correction "
        "questions, and every question that should be declined. Deterministic scoring (no RAGAS).\n\n"
    )
    path.write_text(head + prompt_experiment_table(p) + "\n")


START, END = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"


def update_readme(cfg: Config, readme: str | Path = "README.md") -> bool:
    """Replace the block between the RESULTS markers with the latest results."""
    out = Path(cfg.eval.results_dir)
    metrics_path = out / "metrics.json"
    if not metrics_path.exists():
        return False
    metrics = json.loads(metrics_path.read_text())
    block = [summary_markdown(metrics, heading_level=3)]
    abl = out / "retrieval_ablation.json"
    if abl.exists():
        payload = json.loads(abl.read_text())
        if "sets" in payload:
            block += ["", "### Retrieval ablation", "", ablation_tables(payload)]
    block += ["", "Full reports: [summary](results/summary.md) · [successful answers](results/successful_answers.md) · "
              "[failed answers](results/failed_answers.md) · [retrieval ablation](results/retrieval_ablation.md) · "
              "[gate calibration](results/calibration.md) · [raw per-question records](results/answers.jsonl)"]
    path = Path(readme)
    text = path.read_text()
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), START + "\n" + "\n".join(block) + "\n" + END, text, flags=re.S)
    path.write_text(new)
    return new != text
