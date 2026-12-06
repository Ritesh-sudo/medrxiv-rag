"""Typed configuration loaded from config.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class DataConfig(BaseModel):
    start_date: str = "2025-03-01"
    end_date: str = "2025-03-31"
    categories: list[str] = Field(default_factory=lambda: ["infectious_diseases", "epidemiology"])
    extra_dois_file: str | None = "data/eval_papers.csv"
    corpus_path: str = "data/corpus/papers.jsonl"
    manifest_path: str = "data/manifest.csv"
    full_text: bool = False
    request_delay_s: float = 0.5


class ChunkingConfig(BaseModel):
    chunk_size: int = 1600
    chunk_overlap: int = 200


class EmbeddingsConfig(BaseModel):
    model: str = "BAAI/bge-small-en-v1.5"
    device: str = "auto"
    query_instruction: str = "Represent this sentence for searching relevant passages: "


class VectorStoreConfig(BaseModel):
    persist_dir: str = "storage/chroma"
    collection: str = "medrxiv"
    chunks_path: str = "storage/chunks.jsonl"


class RetrievalConfig(BaseModel):
    dense_k: int = 20
    bm25_k: int = 20
    rrf_k: int = 60
    fused_k: int = 20
    dense_weight: float = 1.0
    bm25_weight: float = 1.0


class RerankerConfig(BaseModel):
    enabled: bool = True
    model: str = "BAAI/bge-reranker-base"
    top_n: int = 5
    min_score: float = 0.3


class LLMConfig(BaseModel):
    model: str = "qwen2.5:7b"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.0
    num_ctx: int = 8192
    seed: int | None = 42
    prompt_variant: str = "v1"  # v1 | v2 | v3 | evidence (see generation.py); judge ignores it


class AbstentionConfig(BaseModel):
    require_citation: bool = True
    decline_message: str = (
        "I can't answer that from the indexed medRxiv reports. "
        "None of the retrieved excerpts contain the information needed."
    )
    advice_message: str = (
        "I can only report what the indexed medRxiv preprints found; I can't give personal medical advice "
        "such as whether to take, stop, or dose a treatment. Please ask a clinician or pharmacist."
    )


class EvalConfig(BaseModel):
    questions_path: str = "eval/questions.jsonl"
    retrieval_hard_path: str | None = "eval/retrieval_hard.jsonl"
    results_dir: str = "results"
    faithfulness_threshold: float = 0.7
    numeric_recall_threshold: float = 0.5
    ragas_max_workers: int = 2
    ragas_timeout_s: int = 600


class Config(BaseModel):
    data: DataConfig = Field(default_factory=DataConfig)
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
    vectorstore: VectorStoreConfig = Field(default_factory=VectorStoreConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    reranker: RerankerConfig = Field(default_factory=RerankerConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    judge: LLMConfig = Field(default_factory=LLMConfig)
    abstention: AbstentionConfig = Field(default_factory=AbstentionConfig)
    eval: EvalConfig = Field(default_factory=EvalConfig)


def load_config(path: str | Path = "config.yaml") -> Config:
    path = Path(path)
    if not path.exists():
        return Config()
    with path.open() as f:
        raw = yaml.safe_load(f) or {}
    return Config.model_validate(raw)
