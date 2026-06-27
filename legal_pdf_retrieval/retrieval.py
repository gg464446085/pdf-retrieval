from __future__ import annotations

import re
from pathlib import Path

from .index import HybridIndex
from .schemas import ArticleUnit, DocumentStatus, SearchResponse, SearchResult, SearchStatus
from .storage import iter_doc_dirs
from .utils import read_json, read_jsonl


MIN_MATCH_SCORE = 0.18


def insufficient_query(query: str) -> bool:
    value = query.strip()
    if len(value) < 2:
        return True
    if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", value):
        return True
    if value in {"这个怎么办", "怎么办", "这个", "那个", "？", "??", "？？？"}:
        return True
    return False


def _load_articles(doc_path: Path) -> list[ArticleUnit]:
    rows = read_jsonl(doc_path / "article_units.clean.jsonl")
    return [ArticleUnit.model_validate(row) for row in rows]


def _candidate_doc_dirs(doc_id: str | None, base_dir: str | Path | None) -> list[Path]:
    if doc_id:
        return [path for path in iter_doc_dirs(base_dir) if path.name == doc_id]
    return iter_doc_dirs(base_dir)


def _quality_status(doc_path: Path) -> DocumentStatus:
    report_path = doc_path / "quality_gate_report.json"
    if not report_path.exists():
        return DocumentStatus.BLOCKED
    report = read_json(report_path)
    return DocumentStatus(str(report.get("status", "blocked")))


def _reason(query: str, article: ArticleUnit, matched_terms: list[str]) -> str:
    if article.article_no and article.article_no in query:
        return f"问题中直接匹配 {article.article_no}。"
    if matched_terms:
        terms = "、".join(matched_terms[:5])
        return f"问题关键词与条文内容存在重合：{terms}。"
    if article.article_title:
        return f"问题语义与“{article.article_title}”相关。"
    return "混合检索和重排认为该条文与问题相关。"


def search(query: str, top_k: int = 5, doc_id: str | None = None, base_dir: str | Path | None = None) -> SearchResponse:
    trace: dict = {"doc_id": doc_id, "threshold": MIN_MATCH_SCORE}
    if insufficient_query(query):
        return SearchResponse(query=query, status=SearchStatus.INSUFFICIENT_QUERY, top_k=top_k, trace=trace)

    all_hits = []
    blocked_docs: list[str] = []
    for doc_path in _candidate_doc_dirs(doc_id, base_dir):
        status = _quality_status(doc_path)
        if status not in {DocumentStatus.SEARCHABLE, DocumentStatus.DEGRADED}:
            blocked_docs.append(doc_path.name)
            continue
        articles = _load_articles(doc_path)
        index = HybridIndex(articles)
        all_hits.extend(index.search(query, top_k=top_k))

    if not all_hits and blocked_docs:
        trace["blocked_docs"] = blocked_docs
        return SearchResponse(query=query, status=SearchStatus.BLOCKED, top_k=top_k, trace=trace)

    ranked = sorted(all_hits, key=lambda hit: hit.score, reverse=True)
    filtered = [hit for hit in ranked if hit.score >= MIN_MATCH_SCORE][:top_k]
    trace["candidate_count"] = len(ranked)
    trace["matched_count"] = len(filtered)

    if not filtered:
        return SearchResponse(query=query, status=SearchStatus.NO_MATCH, top_k=top_k, trace=trace)

    results = [
        SearchResult(
            rank=index + 1,
            unit_id=hit.article.unit_id,
            doc_title=hit.article.doc_title,
            law_name=hit.article.law_name,
            chapter=hit.article.chapter,
            section=hit.article.section,
            article_no=hit.article.article_no,
            article_title=hit.article.article_title,
            text_clean=hit.article.text_clean,
            page_start=hit.article.page_start,
            page_end=hit.article.page_end,
            source_pointer=hit.article.source_pointer,
            score=round(hit.score, 4),
            retrieval_sources={key: round(value, 4) for key, value in hit.sources.items()},
            match_reason=_reason(query, hit.article, hit.matched_terms),
        )
        for index, hit in enumerate(filtered)
    ]
    return SearchResponse(query=query, status=SearchStatus.MATCHED, top_k=top_k, results=results, trace=trace)


def get_article(unit_id: str, base_dir: str | Path | None = None) -> ArticleUnit | None:
    for doc_path in iter_doc_dirs(base_dir):
        for row in read_jsonl(doc_path / "article_units.clean.jsonl"):
            if row.get("unit_id") == unit_id:
                return ArticleUnit.model_validate(row)
    return None

