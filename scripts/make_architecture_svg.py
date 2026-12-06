"""Generate docs/architecture.svg. Run: python scripts/make_architecture_svg.py

Hand-placed layout (no graph library) so the diagram stays legible at GitHub's README width:
three lanes (build the index, answer a question, evaluate), 14-22px type, one palette shared
with the web UI. White background so it reads in GitHub's dark mode too.
"""

from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1400, 1136
FONT = "Atkinson Hyperlegible, Helvetica Neue, Helvetica, Arial, sans-serif"
INK, MUTED, LINE = "#17252C", "#55666B", "#B7C7C3"
TEAL, TEAL_SOFT = "#0E6B63", "#E1EFEC"
AMBER, AMBER_SOFT, AMBER_LINE = "#7A4A00", "#FBEFD9", "#C98A2B"
LANE_BG, ARROW = "#F4F7F6", "#4A5A60"

STYLES = {
    "step": dict(fill="#FFFFFF", stroke=LINE, sw=1.5, title=INK),
    "model": dict(fill="#FFFFFF", stroke=TEAL, sw=2.2, title=TEAL),
    "store": dict(fill=TEAL_SOFT, stroke=TEAL, sw=1.5, title=TEAL),
    "gate": dict(fill=AMBER_SOFT, stroke=AMBER_LINE, sw=1.5, title=AMBER),
    "answer": dict(fill=TEAL, stroke=TEAL, sw=1.5, title="#FFFFFF", text="#E6F2EF"),
}

out: list[str] = []


def text(x, y, s, size=14, weight=400, color=MUTED, anchor="start"):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" '
               f'text-anchor="{anchor}">{escape(s)}</text>')


def box(x, y, w, h, title, lines=(), kind="step", center=False):
    st = STYLES[kind]
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{st["fill"]}" '
               f'stroke="{st["stroke"]}" stroke-width="{st["sw"]}"/>')
    n = 1 + len(lines)
    block = 22 + 20 * (n - 1)
    ty = y + (h - block) / 2 + 16
    tx, anchor = (x + w / 2, "middle") if center else (x + 16, "start")
    text(tx, ty, title, 17, 700, st["title"], anchor)
    for i, line in enumerate(lines):
        text(tx, ty + 22 + 20 * i, line, 14, 400, st.get("text", MUTED), anchor)


def arrow(points, label=None, label_at=None, dashed=False, color=ARROW):
    d = "M " + " L ".join(f"{px} {py}" for px, py in points)
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    marker = "url(#head-amber)" if color == AMBER_LINE else "url(#head)"
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.8"{dash} marker-end="{marker}"/>')
    if label:
        lx, ly = label_at
        text(lx, ly, label, 13, 400, color if color != ARROW else MUTED)


def lane(y, h, title):
    out.append(f'<rect x="24" y="{y}" width="{W - 48}" height="{h}" rx="16" fill="{LANE_BG}" stroke="#D3DDDA"/>')
    text(56, y + 38, title, 21, 700, INK)


# ---------------------------------------------------------------- lane 1: build the index
lane(24, 236, "Build the index (once)")
X = [56, 318, 580, 842, 1104]   # five columns, 222 wide, 40 gap
CW = 222
box(X[0], 84, CW, 140, "medRxiv API", ["249 preprints: infectious", "diseases and epidemiology,", "posted March 2025"])
box(X[1], 84, CW, 140, "Clean and dedupe", ["latest version per DOI", "fix API text artifacts", "manifest.csv: reports used"])
box(X[2], 84, CW, 140, "Chunk", ["1,600 chars, 200 overlap", "about one abstract each", "title on every chunk"])
box(X[3], 84, CW, 66, "Chroma vector store", ["bge-small-en-v1.5"], kind="store")
box(X[3], 158, CW, 66, "BM25 index", ["biomedical tokenizer"], kind="store")
# colour key
text(X[4] + 4, 104, "Key", 15, 700, INK)
for i, (kind, label) in enumerate([("model", "runs a model"), ("store", "stored index"),
                                   ("gate", "safety gate or decline"), ("answer", "what the user gets")]):
    st = STYLES[kind]
    ky = 120 + 26 * i
    out.append(f'<rect x="{X[4] + 4}" y="{ky}" width="26" height="16" rx="4" fill="{st["fill"]}" '
               f'stroke="{st["stroke"]}" stroke-width="{st["sw"]}"/>')
    text(X[4] + 40, ky + 13, label, 14, 400, MUTED)
for a, b in ((0, 1), (1, 2)):
    arrow([(X[a] + CW, 154), (X[b] - 4, 154)])
arrow([(X[2] + CW, 140), (X[3] - 4, 117)])
arrow([(X[2] + CW, 168), (X[3] - 4, 191)])

# ---------------------------------------------------------------- lane 2: answer a question
lane(284, 584, "Answer a question")
for i, line in enumerate([
    "Hybrid search finds candidates, a",
    "cross-encoder re-ranks them, the LLM",
    "answers only from the top five, and",
    "safety checks decide what is returned.",
]):
    text(56, 356 + 24 * i, line, 15.5, 400, MUTED)

box(X[2], 368, CW, 96, "Question", ["web UI or CLI"])
box(X[3], 344, CW, 66, "Meaning search", ["embeddings, top 20"], kind="model")
box(X[3], 420, CW, 66, "Keyword search", ["BM25, top 20"], kind="step")
box(X[4], 368, CW, 96, "Rank fusion (RRF)", ["merge by rank, k = 60", "top 20 candidates"])
arrow([(X[3] + CW / 2, 228), (X[3] + CW / 2, 340)], dashed=True, color=TEAL)
text(X[3] + CW / 2 + 10, 300, "queried per question", 13, 400, TEAL)
arrow([(X[2] + CW, 404), (X[3] - 4, 380)])
arrow([(X[2] + CW, 428), (X[3] - 4, 452)])
arrow([(X[3] + CW, 377), (X[4] - 4, 404)])
arrow([(X[3] + CW, 453), (X[4] - 4, 428)])

# wrap to row B
RB = 536
arrow([(X[4] + CW / 2, 464), (X[4] + CW / 2, 502), (X[0] + CW / 2, 502), (X[0] + CW / 2, RB - 4)])

box(X[0], RB, CW, 112, "Re-ranker", ["cross-encoder:", "bge-reranker-base", "keeps top 5 + scores"], kind="model")
box(X[1], RB, CW, 112, "Gate 1: relevance", ["top re-ranker score", "at least 0.3?"], kind="gate")
box(X[2], RB, CW, 112, "LLM answer", ["qwen2.5:7b via Ollama", "cites excerpts as [n]", "or declines"], kind="model")
box(X[3], RB, CW * 2 + 40, 112, "Safety checks", [
    "Gate 2: the model did not decline or flag medical advice",
    "Gate 3: at least one valid [n] citation",
    "Number check: every number is in a cited paper, else warn",
], kind="gate")
for a in range(3):
    arrow([(X[a] + CW, RB + 56), (X[a + 1] - 4, RB + 56)])
text(X[1] + CW + 6, RB + 48, "yes", 13, 400, MUTED)

# row C: outcomes
RC = 708
box(X[0], RC, X[3] + 60 - X[0], 136, "Decline, with the reason", [
    "Not covered by the preprints (Gate 1, LLM never called)",
    "Not stated in the closest excerpts",
    "Personal medical advice: referral to a clinician instead",
    "No traceable citation: the answer is withheld",
], kind="gate")
box(X[3] + 100, RC, X[4] + CW - X[3] - 100, 136, "Answer and sources", [
    "every claim cites [n], which maps",
    "to the preprint's title, DOI and link",
    "numbers highlighted in the web UI",
], kind="answer")
arrow([(X[1] + CW / 2, RB + 112), (X[1] + CW / 2, RC - 4)], label="score below 0.3", label_at=(X[1] + CW / 2 + 10, RB + 140),
      color=AMBER_LINE)
arrow([(X[3] + 30, RB + 112), (X[3] + 30, RC - 4)], label="fails gate 2 or 3", label_at=(X[3] + 40, RB + 140), color=AMBER_LINE)
arrow([(X[4] + CW / 2 + 20, RB + 112), (X[4] + CW / 2 + 20, RC - 4)], label="passes", label_at=(X[4] + CW / 2 + 30, RB + 140))

# ---------------------------------------------------------------- lane 3: evaluate
lane(892, 220, "Evaluate")
EY = 950
box(X[0], EY, CW, 130, "Eval set", ["105 questions on 72", "real abstracts, 11 types", "33 must be declined"])
box(X[1], EY, CW, 130, "Run the pipeline", ["medrag eval", "same code path as", "the web UI"])
box(X[2], EY, CW, 130, "Deterministic checks", ["declines, citations,", "key numbers, claims,", "ungrounded numbers"])
box(X[3], EY, CW, 130, "RAGAS", ["local Ollama judge:", "faithfulness, relevancy,", "context precision, recall"], kind="model")
box(X[4], EY, CW, 130, "Reports", ["summary, successful and", "failed answers, retrieval", "ablation, README block"])
for a in range(4):
    arrow([(X[a] + CW, EY + 65), (X[a + 1] - 4, EY + 65)])

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" role="img" aria-labelledby="t d">
<title id="t">medrxiv-rag architecture</title>
<desc id="d">Three stages. Build the index: medRxiv API, clean and dedupe, chunk, then a Chroma vector store and a BM25 index. Answer a question: meaning and keyword search, rank fusion, cross-encoder re-ranking, a relevance gate, the LLM, safety checks, then either an answer with sources or a decline with a reason. Evaluate: 105 questions, the pipeline, deterministic checks, RAGAS, reports.</desc>
<defs>
  <marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{ARROW}"/></marker>
  <marker id="head-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{AMBER_LINE}"/></marker>
</defs>
<rect width="{W}" height="{H}" fill="#FFFFFF"/>
{chr(10).join(out)}
</svg>
'''
dst = Path(__file__).resolve().parents[1] / "docs" / "architecture.svg"
dst.write_text(svg)
print(f"wrote {dst}")
