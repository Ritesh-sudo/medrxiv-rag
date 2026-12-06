PY ?= python
MEDRAG = $(PY) -m medrag
LLM ?= qwen2.5:7b

.PHONY: setup models data index ask retrieval-eval calibrate eval eval-quick serve readme all test clean

setup:            ## install the package + dev deps (run inside your venv)
	$(PY) -m pip install -e ".[dev]"

models:           ## pull the local LLM used for answers + RAGAS judge
	ollama pull $(LLM)

data:             ## download medRxiv corpus, then sanity-check the eval set against it
	$(MEDRAG) ingest
	$(MEDRAG) check-eval

index:            ## chunk + embed into Chroma, write BM25 chunk store
	$(MEDRAG) index

ask:              ## make ask Q="your question"
	$(MEDRAG) ask "$(Q)"

retrieval-eval:   ## BM25 vs dense vs hybrid vs +rerank (no LLM, ~1-2 min)
	$(MEDRAG) retrieval-eval

calibrate:        ## sweep the abstention-gate threshold
	$(MEDRAG) calibrate

eval:             ## full end-to-end eval with RAGAS (slow on CPU)
	$(MEDRAG) eval

eval-quick:       ## end-to-end eval without the RAGAS judge
	$(MEDRAG) eval --skip-ragas

serve:            ## local web UI at http://127.0.0.1:8000
	$(MEDRAG) serve

readme:           ## write latest results into README.md
	$(MEDRAG) readme

all: data index retrieval-eval calibrate eval readme

test:
	$(PY) -m pytest -q

clean:
	rm -rf storage .pytest_cache
