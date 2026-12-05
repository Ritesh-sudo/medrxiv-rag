"""Offline fixtures: tiny corpus, hashing embeddings, overlap re-ranker. No torch, no Ollama."""

from __future__ import annotations

import hashlib
import math

import pytest
from langchain_core.embeddings import Embeddings

from medrag.chunking import chunk_papers
from medrag.ingest import Paper
from medrag.retrieval import tokenize


class HashingEmbeddings(Embeddings):
    """Bag-of-words hashed into 256 dims, L2-normalized. Similar text -> similar vectors."""

    dim = 256

    def _embed(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for tok in tokenize(text):
            v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts):
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)


class OverlapReranker:
    """Fraction of query tokens present in the passage."""

    def score(self, query, passages):
        q = set(tokenize(query))
        return [len(q & set(tokenize(p))) / max(len(q), 1) for p in passages]


PAPERS = [
    Paper(
        doi="10.1101/2025.03.05.25323405", version=1, date="2025-03-06", category="infectious diseases",
        license="cc_by", authors="Smith, A.; Jones, B.; Lee, C.; Khan, D.",
        title="Intestinal mucosal immune responses to novel oral poliovirus vaccine type 2 in newborns",
        abstract="In a randomized placebo-controlled phase 2 trial in Bangladesh, 215 newborns received nOPV2 (110) or "
        "placebo (105). Stool neutralization was positive in 51.8% (57/110) at 4 weeks and 90.0% (99/110) at 8 weeks.",
    ),
    Paper(
        doi="10.1101/2025.02.28.25322982", version=2, date="2025-03-02", category="epidemiology",
        license="cc_by", authors="Brown, E.",
        title="Spatial distribution of Culex mosquitoes across England and Wales, July 2023",
        abstract="We surveyed 200 sites and collected 2,157 adult Culex mosquitoes. Culex pipiens biotype pipiens made up "
        "95.8% (1,478 of 1,543) of mosquitoes with confirmed identity; Culex torrentium was 2.5%.",
    ),
    Paper(
        doi="10.1101/2025.03.03.25323259", version=1, date="2025-03-05", category="epidemiology",
        license="cc_by_nc", authors="Garcia, F.; Wu, G.",
        title="An accurate hierarchical model to forecast diverse seasonal infectious diseases",
        abstract="Our hierarchical model forecast US hospital admissions and outperformed a baseline by 42% for COVID-19, "
        "44% for influenza and 41% for RSV. It was the top individual model in the 2023-2024 CDC FluSight challenge.",
    ),
]


@pytest.fixture
def papers():
    return [Paper(**{**p.__dict__}) for p in PAPERS]


@pytest.fixture
def chunks(papers):
    return chunk_papers(papers, chunk_size=200, chunk_overlap=40)


@pytest.fixture
def embeddings():
    return HashingEmbeddings()


@pytest.fixture
def reranker():
    return OverlapReranker()


@pytest.fixture
def vectorstore(chunks, embeddings):
    from medrag.indexing import build_vectorstore

    return build_vectorstore(chunks, embeddings, persist_dir=None, collection="test")
