"""Build / load the Chroma vector store and the chunk store used by BM25."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any

from langchain_core.documents import Document

from .chunking import chunk_papers, load_chunks, save_chunks
from .config import Config
from .ingest import load_corpus

log = logging.getLogger(__name__)


def _sanitize(meta: dict[str, Any]) -> dict[str, Any]:
    """Chroma metadata values must be str/int/float/bool."""
    return {k: v for k, v in meta.items() if isinstance(v, (str, int, float, bool))}


def build_vectorstore(chunks: list[Document], embeddings: Any, persist_dir: str | None, collection: str):
    from langchain_chroma import Chroma

    if persist_dir and Path(persist_dir).exists():
        shutil.rmtree(persist_dir)
    store = Chroma(
        collection_name=collection,
        embedding_function=embeddings,
        persist_directory=persist_dir,
        collection_metadata={"hnsw:space": "cosine"},
    )
    batch = 256
    for i in range(0, len(chunks), batch):
        part = chunks[i : i + batch]
        store.add_documents(
            [Document(page_content=d.page_content, metadata=_sanitize(d.metadata)) for d in part],
            ids=[d.metadata["chunk_id"] for d in part],
        )
        log.info("  embedded %d/%d chunks", min(i + batch, len(chunks)), len(chunks))
    return store


def load_vectorstore(embeddings: Any, persist_dir: str, collection: str):
    from langchain_chroma import Chroma

    if not Path(persist_dir).exists():
        raise FileNotFoundError(f"No index at {persist_dir}. Run `medrag index` first.")
    return Chroma(
        collection_name=collection,
        embedding_function=embeddings,
        persist_directory=persist_dir,
        collection_metadata={"hnsw:space": "cosine"},
    )


def run_index(cfg: Config, embeddings: Any) -> int:
    papers = load_corpus(cfg.data.corpus_path)
    chunks = chunk_papers(papers, cfg.chunking.chunk_size, cfg.chunking.chunk_overlap)
    save_chunks(chunks, cfg.vectorstore.chunks_path)
    log.info("%d papers -> %d chunks", len(papers), len(chunks))
    build_vectorstore(chunks, embeddings, cfg.vectorstore.persist_dir, cfg.vectorstore.collection)
    log.info("Chroma index written to %s", cfg.vectorstore.persist_dir)
    return len(chunks)


def load_chunk_store(cfg: Config) -> list[Document]:
    return load_chunks(cfg.vectorstore.chunks_path)
