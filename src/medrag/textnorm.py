"""Normalize medRxiv API text.

The bioRxiv/medRxiv API returns abstracts with conversion artifacts:
  * `{middle dot}` (or a literal `·`) as the decimal point in Lancet-style abstracts: "91{middle dot}5%"
  * Greek letters as placeholders: "amyloid-{beta}", "IFN-{gamma}"
  * HTML entities: "&ge;150 days", "&lt;0.05"
Left alone, "91{middle dot}5" is two numbers to BM25, the number checker, and the LLM.
"""

from __future__ import annotations

import html
import re

_DECIMAL_DOT_RE = re.compile(r"(?<=\d)\s*(?:\{middle dot\}|\{centered dot\}|·|⋅)\s*(?=\d)", re.I)
_LEFTOVER_DOT_RE = re.compile(r"\{(?:middle|centered) dot\}|·|⋅", re.I)
_GREEK = (
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau "
    "upsilon phi chi psi omega"
).split()
_GREEK_RE = re.compile(r"\{(" + "|".join(_GREEK) + r")\}", re.I)


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = _DECIMAL_DOT_RE.sub(".", text)  # 91{middle dot}5 -> 91.5
    text = _LEFTOVER_DOT_RE.sub(" · ", text)  # separators that aren't decimals
    text = _GREEK_RE.sub(lambda m: m.group(1).lower(), text)  # amyloid-{beta} -> amyloid-beta
    return " ".join(text.split())
