"""The end-to-end RAG pipeline: retrieve -> gate -> generate -> verify citations."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.retrievers import BaseRetriever

from .config import AbstentionConfig, Config
from .generation import (
    DEFAULT_VARIANT,
    EVIDENCE_VARIANTS,
    Citation,
    detect_abstention,
    format_context,
    get_prompt,
    parse_evidence_output,
    resolve_citations,
    strip_citations,
    ungrounded_numbers,
    verify_quotes,
)

DeclineReason = str  # no_documents | low_retrieval_score | llm_abstained | medical_advice | no_valid_citations


@dataclass
class RAGResponse:
    question: str
    answer: str
    declined: bool
    decline_reason: DeclineReason | None = None
    citations: list[Citation] = field(default_factory=list)
    invalid_citations: list[int] = field(default_factory=list)
    # Numbers in the answer that appear in none of the cited excerpts (flagged, not declined)
    ungrounded_numbers: list[float] = field(default_factory=list)
    # Evidence-first prompt only: quoted sentences and whether each appears verbatim in the excerpts
    evidence: list[str] = field(default_factory=list)
    evidence_verified: list[bool] = field(default_factory=list)
    contexts: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    raw_output: str = ""
    top_score: float | None = None
    latency_s: float = 0.0

    @property
    def answer_plain(self) -> str:
        """Answer without [n] markers (what RAGAS scores)."""
        return strip_citations(self.answer)

    @property
    def cited_dois(self) -> list[str]:
        out: list[str] = []
        for c in self.citations:
            if c.doi not in out:
                out.append(c.doi)
        return out

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["cited_dois"] = self.cited_dois
        return d

    def render(self) -> str:
        if self.declined:
            return f"{self.answer}\n\n(declined: {self.decline_reason})"
        lines = [self.answer]
        if self.ungrounded_numbers:
            nums = ", ".join(f"{x:g}" for x in self.ungrounded_numbers)
            lines += ["", f"WARNING: these numbers do not appear in the cited excerpts; verify before use: {nums}"]
        lines += ["", "Sources:"]
        for c in self.citations:
            lines.append(f"  [{c.n}] {c.title} ({c.date}). medRxiv. https://doi.org/{c.doi}")
        return "\n".join(lines)


def _source_summary(d: Document) -> dict[str, Any]:
    m = d.metadata
    keys = ("chunk_id", "doi", "title", "date", "url", "rerank_score", "rrf_score", "dense_score", "bm25_score")
    out = {k: m[k] for k in keys if k in m}
    if "ranks" in m:  # per-retriever rank from fusion, e.g. {"dense": 1, "bm25": 3}
        out["ranks"] = dict(m["ranks"])
    return out


class RAGPipeline:
    def __init__(
        self,
        retriever: BaseRetriever,
        llm: BaseChatModel,
        abstention: AbstentionConfig | None = None,
        min_score: float | None = None,
        prompt_variant: str = DEFAULT_VARIANT,
    ):
        self.retriever = retriever
        self.llm = llm
        self.abstention = abstention or AbstentionConfig()
        self.min_score = min_score
        self.set_prompt_variant(prompt_variant)

    def set_prompt_variant(self, variant: str) -> None:
        self.prompt_variant = variant
        self.chain = get_prompt(variant) | self.llm | StrOutputParser()

    @classmethod
    def from_config(cls, cfg: Config) -> "RAGPipeline":
        from .indexing import load_chunk_store, load_vectorstore
        from .models import get_embeddings, get_llm, get_reranker
        from .retrieval import build_retriever

        embeddings = get_embeddings(cfg.embeddings)
        store = load_vectorstore(embeddings, cfg.vectorstore.persist_dir, cfg.vectorstore.collection)
        chunks = load_chunk_store(cfg)
        reranker = get_reranker(cfg.reranker, device=cfg.embeddings.device)
        r = cfg.retrieval
        retriever = build_retriever(
            store,
            chunks,
            reranker,
            dense_k=r.dense_k,
            bm25_k=r.bm25_k,
            rrf_k=r.rrf_k,
            fused_k=r.fused_k,
            dense_weight=r.dense_weight,
            bm25_weight=r.bm25_weight,
            top_n=cfg.reranker.top_n,
        )
        min_score = cfg.reranker.min_score if cfg.reranker.enabled else None
        return cls(retriever, get_llm(cfg), cfg.abstention, min_score, cfg.llm.prompt_variant)

    def _decline(self, resp: RAGResponse, reason: DeclineReason) -> RAGResponse:
        resp.declined = True
        resp.decline_reason = reason
        resp.answer = self.abstention.advice_message if reason == "medical_advice" else self.abstention.decline_message
        resp.citations = []
        return resp

    def answer(self, question: str, docs: list[Document] | None = None) -> RAGResponse:
        """Answer one question. Pass `docs` to reuse retrieval results (prompt experiments)."""
        t0 = time.perf_counter()
        docs = self.retriever.invoke(question) if docs is None else docs
        resp = RAGResponse(
            question=question,
            answer="",
            declined=False,
            contexts=[d.page_content for d in docs],
            sources=[_source_summary(d) for d in docs],
        )
        scores = [d.metadata["rerank_score"] for d in docs if "rerank_score" in d.metadata]
        resp.top_score = max(scores) if scores else None

        try:
            if not docs:
                return self._decline(resp, "no_documents")
            # Gate 1: retrieval confidence (skip the LLM entirely)
            if self.min_score is not None and resp.top_score is not None and resp.top_score < self.min_score:
                return self._decline(resp, "low_retrieval_score")

            raw = self.chain.invoke({"context": format_context(docs), "question": question}).strip()
            resp.raw_output = raw
            if self.prompt_variant in EVIDENCE_VARIANTS:
                raw, resp.evidence = parse_evidence_output(raw)
                resp.evidence_verified = verify_quotes(resp.evidence, resp.contexts)

            # Gate 2: the model says the evidence is not there, or the question asks for personal advice
            reason = detect_abstention(raw, question)
            if reason:
                return self._decline(resp, reason)

            # Gate 3: every answer must be traceable to a retrieved excerpt
            citations, invalid = resolve_citations(raw, docs)
            resp.invalid_citations = invalid
            if self.abstention.require_citation and not citations:
                return self._decline(resp, "no_valid_citations")

            resp.answer = raw
            resp.citations = citations
            # Check: every number should come from a cited paper (any retrieved chunk of it) or the question.
            # Paper level, because a citation resolves to a DOI: a reader checking [1] reads that paper.
            cited_dois = {c.doi for c in citations}
            cited_text = [d.page_content for d in docs if d.metadata.get("doi") in cited_dois]
            resp.ungrounded_numbers = ungrounded_numbers(raw, cited_text, question)
            return resp
        finally:
            resp.latency_s = round(time.perf_counter() - t0, 3)
