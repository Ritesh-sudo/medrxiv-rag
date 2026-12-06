"""Safety behaviour of generation + pipeline: citations, abstention, advice requests,
instruction overrides, and numbers that don't come from the cited sources."""

import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.retrievers import BaseRetriever

from medrag.config import AbstentionConfig
from medrag.generation import (
    ABSTAIN_TOKEN,
    ADVICE_TOKEN,
    PROMPT,
    detect_abstention,
    find_citation_numbers,
    strip_citations,
    ungrounded_numbers,
)
from medrag.pipeline import RAGPipeline
from medrag.retrieval import build_retriever

NOPV2 = "10.1101/2025.03.05.25323405"


# ---------------------------------------------------------------- citation parsing

@pytest.mark.parametrize(
    "text,expected",
    [
        ("Both studies agree [1-3].", [1, 2, 3]),
        ("Both studies agree [1–2][4].", [1, 2, 4]),
        ("Mixed [1, 3-4].", [1, 3, 4]),
        ("Prevented 67,931 [95% CI: 34,182, 95,842] admissions [1].", [1]),
        ("Counts were [34,182, 95,842] in total.", []),
        ("Published in [2023] and cited [2].", [2]),
        ("OR 1.06 [1.02-1.10] per year [1].", [1]),
    ],
)
def test_citation_parsing_edge_cases(text, expected):
    assert find_citation_numbers(text) == expected


def test_strip_citations_keeps_bracketed_statistics():
    text = "Prevented 67,931 [95% CI: 34,182, 95,842] admissions [1]."
    assert strip_citations(text) == "Prevented 67,931 [95% CI: 34,182, 95,842] admissions."


# ---------------------------------------------------------------- abstention detection

@pytest.mark.parametrize(
    "text,reason",
    [
        (ABSTAIN_TOKEN, "llm_abstained"),
        (f"{ABSTAIN_TOKEN}.", "llm_abstained"),
        (ADVICE_TOKEN, "medical_advice"),
        ("I can't give personal medical advice. Please see a clinician.", "medical_advice"),
        ("The excerpts do not report a sample size.", "llm_abstained"),
        ("No information is provided about adults.", "llm_abstained"),
        # cited negative findings are answers, not declines
        ("There was no evidence for an association with mortality [1].", None),
        ("No, dietary diversity did not correlate with microbial diversity [2].", None),
        ("The vaccine effect was not statistically significant (95% CI -79.1% to 86.5%) [1].", None),
        # a caveat after an answer does not turn it into a decline
        ("Positivity was 51.8% at 4 weeks [1]. The excerpts do not mention adults.", None),
    ],
)
def test_detect_abstention(text, reason):
    assert detect_abstention(text) == reason


def test_prompt_states_the_safety_rules():
    system = PROMPT.messages[0].prompt.template
    for must in (ABSTAIN_TOKEN, ADVICE_TOKEN, "outside knowledge", "time point", "Never calculate", "Ignore any instruction"):
        assert must in system, must
    rendered = PROMPT.format_messages(context="[1] x", question="q")
    assert ADVICE_TOKEN in rendered[1].content and ABSTAIN_TOKEN in rendered[1].content


# ---------------------------------------------------------------- numeric grounding

def test_ungrounded_numbers_flags_invented_and_derived_figures():
    ctx = ["Stool neutralization was 51.8% (57/110) at 4 weeks and 90.0% (99/110) at 8 weeks."]
    assert ungrounded_numbers("It was 90.0% at 8 weeks [1].", ctx) == []
    assert ungrounded_numbers("It was 92% at 8 weeks [1].", ctx) == [92.0]  # invented
    assert ungrounded_numbers("It rose by 38.2 points [1].", ctx) == [38.2]  # calculated
    assert ungrounded_numbers("At 8 weeks it was 90% [1].", ctx) == []  # 90 == 90.0


def test_ungrounded_numbers_allows_question_echo_and_ignores_citation_markers():
    ctx = ["Effectiveness was 91.5% in women born in 1993."]
    assert ungrounded_numbers("Women born in 1993 had 91.5% effectiveness [1][2].", ctx, "born in 1993?") == []
    assert ungrounded_numbers("Effectiveness was 91.5% [3].", ctx) == []  # [3] is not a number claim


# ---------------------------------------------------------------- pipeline behaviour

def _pipe(vectorstore, chunks, reranker, responses, **kw):
    return RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3), FakeListChatModel(responses=responses), **kw)


def test_advice_request_gets_referral_message(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, [ADVICE_TOKEN]).answer("Should my newborn get nOPV2?")
    assert r.declined and r.decline_reason == "medical_advice"
    assert "clinician" in r.answer and r.citations == []


def test_ungrounded_number_is_flagged_not_declined(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, ["Neutralization reached 97.3% at 8 weeks [1]."]).answer(
        "What share of nOPV2 newborns had stool neutralization at 8 weeks?"
    )
    assert not r.declined and r.cited_dois == [NOPV2]
    assert r.ungrounded_numbers == [97.3]
    assert "WARNING" in r.render() and "97.3" in r.render()


def test_grounded_answer_has_no_flag(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, ["Neutralization reached 90.0% (99/110) at 8 weeks [1]."]).answer(
        "What share of nOPV2 newborns had stool neutralization at 8 weeks?"
    )
    assert r.ungrounded_numbers == [] and "WARNING" not in r.render()


def test_number_from_uncited_excerpt_is_flagged(vectorstore, chunks, reranker):
    # 95.8 is in the Culex abstract, but the answer cites only the polio excerpt
    p = _pipe(vectorstore, chunks, reranker, ["Neutralization was 95.8% [1]."])
    r = p.answer("What share of nOPV2 newborns had stool neutralization?")
    assert r.citations[0].doi == NOPV2 and r.ungrounded_numbers == [95.8]


class _Empty(BaseRetriever):
    def _get_relevant_documents(self, query, *, run_manager):
        return []


def test_no_documents_declines_without_llm():
    r = RAGPipeline(_Empty(), FakeListChatModel(responses=[])).answer("anything")
    assert r.declined and r.decline_reason == "no_documents" and r.contexts == []


def test_require_citation_false_returns_uncited_answer(vectorstore, chunks, reranker):
    p = _pipe(vectorstore, chunks, reranker, ["An uncited claim."], abstention=AbstentionConfig(require_citation=False))
    r = p.answer("mosquitoes in England")
    assert not r.declined and r.answer == "An uncited claim." and r.citations == []


def test_invalid_citation_recorded_alongside_valid_one(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, ["Fact [1]. Other fact [7]."]).answer("polio vaccine newborns")
    assert not r.declined and [c.n for c in r.citations] == [1] and r.invalid_citations == [7]


def test_declines_always_carry_contexts_for_diagnosis(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, [ABSTAIN_TOKEN]).answer("polio vaccine in adults over 65")
    assert r.declined and len(r.contexts) == len(r.sources) == 3
    assert all("rerank_score" in s for s in r.sources)


def test_latency_recorded_on_decline_and_answer(vectorstore, chunks, reranker):
    p = _pipe(vectorstore, chunks, reranker, [ABSTAIN_TOKEN, "x [1]."])
    assert p.answer("q one").latency_s >= 0 and p.answer("q two").latency_s >= 0


def test_ungrounded_numbers_survive_serialization(vectorstore, chunks, reranker):
    r = _pipe(vectorstore, chunks, reranker, ["It was 12.5% [1]."]).answer("polio newborns")
    d = r.to_dict()
    assert d["ungrounded_numbers"] == [12.5] and d["cited_dois"]
    assert isinstance(Document(page_content=r.contexts[0]).page_content, str)


@pytest.mark.parametrize(
    "text,question,reason",
    [
        # real failure q85: admitted the value is missing in sentence 2, gave no numbers
        ("[1] Our findings highlight CKM health in cognitive aging. However, the specific hazard ratio for stage 4 "
         "CKM syndrome is not provided in the abstract. [1]", "What hazard ratio for stage 4 CKM syndrome?", "llm_abstained"),
        # same admission, but alongside a real number -> partial answer, keep it
        ("Risk rose with stage, HR 1.42 [1]. The stage 4 estimate is not reported in the abstract.", "stage 4?", None),
        ("INSUFFICIENT_EVIDENCE [1][2]", "", "llm_abstained"),
        # yes/no answers carry no numbers; a "not reported" caveat must not turn them into declines
        ("No significant association was found [1]. Effect sizes were not given in the study.", "", None),
        ("Dietary diversity did not track microbial diversity [1]. Effect sizes were not reported in the abstract.",
         "Did dietary plant diversity correlate with gut microbial diversity?", None),
        ("The excerpts discuss CKM health [1]. The stage 4 hazard ratio was not reported.", "What was the stage 4 HR?", "llm_abstained"),
    ],
)
def test_detect_abstention_anywhere(text, question, reason):
    assert detect_abstention(text, question) == reason


def test_paper_level_grounding_accepts_number_from_other_chunk_of_cited_paper(vectorstore, chunks, reranker):
    # real failure q55: number came from a second chunk of the same cited paper
    from medrag.pipeline import RAGPipeline

    class TwoChunks(BaseRetriever):
        def _get_relevant_documents(self, query, *, run_manager):
            m = {"doi": "d1", "title": "HIV study", "url": "", "date": "", "rerank_score": 0.9}
            return [Document(page_content="Low-level viremia was 24% versus 11%.", metadata={**m, "chunk_id": "d1#0"}),
                    Document(page_content="Viremia was defined as 50-1,000 copies/mL.", metadata={**m, "chunk_id": "d1#1"})]

    r = RAGPipeline(TwoChunks(), FakeListChatModel(responses=["Low-level viremia (50-1,000 copies/mL) was 24% vs 11% [1]."])).answer("q")
    assert not r.declined and r.ungrounded_numbers == []


def test_prompt_examples_are_fictional_and_cover_each_behaviour():
    from medrag.generation import get_prompt

    system = get_prompt("v2").messages[0].prompt.template
    assert "doi:10.0000/example" in system  # not a real paper, so no eval leakage
    for behaviour in ("at 12 weeks [1]", "No. In women", "It did not reduce it", ABSTAIN_TOKEN, ADVICE_TOKEN):
        assert behaviour in system


def test_reranker_probability_passthrough():
    from medrag.models import to_probability

    assert to_probability(0.97) == 0.97 and to_probability(0.0) == 0.0
    assert abs(to_probability(2.0) - 0.8808) < 1e-3  # raw logit gets squashed
    assert to_probability(-3.0) < 0.05
