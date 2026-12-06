"""Command-line interface: `medrag <command>` (or `python -m medrag <command>`)."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from .config import load_config

_NOISY = ("httpx", "httpcore", "urllib3", "huggingface_hub", "transformers", "sentence_transformers", "chromadb")


class _QuietThirdParty(logging.Filter):
    """Drop INFO/DEBUG chatter from HTTP and model-loading libraries; keep their warnings."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING or not record.name.startswith(_NOISY)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="medrag", description="Hybrid, cited, abstaining RAG over medRxiv.")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ingest", help="download medRxiv metadata + abstracts")
    sub.add_parser("index", help="chunk, embed, and write the Chroma + BM25 stores")
    sub.add_parser("check-eval", help="verify gold DOIs and reference numbers exist in the corpus")
    ask = sub.add_parser("ask", help="answer one question")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true", help="print the full response as JSON")
    sub.add_parser("retrieval-eval", help="BM25 vs dense vs hybrid vs +rerank ablation (no LLM)")
    sub.add_parser("calibrate", help="sweep the abstention-gate threshold")
    pe = sub.add_parser("prompt-experiment", help="compare prompt variants on the hard question subset")
    pe.add_argument("--variants", default="v1,v2,v3,evidence")
    ev = sub.add_parser("eval", help="end-to-end eval with RAGAS")
    ev.add_argument("--limit", type=int, default=None)
    ev.add_argument("--skip-ragas", action="store_true")
    sub.add_parser("readme", help="write the latest results into README.md")
    sv = sub.add_parser("serve", help="start the local web UI")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(message)s")
    # huggingface_hub / transformers reset their own logger levels on import, so filter at the handler.
    for handler in logging.getLogger().handlers:
        handler.addFilter(_QuietThirdParty())
    cfg = load_config(args.config)

    if args.cmd == "ingest":
        from .ingest import run_ingest

        run_ingest(cfg)
    elif args.cmd == "index":
        from .indexing import run_index
        from .models import get_embeddings

        run_index(cfg, get_embeddings(cfg.embeddings))
    elif args.cmd == "check-eval":
        from .evaluation import check_eval_set

        problems = check_eval_set(cfg)
        for prob in problems:
            print("WARN", prob)
        print(f"{len(problems)} problem(s)")
        return 1 if any("not in corpus" in x for x in problems) else 0
    elif args.cmd == "ask":
        from .pipeline import RAGPipeline

        resp = RAGPipeline.from_config(cfg).answer(args.question)
        print(json.dumps(resp.to_dict(), indent=2) if args.json else resp.render())
    elif args.cmd == "retrieval-eval":
        from .evaluation import run_retrieval_ablation

        from .reporting import ablation_tables

        print(ablation_tables(run_retrieval_ablation(cfg)))
    elif args.cmd == "calibrate":
        from .evaluation import run_calibration

        payload = run_calibration(cfg)
        print("best F1:", payload["best_f1"])
        print("max threshold with zero false declines:", payload["max_zero_false_decline"])
    elif args.cmd == "prompt-experiment":
        from .evaluation import run_prompt_experiment
        from .reporting import prompt_experiment_table

        payload = run_prompt_experiment(cfg, [v.strip() for v in args.variants.split(",") if v.strip()])
        print(prompt_experiment_table(payload))
    elif args.cmd == "eval":
        from .evaluation import run_eval
        from .reporting import summary_markdown

        metrics = run_eval(cfg, limit=args.limit, skip_ragas=args.skip_ragas)
        print(summary_markdown(metrics))
    elif args.cmd == "serve":
        from .web.app import serve

        serve(cfg, host=args.host, port=args.port)
    elif args.cmd == "readme":
        from .reporting import update_readme

        print("README updated" if update_readme(cfg) else "README unchanged (no results yet?)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
