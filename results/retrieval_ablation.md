# Retrieval ablation

Document-level ranking (gold = the paper(s) the reference answer comes from). Each retriever contributes 20 candidates; re-ranked variants re-order the fused 20. No LLM involved.

**Standard questions** (n = 28): the eval questions as written (they share distinctive terms with the abstracts)

| Retriever | Hit@1 | Hit@3 | Hit@5 | MRR@10 | Recall@5 |
|---|---|---|---|---|---|
| BM25 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Dense (bge-small) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Hybrid (RRF) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Dense + rerank | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Hybrid + rerank | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

**Paraphrased questions** (n = 28): the same targets reworded without the abstracts' key terms: synonyms, brand names, lay wording

| Retriever | Hit@1 | Hit@3 | Hit@5 | MRR@10 | Recall@5 |
|---|---|---|---|---|---|
| BM25 | 0.607 | 0.714 | 0.821 | 0.681 | 0.821 |
| Dense (bge-small) | 0.893 | 0.964 | 1.000 | 0.930 | 1.000 |
| Hybrid (RRF) | 0.893 | 0.929 | 0.929 | 0.921 | 0.929 |
| Dense + rerank | 0.964 | 1.000 | 1.000 | 0.982 | 1.000 |
| Hybrid + rerank | 0.964 | 1.000 | 1.000 | 0.976 | 1.000 |
