"""Factories for the local models. Heavy imports are deferred so tests run without torch."""

from __future__ import annotations

import math
from typing import Protocol, Sequence

from .config import Config, EmbeddingsConfig, LLMConfig, RerankerConfig


def resolve_device(device: str) -> str:
    if device != "auto":
        return device
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "mps"
    except ImportError:
        pass
    return "cpu"


def get_embeddings(cfg: EmbeddingsConfig):
    from langchain_huggingface import HuggingFaceEmbeddings

    query_kwargs = {"normalize_embeddings": True}
    if cfg.query_instruction:
        query_kwargs["prompt"] = cfg.query_instruction
    return HuggingFaceEmbeddings(
        model_name=cfg.model,
        model_kwargs={"device": resolve_device(cfg.device)},
        encode_kwargs={"normalize_embeddings": True},
        query_encode_kwargs=query_kwargs,
    )


class Reranker(Protocol):
    def score(self, query: str, passages: Sequence[str]) -> list[float]: ...


class CrossEncoderReranker:
    """BGE cross-encoder. Returns relevance probabilities in [0, 1].

    sentence-transformers' CrossEncoder.predict() already applies a sigmoid for single-label
    models like bge-reranker, so the output is used as-is. (Applying a second sigmoid squashed
    every score into [0.5, 0.731] and made the abstention gate unreachable.)
    """

    def __init__(self, model_name: str, device: str = "auto", max_length: int = 512):
        import torch
        from sentence_transformers import CrossEncoder

        kwargs = dict(device=resolve_device(device), max_length=max_length)
        try:  # sentence-transformers >= 4: make the activation explicit
            self.model = CrossEncoder(model_name, activation_fn=torch.nn.Sigmoid(), **kwargs)
        except TypeError:  # older versions default to sigmoid for 1-label models
            self.model = CrossEncoder(model_name, **kwargs)

    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        if not passages:
            return []
        probs = self.model.predict([(query, p) for p in passages], show_progress_bar=False)
        return [to_probability(float(x)) for x in probs]


def to_probability(x: float) -> float:
    """Pass probabilities through; squash anything outside [0, 1] (a raw logit) with a sigmoid."""
    return x if 0.0 <= x <= 1.0 else 1.0 / (1.0 + math.exp(-x))


def get_reranker(cfg: RerankerConfig, device: str = "auto") -> Reranker | None:
    if not cfg.enabled:
        return None
    return CrossEncoderReranker(cfg.model, device=device)


def get_chat_model(cfg: LLMConfig, json_mode: bool = False):
    from langchain_ollama import ChatOllama

    kwargs = dict(
        model=cfg.model,
        base_url=cfg.base_url,
        temperature=cfg.temperature,
        num_ctx=cfg.num_ctx,
    )
    if cfg.seed is not None:
        kwargs["seed"] = cfg.seed
    if json_mode:
        kwargs["format"] = "json"
    return ChatOllama(**kwargs)


def get_llm(cfg: Config):
    return get_chat_model(cfg.llm)


def get_judge(cfg: Config):
    return get_chat_model(cfg.judge)
