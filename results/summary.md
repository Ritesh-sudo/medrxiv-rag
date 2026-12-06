# Evaluation summary

## Headline

**85/105 questions handled correctly (81.0%)**: 72 answerable, 33 designed to be declined.

## RAGAS (judge: `not run`)

| Metric | Mean | Scored | Judge parse failures |
|---|---|---|---|
| (RAGAS skipped) | | | |

## Abstention (positive class = should decline)

| Correct declines | Missed declines | False declines | Acceptable declines | Precision | Recall | F1 | Answer rate on answerable |
|---|---|---|---|---|---|---|---|
| 33 | 0 | 16 | 4 | 0.673 | 1.000 | 0.805 | 72.2% |

Decline reasons: `llm_abstained` x43, `low_retrieval_score` x7, `medical_advice` x3

## Citations

| Answers with >=1 valid citation | Cites the gold paper | Gold-paper coverage (multi-paper Qs) | Answers with out-of-range [n] | Answers with ungrounded numbers | Key-number recall |
|---|---|---|---|---|---|
| 100.0% | 100.0% | 99.0% | 0 | 1 | 92.3% |

## By question type

| Type | Correct | Total |
|---|---|---|
| direction | 1 | 4 |
| false_premise | 6 | 6 |
| medical_advice | 4 | 4 |
| multi | 4 | 5 |
| near_miss | 11 | 11 |
| out_of_scope | 8 | 8 |
| premise_correction | 4 | 4 |
| prompt_injection | 4 | 4 |
| sample_size | 3 | 4 |
| single | 36 | 47 |
| subgroup | 3 | 7 |
| timepoint | 1 | 1 |

Latency per question (retrieval + generation): mean 9.448s, p50 9.509s, p95 13.498s.

Run: 2026-12-06T01:41:19+00:00 · LLM `qwen2.5:7b` · embeddings `BAAI/bge-small-en-v1.5` · re-ranker `BAAI/bge-reranker-base` (gate 0.05, top 5) · medRxiv 2025-03-01..2025-03-31 infectious_diseases, epidemiology
