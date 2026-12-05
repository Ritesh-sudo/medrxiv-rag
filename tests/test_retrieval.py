from langchain_core.documents import Document

from medrag.retrieval import (
    BM25Retriever,
    DenseRetriever,
    HybridRetriever,
    RerankingRetriever,
    build_retriever,
    reciprocal_rank_fusion,
    tokenize,
)


def test_tokenize_keeps_biomedical_tokens():
    toks = tokenize("SARS-CoV-2 C677T carriers had 95.8% of the risk")
    assert "sars-cov-2" in toks and "c677t" in toks and "95.8" in toks
    assert "the" not in toks


def test_bm25_ranks_keyword_match_first(chunks):
    docs = BM25Retriever(docs=chunks, k=5).invoke("Culex torrentium mosquitoes")
    assert docs[0].metadata["doi"] == "10.1101/2025.02.28.25322982"
    assert docs[0].metadata["bm25_score"] > 0


def test_rrf_math_and_merge():
    a = Document(page_content="a", metadata={"chunk_id": "a", "dense_score": 0.9})
    b = Document(page_content="b", metadata={"chunk_id": "b"})
    c = Document(page_content="c", metadata={"chunk_id": "c"})
    b2 = Document(page_content="b", metadata={"chunk_id": "b", "bm25_score": 3.0})
    fused = reciprocal_rank_fusion([[a, b], [b2, c]], k=60, names=["dense", "bm25"])
    assert [d.metadata["chunk_id"] for d in fused] == ["b", "a", "c"]  # b appears in both lists
    assert abs(fused[0].metadata["rrf_score"] - (1 / 62 + 1 / 61)) < 1e-12
    assert fused[0].metadata["ranks"] == {"dense": 2, "bm25": 1}
    assert fused[0].metadata["bm25_score"] == 3.0
    assert "rrf_score" not in a.metadata  # inputs are not mutated


def test_dense_retriever_scores(vectorstore):
    docs = DenseRetriever(vectorstore=vectorstore, k=3).invoke("poliovirus vaccine newborns stool")
    assert docs[0].metadata["doi"] == "10.1101/2025.03.05.25323405"
    assert -1.0 <= docs[0].metadata["dense_score"] <= 1.0


def test_hybrid_modes(vectorstore, chunks):
    dense = DenseRetriever(vectorstore=vectorstore, k=5)
    sparse = BM25Retriever(docs=chunks, k=5)
    for mode in ("hybrid", "dense", "bm25"):
        docs = HybridRetriever(dense=dense, sparse=sparse, mode=mode, top_n=3).invoke("influenza forecasting FluSight")
        assert docs and docs[0].metadata["doi"] == "10.1101/2025.03.03.25323259", mode


def test_reranker_reorders_and_truncates(vectorstore, chunks, reranker):
    r = build_retriever(vectorstore, chunks, reranker, top_n=2)
    assert isinstance(r, RerankingRetriever)
    docs = r.invoke("How many Culex mosquitoes were collected at 200 sites?")
    assert len(docs) == 2
    assert docs[0].metadata["rerank_score"] >= docs[1].metadata["rerank_score"]
    assert docs[0].metadata["doi"] == "10.1101/2025.02.28.25322982"
