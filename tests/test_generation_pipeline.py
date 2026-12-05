import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from medrag.generation import find_citation_numbers, format_context, is_abstention, resolve_citations, strip_citations
from medrag.pipeline import RAGPipeline
from medrag.retrieval import build_retriever


@pytest.mark.parametrize(
    "text,expected",
    [
        ("A [1]. B [2][3].", [1, 2, 3]),
        ("A [2, 4]; B [4].", [2, 4]),
        ("A [Source 1]. B [source 2, source 3]", [1, 2, 3]),
        ("No cites here (2021).", []),
    ],
)
def test_find_citation_numbers(text, expected):
    assert find_citation_numbers(text) == expected


def test_strip_citations():
    assert strip_citations("Rate was 90.0% [1]. Done [2][3].") == "Rate was 90.0%. Done."


@pytest.mark.parametrize(
    "text,abstain",
    [
        ("INSUFFICIENT_EVIDENCE", True),
        ("The excerpts do not report the sample size. They describe an LSTM [1].", True),
        ("This cannot be answered from the provided context.", True),
        ("Stool neutralization was 90.0% at 8 weeks [1].", False),
        ("Positivity was 51.8% [1]. The excerpts do not mention adults.", False),  # partial note after an answer
    ],
)
def test_is_abstention(text, abstain):
    assert is_abstention(text) is abstain


def test_resolve_citations_flags_out_of_range():
    docs = [Document(page_content="x", metadata={"doi": "d1", "title": "t1", "url": "u", "date": "", "chunk_id": "c"})]
    valid, invalid = resolve_citations("A [1]. B [3].", docs)
    assert [c.doi for c in valid] == ["d1"] and invalid == [3]


def test_format_context_numbers_and_dedupes_title():
    d = Document(page_content="Title: T\nbody", metadata={"title": "T", "doi": "x", "date": "2025"})
    ctx = format_context([d])
    assert ctx.startswith("[1] T (medRxiv 2025, doi:x)\nbody")


def _pipeline(vectorstore, chunks, reranker, responses, min_score=None):
    retriever = build_retriever(vectorstore, chunks, reranker, top_n=3)
    return RAGPipeline(retriever, FakeListChatModel(responses=responses), min_score=min_score)


def test_answer_with_valid_citation(vectorstore, chunks, reranker):
    p = _pipeline(vectorstore, chunks, reranker, ["Stool neutralization reached 90.0% at 8 weeks [1]."])
    r = p.answer("What share of nOPV2 newborns had stool neutralization at 8 weeks?")
    assert not r.declined
    assert r.cited_dois == ["10.1101/2025.03.05.25323405"]
    assert r.answer_plain == "Stool neutralization reached 90.0% at 8 weeks."
    assert "Sources:" in r.render() and len(r.contexts) == 3


def test_llm_abstention_declines(vectorstore, chunks, reranker):
    r = _pipeline(vectorstore, chunks, reranker, ["INSUFFICIENT_EVIDENCE"]).answer("What is the capital of Australia?")
    assert r.declined and r.decline_reason == "llm_abstained" and r.citations == []


def test_uncited_answer_declines(vectorstore, chunks, reranker):
    r = _pipeline(vectorstore, chunks, reranker, ["Canberra is the capital."]).answer("capital of Australia")
    assert r.declined and r.decline_reason == "no_valid_citations"
    assert r.raw_output == "Canberra is the capital."


def test_out_of_range_citation_declines(vectorstore, chunks, reranker):
    r = _pipeline(vectorstore, chunks, reranker, ["Something [9]."]).answer("mosquitoes")
    assert r.declined and r.invalid_citations == [9]


def test_low_score_gate_skips_llm(vectorstore, chunks, reranker):
    # No scripted responses: calling the LLM would raise, so this proves the gate fired first.
    p = _pipeline(vectorstore, chunks, reranker, [], min_score=0.5)
    r = p.answer("What is the recommended amoxicillin dose for otitis media?")
    assert r.declined and r.decline_reason == "low_retrieval_score"
    assert r.top_score < 0.5 and r.contexts
