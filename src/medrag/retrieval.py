"""Hybrid retrieval: dense (Chroma) + sparse (BM25) fused with Reciprocal Rank Fusion,
then re-ranked by a cross-encoder. All pieces are LangChain `BaseRetriever`s so they
compose with any LangChain chain and can be swapped independently for ablations."""

from __future__ import annotations

import re
from typing import Any, Literal

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict, PrivateAttr
from rank_bm25 import BM25Okapi

from .models import Reranker

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")
_STOPWORDS = frozenset(
    "a an and are as at be by did do does for from had has have how in is it its of on or that the "
    "their there these this those to was were what when where which who why with within".split()
)


def tokenize(text: str) -> list[str]:
    """Lowercase tokens; keeps biomedical forms like 'sars-cov-2', 'c677t', '95.8'."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


def _copy(doc: Document, **extra: Any) -> Document:
    return Document(page_content=doc.page_content, metadata={**doc.metadata, **extra})


class BM25Retriever(BaseRetriever):
    """Okapi BM25 over the chunk store (kept in memory; rebuilt from chunks.jsonl at load)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    docs: list[Document]
    k: int = 20
    _bm25: BM25Okapi = PrivateAttr()

    def model_post_init(self, __context: Any) -> None:
        self._bm25 = BM25Okapi([tokenize(d.page_content) for d in self.docs])

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[: self.k]
        return [_copy(self.docs[i], bm25_score=float(scores[i])) for i in order if scores[i] > 0]


class DenseRetriever(BaseRetriever):
    """Chroma similarity search that records the cosine similarity on each document."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    vectorstore: Any
    k: int = 20

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        hits = self.vectorstore.similarity_search_with_score(query, k=self.k)
        # Collection uses cosine distance -> similarity = 1 - distance
        return [_copy(doc, dense_score=float(1.0 - dist)) for doc, dist in hits]


def reciprocal_rank_fusion(
    ranked_lists: list[list[Document]],
    weights: list[float] | None = None,
    k: int = 60,
    top_n: int | None = None,
    names: list[str] | None = None,
) -> list[Document]:
    """score(d) = sum_i w_i / (k + rank_i(d)), rank starting at 1. Keyed by chunk_id."""
    weights = weights or [1.0] * len(ranked_lists)
    names = names or [f"r{i}" for i in range(len(ranked_lists))]
    scores: dict[str, float] = {}
    docs: dict[str, Document] = {}
    ranks: dict[str, dict[str, int]] = {}
    for lst, w, name in zip(ranked_lists, weights, names):
        for rank, doc in enumerate(lst, start=1):
            key = doc.metadata.get("chunk_id") or doc.page_content
            scores[key] = scores.get(key, 0.0) + w / (k + rank)
            if key in docs:  # merge per-retriever scores (dense_score, bm25_score)
                docs[key].metadata.update({m: v for m, v in doc.metadata.items() if m.endswith("_score")})
            else:
                docs[key] = _copy(doc)
            ranks.setdefault(key, {})[name] = rank
    order = sorted(scores, key=scores.get, reverse=True)
    if top_n is not None:
        order = order[:top_n]
    out = []
    for key in order:
        d = docs[key]
        d.metadata["rrf_score"] = scores[key]
        d.metadata["ranks"] = dict(ranks[key])
        out.append(d)
    return out


class HybridRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    dense: BaseRetriever
    sparse: BaseRetriever
    mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    dense_weight: float = 1.0
    bm25_weight: float = 1.0
    rrf_k: int = 60
    top_n: int = 20

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        if self.mode == "dense":
            return self.dense.invoke(query)[: self.top_n]
        if self.mode == "bm25":
            return self.sparse.invoke(query)[: self.top_n]
        return reciprocal_rank_fusion(
            [self.dense.invoke(query), self.sparse.invoke(query)],
            weights=[self.dense_weight, self.bm25_weight],
            k=self.rrf_k,
            top_n=self.top_n,
            names=["dense", "bm25"],
        )


class RerankingRetriever(BaseRetriever):
    """Re-score the base retriever's candidates with a cross-encoder and keep the top_n."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    base: BaseRetriever
    reranker: Any  # models.Reranker
    top_n: int = 5

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        candidates = self.base.invoke(query)
        if not candidates:
            return []
        scores = self.reranker.score(query, [d.page_content for d in candidates])
        ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)[: self.top_n]
        return [_copy(d, rerank_score=float(s)) for d, s in ranked]


def build_retriever(
    vectorstore: Any,
    chunks: list[Document],
    reranker: Reranker | None,
    *,
    dense_k: int = 20,
    bm25_k: int = 20,
    rrf_k: int = 60,
    fused_k: int = 20,
    dense_weight: float = 1.0,
    bm25_weight: float = 1.0,
    top_n: int = 5,
    mode: Literal["hybrid", "dense", "bm25"] = "hybrid",
) -> BaseRetriever:
    hybrid = HybridRetriever(
        dense=DenseRetriever(vectorstore=vectorstore, k=dense_k),
        sparse=BM25Retriever(docs=chunks, k=bm25_k),
        mode=mode,
        dense_weight=dense_weight,
        bm25_weight=bm25_weight,
        rrf_k=rrf_k,
        top_n=fused_k,
    )
    if reranker is None:
        return hybrid
    return RerankingRetriever(base=hybrid, reranker=reranker, top_n=top_n)
