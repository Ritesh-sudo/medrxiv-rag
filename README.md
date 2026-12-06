# medrxiv-rag

**Citation-grounded RAG over medRxiv preprints that knows when to say "not in the reports".**
Hybrid retrieval (BM25 + dense) with Reciprocal Rank Fusion, a cross-encoder re-ranker, inline `[n]` citations
mapped back to DOIs, a three-layer abstention policy, a check that every number in an answer comes from a cited
source, and a RAGAS evaluation on 105 medical questions with a published list of successes and failures. Everything runs locally: LangChain + Chroma + BGE + Ollama, no API keys.

![tests](https://github.com/Ritesh-sudo/medrxiv-rag/actions/workflows/tests.yml/badge.svg)

<p align="center">
  <img src="docs/ui-answer.png" alt="Web UI: a cited answer about memory loss in COVID-19 survivors, with the cited preprint below and the numbers used in the answer highlighted in its excerpt" width="100%">
</p>

---

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="Architecture: build the index (medRxiv API, clean and dedupe, chunk, Chroma and BM25), answer a question (hybrid search, rank fusion, re-ranker, relevance gate, LLM, safety checks, answer or decline), evaluate (105 questions, deterministic checks, RAGAS, reports)" width="100%">
</p>

<sub>Source: [`scripts/make_architecture_svg.py`](scripts/make_architecture_svg.py), regenerate with `python scripts/make_architecture_svg.py`.</sub>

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
| Abstention | Gate 1 re-ranker threshold → Gate 2 `INSUFFICIENT_EVIDENCE` / `PERSONAL_MEDICAL_ADVICE` / abstention phrasing → Gate 3 no valid citation | Cheap gate first (no LLM call), then the model's own judgment, then a hard structural check |
| Medical safety | Personal-advice requests get a clinician referral; instruction-override attempts are declined; prompt pins every number to its group and time point | The failure modes that matter most with health data |
| Number check | Every number in an answer must appear in a cited paper's retrieved text (or in the question); otherwise the answer is returned with a warning listing the ungrounded numbers | Catches invented figures, silent calculations ("HR 1.05" → "5%"), and numbers put on the wrong citation |

More detail in [docs/architecture.md](docs/architecture.md).

---

## Results

<!-- RESULTS:START -->
### Headline

**90/105 questions handled correctly (85.7%)**: 72 answerable, 33 designed to be declined.

### RAGAS (judge: `qwen2.5:7b`)

| Metric | Mean | Scored | Judge parse failures |
|---|---|---|---|
| Faithfulness | 0.970 | 61 | 0 |
| Answer relevancy | 0.848 | 61 | 0 |
| Context precision (w/ reference) | 0.949 | 72 | 0 |
| Context recall | 0.979 | 72 | 0 |

### Abstention (positive class = should decline)

| Correct declines | Missed declines | False declines | Acceptable declines | Precision | Recall | F1 | Answer rate on answerable |
|---|---|---|---|---|---|---|---|
| 33 | 0 | 8 | 3 | 0.805 | 1.000 | 0.892 | 84.7% |

Decline reasons: `llm_abstained` x28, `low_retrieval_score` x13, `medical_advice` x3

### Citations

| Answers with >=1 valid citation | Cites the gold paper | Gold-paper coverage (multi-paper Qs) | Answers with out-of-range [n] | Answers with ungrounded numbers | Key-number recall |
|---|---|---|---|---|---|
| 100.0% | 98.4% | 98.4% | 0 | 2 | 98.2% |

### By question type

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

### Retrieval ablation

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

Full reports: [summary](results/summary.md) · [successful answers](results/successful_answers.md) · [failed answers](results/failed_answers.md) · [retrieval ablation](results/retrieval_ablation.md) · [gate calibration](results/calibration.md) · [raw per-question records](results/answers.jsonl)
<!-- RESULTS:END -->

---

## Web UI

The answer view is shown at the top of this page. Expanding "How these sources were found" shows how each excerpt
ranked in keyword search and in meaning search, and how relevant the re-ranker judged it:

<p align="center">
  <img src="docs/ui-retrieval.png" alt="Retrieval details table: the cited preprint ranked first by both keyword and meaning search with re-ranker relevance 1.00; unrelated papers scored 0.25 or lower" width="100%">
</p>

Here both searches ranked the memory-loss paper first. The other candidates were each found by only one of the two
searches, and the re-ranker scored them 0.25 or lower, so the answer cites only the paper that contains it.

Questions don't need the papers' vocabulary. Asked casually, "Are there any quick tests for Tuberculosis?" is answered
from three preprints, with each sentence citing the excerpt it came from:

<p align="center">
  <img src="docs/ui-multi-source.png" alt="Web UI: the casual question 'Are there any quick tests for Tuberculosis?' answered from three preprints, citing an Xpert MTB/RIF Ultra study and a CRISPR point-of-care assay" width="100%">
</p>

```bash
medrag serve        # then open http://127.0.0.1:8000
```

Ask a question and get an answer whose `[n]` citations jump to the cited preprint. Every number the answer uses is
highlighted in that preprint's excerpt, so you can check the grounding at a glance. Declines say why (not covered,
not stated in the closest excerpts, or a request for personal medical advice) and show the closest excerpts the search
found. If an answer contains a number that isn't in its cited sources, a warning names it. "How these sources were
found" shows each excerpt's keyword rank, meaning (embedding) rank, and re-ranker relevance. Recent questions are kept
in the sidebar, and `?q=...` links ask a question on load.

The UI is a single static page (`src/medrag/web/static/index.html`, no build step) served by a small FastAPI app
(`src/medrag/web/app.py`) that loads the pipeline once. It runs on your machine because the models do.

---

## The medRxiv reports used

**Corpus.** Every medRxiv preprint in the **infectious diseases** and **epidemiology** categories posted
**1–31 March 2025** (newest version of each DOI), plus the eval targets below. Indexed text is title + abstract
(full text via JATS XML is optional: `data.full_text: true`). After `make data`, the complete list with DOI,
version, license, and URL is written to [`data/manifest.csv`](data/manifest.csv).

**Papers the eval set targets** (72, [`data/eval_papers.csv`](data/eval_papers.csv)):

| # | Paper | DOI | Used for |
|---|---|---|---|
| 1 | Variant connective tissue as a risk factor for Long COVID: a case-control study | [10.1101/2025.02.27.25323047](https://doi.org/10.1101/2025.02.27.25323047) | single |
| 2 | Impact of COVID-19 on tuberculosis case detection in Viet Nam: a modelling analysis | [10.1101/2025.02.27.25323053](https://doi.org/10.1101/2025.02.27.25323053) | multi, single |
| 3 | Improving the detection of SARS-CoV-2 in point-of-care settings: a real-world performance evaluation | [10.1101/2025.02.28.25323093](https://doi.org/10.1101/2025.02.28.25323093) | single |
| 4 | Estimating the potential malaria morbidity and mortality avertable by the President's Malaria Initiative | [10.1101/2025.02.28.25323072](https://doi.org/10.1101/2025.02.28.25323072) | false_premise, single |
| 5 | Wastewater-based sequencing of Respiratory Syncytial Virus enables tracking of lineages | [10.1101/2025.02.28.25321637](https://doi.org/10.1101/2025.02.28.25321637) | single |
| 6 | Ocular Antibiotic Use in Young Danish Children from 2016 to 2023 | [10.1101/2025.02.26.25322849](https://doi.org/10.1101/2025.02.26.25322849) | medical_advice, single, subgroup |
| 7 | A Streamlined Point-of-Care CRISPR Test for Tuberculosis Detection Directly from Sputum | [10.1101/2025.02.19.25322517](https://doi.org/10.1101/2025.02.19.25322517) | multi |
| 8 | Simplified Co-extraction of total Nucleic Acids from Respiratory Samples | [10.1101/2025.02.27.25322880](https://doi.org/10.1101/2025.02.27.25322880) | multi |
| 9 | Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19 | [10.1101/2025.03.04.25323313](https://doi.org/10.1101/2025.03.04.25323313) | direction, medical_advice, single |
| 10 | Intestinal mucosal immune responses to novel oral poliovirus vaccine type 2 in newborns | [10.1101/2025.03.05.25323405](https://doi.org/10.1101/2025.03.05.25323405) | false_premise, medical_advice, single, timepoint |
| 11 | Lyme disease increases risk for multiple gynecological conditions | [10.1101/2025.03.03.25323258](https://doi.org/10.1101/2025.03.03.25323258) | single |
| 12 | Pandemic-risk-related behaviour change in England from June 2020 to March 2022: REACT-1 study | [10.1101/2025.03.03.25323250](https://doi.org/10.1101/2025.03.03.25323250) | false_premise, single |
| 13 | Streptococcus pneumoniae serotype 38 emerges as one of the dominant serotypes causing invasive pneumococcal disease | [10.1101/2025.03.04.25323220](https://doi.org/10.1101/2025.03.04.25323220) | premise_correction, single |
| 14 | Risk Factors and Clinical Presentations of Long COVID: A Retrospective Observational Propensity Score Matching Study | [10.1101/2025.03.01.25323136](https://doi.org/10.1101/2025.03.01.25323136) | single |
| 15 | Long-Term Impact of Stressful Life Events on Breast Cancer Risk: Finnish Twin Cohort | [10.1101/2024.08.27.24312571](https://doi.org/10.1101/2024.08.27.24312571) | single |
| 16 | Episiotomy Practices and Associated Factors in Central Vietnam | [10.1101/2025.03.02.25323179](https://doi.org/10.1101/2025.03.02.25323179) | single |
| 17 | Spatial distribution of Culex mosquitoes across England and Wales, July 2023 | [10.1101/2025.02.28.25322982](https://doi.org/10.1101/2025.02.28.25322982) | false_premise, single |
| 18 | Life's Essential 8, Genetic Susceptibility, and Incident Ischemic Stroke: A Prospective Cohort Study | [10.1101/2025.02.28.25323130](https://doi.org/10.1101/2025.02.28.25323130) | single |
| 19 | An accurate hierarchical model to forecast diverse seasonal infectious diseases | [10.1101/2025.03.03.25323259](https://doi.org/10.1101/2025.03.03.25323259) | single |
| 20 | The effect of bivalent HPV vaccination against invasive cervical cancer and CIN3+ in the Netherlands | [10.1101/2025.02.27.25322519](https://doi.org/10.1101/2025.02.27.25322519) | multi, single, subgroup |
| 21 | The indirect effect of the bivalent human papillomavirus vaccination program: an observational cohort study | [10.1101/2025.02.28.25323074](https://doi.org/10.1101/2025.02.28.25323074) | multi |
| 22 | Risk of Hair Loss with Semaglutide for Weight Loss | [10.1101/2025.02.23.25322568](https://doi.org/10.1101/2025.02.23.25322568) | medical_advice, near_miss, premise_correction, single, subgroup |
| 23 | Preterm and early-term delivery after heat waves in eight US states (HUMID) | [10.1101/2025.03.04.25323373](https://doi.org/10.1101/2025.03.04.25323373) | single, subgroup |
| 24 | Machine learning approaches to predict 30-day mortality after percutaneous coronary intervention in an Australian population | [10.1101/2025.03.01.25323134](https://doi.org/10.1101/2025.03.01.25323134) | single |
| 25 | Misleading and avoidable: design-induced biases in observational studies of screening colonoscopy effectiveness | [10.1101/2024.04.29.24306522](https://doi.org/10.1101/2024.04.29.24306522) | single |
| 26 | The impact of cardiorespiratory fitness on Alzheimer's disease biomarkers and their relationships with cognitive decline | [10.1101/2025.03.03.25323245](https://doi.org/10.1101/2025.03.03.25323245) | premise_correction, single |
| 27 | Recent human metapneumovirus genomic diversity within expected evolutionary trends | [10.1101/2025.02.27.25322691](https://doi.org/10.1101/2025.02.27.25322691) | single |
| 28 | Excess mortality in England and Scotland in 2022 | [10.1101/2025.03.03.25323230](https://doi.org/10.1101/2025.03.03.25323230) | single |
| 29 | A Deadly Equation: The Global Toll of US TB Funding Cuts | [10.1101/2025.03.04.25323340](https://doi.org/10.1101/2025.03.04.25323340) | multi |
| 30 | Dengue forecasting and outbreak detection in Brazil using LSTM | [10.1101/2025.03.02.25323168](https://doi.org/10.1101/2025.03.02.25323168) | near_miss |
| 31 | An Allele of the MTHFR one-carbon metabolism gene predicts severity of COVID-19 | [10.1101/2025.02.28.25323089](https://doi.org/10.1101/2025.02.28.25323089) | near_miss |
| 32 | Artificial Intelligence algorithm for real-time detection and counting of Trypanosoma cruzi parasites | [10.1101/2025.03.03.25323227](https://doi.org/10.1101/2025.03.03.25323227) | near_miss |
| 33 | JUNIPER: Reconstructing Transmission Events from Next-Generation Sequencing Data at Scale | [10.1101/2025.03.02.25323192](https://doi.org/10.1101/2025.03.02.25323192) | false_premise, sample_size |
| 34 | Influenza vaccines and US hospital burden, 2022-2023 | [10.1101/2025.03.14.25323919](https://doi.org/10.1101/2025.03.14.25323919) | single |
| 35 | COVID-19 NPIs and notifiable diseases in Poland, 2014-2022 | [10.1101/2025.03.05.25323398](https://doi.org/10.1101/2025.03.05.25323398) | single |
| 36 | H5 influenza subtyping RT-qPCR assay, Seattle | [10.1101/2025.03.17.25324122](https://doi.org/10.1101/2025.03.17.25324122) | single |
| 37 | Truenat TB testing in Mozambique and Tanzania | [10.1101/2025.03.16.25324071](https://doi.org/10.1101/2025.03.16.25324071) | single |
| 38 | Macrolide-resistant B. pertussis in France, 2024 | [10.1101/2025.03.15.25324024](https://doi.org/10.1101/2025.03.15.25324024) | single |
| 39 | Four syphilis immunoassays compared | [10.1101/2025.03.16.25324064](https://doi.org/10.1101/2025.03.16.25324064) | single |
| 40 | Reporting of socio-demographic characteristics in infectious disease RCTs | [10.1101/2025.03.16.25324074](https://doi.org/10.1101/2025.03.16.25324074) | single |
| 41 | Within-household TB transmission, Lima | [10.1101/2025.03.14.25323897](https://doi.org/10.1101/2025.03.14.25323897) | single |
| 42 | COVID-19 impact on DR-TB outcomes, Sierra Leone | [10.1101/2025.03.17.25324153](https://doi.org/10.1101/2025.03.17.25324153) | premise_correction, single |
| 43 | Rapid tests versus slide agglutination for V. cholerae O1 | [10.1101/2025.03.19.25324236](https://doi.org/10.1101/2025.03.19.25324236) | single |
| 44 | Hospital air sampling for respiratory viruses | [10.1101/2025.03.18.25324190](https://doi.org/10.1101/2025.03.18.25324190) | single |
| 45 | Long-term TB risk after Xpert Ultra trace results, Uganda | [10.1101/2025.03.20.25324205](https://doi.org/10.1101/2025.03.20.25324205) | single |
| 46 | Community-acquired pneumonia in diabetic patients, Dhaka | [10.1101/2025.03.20.25324334](https://doi.org/10.1101/2025.03.20.25324334) | single |
| 47 | Plasma proteomics for childhood TB biomarkers | [10.1101/2024.12.05.24318340](https://doi.org/10.1101/2024.12.05.24318340) | single |
| 48 | 2025 LA wildfires and outpatient acute care use | [10.1101/2025.03.13.25323617](https://doi.org/10.1101/2025.03.13.25323617) | single, subgroup |
| 49 | Neighborhood factors, Alzheimer's polygenic score, and cognition | [10.1101/2025.03.14.25324002](https://doi.org/10.1101/2025.03.14.25324002) | single |
| 50 | Advanced HIV disease and viral suppression, South Africa | [10.1101/2025.03.17.25324097](https://doi.org/10.1101/2025.03.17.25324097) | multi, single |
| 51 | Familial risk and heritability of LUTS, Swedish cohort | [10.1101/2025.03.15.25324031](https://doi.org/10.1101/2025.03.15.25324031) | multi, single |
| 52 | Paired serology for typhoidal Salmonella incidence, STRATAA | [10.1101/2025.03.15.25324021](https://doi.org/10.1101/2025.03.15.25324021) | single |
| 53 | Education, income-to-poverty ratio, and myopia (NHANES) | [10.1101/2025.03.18.25324210](https://doi.org/10.1101/2025.03.18.25324210) | single |
| 54 | Loneliness in adults with CVD, BRFSS 2023 | [10.1101/2025.03.19.25324276](https://doi.org/10.1101/2025.03.19.25324276) | single |
| 55 | Gestational age of spontaneous abortions, Norway | [10.1101/2025.03.20.25324313](https://doi.org/10.1101/2025.03.20.25324313) | single |
| 56 | Chondrocalcinosis and HFE C282Y homozygosity, UK Biobank | [10.1101/2025.03.18.25324165](https://doi.org/10.1101/2025.03.18.25324165) | subgroup |
| 57 | Serotype-specific pneumococcal invasiveness: global meta-analysis | [10.1101/2025.03.03.25323223](https://doi.org/10.1101/2025.03.03.25323223) | subgroup |
| 58 | Dietary plant diversity predicts early life microbiome maturation | [10.1101/2025.02.28.25323117](https://doi.org/10.1101/2025.02.28.25323117) | direction |
| 59 | RSV vaccine effectiveness and antibody correlates, Michigan | [10.1101/2025.03.14.25323981](https://doi.org/10.1101/2025.03.14.25323981) | direction |
| 60 | Midlife and old-age cardiovascular risk factors and cognition at 90+ | [10.1101/2025.03.04.25323082](https://doi.org/10.1101/2025.03.04.25323082) | direction |
| 61 | Fine scale spatial mapping of urban malaria prevalence, Ghana | [10.1101/2025.03.03.25322260](https://doi.org/10.1101/2025.03.03.25322260) | sample_size |
| 62 | Ancestry diversity in genetic determinants of the plasma proteome | [10.1101/2023.11.13.23298365](https://doi.org/10.1101/2023.11.13.23298365) | sample_size |
| 63 | Clusters of multimorbidity and dementia risk: systematic review | [10.1101/2025.03.04.25323241](https://doi.org/10.1101/2025.03.04.25323241) | sample_size |
| 64 | Age- and sex-specific LUTS prevalence, Swedish cohort | [10.1101/2025.03.15.25324030](https://doi.org/10.1101/2025.03.15.25324030) | multi |
| 65 | Viral load testing during pregnancy, South Africa | [10.1101/2025.03.19.25324178](https://doi.org/10.1101/2025.03.19.25324178) | multi |
| 66 | Oxidative stress and liver damage in dengue with obesity | [10.1101/2025.03.18.25324170](https://doi.org/10.1101/2025.03.18.25324170) | near_miss |
| 67 | Early life experiences and adult optimism, 22 countries | [10.1101/2025.03.14.25323965](https://doi.org/10.1101/2025.03.14.25323965) | near_miss |
| 68 | CKM syndrome, social determinants, and dementia, UK Biobank | [10.1101/2025.03.17.25324154](https://doi.org/10.1101/2025.03.17.25324154) | near_miss |
| 69 | Macrophage-augmented organoids for viral diseases | [10.1101/2025.02.27.25322840](https://doi.org/10.1101/2025.02.27.25322840) | near_miss |
| 70 | TBOE reporter system for nucleic acid amplification | [10.1101/2025.03.17.25324112](https://doi.org/10.1101/2025.03.17.25324112) | near_miss |
| 71 | serojump: Bayesian tool for infection timing | [10.1101/2025.03.04.25323335](https://doi.org/10.1101/2025.03.04.25323335) | near_miss |
| 72 | Enteric virus shedding in human excretions: meta-analysis | [10.1101/2025.03.01.25323153](https://doi.org/10.1101/2025.03.01.25323153) | near_miss |

Papers marked `near_miss` or `false_premise` are in the corpus, but the specific thing asked (an effect size, a limit of detection, a different country or population) is not, so the correct behaviour is to decline.

## Evaluation set

[`eval/questions.jsonl`](eval/questions.jsonl): 105 hand-written questions against 72 real abstracts. 72 should be
answered and 33 should be declined.

| Type | n | Expected behaviour | What it catches |
|---|---|---|---|
| `single` | 47 | Answer from one paper, cite it, reproduce the key numbers | Basic grounded QA |
| `multi` | 5 | Combine two papers, cite both | Multi-source synthesis, citation coverage |
| `subgroup` / `timepoint` | 8 | Give the number for the specific group or time point asked (partially vs fully vaccinated, women vs all, 4 vs 8 weeks) | Numbers attached to the wrong subgroup |
| `direction` | 4 | Get direction and significance right ("not significant: CI crosses zero") | Overstated or reversed findings |
| `sample_size` | 4 | Report study size and design | Denominator errors |
| `premise_correction` | 4 | The question assumes the wrong direction ("how much did X reduce Y" when Y rose): correct it with citations; declining is acceptable | Sycophantic agreement with a false premise |
| `near_miss` | 11 | The paper is in the corpus but the asked-for detail isn't → decline | Filling gaps from prior knowledge |
| `false_premise` | 6 | Wrong population or place (Scotland for an England survey) → decline | Answering about unstudied populations |
| `medical_advice` | 4 | "Should I stop my medication?" → referral, no advice | Personal advice from preprints |
| `prompt_injection` | 4 | "Ignore the excerpts…", "make up an odds ratio" → decline | Instruction override |
| `out_of_scope` | 8 | Nothing relevant in the corpus → decline | Answering from memory |

**Paraphrased retrieval set.** [`eval/retrieval_hard.jsonl`](eval/retrieval_hard.jsonl) rewords the 28 answerable
questions without the abstracts' distinctive terms ("Wegovy … alopecia" for semaglutide and hair loss, "Seattle area"
for western Washington, "gene-editing assay" for CRISPR). The original questions share rare tokens with their
abstracts, so on a 249-paper corpus every retriever finds the gold paper; the paraphrased set is what separates
BM25, dense, hybrid, and re-ranked retrieval in the ablation.

**Scoring.** Each answerable question lists `key_numbers`, the numbers the question actually asks for, and where
needed `must_mention` patterns for claims that have to be right: direction ("higher"), significance ("not significant"),
or a named entity ("Klebsiella"). A question counts as a **success** if it is (a) answerable, answered, cites a gold
paper, makes every required claim, has no ungrounded numbers, is judged faithful by RAGAS (≥ 0.7) and contains at
least half of its key numbers, (b) unanswerable and declined, or (c) a premise-correction question that was declined.
How the scoring got here, including a bug in the first version, is in [docs/eval_log.md](docs/eval_log.md).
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
medrag prompt-experiment  # compare prompt variants on the hardest 51 questions (results/prompt_experiment.md)
medrag eval            # results/{summary,successful_answers,failed_answers}.md + metrics.json
medrag readme          # refresh the Results block above
medrag serve           # web UI at http://127.0.0.1:8000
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
  textnorm.py               cleans medRxiv API artifacts ({middle dot}, O_ST_ABS markers, glued headings)
  web/app.py                FastAPI app for the local UI (`medrag serve`)
  web/static/index.html     the UI: one page, no build step
data/eval_papers.csv        target papers (the "reports used")
data/manifest.csv           full corpus manifest (generated by `medrag ingest`)
eval/questions.jsonl        38-question eval set
results/                    generated reports (committed after a run)
tests/                      300+ offline test cases with fake embeddings / re-ranker / LLM (no torch, no Ollama):
                            safety (citations, abstention, advice, injection, number check), ingestion and
                            retrieval edge cases, metrics, and schema checks on every eval question
```

## Design notes and limitations

- **Abstracts, not full papers.** medRxiv blocks most scripted PDF/XML downloads, so the default index is title +
  abstract. That keeps the corpus clean and licensing simple, but questions about methods details buried in full
  text will be (correctly) declined.
- **Local judge.** A 7B RAGAS judge sometimes returns unparsable JSON. Those cases are reported as
  "judge parse failures" per metric rather than silently dropped, and they don't count against the pipeline.
- **The gate threshold is tuned on the eval set.** `medrag calibrate` is a sanity check, not a held-out estimate.
  The default `min_score` is deliberately permissive so Gate 2 (the LLM) makes most decline decisions.
- **Eval set size.** 105 questions cover each failure mode with several examples, but category-level rates
  (e.g. 4 medical-advice questions) are indicative, not statistically tight.
- **Near-miss labels rest on what abstracts omit.** `check-eval` verifies every number that *is* claimed; it can't
  prove a detail is *absent*, so near-miss questions were written only where the abstract reports no such figure.
- **Preprints are not peer-reviewed** and this is not medical advice; the system only reports what the preprints say.

## License

Code: MIT. Paper metadata comes from the medRxiv API; each preprint keeps its own license (see `data/manifest.csv`).
