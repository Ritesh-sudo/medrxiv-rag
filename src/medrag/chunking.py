"""Paper -> LangChain Documents -> chunks with citation-ready metadata."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .ingest import Paper


def _short_authors(authors: str, n: int = 3) -> str:
    parts = [a.strip() for a in authors.split(";") if a.strip()]
    return "; ".join(parts[:n]) + (" et al." if len(parts) > n else "")


def paper_to_text(p: Paper) -> str:
    # Label inline: on its own line, "Abstract" became a junk chunk whenever the abstract
    # was longer than one chunk (the splitter can't merge it with the oversized next piece).
    text = f"Abstract: {p.abstract}"
    if p.full_text:
        text += f"\n\n{p.full_text}"
    return text


def chunk_papers(papers: list[Paper], chunk_size: int = 1600, chunk_overlap: int = 200) -> list[Document]:
    """Split each paper and prefix every chunk with its title.

    The title header gives BM25 and the embedder the paper's topic even for
    chunks from the middle of a document ("contextual chunk headers").
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "; ", ", ", " ", ""],
    )
    chunks: list[Document] = []
    for p in papers:
        pieces = splitter.split_text(paper_to_text(p))
        for i, piece in enumerate(pieces):
            meta = {
                "chunk_id": f"{p.doi}v{p.version}#{i}",
                "chunk_index": i,
                "doi": p.doi,
                "version": p.version,
                "title": p.title,
                "authors": _short_authors(p.authors),
                "date": p.date,
                "category": p.category,
                "license": p.license,
                "url": p.url,
                "source": "medRxiv",
            }
            chunks.append(Document(page_content=f"Title: {p.title}\n{piece}", metadata=meta))
    return chunks


def save_chunks(chunks: list[Document], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for d in chunks:
            f.write(json.dumps({"page_content": d.page_content, "metadata": d.metadata}, ensure_ascii=False) + "\n")


def load_chunks(path: str | Path) -> list[Document]:
    with Path(path).open() as f:
        return [Document(**json.loads(line)) for line in f if line.strip()]
