from __future__ import annotations

from collections import Counter

from pydantic import ValidationError

from .schemas import ArticleUnit, DocumentStatus, QualityReport


def pointer_report(articles: list[ArticleUnit]) -> dict:
    total = len(articles)
    valid = 0
    invalid_units: list[str] = []
    for article in articles:
        ok = bool(article.source_pointer) and all(ptr.page >= 1 and ptr.block_id and len(ptr.bbox) == 4 for ptr in article.source_pointer)
        if ok:
            valid += 1
        else:
            invalid_units.append(article.unit_id)
    return {
        "article_count": total,
        "valid_pointer_count": valid,
        "pointer_valid_rate": valid / total if total else 0.0,
        "invalid_units": invalid_units,
    }


def schema_report(rows: list[dict]) -> dict:
    total = len(rows)
    valid = 0
    errors: list[dict] = []
    for row in rows:
        try:
            ArticleUnit.model_validate(row)
            valid += 1
        except ValidationError as exc:
            errors.append({"unit_id": row.get("unit_id"), "errors": exc.errors()})
    return {"total": total, "valid": valid, "schema_valid_rate": valid / total if total else 0.0, "errors": errors}


def article_stats(articles: list[ArticleUnit]) -> dict:
    numbers = [article.article_no for article in articles if article.article_no]
    duplicates = [number for number, count in Counter(numbers).items() if count > 1]
    empty = [article.unit_id for article in articles if not article.text_clean.strip()]
    return {
        "article_count": len(articles),
        "article_duplicate_count": len(duplicates),
        "duplicates": duplicates,
        "unit_without_text": len(empty),
        "empty_units": empty,
    }


def quality_gate(doc_id: str, articles: list[ArticleUnit], index_count: int, eval_result: dict | None = None) -> QualityReport:
    schema_valid = 1.0
    stats = article_stats(articles)
    pointers = pointer_report(articles)
    index_consistency = 1.0 if index_count == len(articles) else 0.0
    issues: list[str] = []

    if not articles:
        issues.append("no_article_units")
    if stats["article_duplicate_count"]:
        issues.append("duplicate_article_no")
    if stats["unit_without_text"]:
        issues.append("unit_without_text")
    if pointers["pointer_valid_rate"] < 0.995:
        issues.append("pointer_valid_rate_below_threshold")
    if index_consistency < 1.0:
        issues.append("index_consistency_failed")

    status = DocumentStatus.SEARCHABLE if not issues else DocumentStatus.BLOCKED
    return QualityReport(
        doc_id=doc_id,
        status=status,
        schema_valid_rate=schema_valid,
        article_duplicate_count=stats["article_duplicate_count"],
        unit_without_text=stats["unit_without_text"],
        pointer_valid_rate=pointers["pointer_valid_rate"],
        index_consistency=index_consistency,
        recall_at_3=eval_result.get("recall_at_3") if eval_result else None,
        recall_at_5=eval_result.get("recall_at_5") if eval_result else None,
        no_match_precision=eval_result.get("no_match_precision") if eval_result else None,
        article_count=len(articles),
        issues=issues,
    )

