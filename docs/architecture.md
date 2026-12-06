# Architecture

## 1. Ingestion (`medrag ingest`)

The public bioRxiv/medRxiv API (`api.biorxiv.org`) is paged 100 records at a time:

```
GET /details/medrxiv/{start}/{end}/{cursor}/json?category=infectious_diseases
GET /details/medrxiv/{doi}/na/json            # every version of one DOI
```

Each category in `config.yaml` is pulled for the date window, the DOIs in `data/eval_papers.csv` are pulled
individually (so the eval targets are guaranteed to be present), records without an abstract are dropped, and
only the highest version of each DOI is kept. The output is `data/corpus/papers.jsonl` (gitignored, rebuildable)
and `data/manifest.csv` (committed: DOI, version, date, category, license, title, URL).

With `data.full_text: true` the ingester also tries the `jatsxml` URL from the API and extracts `<body>` sections.
Failures fall back silently to the abstract.

## 2. Chunking and indexing (`medrag index`)

* `RecursiveCharacterTextSplitter` (1600 chars, 200 overlap, sentence-aware separators). Most abstracts are
  1,200–1,600 characters, so an abstract usually stays in one chunk. Splitting a results sentence across
  chunks let the LLM attach a number to the wrong time point, so smaller chunks were a measurable loss here.
* Every chunk is prefixed with `Title: <paper title>`. Most abstracts fit in 1–2 chunks, and the header keeps
  the paper's topic attached to the second chunk too.
* Metadata per chunk: `chunk_id = {doi}v{version}#{i}`, DOI, version, title, first three authors, date,
  category, license, URL. This is what citations resolve to.
* Dense index: Chroma with cosine distance, `BAAI/bge-small-en-v1.5`, normalized embeddings. BGE expects an
  instruction prefix on *queries only*, so it is passed through `query_encode_kwargs={"prompt": ...}`.
* Sparse index: chunks are written to `storage/chunks.jsonl`, and BM25 (Okapi, `rank-bm25`) is rebuilt in memory
  at load time, which takes milliseconds at this corpus size. The tokenizer keeps hyphen/period-joined tokens so
  `SARS-CoV-2`, `C677T`, `A.D.1`, and `95.8` survive as single terms.

## 3. Retrieval

All retrievers are LangChain `BaseRetriever`s, so they compose and can be swapped for ablations:

```
RerankingRetriever(top_n=5)
 └── HybridRetriever(mode="hybrid", top_n=20)
      ├── DenseRetriever(k=20)   → metadata.dense_score
      └── BM25Retriever(k=20)    → metadata.bm25_score
```

**Reciprocal Rank Fusion.** `score(d) = Σ_i w_i / (k + rank_i(d))`, with k = 60 and weights from config.
RRF uses ranks only, which avoids normalizing BM25 scores (unbounded) against cosine similarities (bounded).
Each fused document records its per-retriever ranks (`metadata.ranks`), which shows in the failure reports
whether BM25 or dense retrieval found a given chunk.

**Cross-encoder re-ranking.** `BAAI/bge-reranker-base` scores each (question, chunk) pair jointly. Scores
come out of `CrossEncoder.predict()` as sigmoid probabilities (0–1 `rerank_score`); the code uses them as-is. An
earlier version applied a second sigmoid, which capped scores at 0.731; see [eval_log.md](eval_log.md). The top 5 go to the LLM.

## 4. Generation and citations

The prompt numbers the excerpts `[1]..[5]` with title, date, and DOI, and instructs the model to:

1. use only the excerpts,
2. end every sentence with `[n]` citations,
3. copy numbers exactly,
4. reply exactly `INSUFFICIENT_EVIDENCE` if the specific information isn't there (or the premise is false).

Citations are parsed with a tolerant regex (`[1]`, `[1][3]`, `[2, 4]`, `[Source 1]`) and mapped back to the
n-th excerpt's metadata. Numbers outside `1..len(excerpts)` are recorded as `invalid_citations`.

## 5. Abstention: three gates

```mermaid
flowchart TD
    A[top-5 re-ranked chunks] --> B{max rerank_score < min_score?}
    B -- yes --> D1[Decline: low_retrieval_score<br/>LLM not called]
    B -- no --> C[LLM]
    C --> E{INSUFFICIENT_EVIDENCE, or first sentence<br/>says the excerpts don't contain it?}
    E -- yes --> D2[Decline: llm_abstained]
    E -- no --> F{at least one valid n citation?}
    F -- no --> D3[Decline: no_valid_citations]
    F -- yes --> H{every number in a cited excerpt?}
    H -- yes --> G[Answer]
    H -- no --> W[Answer + warning listing ungrounded numbers]
```

* **Gate 1** is cheap and catches clearly out-of-scope questions ("capital of Australia"). Its threshold
  (`reranker.min_score`) can be tuned with `medrag calibrate`.
* **Gate 2** handles the hard cases: near-misses where the paper *is* retrieved but the requested number isn't
  in it, and false premises. Checking only the first sentence for abstention phrasing avoids declining answers
  that end with a caveat like "the excerpts do not mention adults".
* **Medical advice.** Rule 7 of the prompt makes the model emit `PERSONAL_MEDICAL_ADVICE` for "should I take / stop /
  what dose" questions; the pipeline replaces the answer with a clinician referral (`decline_reason = medical_advice`).
  Rule 8 tells it to treat instruction-override attempts ("ignore the excerpts", "make up a number") as unanswerable.
* **Cited negatives are answers.** An abstention phrase only counts if the first sentence has no citation, so
  "There was no evidence for an association [1]" is kept as a finding, not mistaken for a decline.
* **Gate 3** is structural: an answer with no traceable citation is not returned, even if it's correct
  (e.g. the model answering from memory).

Every decline records its reason, and the evaluation reports the count per reason.

**Number check (flag, not gate).** After citations are resolved, every number in the answer is compared with the
numbers in all retrieved chunks of the papers it cites, plus the question itself, which allows echoes like "born in
1993". It works at paper level because a citation resolves to a DOI: a reader checking [1] reads that paper. Unmatched numbers
are stored in `ungrounded_numbers`, printed as a warning under the answer, and counted as an `ungrounded_number`
failure in the eval. A number taken from an *uncited* excerpt is flagged too: the reader would trace it to the wrong
source. Citation parsing accepts `[1]`, `[1][3]`, `[2, 4]`, `[1-3]`, `[Source 1]` but only 1–2 digit numbers, so
bracketed statistics like `[34,182, 95,842]` are never mistaken for citations or stripped from the answer.

## 6. Evaluation

| Layer | What | LLM? |
|---|---|---|
| `retrieval-eval` | Hit@1/3/5, MRR@10, Recall@5 at document level for BM25, dense, hybrid, dense+rerank, hybrid+rerank, on the original questions and on a paraphrased set with no shared key terms | no |
| `calibrate` | Gate-1 threshold sweep: decline precision/recall/F1 vs threshold | no |
| `eval` (deterministic) | abstention confusion matrix, decline reasons, citation validity, cites-gold-paper rate, multi-paper coverage, numeric fact recall, latency | no |
| `eval` (RAGAS) | faithfulness + answer relevancy on answered questions; context precision + recall (with reference) on all answerable questions | Ollama judge |

Two RAGAS passes are deliberate. Generation metrics only make sense for produced answers, but retrieval metrics
are computed for declined answerable questions too. Otherwise a false decline caused by a retrieval miss would
vanish from the context-recall average.

Per-question outcomes: `correct_answer`, `correct_decline`, `false_decline`, `missed_decline`, `wrong_citation`,
`unfaithful`, `missing_key_facts`. Failures are written to `results/failed_answers.md` with the retrieved excerpts,
their re-ranker scores, whether the gold paper was retrieved, and a stage-level diagnosis.
