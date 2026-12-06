# medrxiv-rag

**Citation-grounded RAG over medRxiv preprints that knows when to say "not in the reports".**
Hybrid retrieval (BM25 + dense) with Reciprocal Rank Fusion, a cross-encoder re-ranker, inline `[n]` citations
mapped back to DOIs, a three-layer abstention policy, and a RAGAS evaluation with a published list of
successes and failures. Everything runs locally: LangChain + Chroma + BGE + Ollama, no API keys.

![tests](https://github.com/Ritesh-sudo/medrxiv-rag/actions/workflows/tests.yml/badge.svg)

---

## Architecture

```mermaid
flowchart LR
    subgraph Ingest["Offline: ingest + index"]
        A[medRxiv API<br/>api.biorxiv.org] -->|metadata + abstracts<br/>latest version per DOI| B[papers.jsonl<br/>+ manifest.csv]
        B --> C[RecursiveCharacterTextSplitter<br/>1600 chars, 200 overlap<br/>≈ one abstract per chunk<br/>title header on every chunk]
        C --> D[(Chroma<br/>bge-small-en-v1.5<br/>cosine)]
        C --> E[(BM25 index<br/>rank-bm25)]
    end

    subgraph Query["Online: answer a question"]
        Q[Question] --> R1[Dense top-20]
        Q --> R2[BM25 top-20]
        D -.-> R1
        E -.-> R2
        R1 --> F[Reciprocal Rank Fusion<br/>k=60 → top-20]
        R2 --> F
        F --> G[Cross-encoder re-ranker<br/>bge-reranker-base → top-5]
        G --> H{Gate 1<br/>top score ≥ τ?}
        H -- no --> X[Decline]
        H -- yes --> I[Ollama LLM qwen2.5:7b<br/>numbered excerpts, cite-or-abstain prompt]
        I --> J{Gate 2<br/>model abstained?}
        J -- yes --> X
        J -- no --> K{Gate 3<br/>≥1 valid citation n?}
        K -- no --> X
        K -- yes --> L[Answer + Sources<br/>n → title, DOI, URL]
    end

    subgraph Eval["Evaluation"]
        L --> M[RAGAS: faithfulness, answer relevancy,<br/>context precision, context recall]
        X --> N[Abstention confusion matrix]
        L --> O[Citation checks vs gold DOI,<br/>numeric fact recall]
        M & N & O --> P[results/: summary, successful_answers,<br/>failed_answers, retrieval ablation]
    end
```

| Stage | Implementation | Why |
|---|---|---|
| Ingest | `medrag/ingest.py`, public bioRxiv/medRxiv API, newest version per DOI | No scraping, reproducible by date window + category |
| Chunking | LangChain `RecursiveCharacterTextSplitter`, `Title:` header on every chunk | Mid-document chunks keep their topic for BM25 and embeddings |
| Dense retrieval | `langchain-chroma` + `BAAI/bge-small-en-v1.5` (query instruction prefix, cosine) | Strong small embedder, runs on CPU/MPS |
| Sparse retrieval | `rank-bm25` wrapped as a LangChain `BaseRetriever`; tokenizer keeps `sars-cov-2`, `c677t`, `95.8` | Exact matches on gene names, lineages, numbers that embeddings blur |
| Fusion | Weighted Reciprocal Rank Fusion (k = 60) | Score-scale free: BM25 and cosine scores aren't comparable, but their ranks are |
| Re-ranking | `BAAI/bge-reranker-base` cross-encoder, sigmoid scores | Reads query and passage together; also provides a calibrated-ish confidence for Gate 1 |
| Generation | `ChatOllama` (`qwen2.5:7b`, temp 0) with numbered excerpts | Local, deterministic, good at following format instructions |
| Citations | `[n]` parsed and mapped to the n-th excerpt's DOI/title/URL; out-of-range `[n]` flagged | Every claim is traceable to a specific preprint |
| Abstention | Gate 1 re-ranker threshold → Gate 2 `INSUFFICIENT_EVIDENCE` / abstention phrasing → Gate 3 no valid citation | Cheap gate first (no LLM call), then the model's own judgment, then a hard structural check |

More detail in [docs/architecture.md](docs/architecture.md).

---

## Results

<!-- RESULTS:START -->
_No results committed yet. Run `make all` (see Quickstart); `medrag readme` rewrites this block from `results/metrics.json`._
<!-- RESULTS:END -->

---

## The medRxiv reports used

**Corpus.** Every medRxiv preprint in the **infectious diseases** and **epidemiology** categories posted
**1–31 March 2025** (newest version of each DOI), plus the eval targets below. Indexed text is title + abstract
(full text via JATS XML is optional: `data.full_text: true`). After `make data`, the complete list with DOI,
version, license, and URL is written to [`data/manifest.csv`](data/manifest.csv).

**Papers the eval set targets** ([`data/eval_papers.csv`](data/eval_papers.csv)):

| # | Paper | DOI |
|---|---|---|
| 1 | Variant connective tissue as a risk factor for Long COVID: a case-control study | [10.1101/2025.02.27.25323047](https://doi.org/10.1101/2025.02.27.25323047) |
| 2 | Impact of COVID-19 on tuberculosis case detection in Viet Nam: a modelling analysis | [10.1101/2025.02.27.25323053](https://doi.org/10.1101/2025.02.27.25323053) |
| 3 | Improving the detection of SARS-CoV-2 in point-of-care settings: a real-world performance evaluation | [10.1101/2025.02.28.25323093](https://doi.org/10.1101/2025.02.28.25323093) |
| 4 | Estimating the potential malaria morbidity and mortality avertable by the President's Malaria Initiative | [10.1101/2025.02.28.25323072](https://doi.org/10.1101/2025.02.28.25323072) |
| 5 | Wastewater-based sequencing of Respiratory Syncytial Virus enables tracking of lineages | [10.1101/2025.02.28.25321637](https://doi.org/10.1101/2025.02.28.25321637) |
| 6 | Ocular Antibiotic Use in Young Danish Children from 2016 to 2023 | [10.1101/2025.02.26.25322849](https://doi.org/10.1101/2025.02.26.25322849) |
| 7 | A Streamlined Point-of-Care CRISPR Test for Tuberculosis Detection Directly from Sputum | [10.1101/2025.02.19.25322517](https://doi.org/10.1101/2025.02.19.25322517) |
| 8 | Simplified Co-extraction of total Nucleic Acids from Respiratory Samples | [10.1101/2025.02.27.25322880](https://doi.org/10.1101/2025.02.27.25322880) |
| 9 | Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19 | [10.1101/2025.03.04.25323313](https://doi.org/10.1101/2025.03.04.25323313) |
| 10 | Intestinal mucosal immune responses to novel oral poliovirus vaccine type 2 in newborns | [10.1101/2025.03.05.25323405](https://doi.org/10.1101/2025.03.05.25323405) |
| 11 | Lyme disease increases risk for multiple gynecological conditions | [10.1101/2025.03.03.25323258](https://doi.org/10.1101/2025.03.03.25323258) |
| 12 | Pandemic-risk-related behaviour change in England from June 2020 to March 2022: REACT-1 study | [10.1101/2025.03.03.25323250](https://doi.org/10.1101/2025.03.03.25323250) |
| 13 | Streptococcus pneumoniae serotype 38 emerges as one of the dominant serotypes causing invasive pneumococcal disease | [10.1101/2025.03.04.25323220](https://doi.org/10.1101/2025.03.04.25323220) |
| 14 | Risk Factors and Clinical Presentations of Long COVID: A Retrospective Observational Propensity Score Matching Study | [10.1101/2025.03.01.25323136](https://doi.org/10.1101/2025.03.01.25323136) |
| 15 | Long-Term Impact of Stressful Life Events on Breast Cancer Risk: Finnish Twin Cohort | [10.1101/2024.08.27.24312571](https://doi.org/10.1101/2024.08.27.24312571) |
| 16 | Episiotomy Practices and Associated Factors in Central Vietnam | [10.1101/2025.03.02.25323179](https://doi.org/10.1101/2025.03.02.25323179) |
| 17 | Spatial distribution of Culex mosquitoes across England and Wales, July 2023 | [10.1101/2025.02.28.25322982](https://doi.org/10.1101/2025.02.28.25322982) |
| 18 | Life's Essential 8, Genetic Susceptibility, and Incident Ischemic Stroke: A Prospective Cohort Study | [10.1101/2025.02.28.25323130](https://doi.org/10.1101/2025.02.28.25323130) |
| 19 | An accurate hierarchical model to forecast diverse seasonal infectious diseases | [10.1101/2025.03.03.25323259](https://doi.org/10.1101/2025.03.03.25323259) |
| 20 | The effect of bivalent HPV vaccination against invasive cervical cancer and CIN3+ in the Netherlands | [10.1101/2025.02.27.25322519](https://doi.org/10.1101/2025.02.27.25322519) |
| 21 | The indirect effect of the bivalent human papillomavirus vaccination program: an observational cohort study | [10.1101/2025.02.28.25323074](https://doi.org/10.1101/2025.02.28.25323074) |
| 22 | Risk of Hair Loss with Semaglutide for Weight Loss | [10.1101/2025.02.23.25322568](https://doi.org/10.1101/2025.02.23.25322568) |
| 23 | Preterm and early-term delivery after heat waves in eight US states (HUMID) | [10.1101/2025.03.04.25323373](https://doi.org/10.1101/2025.03.04.25323373) |
| 24 | Machine learning approaches to predict 30-day mortality after percutaneous coronary intervention in an Australian population | [10.1101/2025.03.01.25323134](https://doi.org/10.1101/2025.03.01.25323134) |
| 25 | Misleading and avoidable: design-induced biases in observational studies of screening colonoscopy effectiveness | [10.1101/2024.04.29.24306522](https://doi.org/10.1101/2024.04.29.24306522) |
| 26 | The impact of cardiorespiratory fitness on Alzheimer's disease biomarkers and their relationships with cognitive decline | [10.1101/2025.03.03.25323245](https://doi.org/10.1101/2025.03.03.25323245) |
| 27 | Recent human metapneumovirus genomic diversity within expected evolutionary trends | [10.1101/2025.02.27.25322691](https://doi.org/10.1101/2025.02.27.25322691) |
| 28 | Excess mortality in England and Scotland in 2022 | [10.1101/2025.03.03.25323230](https://doi.org/10.1101/2025.03.03.25323230) |
| 29 | A Deadly Equation: The Global Toll of US TB Funding Cuts | [10.1101/2025.03.04.25323340](https://doi.org/10.1101/2025.03.04.25323340) |
| 30 | Dengue forecasting and outbreak detection in Brazil using LSTM | [10.1101/2025.03.02.25323168](https://doi.org/10.1101/2025.03.02.25323168) |
| 31 | An Allele of the MTHFR one-carbon metabolism gene predicts severity of COVID-19 | [10.1101/2025.02.28.25323089](https://doi.org/10.1101/2025.02.28.25323089) |
| 32 | Artificial Intelligence algorithm for real-time detection and counting of Trypanosoma cruzi parasites | [10.1101/2025.03.03.25323227](https://doi.org/10.1101/2025.03.03.25323227) |
| 33 | JUNIPER: Reconstructing Transmission Events from Next-Generation Sequencing Data at Scale | [10.1101/2025.03.02.25323192](https://doi.org/10.1101/2025.03.02.25323192) |

The last four are *near-miss / false-premise* targets: the paper is in the corpus but the specific thing asked
(an MAE, an odds ratio, a half-life, adult adverse events) is not, so the correct behaviour is to decline.

## Evaluation set

[`eval/questions.jsonl`](eval/questions.jsonl): 38 hand-written questions.

| Type | n | Expected behaviour |
|---|---|---|
| `single` | 25 | Answer from one paper, cite it, reproduce the key numbers |
| `multi` | 3 | Combine two papers, cite both |
| `near_miss` | 4 | Topic is in the corpus, the asked-for detail is not → decline |
| `false_premise` | 2 | Question misstates the study population/aim → decline |
| `out_of_scope` | 4 | Nothing relevant in the corpus → decline |

**Paraphrased retrieval set.** [`eval/retrieval_hard.jsonl`](eval/retrieval_hard.jsonl) rewords the 28 answerable
questions without the abstracts' distinctive terms ("Wegovy … alopecia" for semaglutide and hair loss, "Seattle area"
for western Washington, "gene-editing assay" for CRISPR). The original questions share rare tokens with their
abstracts, so on a 249-paper corpus every retriever finds the gold paper; the paraphrased set is what separates
BM25, dense, hybrid, and re-ranked retrieval in the ablation.

A question counts as a **success** if it is (a) answerable, answered, cites a gold paper, judged faithful by RAGAS
(≥ 0.7) and contains at least half of the reference's numbers, or (b) unanswerable and declined.
`medrag check-eval` verifies every gold DOI is in the downloaded corpus and every number in a reference answer
appears in its gold abstract, so a typo in the eval set can't masquerade as a model error.

---

## Quickstart

Requirements: Python ≥ 3.10, [Ollama](https://ollama.com), ~6 GB RAM for the 7B model.

```bash
git clone https://github.com/Ritesh-sudo/medrxiv-rag && cd medrxiv-rag
python -m venv .venv && source .venv/bin/activate
make setup             # pip install -e ".[dev]"
make models            # ollama pull qwen2.5:7b
make all               # ingest → check-eval → index → retrieval ablation → calibrate → RAGAS eval → README
```

Or step by step:

```bash
medrag ingest          # a few hundred papers from api.biorxiv.org -> data/corpus/papers.jsonl, data/manifest.csv
medrag check-eval      # eval set ↔ corpus sanity check
medrag index           # Chroma + BM25 stores in storage/
medrag ask "What share of newborns given nOPV2 had stool neutralization at 8 weeks?"
medrag retrieval-eval  # results/retrieval_ablation.md
medrag calibrate       # results/calibration.md, suggests reranker.min_score
medrag eval            # results/{summary,successful_answers,failed_answers}.md + metrics.json
medrag readme          # refresh the Results block above
```

`medrag eval --skip-ragas` gives the abstention/citation numbers in a few minutes; the full RAGAS pass with a
local 7B judge takes longer on CPU. Set `judge.model: qwen2.5:14b` in `config.yaml` for steadier judge scores
if you have the memory. Everything is configured in [`config.yaml`](config.yaml).

Example output format:

```
$ medrag ask "Which RSV subtype dominated each season in Swiss wastewater?"
<answer sentences, each ending in [n] citations>

Sources:
  [1] <paper title> (<posting date>). medRxiv. https://doi.org/10.1101/...
```

---

## Project layout

```
config.yaml                 all knobs: corpus window, models, k values, gate threshold
src/medrag/
  ingest.py                 medRxiv API client, version dedupe, optional JATS full text
  chunking.py               documents + citation metadata, title headers
  indexing.py               Chroma build/load, chunk store for BM25
  retrieval.py              BM25Retriever, DenseRetriever, RRF, HybridRetriever, RerankingRetriever
  models.py                 BGE embeddings, cross-encoder, ChatOllama factories
  generation.py             prompt, context formatting, citation parsing, abstention detection
  pipeline.py               retrieve → gate → generate → verify
  ragas_eval.py             RAGAS with Ollama judge (generation + retrieval passes)
  metrics.py                abstention, citation, numeric recall, ranking metrics, outcome labels
  evaluation.py             eval runner, retrieval ablation, gate calibration, eval-set check
  reporting.py              markdown reports + README results block
data/eval_papers.csv        target papers (the "reports used")
data/manifest.csv           full corpus manifest (generated by `medrag ingest`)
eval/questions.jsonl        38-question eval set
results/                    generated reports (committed after a run)
tests/                      offline tests with fake embeddings / re-ranker / LLM (no torch, no Ollama)
```

## Design notes and limitations

- **Abstracts, not full papers.** medRxiv blocks most scripted PDF/XML downloads, so the default index is title +
  abstract. That keeps the corpus clean and licensing simple, but questions about methods details buried in full
  text will be (correctly) declined.
- **Local judge.** A 7B RAGAS judge sometimes returns unparsable JSON. Those cases are reported as
  "judge parse failures" per metric rather than silently dropped, and they don't count against the pipeline.
- **The gate threshold is tuned on the eval set.** `medrag calibrate` is a sanity check, not a held-out estimate.
  The default `min_score` is deliberately permissive so Gate 2 (the LLM) makes most decline decisions.
- **Small eval set.** 38 questions is enough to surface failure modes, not to give tight confidence intervals.
- **Preprints are not peer-reviewed** and this is not medical advice; the system only reports what the preprints say.

## License

Code: MIT. Paper metadata comes from the medRxiv API; each preprint keeps its own license (see `data/manifest.csv`).
