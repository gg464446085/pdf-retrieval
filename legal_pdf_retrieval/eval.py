from __future__ import annotations

from pathlib import Path

from .index import HybridIndex
from .schemas import ArticleUnit


def generate_eval_set(articles: list[ArticleUnit], limit: int = 20) -> list[dict]:
    rows: list[dict] = []
    for article in articles[:limit]:
        if article.article_no:
            rows.append({"query": article.article_no, "expected_unit_id": article.unit_id, "type": "article_no"})
        if article.article_title:
            rows.append({"query": article.article_title, "expected_unit_id": article.unit_id, "type": "article_title"})
        else:
            snippet = article.text_clean[:18]
            if snippet:
                rows.append({"query": snippet, "expected_unit_id": article.unit_id, "type": "content"})
    rows.append({"query": "明天天气预报下雨吗", "expected_status": "no_match", "type": "negative"})
    return rows


def run_eval(articles: list[ArticleUnit], eval_set: list[dict]) -> dict:
    index = HybridIndex(articles)
    total_positive = 0
    recall3 = 0
    recall5 = 0
    negatives = 0
    negative_ok = 0
    details: list[dict] = []

    for case in eval_set:
        hits = index.search(case["query"], top_k=5)
        if "expected_unit_id" in case:
            total_positive += 1
            top3 = [hit.article.unit_id for hit in hits[:3]]
            top5 = [hit.article.unit_id for hit in hits[:5]]
            ok3 = case["expected_unit_id"] in top3
            ok5 = case["expected_unit_id"] in top5
            recall3 += int(ok3)
            recall5 += int(ok5)
            details.append({"query": case["query"], "expected": case["expected_unit_id"], "top3": top3, "recall3": ok3, "recall5": ok5})
        else:
            negatives += 1
            top_score = hits[0].score if hits else 0.0
            ok = top_score < 0.18
            negative_ok += int(ok)
            details.append({"query": case["query"], "expected_status": "no_match", "top_score": top_score, "ok": ok})

    return {
        "positive_count": total_positive,
        "negative_count": negatives,
        "recall_at_3": recall3 / total_positive if total_positive else None,
        "recall_at_5": recall5 / total_positive if total_positive else None,
        "no_match_precision": negative_ok / negatives if negatives else None,
        "details": details,
    }

