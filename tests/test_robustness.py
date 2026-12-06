"""Edge cases across ingestion, chunking, retrieval, config, metrics, and reporting."""

import json

import pytest
from langchain_core.documents import Document

from medrag import ingest as ingest_mod
from medrag.chunking import chunk_papers
from medrag.config import Config, load_config
from medrag.ingest import MedRxivClient, Paper, dedupe_latest, parse_record
from medrag.metrics import aggregate, classify, extract_numbers, numeric_recall, percentile
from medrag.reporting import summary_markdown, update_readme
from medrag.retrieval import BM25Retriever, HybridRetriever, RerankingRetriever, reciprocal_rank_fusion
from medrag.textnorm import normalize_text


# ---------------------------------------------------------------- ingestion

class _Resp:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self._payload, self.text, self.url = status, payload, text, "u"

    def json(self):
        return self._payload


class _Session:
    def __init__(self, responses):
        self.responses, self.calls, self.headers = list(responses), [], {}

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def _page(n, total, start=0):
    coll = [{"doi": f"10.1101/x.{start + i}", "title": "t", "abstract": "a", "version": "1"} for i in range(n)]
    return _Resp(200, {"messages": [{"status": "ok", "count": n, "total": total}], "collection": coll})


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(ingest_mod.time, "sleep", lambda s: None)


def test_pagination_follows_cursor_until_total(no_sleep):
    c = MedRxivClient(delay_s=0)
    c.session = _Session([_page(100, 230), _page(100, 230, 100), _page(30, 230, 200)])
    recs = c.fetch_interval("2025-03-01", "2025-03-31", "epidemiology")
    assert len(recs) == 230
    assert [u.rsplit("/", 2)[-2] for u, _ in c.session.calls] == ["0", "100", "200"]
    assert c.session.calls[0][1] == {"category": "epidemiology"}


def test_pagination_stops_on_empty_or_error_status(no_sleep):
    c = MedRxivClient(delay_s=0)
    c.session = _Session([_Resp(200, {"messages": [{"status": "no posts found"}], "collection": []})])
    assert c.fetch_interval("2025-03-01", "2025-03-02") == []


def test_retries_then_succeeds(no_sleep):
    import requests

    c = MedRxivClient(delay_s=0, retries=3)
    c.session = _Session([requests.ConnectionError("x"), _Resp(503), _page(1, 1)])
    assert len(c.fetch_interval("a", "b")) == 1


def test_retries_exhausted_raises(no_sleep):
    c = MedRxivClient(delay_s=0, retries=2)
    c.session = _Session([_Resp(500), _Resp(500)])
    with pytest.raises(RuntimeError, match="failed after 2 attempts"):
        c.fetch_interval("a", "b")


def test_full_text_failure_returns_empty():
    c = MedRxivClient()
    c.session = _Session([_Resp(403, text="<html>blocked"), _Resp(200, text="not xml"), RuntimeError("boom")])
    assert c.fetch_full_text("u1") == "" and c.fetch_full_text("u2") == "" and c.fetch_full_text("u3") == ""
    assert c.fetch_full_text("") == ""


def test_parse_record_bad_version_and_missing_fields():
    p = parse_record({"doi": "d", "title": "t", "abstract": "a", "version": "v2?"})
    assert p.version == 1 and p.authors == "" and p.published == ""


def test_dedupe_is_order_independent():
    a = parse_record({"doi": "d", "title": "t", "abstract": "a", "version": "2", "date": "2025-03-02"})
    b = parse_record({"doi": "d", "title": "t", "abstract": "a", "version": "1", "date": "2025-03-01"})
    assert dedupe_latest([a, b])[0].version == dedupe_latest([b, a])[0].version == 2


@pytest.mark.parametrize(
    "raw,clean",
    [
        ("HR 0{middle dot}42 (0{middle dot}20-0{middle dot}88)", "HR 0.42 (0.20-0.88)"),
        ("p &lt; 0.05 and &ge;16", "p < 0.05 and ≥16"),
        ("IFN-{gamma} and TNF-{alpha}", "IFN-gamma and TNF-alpha"),
        ("{beta}-lactam", "beta-lactam"),
        ("  spaced\n\ttext  ", "spaced text"),
        (None, ""),
    ],
)
def test_normalize_text(raw, clean):
    assert normalize_text(raw) == clean


# ---------------------------------------------------------------- chunking

def test_long_paper_splits_with_overlap_and_titles():
    long = " ".join(f"Sentence {i} reports a result of {i}.{i} percent." for i in range(200))
    p = Paper(doi="d", version=1, title="Long study", authors="", date="", category="", license="", abstract=long)
    chunks = chunk_papers([p], 1600, 200)
    assert len(chunks) > 3
    assert all(c.page_content.startswith("Title: Long study\n") for c in chunks)
    assert [c.metadata["chunk_index"] for c in chunks] == list(range(len(chunks)))
    # overlap: the start of each chunk's body appears near the end of the previous chunk
    body = lambda c: c.page_content.split("\n", 1)[1]
    assert body(chunks[1])[:40] in body(chunks[0])


def test_full_text_is_appended_after_abstract():
    p = Paper(doi="d", version=1, title="T", authors="", date="", category="", license="",
              abstract="Short abstract.", full_text="Methods\nWe did things.")
    text = "\n".join(c.page_content for c in chunk_papers([p], 1600, 200))
    assert text.index("Short abstract.") < text.index("We did things.")


# ---------------------------------------------------------------- retrieval

def test_bm25_stopword_only_query_returns_nothing(chunks):
    assert BM25Retriever(docs=chunks, k=5).invoke("what is the of and") == []


def _doc(cid):
    return Document(page_content=cid, metadata={"chunk_id": cid})


def test_rrf_weights_change_order():
    dense, bm25 = [_doc("a"), _doc("b")], [_doc("b"), _doc("a")]
    assert reciprocal_rank_fusion([dense, bm25], weights=[1.0, 0.0])[0].metadata["chunk_id"] == "a"
    assert reciprocal_rank_fusion([dense, bm25], weights=[0.0, 1.0])[0].metadata["chunk_id"] == "b"


def test_rrf_handles_empty_lists_and_top_n():
    assert reciprocal_rank_fusion([[], []]) == []
    assert len(reciprocal_rank_fusion([[_doc("a"), _doc("b"), _doc("c")]], top_n=2)) == 2


def test_hybrid_survives_empty_sparse_results(vectorstore, chunks):
    from medrag.retrieval import DenseRetriever

    h = HybridRetriever(dense=DenseRetriever(vectorstore=vectorstore, k=3), sparse=BM25Retriever(docs=chunks, k=3))
    docs = h.invoke("the of and")  # BM25 finds nothing, dense still returns candidates
    assert docs and all(d.metadata["ranks"].keys() == {"dense"} for d in docs)


def test_reranker_with_no_candidates(chunks, reranker):
    r = RerankingRetriever(base=BM25Retriever(docs=chunks, k=5), reranker=reranker, top_n=3)
    assert r.invoke("the of") == []


# ---------------------------------------------------------------- config

def test_missing_config_file_gives_defaults(tmp_path):
    cfg = load_config(tmp_path / "nope.yaml")
    assert cfg.chunking.chunk_size == 1600 and cfg.reranker.top_n == 5


def test_yaml_overrides_are_typed(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("reranker:\n  min_score: 0.3\nllm:\n  model: llama3.1:8b\n")
    cfg = load_config(p)
    assert cfg.reranker.min_score == 0.3 and cfg.llm.model == "llama3.1:8b" and cfg.judge.model == "qwen2.5:7b"


def test_shipped_config_loads():
    from pathlib import Path

    cfg = load_config(Path(__file__).resolve().parents[1] / "config.yaml")
    assert cfg.eval.retrieval_hard_path and cfg.abstention.advice_message


# ---------------------------------------------------------------- metrics

def _rec(**kw):
    base = dict(answerable=True, declined=False, gold_dois=["g"], cited_dois=["g"], reference="x 5", answer="y 5",
                ragas={}, decline_reason=None, type="single", latency_s=1.0, invalid_citations=[], ungrounded_numbers=[])
    base.update(kw)
    return base


def test_classify_new_outcomes():
    assert classify(_rec(declined=True, accept_decline=True))["outcome"] == "acceptable_decline"
    assert classify(_rec(declined=True, accept_decline=True))["success"] is True
    assert classify(_rec(ungrounded_numbers=[7.0]))["outcome"] == "ungrounded_number"
    out = classify(_rec(cited_dois=["x"], ungrounded_numbers=[7.0]))
    assert out["outcome"] == "wrong_citation" and out["problems"] == ["wrong_citation", "ungrounded_number"]


def test_acceptable_declines_dont_hurt_decline_precision():
    recs = [_rec(declined=True, accept_decline=True, decline_reason="llm_abstained"),
            _rec(answerable=False, declined=True, decline_reason="llm_abstained", gold_dois=[])]
    for r in recs:
        r.update(classify(r))
    a = aggregate(recs)["abstention"]
    assert a["false_declines"] == 0 and a["acceptable_declines"] == 1 and a["decline_precision"] == 1.0


def test_aggregate_counts_ungrounded_numbers():
    recs = [_rec(ungrounded_numbers=[3.0]), _rec(answerable=False, gold_dois=[], ungrounded_numbers=[9.0]), _rec()]
    for r in recs:
        r.update(classify(r))
    c = aggregate(recs)["citations"]
    assert c["answers_with_ungrounded_numbers"] == 2 and c["missed_declines_with_ungrounded_numbers"] == 1


@pytest.mark.parametrize(
    "text,nums",
    [
        ("12,807,473 tests", {12807473.0}),
        ("OR 0.58 (95% CI 0.42 to 0.82)", {0.58, 0.42, 0.82}),
        ("1.8% and 95.51%", {1.8, 95.51}),
        ("HR 14.6 (3.3-63.8)", {14.6, 3.3, 63.8}),
        ("lineage A.D.1 and B.D.E.1", set()),
        ("ages 5–9 to 30+", {5.0, 9.0, 30.0}),
    ],
)
def test_extract_numbers_cases(text, nums):
    assert extract_numbers(text) == nums


def test_numeric_recall_full_and_none():
    assert numeric_recall("OR 2.12 (1.43–3.16)", "OR 2.12, CI 1.43 to 3.16") == 1.0
    assert numeric_recall("OR 2.12", "no numbers here") == 0.0


def test_percentile_edge_cases():
    assert percentile([], 0.5) is None and percentile([3.0], 0.95) == 3.0
    assert percentile([1, 2, 3, 4], 0.5) == 2


# ---------------------------------------------------------------- reporting

def test_summary_markdown_tolerates_missing_values():
    recs = [_rec(answerable=False, declined=True, decline_reason="medical_advice", gold_dois=[])]
    for r in recs:
        r.update(classify(r))
    m = aggregate(recs)
    md = summary_markdown(m)
    assert "1/1" in md and "medical_advice" in md and "n/a" in md


def test_update_readme_without_results(tmp_path):
    cfg = Config.model_validate({"eval": {"results_dir": str(tmp_path / "none")}})
    (tmp_path / "README.md").write_text("x")
    assert update_readme(cfg, tmp_path / "README.md") is False


def test_answers_jsonl_is_valid_json_lines(tmp_path, papers, vectorstore, chunks, reranker):
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    from medrag.evaluation import run_eval
    from medrag.ingest import save_corpus
    from medrag.pipeline import RAGPipeline
    from medrag.retrieval import build_retriever

    save_corpus(papers, tmp_path / "p.jsonl")
    q = {"id": "q1", "question": "polio newborns stool 8 weeks", "reference": "90.0%", "answerable": True,
         "gold_dois": [papers[0].doi], "type": "single"}
    (tmp_path / "q.jsonl").write_text(json.dumps(q))
    cfg = Config.model_validate({"data": {"corpus_path": str(tmp_path / "p.jsonl")},
                                 "eval": {"questions_path": str(tmp_path / "q.jsonl"), "results_dir": str(tmp_path / "r")}})
    pipe = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=2), FakeListChatModel(responses=["97% [1]."]))
    m = run_eval(cfg, pipeline=pipe, skip_ragas=True)
    rows = [json.loads(line) for line in (tmp_path / "r" / "answers.jsonl").read_text().splitlines()]
    assert rows[0]["ungrounded_numbers"] == [97.0] and rows[0]["outcome"] == "ungrounded_number"
    assert m["outcomes"] == {"ungrounded_number": 1}
    assert "Ungrounded numbers" in (tmp_path / "r" / "failed_answers.md").read_text()


def test_no_chunk_is_label_only():
    long = "Results were reported. " * 120
    p = Paper(doi="d", version=1, title="T", authors="", date="", category="", license="", abstract=long)
    for c in chunk_papers([p], 1600, 200):
        assert len(c.page_content.split("\n", 1)[1]) > 100


def test_key_numbers_and_must_mention_scoring():
    base = _rec(reference="Rate was 90.0% at 8 weeks among 215 newborns.", answer="It was 90.0% at 8 weeks [1].")
    assert classify({**base, "key_numbers": [90.0]})["numeric_recall"] == 1.0
    assert classify({**base, "key_numbers": [51.8]})["outcome"] == "missing_key_facts"
    assert classify({**base, "key_numbers": []})["numeric_recall"] is None
    r = classify({**base, "key_numbers": [90.0], "must_mention": [r"not (?:statistically )?significant"]})
    assert r["outcome"] == "missing_key_claim" and r["missing_claims"]
    ok = classify({**base, "answer": "No, it was not statistically significant, 90.0% [1].",
                   "key_numbers": [90.0], "must_mention": [r"not (?:statistically )?significant"]})
    assert ok["outcome"] == "correct_answer"


def test_terse_correct_answer_passes_with_key_numbers():
    # real failure q43: answer "14 [1][2]" was scored 0.0 against a padded reference
    r = _rec(reference="14 cases were identified, compared against 1,571 susceptible isolates.", answer="14 [1][2]",
             key_numbers=[14])
    assert classify(r)["outcome"] == "correct_answer"


@pytest.mark.parametrize(
    "raw,clean",
    [
        # real medRxiv API text (Culex survey abstract)
        ("Abstract and keywordsO_ST_ABSBackgroundC_ST_ABSWith medically important arboviruses. MethodsMosquitoes were "
         "sampled. ResultsA total of 2,157 adult mosquitoes.",
         "Background: With medically important arboviruses. Methods: Mosquitoes were sampled. Results: A total of 2,157 adult mosquitoes."),
        ("O_LIfirst itemC_LIO_LIsecond itemC_LI", "first item second item"),
        ("2 doses [&ge;]150 days apart; p [&lt;] 0.05", "2 doses ≥150 days apart; p < 0.05"),
        ("We used Design-based Methods in the Results section.", "We used Design-based Methods in the Results section."),
        ("RSV-B dominated; MethodsBased on sewage.", "RSV-B dominated; Methods: Based on sewage."),
    ],
)
def test_normalize_structured_abstract_markers(raw, clean):
    assert normalize_text(raw) == clean
