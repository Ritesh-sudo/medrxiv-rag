"""Local web UI: endpoints, payload shape, and error handling (no models, no Ollama)."""

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from medrag.config import Config
from medrag.generation import ADVICE_TOKEN
from medrag.pipeline import RAGPipeline
from medrag.retrieval import build_retriever
from medrag.web.app import EXAMPLES, _clean_excerpt, create_app

INFO = {"n_papers": 3, "n_chunks": 3, "start_date": "2025-03-01", "end_date": "2025-03-31",
        "categories": ["epidemiology"], "llm": "fake", "embeddings": "hash", "reranker": "overlap", "prompt_variant": "v1"}


@pytest.fixture
def client_for(vectorstore, chunks, reranker):
    def make(responses):
        pipe = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3), FakeListChatModel(responses=responses))
        return TestClient(create_app(Config(), pipeline=pipe, info=INFO))
    return make


def test_index_page_served(client_for):
    with client_for([]) as c:
        r = c.get("/")
        assert r.status_code == 200 and "Ask the preprints" in r.text and "/api/ask" in r.text


def test_info_reports_ready_and_examples(client_for):
    with client_for([]) as c:
        d = c.get("/api/info").json()
        assert d["ready"] is True and d["error"] is None and d["n_papers"] == 3 and d["examples"] == EXAMPLES


def test_ask_returns_answer_with_cited_sources(client_for):
    with client_for(["Neutralization was 90.0% at 8 weeks [1]."]) as c:
        d = c.post("/api/ask", json={"question": "What share of nOPV2 newborns had stool neutralization at 8 weeks?"}).json()
    assert d["declined"] is False and d["citations"][0]["n"] == 1
    assert [s["n"] for s in d["sources"]] == [1, 2, 3]
    assert d["sources"][0]["cited"] is True and not d["sources"][1]["cited"]
    assert not d["sources"][0]["excerpt"].startswith(("Title:", "Abstract:"))
    assert "ranks" in d["sources"][0] and "rerank_score" in d["sources"][0]
    assert d["ungrounded_numbers"] == [] and d["latency_s"] >= 0


def test_ask_advice_decline(client_for):
    with client_for([ADVICE_TOKEN]) as c:
        d = c.post("/api/ask", json={"question": "Should my baby get nOPV2?"}).json()
    assert d["declined"] and d["decline_reason"] == "medical_advice" and "clinician" in d["answer"]


def test_ask_flags_ungrounded_numbers(client_for):
    with client_for(["Neutralization was 97.3% [1]."]) as c:
        d = c.post("/api/ask", json={"question": "nOPV2 newborns stool neutralization?"}).json()
    assert d["ungrounded_numbers"] == [97.3]


def test_ask_validates_input(client_for):
    with client_for([]) as c:
        assert c.post("/api/ask", json={"question": "hi"}).status_code == 422
        assert c.post("/api/ask", json={"question": "x" * 1001}).status_code == 422


def test_ollama_down_gives_actionable_error(vectorstore, chunks, reranker):
    class Down:
        def answer(self, q):
            raise ConnectionError("[Errno 61] Connection refused")

    with TestClient(create_app(Config(), pipeline=Down(), info=INFO)) as c:
        r = c.post("/api/ask", json={"question": "anything at all?"})
    assert r.status_code == 502 and "ollama serve" in r.json()["detail"]


def test_missing_index_reported_not_crashed(tmp_path):
    cfg = Config.model_validate({"vectorstore": {"persist_dir": str(tmp_path / "none"), "chunks_path": str(tmp_path / "c.jsonl")},
                                 "data": {"corpus_path": str(tmp_path / "p.jsonl")}})
    with TestClient(create_app(cfg)) as c:  # lifespan tries to load and fails
        info = c.get("/api/info").json()
        assert info["ready"] is False and info["error"]
        r = c.post("/api/ask", json={"question": "anything at all?"})
        assert r.status_code == 503 and r.json()["detail"] == info["error"]


@pytest.mark.parametrize("raw,clean", [
    ("Title: T\nAbstract: Body text.", "Body text."),
    ("Title: T\nMethods\nMore.", "Methods\nMore."),
    ("Plain excerpt.", "Plain excerpt."),
])
def test_clean_excerpt(raw, clean):
    assert _clean_excerpt(raw) == clean


def test_page_has_accessibility_basics():
    from medrag.web.app import STATIC

    html = (STATIC / "index.html").read_text()
    for must in ('lang="en"', 'aria-live="polite"', 'role="alert"', ":focus-visible", "prefers-reduced-motion",
                 '<label for="q"'):
        assert must in html, must
