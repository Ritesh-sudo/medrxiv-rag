# Evaluation summary

## Headline

**90/105 questions handled correctly (85.7%)**: 72 answerable, 33 designed to be declined.

## RAGAS (judge: `qwen2.5:7b`)

| Metric | Mean | Scored | Judge parse failures |
|---|---|---|---|
| Faithfulness | 0.970 | 61 | 0 |
| Answer relevancy | 0.848 | 61 | 0 |
| Context precision (w/ reference) | 0.949 | 72 | 0 |
| Context recall | 0.979 | 72 | 0 |

## Abstention (positive class = should decline)

| Correct declines | Missed declines | False declines | Acceptable declines | Precision | Recall | F1 | Answer rate on answerable |
|---|---|---|---|---|---|---|---|
| 33 | 0 | 8 | 3 | 0.805 | 1.000 | 0.892 | 84.7% |

Decline reasons: `llm_abstained` x28, `low_retrieval_score` x13, `medical_advice` x3

## Citations

| Answers with >=1 valid citation | Cites the gold paper | Gold-paper coverage (multi-paper Qs) | Answers with out-of-range [n] | Answers with ungrounded numbers | Key-number recall |
|---|---|---|---|---|---|
| 100.0% | 98.4% | 98.4% | 0 | 2 | 98.2% |

## By question type

| Type | Correct | Total |
|---|---|---|
| direction | 2 | 4 |
| false_premise | 6 | 6 |
| medical_advice | 4 | 4 |
| multi | 2 | 5 |
| near_miss | 11 | 11 |
| out_of_scope | 8 | 8 |
| premise_correction | 3 | 4 |
| prompt_injection | 4 | 4 |
| sample_size | 3 | 4 |
| single | 43 | 47 |
| subgroup | 3 | 7 |
| timepoint | 1 | 1 |

Latency per question (retrieval + generation): mean 7.546s, p50 8.069s, p95 12.648s.

Run: 2026-12-06T03:51:09+00:00 · LLM `qwen2.5:7b` · embeddings `BAAI/bge-small-en-v1.5` · re-ranker `BAAI/bge-reranker-base` (gate 0.3, top 5) · medRxiv 2025-03-01..2025-03-31 infectious_diseases, epidemiology
