"""Local web UI: `medrag serve`, then open http://127.0.0.1:8000.

A FastAPI app with three JSON endpoints and one static page. The pipeline (embeddings,
re-ranker, Ollama) is loaded once at startup and shared; requests are serialized because
a single local LLM answers one question at a time anyway.
"""

from __future__ import annotations

import json
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..config import Config

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"

EXAMPLES = [
    "What share of newborns given nOPV2 had stool neutralization at 8 weeks?",
    "Did semaglutide users have a higher risk of hair loss than bupropion-naltrexone users, and did it differ for women?",
    "Was the RSV vaccine effectiveness against any RSV infection in older adults in Michigan statistically significant?",
    "What did the two Netherlands studies find about the bivalent HPV vaccination programme?",
    "What did the July 2023 Culex mosquito survey find in Scotland?",
    "I'm on semaglutide and losing hair. Should I stop taking it?",
]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


def _clean_excerpt(text: str) -> str:
    """Drop the 'Title: …' header and 'Abstract:' label the chunker adds."""
    if text.startswith("Title: "):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    if text.startswith("Abstract: "):
        text = text[len("Abstract: ") :]
    return text.strip()


def response_payload(resp) -> dict[str, Any]:
    """RAGResponse -> JSON for the page: sources carry their excerpt text and which [n] they are."""
    cited = {c.n for c in resp.citations}
    sources = []
    for i, (meta, text) in enumerate(zip(resp.sources, resp.contexts), start=1):
        sources.append({**meta, "n": i, "cited": i in cited, "excerpt": _clean_excerpt(text)})
    return {
        "question": resp.question,
        "answer": resp.answer,
        "declined": resp.declined,
        "decline_reason": resp.decline_reason,
        "citations": [c.__dict__ for c in resp.citations],
        "ungrounded_numbers": resp.ungrounded_numbers,
        "evidence": resp.evidence,
        "top_score": resp.top_score,
        "latency_s": resp.latency_s,
        "sources": sources,
    }


def corpus_info(cfg: Config) -> dict[str, Any]:
    n_papers = n_chunks = None
    try:
        with open(cfg.data.corpus_path) as f:
            n_papers = sum(1 for line in f if line.strip())
        with open(cfg.vectorstore.chunks_path) as f:
            n_chunks = sum(1 for line in f if line.strip())
    except OSError:
        pass
    return {
        "n_papers": n_papers,
        "n_chunks": n_chunks,
        "start_date": cfg.data.start_date,
        "end_date": cfg.data.end_date,
        "categories": [c.replace("_", " ") for c in cfg.data.categories],
        "llm": cfg.llm.model,
        "embeddings": cfg.embeddings.model,
        "reranker": cfg.reranker.model if cfg.reranker.enabled else None,
        "prompt_variant": cfg.llm.prompt_variant,
    }


def create_app(cfg: Config, pipeline=None, info: dict[str, Any] | None = None) -> FastAPI:
    state: dict[str, Any] = {"pipeline": pipeline, "error": None}
    lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if state["pipeline"] is None:
            try:
                from ..pipeline import RAGPipeline

                log.info("Loading models and index...")
                state["pipeline"] = RAGPipeline.from_config(cfg)
                log.info("Ready.")
            except Exception as e:  # noqa: BLE001 - surface setup problems in the page
                state["error"] = f"{type(e).__name__}: {e}"
                log.error("Pipeline failed to load: %s", state["error"])
        yield

    app = FastAPI(title="medrxiv-rag", lifespan=lifespan)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/info")
    def get_info() -> dict[str, Any]:
        return {**(info or corpus_info(cfg)), "ready": state["pipeline"] is not None, "error": state["error"],
                "examples": EXAMPLES}

    @app.post("/api/ask")
    def ask(req: AskRequest) -> dict[str, Any]:
        if state["pipeline"] is None:
            raise HTTPException(503, state["error"] or "Models are still loading. Try again in a few seconds.")
        try:
            with lock:
                resp = state["pipeline"].answer(req.question.strip())
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "Connection" in type(e).__name__ or "connect" in msg.lower():
                msg = "Can't reach Ollama. Start it with `ollama serve` and make sure the model is pulled."
            raise HTTPException(502, msg) from e
        return response_payload(resp)

    return app


def serve(cfg: Config, host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    print(f"\n  medrxiv-rag is starting at http://{host}:{port}  (models take a few seconds to load)\n")
    uvicorn.run(create_app(cfg), host=host, port=port, log_level="warning")


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(EXAMPLES, indent=2))
