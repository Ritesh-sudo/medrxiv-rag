"""Prompting, citation parsing, and abstention detection."""

from __future__ import annotations

import re
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate

ABSTAIN_TOKEN = "INSUFFICIENT_EVIDENCE"

SYSTEM_PROMPT = f"""You are a careful biomedical research assistant. You answer questions using ONLY the numbered medRxiv preprint excerpts provided by the user.

Rules:
1. Use only facts stated in the excerpts. Never use outside knowledge, even if you are confident.
2. End every sentence with one or more citations to the excerpt numbers it relies on, in square brackets, e.g. [1] or [2][4].
3. Report numbers, units, and confidence intervals exactly as written in the excerpts.
4. If the excerpts do not contain the specific information the question asks for, reply with exactly {ABSTAIN_TOKEN} and nothing else. Do not describe related findings instead.
5. If the question contains a false premise (e.g. asks about a population, outcome, or intervention the excerpts do not study), reply with exactly {ABSTAIN_TOKEN}.
6. Be concise: 1-4 sentences."""

HUMAN_PROMPT = """Excerpts:
{context}

Question: {question}

Answer (with [n] citations, or {abstain_token}):"""

PROMPT = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT), ("human", HUMAN_PROMPT)]).partial(
    abstain_token=ABSTAIN_TOKEN
)


def format_context(docs: list[Document]) -> str:
    blocks = []
    for i, d in enumerate(docs, start=1):
        m = d.metadata
        header = f"[{i}] {m.get('title', 'Untitled')} (medRxiv {m.get('date', '')}, doi:{m.get('doi', '')})"
        body = d.page_content
        title_line = f"Title: {m.get('title', '')}\n"
        if body.startswith(title_line):  # title already in the header
            body = body[len(title_line) :]
        blocks.append(f"{header}\n{body}")
    return "\n\n".join(blocks)


_CITE_RE = re.compile(r"\[\s*(?:source\s*)?(\d+(?:\s*[,;]\s*(?:source\s*)?\d+)*)\s*\]", re.IGNORECASE)


def find_citation_numbers(text: str) -> list[int]:
    """All citation numbers in order of first appearance: '[1][3]', '[2, 4]', '[Source 1]'."""
    seen: list[int] = []
    for m in _CITE_RE.finditer(text):
        for n in re.findall(r"\d+", m.group(1)):
            n = int(n)
            if n not in seen:
                seen.append(n)
    return seen


def strip_citations(text: str) -> str:
    return re.sub(r"\s+([.,;:])", r"\1", _CITE_RE.sub("", text)).strip()


@dataclass
class Citation:
    n: int
    doi: str
    title: str
    url: str
    date: str
    chunk_id: str


def resolve_citations(text: str, docs: list[Document]) -> tuple[list[Citation], list[int]]:
    """Map [n] markers to retrieved documents. Returns (valid citations, invalid numbers)."""
    valid, invalid = [], []
    for n in find_citation_numbers(text):
        if 1 <= n <= len(docs):
            m = docs[n - 1].metadata
            valid.append(
                Citation(
                    n=n,
                    doi=m.get("doi", ""),
                    title=m.get("title", ""),
                    url=m.get("url", ""),
                    date=m.get("date", ""),
                    chunk_id=m.get("chunk_id", ""),
                )
            )
        else:
            invalid.append(n)
    return valid, invalid


_ABSTAIN_PATTERNS = [
    r"\binsufficient[_ ]evidence\b",
    r"\b(excerpts?|context|provided (?:text|information|documents?)|sources?)\s+(?:do(?:es)?\s+not|don't|doesn't)\s+(?:contain|provide|mention|include|report|specify|state|address|discuss)",
    r"\bno (?:information|data|mention|evidence)\s+(?:is\s+)?(?:about|on|regarding|for|in|provided)",
    r"\bnot (?:reported|mentioned|stated|provided|specified|available|described)\s+in\s+the\s+(?:excerpts?|context|provided)",
    r"\b(?:cannot|can't|unable to)\s+(?:be\s+)?(?:answer|determine|find|answered)",
]
_ABSTAIN_RE = re.compile("|".join(_ABSTAIN_PATTERNS), re.IGNORECASE)


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)[0]


def is_abstention(text: str) -> bool:
    """True if the model declined.

    - exact token anywhere -> decline
    - otherwise an abstention phrase in the *first* sentence -> decline (the model led
      with "the excerpts do not report X" and then padded with related facts)
    """
    if ABSTAIN_TOKEN in text:
        return True
    return bool(_ABSTAIN_RE.search(_first_sentence(text)))
