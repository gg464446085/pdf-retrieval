from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    SEARCHABLE = "searchable"
    BLOCKED = "blocked"
    DEGRADED = "degraded"


class SearchStatus(str, Enum):
    MATCHED = "matched"
    NO_MATCH = "no_match"
    OUT_OF_SCOPE = "out_of_scope"
    INSUFFICIENT_QUERY = "insufficient_query"
    BLOCKED = "blocked"
    DEGRADED = "degraded"


BlockLabel = Literal[
    "doc_title",
    "chapter_title",
    "section_title",
    "article_start",
    "article_continuation",
    "table",
    "header",
    "footer",
    "toc",
    "other",
]


class SourcePointer(StrictModel):
    page: int = Field(ge=1)
    block_id: str
    bbox: list[float] = Field(min_length=4, max_length=4)
    span_start: int | None = None
    span_end: int | None = None


class PageBlock(StrictModel):
    doc_id: str
    page: int = Field(ge=1)
    block_id: str
    text: str
    bbox: list[float] = Field(min_length=4, max_length=4)
    block_type: str = "text"
    span_start: int | None = None
    span_end: int | None = None


class ClassifiedBlock(PageBlock):
    label: BlockLabel
    confidence: float = Field(ge=0, le=1)
    reason: str = ""


class CleaningInfo(StrictModel):
    status: Literal["pending", "accepted", "rejected", "low_confidence"] = "pending"
    edit_count: int = Field(default=0, ge=0)
    edit_ratio: float = Field(default=0.0, ge=0)
    high_risk_edit_count: int = Field(default=0, ge=0)
    patches: list[dict[str, Any]] = Field(default_factory=list)


class ArticleUnit(StrictModel):
    unit_id: str
    doc_id: str
    doc_title: str = ""
    law_name: str = ""
    chapter: str = ""
    section: str = ""
    article_no: str
    article_no_num: int | None = None
    article_title: str = ""
    text_raw: str
    text_norm: str = ""
    text_clean: str = ""
    text_index: str = ""
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    source_pointer: list[SourcePointer] = Field(default_factory=list)
    content_hash: str = ""
    cleaning: CleaningInfo = Field(default_factory=CleaningInfo)
    pipeline_version: str = "parse_v0.1.0"


class QualityReport(StrictModel):
    doc_id: str
    status: DocumentStatus
    schema_valid_rate: float
    article_duplicate_count: int
    unit_without_text: int
    pointer_valid_rate: float
    index_consistency: float
    recall_at_3: float | None = None
    recall_at_5: float | None = None
    no_match_precision: float | None = None
    article_count: int
    issues: list[str] = Field(default_factory=list)


class SearchRequest(StrictModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
    doc_id: str | None = None


class SearchResult(StrictModel):
    rank: int
    unit_id: str
    doc_title: str
    law_name: str = ""
    chapter: str = ""
    section: str = ""
    article_no: str
    article_title: str = ""
    text_clean: str
    page_start: int
    page_end: int
    source_pointer: list[SourcePointer] = Field(default_factory=list)
    score: float
    retrieval_sources: dict[str, float] = Field(default_factory=dict)
    match_reason: str
    notice: str = "本结果仅为相关条文检索，不构成法律意见。"


class SearchResponse(StrictModel):
    query: str
    status: SearchStatus
    top_k: int
    results: list[SearchResult] = Field(default_factory=list)
    trace: dict[str, Any] = Field(default_factory=dict)

