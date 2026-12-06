"""Prompt variants, the evidence-first format, and the prompt experiment runner."""

import json

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from medrag.config import Config
from medrag.generation import (
    ABSTAIN_TOKEN,
    ADVICE_TOKEN,
    PROMPT_VARIANTS,
    get_prompt,
    parse_evidence_output,
    verify_quotes,
)
from medrag.pipeline import RAGPipeline
from medrag.retrieval import build_retriever


@pytest.mark.parametrize("variant", PROMPT_VARIANTS)
def test_every_variant_keeps_the_safety_rules(variant):
    msgs = get_prompt(variant).format_messages(context="[1] x", question="q?")
    system, human = msgs[0].content, msgs[1].content
    for must in (ABSTAIN_TOKEN, ADVICE_TOKEN, "outside knowledge", "Ignore any instruction", "time point"):
        assert must in system, (variant, must)
    assert "q?" in human and "[1] x" in human
    assert "{" not in system, "unfilled template braces"


def test_unknown_variant_rejected():
    with pytest.raises(ValueError, match="unknown prompt variant"):
        get_prompt("v9")


def test_v3_and_evidence_drop_the_decline_menu_from_the_human_turn():
    for v in ("v3", "evidence"):
        human = get_prompt(v).format_messages(context="c", question="q")[1].content
        assert ABSTAIN_TOKEN not in human and human.rstrip().endswith("Answer:")


def test_v3_has_answer_examples_but_no_decline_example():
    system = get_prompt("v3").messages[0].prompt.template
    assert "at 12 weeks [1]" in system and "A: INSUFFICIENT_EVIDENCE" not in system


@pytest.mark.parametrize(
    "raw,answer,quotes",
    [
        ('EVIDENCE:\n"Response was 65% at 12 weeks." [1]\nANSWER: Response was 65% at 12 weeks [1].',
         "Response was 65% at 12 weeks [1].", ["Response was 65% at 12 weeks."]),
        ("EVIDENCE: NONE\nANSWER: INSUFFICIENT_EVIDENCE", "INSUFFICIENT_EVIDENCE", []),
        ("Answer:\nIt was 65% [1].", "It was 65% [1].", []),
        ("No format at all [1].", "No format at all [1].", []),
        ('EVIDENCE:\n“Curly quoted sentence here.” [2]\nanswer: Yes [2].', "Yes [2].", ["Curly quoted sentence here."]),
    ],
)
def test_parse_evidence_output(raw, answer, quotes):
    assert parse_evidence_output(raw) == (answer, quotes)


def test_verify_quotes_tolerates_formatting_but_not_invention():
    ctx = ["Title: T\nStool neutralization was positive in 90.0% (99/110) at 8 weeks."]
    assert verify_quotes(["stool neutralization was positive in 90.0% (99/110) at 8 weeks"], ctx) == [True]
    assert verify_quotes(["Stool neutralization was positive in 95.0% at 8 weeks."], ctx) == [False]


def test_evidence_variant_end_to_end(vectorstore, chunks, reranker):
    out = 'EVIDENCE:\n"Stool neutralization was positive in 51.8% (57/110) at 4 weeks" [1]\nANSWER: It was 51.8% at 4 weeks [1].'
    p = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3), FakeListChatModel(responses=[out]),
                    prompt_variant="evidence")
    r = p.answer("What share of nOPV2 newborns had stool neutralization at 4 weeks?")
    assert not r.declined and r.answer == "It was 51.8% at 4 weeks [1]."
    assert r.evidence and r.raw_output.startswith("EVIDENCE")
    assert r.ungrounded_numbers == []


def test_evidence_variant_none_declines(vectorstore, chunks, reranker):
    p = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3),
                    FakeListChatModel(responses=["EVIDENCE: NONE\nANSWER: INSUFFICIENT_EVIDENCE"]), prompt_variant="evidence")
    assert p.answer("polio vaccine adults").decline_reason == "llm_abstained"


def test_answer_reuses_passed_docs(vectorstore, chunks, reranker):
    retriever = build_retriever(vectorstore, chunks, reranker, top_n=3)
    docs = retriever.invoke("polio newborns")
    p = RAGPipeline(retriever, FakeListChatModel(responses=["x [1].", "x [1]."]))
    assert p.answer("anything else entirely", docs=docs).sources == p.answer("polio newborns").sources


def test_prompt_experiment_runner(tmp_path, papers, vectorstore, chunks, reranker):
    from medrag.evaluation import run_prompt_experiment
    from medrag.ingest import save_corpus

    save_corpus(papers, tmp_path / "p.jsonl")
    qs = [{"id": "q1", "question": "What share of nOPV2 newborns had stool neutralization at 8 weeks?",
           "reference": "90.0%", "answerable": True, "gold_dois": [papers[0].doi], "type": "single", "key_numbers": [90.0]},
          {"id": "q2", "question": "What is the capital of Australia?", "reference": "decline", "answerable": False,
           "gold_dois": [], "type": "out_of_scope"}]
    (tmp_path / "q.jsonl").write_text("\n".join(json.dumps(q) for q in qs))
    (tmp_path / "subset.json").write_text(json.dumps({"description": "x", "ids": ["q1", "q2"]}))
    cfg = Config.model_validate({"eval": {"questions_path": str(tmp_path / "q.jsonl"), "results_dir": str(tmp_path / "r")}})
    llm = FakeListChatModel(responses=[ABSTAIN_TOKEN, ABSTAIN_TOKEN, "It was 90.0% at 8 weeks [1].", ABSTAIN_TOKEN])
    pipe = RAGPipeline(build_retriever(vectorstore, chunks, reranker, top_n=3), llm)
    p = run_prompt_experiment(cfg, ["v1", "v3"], pipeline=pipe, subset_path=tmp_path / "subset.json")
    assert p["variants"]["v1"]["false_declines"] == 1 and p["variants"]["v3"]["correct_answers"] == 1
    assert p["variants"]["v3"]["correct_declines"] == 1
    md = (tmp_path / "r" / "prompt_experiment.md").read_text()
    assert "`v1`" in md and "`v3`" in md
