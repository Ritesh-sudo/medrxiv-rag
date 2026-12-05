"""Download medRxiv preprint metadata + abstracts from the public bioRxiv/medRxiv API.

API docs: https://api.biorxiv.org/  (no key required)

  /details/medrxiv/{start}/{end}/{cursor}/json?category=...   -> paged, 100 per page
  /details/medrxiv/{doi}/na/json                               -> every version of one DOI
"""

from __future__ import annotations

import csv
import json
import logging
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

import requests

from .config import Config
from .textnorm import normalize_text

log = logging.getLogger(__name__)

API_BASE = "https://api.biorxiv.org/details/medrxiv"
USER_AGENT = "medrxiv-rag/0.1 (research portfolio project)"


@dataclass
class Paper:
    doi: str
    version: int
    title: str
    authors: str
    date: str
    category: str
    license: str
    abstract: str
    jatsxml: str = ""
    published: str = ""
    full_text: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def url(self) -> str:
        return f"https://www.medrxiv.org/content/{self.doi}v{self.version}"

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        d["url"] = self.url
        return d

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "Paper":
        d = {k: v for k, v in d.items() if k != "url"}
        return cls(**d)


def _clean(text: str | None) -> str:
    return normalize_text(text)


def parse_record(rec: dict[str, Any]) -> Paper | None:
    """Turn one API `collection` entry into a Paper (None if it has no abstract)."""
    abstract = _clean(rec.get("abstract"))
    title = _clean(rec.get("title"))
    if not abstract or not title:
        return None
    try:
        version = int(rec.get("version", 1))
    except (TypeError, ValueError):
        version = 1
    published = rec.get("published") or ""
    return Paper(
        doi=_clean(rec.get("doi")),
        version=version,
        title=title,
        authors=_clean(rec.get("authors")),
        date=_clean(rec.get("date")),
        category=_clean(rec.get("category")),
        license=_clean(rec.get("license")),
        abstract=abstract,
        jatsxml=_clean(rec.get("jatsxml")),
        published="" if published == "NA" else _clean(published),
    )


def dedupe_latest(papers: Iterable[Paper]) -> list[Paper]:
    """Keep only the highest version of each DOI."""
    best: dict[str, Paper] = {}
    for p in papers:
        cur = best.get(p.doi)
        if cur is None or p.version > cur.version:
            best[p.doi] = p
    return sorted(best.values(), key=lambda p: (p.date, p.doi))


class MedRxivClient:
    def __init__(self, delay_s: float = 0.5, timeout_s: float = 30.0, retries: int = 4):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.delay_s = delay_s
        self.timeout_s = timeout_s
        self.retries = retries

    def _get(self, url: str, params: dict[str, str] | None = None) -> requests.Response:
        last_err: Exception | None = None
        for attempt in range(self.retries):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout_s)
                if resp.status_code == 200:
                    return resp
                last_err = RuntimeError(f"HTTP {resp.status_code} for {resp.url}")
            except requests.RequestException as e:  # network hiccup
                last_err = e
            time.sleep(2**attempt)
        raise RuntimeError(f"GET failed after {self.retries} attempts: {url}") from last_err

    def fetch_interval(self, start: str, end: str, category: str | None = None) -> list[dict]:
        """All records posted in [start, end], optionally filtered by category."""
        cursor, out = 0, []
        params = {"category": category} if category else None
        while True:
            data = self._get(f"{API_BASE}/{start}/{end}/{cursor}/json", params).json()
            msg = (data.get("messages") or [{}])[0]
            coll = data.get("collection") or []
            if msg.get("status") != "ok" or not coll:
                break
            out.extend(coll)
            total = int(msg.get("total", 0) or 0)
            cursor += int(msg.get("count", len(coll)) or len(coll))
            log.info("  %s %s: %d/%d", category or "all", f"{start}..{end}", cursor, total)
            if cursor >= total:
                break
            time.sleep(self.delay_s)
        return out

    def fetch_doi(self, doi: str) -> list[dict]:
        data = self._get(f"{API_BASE}/{doi}/na/json").json()
        return data.get("collection") or []

    def fetch_full_text(self, jatsxml_url: str) -> str:
        """Best-effort body text from medRxiv JATS XML. Returns '' on any failure."""
        if not jatsxml_url:
            return ""
        try:
            resp = self.session.get(jatsxml_url, timeout=self.timeout_s)
            if resp.status_code != 200 or not resp.text.lstrip().startswith("<"):
                return ""
            return extract_jats_body(resp.text)
        except Exception:  # noqa: BLE001 - full text is optional
            return ""


def extract_jats_body(xml_text: str) -> str:
    root = ET.fromstring(xml_text)
    body = root.find(".//body")
    if body is None:
        return ""
    sections = []
    for sec in body.iter("sec"):
        title_el = sec.find("title")
        paras = [_clean("".join(p.itertext())) for p in sec.findall("p")]
        paras = [p for p in paras if p]
        if paras:
            heading = _clean("".join(title_el.itertext())) if title_el is not None else ""
            sections.append((heading + "\n" if heading else "") + "\n".join(paras))
    return "\n\n".join(sections)


def read_extra_dois(path: str | None) -> list[str]:
    if not path or not Path(path).exists():
        return []
    with open(path, newline="") as f:
        return [row["doi"].strip() for row in csv.DictReader(f) if row.get("doi", "").strip()]


def write_manifest(papers: list[Paper], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["doi", "version", "date", "category", "license", "title", "url", "published"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for p in papers:
            w.writerow({c: getattr(p, c) for c in cols})


def save_corpus(papers: list[Paper], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for p in papers:
            f.write(json.dumps(p.to_json(), ensure_ascii=False) + "\n")


def load_corpus(path: str | Path) -> list[Paper]:
    with Path(path).open() as f:
        return [Paper.from_json(json.loads(line)) for line in f if line.strip()]


def run_ingest(cfg: Config, client: MedRxivClient | None = None) -> list[Paper]:
    d = cfg.data
    client = client or MedRxivClient(delay_s=d.request_delay_s)
    records: list[dict] = []
    for cat in d.categories or [None]:
        log.info("Fetching medRxiv %s..%s category=%s", d.start_date, d.end_date, cat)
        records.extend(client.fetch_interval(d.start_date, d.end_date, cat))

    extra = read_extra_dois(d.extra_dois_file)
    if extra:
        log.info("Fetching %d extra DOIs from %s", len(extra), d.extra_dois_file)
    for doi in extra:
        records.extend(client.fetch_doi(doi))
        time.sleep(d.request_delay_s)

    papers = dedupe_latest(p for p in (parse_record(r) for r in records) if p)
    missing = sorted(set(extra) - {p.doi for p in papers})
    if missing:
        log.warning("Extra DOIs not found via API: %s", ", ".join(missing))

    if d.full_text:
        got = 0
        for p in papers:
            p.full_text = client.fetch_full_text(p.jatsxml)
            got += bool(p.full_text)
            time.sleep(d.request_delay_s)
        log.info("Full text retrieved for %d/%d papers", got, len(papers))

    save_corpus(papers, d.corpus_path)
    write_manifest(papers, d.manifest_path)
    log.info("Saved %d papers -> %s (manifest: %s)", len(papers), d.corpus_path, d.manifest_path)
    return papers
