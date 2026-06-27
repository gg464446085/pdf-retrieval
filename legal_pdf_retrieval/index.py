from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from .schemas import ArticleUnit


TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(text.lower()):
        value = match.group(0)
        if re.fullmatch(r"[\u4e00-\u9fff]+", value):
            tokens.extend(value)
            tokens.extend(value[i : i + 2] for i in range(max(0, len(value) - 1)))
        else:
            tokens.append(value)
    return [token for token in tokens if token.strip()]


@dataclass
class SearchHit:
    article: ArticleUnit
    score: float
    sources: dict[str, float]
    matched_terms: list[str]


class HybridIndex:
    def __init__(self, articles: list[ArticleUnit]):
        self.articles = articles
        self.doc_tokens = [tokenize(article.text_index) for article in articles]
        self.doc_term_counts = [Counter(tokens) for tokens in self.doc_tokens]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]
        self.avgdl = sum(self.doc_lengths) / max(len(self.doc_lengths), 1)
        df: dict[str, int] = defaultdict(int)
        for tokens in self.doc_tokens:
            for token in set(tokens):
                df[token] += 1
        n_docs = max(len(articles), 1)
        self.idf = {term: math.log(1 + (n_docs - count + 0.5) / (count + 0.5)) for term, count in df.items()}

    def bm25_scores(self, query_tokens: list[str]) -> list[float]:
        k1 = 1.5
        b = 0.75
        scores: list[float] = []
        for counts, doc_len in zip(self.doc_term_counts, self.doc_lengths):
            score = 0.0
            for term in query_tokens:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                denom = tf + k1 * (1 - b + b * doc_len / max(self.avgdl, 1))
                score += self.idf.get(term, 0.0) * (tf * (k1 + 1) / denom)
            scores.append(score)
        return scores

    def vector_score(self, query_counts: Counter[str], doc_counts: Counter[str]) -> float:
        if not query_counts or not doc_counts:
            return 0.0
        dot = sum(weight * doc_counts.get(term, 0) for term, weight in query_counts.items())
        q_norm = math.sqrt(sum(weight * weight for weight in query_counts.values()))
        d_norm = math.sqrt(sum(weight * weight for weight in doc_counts.values()))
        return dot / (q_norm * d_norm) if q_norm and d_norm else 0.0

    def field_score(self, query: str, article: ArticleUnit, query_tokens: set[str]) -> float:
        score = 0.0
        fields = [article.article_no, article.article_title, article.chapter, article.section, article.law_name]
        joined = " ".join(fields)
        if article.article_no and article.article_no in query:
            score += 1.0
        field_tokens = set(tokenize(joined))
        if field_tokens:
            score += min(len(query_tokens & field_tokens) / max(len(query_tokens), 1), 1.0)
        return min(score, 1.0)

    def search(self, query: str, top_k: int = 5) -> list[SearchHit]:
        query_tokens = tokenize(query)
        query_counts = Counter(query_tokens)
        query_set = set(query_tokens)
        bm25 = self.bm25_scores(query_tokens)
        max_bm25 = max(bm25) if bm25 else 0.0
        hits: list[SearchHit] = []

        for idx, article in enumerate(self.articles):
            bm25_norm = bm25[idx] / max_bm25 if max_bm25 else 0.0
            vector = self.vector_score(query_counts, self.doc_term_counts[idx])
            field = self.field_score(query, article, query_set)
            score = 0.55 * bm25_norm + 0.30 * vector + 0.15 * field
            matched = sorted(query_set & set(self.doc_tokens[idx]), key=len, reverse=True)[:12]
            if score > 0:
                hits.append(SearchHit(article=article, score=score, sources={"bm25": bm25_norm, "vector": vector, "field": field}, matched_terms=matched))
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:top_k]


def build_index_manifests(doc_id: str, articles: list[ArticleUnit]) -> tuple[dict, dict]:
    idx = HybridIndex(articles)
    bm25 = {
        "doc_id": doc_id,
        "method": "bm25_in_memory_v0",
        "article_count": len(articles),
        "avg_doc_length": idx.avgdl,
        "term_count": len(idx.idf),
    }
    vector = {
        "doc_id": doc_id,
        "method": "token_counter_cosine_v0",
        "article_count": len(articles),
        "dimension": "sparse_terms",
    }
    return bm25, vector

