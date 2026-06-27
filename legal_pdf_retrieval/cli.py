from __future__ import annotations

import argparse
import json
from pathlib import Path

from .ops import daily_report
from .pipeline import run_pipeline
from .retrieval import get_article, search
from .storage import artifact_path
from .utils import read_json


def _print(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="legal-pdf", description="法律 PDF 条文级结构化检索系统 MVP")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="运行 PDF -> ArticleUnit -> 索引 -> 质量门禁流水线")
    ingest.add_argument("pdf", type=Path)
    ingest.add_argument("--doc-id", default=None)
    ingest.add_argument("--data-dir", default=None)

    search_cmd = sub.add_parser("search", help="检索已发布文档")
    search_cmd.add_argument("query")
    search_cmd.add_argument("--doc-id", default=None)
    search_cmd.add_argument("--top-k", type=int, default=5)
    search_cmd.add_argument("--data-dir", default=None)

    quality = sub.add_parser("quality", help="查看质量门禁报告")
    quality.add_argument("doc_id")
    quality.add_argument("--data-dir", default=None)

    article = sub.add_parser("article", help="查看单条 ArticleUnit")
    article.add_argument("unit_id")
    article.add_argument("--data-dir", default=None)

    source = sub.add_parser("source", help="查看单条 ArticleUnit 的 source pointer")
    source.add_argument("unit_id")
    source.add_argument("--data-dir", default=None)

    report = sub.add_parser("daily-report", help="生成运维日报")
    report.add_argument("--data-dir", default=None)

    args = parser.parse_args(argv)

    if args.command == "ingest":
        _print(run_pipeline(args.pdf, doc_id=args.doc_id, base_dir=args.data_dir))
    elif args.command == "search":
        _print(search(args.query, top_k=args.top_k, doc_id=args.doc_id, base_dir=args.data_dir).model_dump(mode="json"))
    elif args.command == "quality":
        _print(read_json(artifact_path(args.doc_id, "quality_gate_report.json", args.data_dir)))
    elif args.command == "article":
        item = get_article(args.unit_id, args.data_dir)
        _print(item.model_dump(mode="json") if item else {"error": "article not found"})
    elif args.command == "source":
        item = get_article(args.unit_id, args.data_dir)
        _print({"unit_id": args.unit_id, "source_pointer": [ptr.model_dump(mode="json") for ptr in item.source_pointer]} if item else {"error": "article not found"})
    elif args.command == "daily-report":
        _print(daily_report(args.data_dir))

