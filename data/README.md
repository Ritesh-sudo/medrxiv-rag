# data/

| File | Committed | Description |
|---|---|---|
| `eval_papers.csv` | yes | The 72 medRxiv preprints the eval set targets (always fetched, regardless of the date window) |
| `manifest.csv` | yes, after `medrag ingest` | Every paper in the corpus: DOI, version, posting date, category, license, title, URL |
| `corpus/papers.jsonl` | no (rebuildable) | Titles, authors, abstracts (and optional full text) used for indexing |

Corpus definition (see `config.yaml`): medRxiv `infectious_diseases` + `epidemiology`, posted 2025-03-01 to
2025-03-31, latest version per DOI, plus `eval_papers.csv`. Source: the public bioRxiv/medRxiv API at
https://api.biorxiv.org/.
