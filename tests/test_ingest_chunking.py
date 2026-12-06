from medrag.chunking import chunk_papers
from medrag.config import Config
from medrag.ingest import dedupe_latest, extract_jats_body, load_corpus, parse_record, run_ingest

REC = {
    "doi": "10.1101/2025.01.01.25000001", "title": "  A  title ", "authors": "X, Y.; Z, W.",
    "date": "2025-03-01", "version": "2", "category": "epidemiology", "license": "cc_by",
    "abstract": "Some   abstract text.", "jatsxml": "", "published": "NA",
}


def test_parse_record_cleans_and_types():
    p = parse_record(REC)
    assert p.title == "A title" and p.abstract == "Some abstract text."
    assert p.version == 2 and p.published == ""
    assert p.url == "https://www.medrxiv.org/content/10.1101/2025.01.01.25000001v2"


def test_parse_record_skips_empty_abstract():
    assert parse_record({**REC, "abstract": ""}) is None


def test_dedupe_keeps_latest_version():
    v1, v3 = parse_record({**REC, "version": "1"}), parse_record({**REC, "version": "3"})
    out = dedupe_latest([v1, v3, parse_record(REC)])
    assert len(out) == 1 and out[0].version == 3


def test_jats_body_extraction():
    xml = "<article><body><sec><title>Methods</title><p>We did <i>things</i>.</p></sec></body></article>"
    assert extract_jats_body(xml) == "Methods\nWe did things."


class FakeClient:
    def fetch_interval(self, start, end, category=None):
        return [REC, {**REC, "version": "1"}] if category == "epidemiology" else []

    def fetch_doi(self, doi):
        return [{**REC, "doi": doi, "version": "1"}]

    def fetch_full_text(self, url):
        return ""


def test_run_ingest_writes_corpus_and_manifest(tmp_path):
    extra = tmp_path / "extra.csv"
    extra.write_text("doi,title_short\n10.1101/2025.02.02.25000002,x\n")
    cfg = Config.model_validate({"data": {
        "categories": ["epidemiology", "infectious_diseases"], "extra_dois_file": str(extra),
        "corpus_path": str(tmp_path / "c.jsonl"), "manifest_path": str(tmp_path / "m.csv"), "request_delay_s": 0}})
    papers = run_ingest(cfg, client=FakeClient())
    assert {p.doi for p in papers} == {REC["doi"], "10.1101/2025.02.02.25000002"}
    assert len(load_corpus(cfg.data.corpus_path)) == 2
    assert (tmp_path / "m.csv").read_text().startswith("doi,version,date")


def test_chunks_carry_citation_metadata(papers):
    chunks = chunk_papers(papers, chunk_size=200, chunk_overlap=40)
    ids = [c.metadata["chunk_id"] for c in chunks]
    assert len(ids) == len(set(ids))
    for c in chunks:
        assert c.page_content.startswith("Title: ")
        assert {"doi", "title", "url", "date", "version"} <= c.metadata.keys()
    assert chunks[0].metadata["authors"].endswith("et al.")


def test_normalize_api_artifacts():
    from medrag.textnorm import normalize_text

    raw = "VE was 91{middle dot}5% in amyloid-{beta} &ge;150 days; A {middle dot} B"
    assert normalize_text(raw) == "VE was 91.5% in amyloid-beta ≥150 days; A · B"
    p = parse_record({**REC, "abstract": "OR 2{middle dot}12 for IFN-{gamma}"})
    assert p.abstract == "OR 2.12 for IFN-gamma"


def test_typical_abstract_is_one_chunk():
    from medrag.config import ChunkingConfig

    c = ChunkingConfig()
    p = parse_record({**REC, "abstract": ("Stool neutralization was 51.8% at 4 weeks and 90.0% at 8 weeks. " * 21)[:1400]})
    assert len(chunk_papers([p], c.chunk_size, c.chunk_overlap)) == 1


def test_cli_filter_drops_http_info_keeps_warnings():
    import logging

    from medrag.cli import _QuietThirdParty

    f = _QuietThirdParty()
    mk = lambda name, lvl: logging.LogRecord(name, lvl, "", 0, "m", None, None)
    assert not f.filter(mk("httpx", logging.INFO))
    assert f.filter(mk("httpx", logging.WARNING))
    assert f.filter(mk("medrag.ingest", logging.INFO))
