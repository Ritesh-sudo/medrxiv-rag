"""Normalize medRxiv API text.

The bioRxiv/medRxiv API returns abstracts with conversion artifacts:
  * `{middle dot}` (or a literal `·`) as the decimal point in Lancet-style abstracts: "91{middle dot}5%"
  * Greek letters as placeholders: "amyloid-{beta}", "IFN-{gamma}"
  * HTML entities: "&ge;150 days", "&lt;0.05"
  * Structured-abstract markers: "Abstract and keywordsO_ST_ABSBackgroundC_ST_ABSWith ...", list/figure
    markers (O_LI ... C_LI), and section headings glued to the next word ("MethodsMosquitoes were")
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


_SECTION_TITLE_RE = re.compile(r"O_ST_ABS\s*(.*?)\s*C_ST_ABS")
_MARKER_RE = re.compile(r"[OC]_(?:ST_ABS|LI|FIG|FIGURE|TBL|TABLE|FN|QD|SUP)")
_ABSTRACT_PREFIX_RE = re.compile(r"^\s*(?:Abstract and keywords|Abstract)\s*(?=[A-Z])")
_HEADINGS = (
    "Background|Introduction|Objectives?|Aims?|Purpose|Methods|Design|Setting|Participants|Interventions?|"
    "Results|Findings|Conclusions?|Interpretation|Discussion|Significance|Funding|Importance"
)
_GLUED_HEADING_RE = re.compile(r"(?<![A-Za-z])(" + _HEADINGS + r")(?=[A-Z](?:[a-z]|\s))")


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"\[\s*([≥≤±<>])\s*\]", r"\1", text)  # "[≥]150 days" -> "≥150 days"
    text = _SECTION_TITLE_RE.sub(lambda m: f" {m.group(1).strip()}: ", text)  # O_ST_ABSMethodsC_ST_ABS -> Methods:
    text = _MARKER_RE.sub(" ", text)
    text = _ABSTRACT_PREFIX_RE.sub("", text)
    text = _GLUED_HEADING_RE.sub(r"\1: ", text)  # "MethodsMosquitoes were" -> "Methods: Mosquitoes were"
    text = _DECIMAL_DOT_RE.sub(".", text)  # 91{middle dot}5 -> 91.5
    text = _LEFTOVER_DOT_RE.sub(" · ", text)  # separators that aren't decimals
    text = _GREEK_RE.sub(lambda m: m.group(1).lower(), text)  # amyloid-{beta} -> amyloid-beta
    return " ".join(text.split())
