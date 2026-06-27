from __future__ import annotations

import re
from collections import Counter

from .cleaning import normalize_text
from .schemas import ArticleUnit, ClassifiedBlock, CleaningInfo, PageBlock, SourcePointer
from .utils import stable_hash


ARTICLE_RE = re.compile(r"^(第[零〇一二三四五六七八九十百千万亿两\d]+条)(?:[\s　:：、.．]*(.*))?$")
CHAPTER_RE = re.compile(r"^第[零〇一二三四五六七八九十百千万亿两\d]+[编章节部分].{0,50}$")
SECTION_RE = re.compile(r"^第[零〇一二三四五六七八九十百千万亿两\d]+(?:分编|节).{0,50}$")
TOC_RE = re.compile(r"(\.{2,}|…{2,}|\s+[0-9]{1,4}$)")

CN_NUM = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_UNIT = {"十": 10, "百": 100, "千": 1000, "万": 10000, "亿": 100000000}


def chinese_number_to_int(value: str) -> int | None:
    value = value.replace("第", "").replace("条", "")
    if value.isdigit():
        return int(value)
    total = 0
    section = 0
    number = 0
    for char in value:
        if char in CN_NUM:
            number = CN_NUM[char]
        elif char in CN_UNIT:
            unit = CN_UNIT[char]
            if unit >= 10000:
                section = (section + number) * unit
                total += section
                section = 0
            else:
                section += (number or 1) * unit
            number = 0
        else:
            return None
    return total + section + number


def _norm_for_repeat(text: str) -> str:
    return re.sub(r"\s+", "", text)


def classify_blocks(blocks: list[PageBlock]) -> list[ClassifiedBlock]:
    repeated = Counter(_norm_for_repeat(block.text) for block in blocks if len(_norm_for_repeat(block.text)) >= 6)
    first_content_seen = False
    classified: list[ClassifiedBlock] = []

    for block in blocks:
        text = normalize_text(block.text.strip()).replace("\n", " ")
        compact = _norm_for_repeat(text)
        y0 = block.bbox[1]
        label = "article_continuation"
        confidence = 0.72
        reason = "default_content"

        if repeated[compact] >= 2 and y0 < 80:
            label, confidence, reason = "header", 0.93, "repeated_top_text"
        elif repeated[compact] >= 2 and block.bbox[3] > 730:
            label, confidence, reason = "footer", 0.9, "repeated_bottom_text"
        elif text == "目录" or (TOC_RE.search(text) and not ARTICLE_RE.match(text)):
            label, confidence, reason = "toc", 0.88, "toc_pattern"
        elif ARTICLE_RE.match(text):
            label, confidence, reason = "article_start", 0.97, "article_number_pattern"
        elif SECTION_RE.match(text):
            label, confidence, reason = "section_title", 0.9, "section_pattern"
        elif CHAPTER_RE.match(text) or text in {"附则", "总则"}:
            label, confidence, reason = "chapter_title", 0.88, "chapter_pattern"
        elif not first_content_seen and len(text) <= 80:
            label, confidence, reason = "doc_title", 0.7, "first_visible_line"
            first_content_seen = True
        elif "\t" in text or re.search(r"\S\s{3,}\S", text):
            label, confidence, reason = "table", 0.65, "wide_spacing"

        classified.append(
            ClassifiedBlock(
                **block.model_dump(),
                label=label,  # type: ignore[arg-type]
                confidence=confidence,
                reason=reason,
            )
        )
    return classified


def _split_article_start(text: str) -> tuple[str, str, str]:
    match = ARTICLE_RE.match(text)
    if not match:
        return "", "", text
    article_no = match.group(1)
    rest = (match.group(2) or "").strip()
    article_title = ""
    body = rest
    if rest and len(rest) <= 24 and not re.search(r"[。；;，,]", rest):
        article_title = rest
        body = ""
    return article_no, article_title, body


def _source(blocks: list[ClassifiedBlock]) -> list[SourcePointer]:
    return [
        SourcePointer(
            page=block.page,
            block_id=block.block_id,
            bbox=block.bbox,
            span_start=block.span_start,
            span_end=block.span_end,
        )
        for block in blocks
    ]


def build_article_units(doc_id: str, classified: list[ClassifiedBlock]) -> list[ArticleUnit]:
    doc_title = ""
    law_name = ""
    chapter = ""
    section = ""
    units: list[ArticleUnit] = []
    current: dict | None = None

    def flush() -> None:
        nonlocal current
        if not current:
            return
        body = "\n".join(part for part in current["parts"] if part.strip()).strip()
        if not body:
            body = current["article_title"]
        text_norm = normalize_text(body)
        unit_index = len(units) + 1
        article_no = current["article_no"]
        unit_id = f"{doc_id}_article_{unit_index:04d}"
        units.append(
            ArticleUnit(
                unit_id=unit_id,
                doc_id=doc_id,
                doc_title=doc_title or law_name,
                law_name=law_name or doc_title,
                chapter=current["chapter"],
                section=current["section"],
                article_no=article_no,
                article_no_num=chinese_number_to_int(article_no),
                article_title=current["article_title"],
                text_raw=body,
                text_norm=text_norm,
                text_clean=text_norm,
                text_index=normalize_text(" ".join([doc_title, law_name, current["chapter"], current["section"], article_no, current["article_title"], body])),
                page_start=min(block.page for block in current["blocks"]),
                page_end=max(block.page for block in current["blocks"]),
                source_pointer=_source(current["blocks"]),
                content_hash=stable_hash(body),
                cleaning=CleaningInfo(status="pending"),
            )
        )
        current = None

    for block in classified:
        text = normalize_text(block.text.strip()).replace("\n", " ")
        if block.label in {"header", "footer", "toc"}:
            continue
        if block.label == "doc_title" and not doc_title:
            doc_title = text
            law_name = text
            continue
        if block.label == "chapter_title":
            flush()
            chapter = text
            continue
        if block.label == "section_title":
            flush()
            section = text
            continue
        if block.label == "article_start":
            flush()
            article_no, article_title, body = _split_article_start(text)
            current = {
                "article_no": article_no,
                "article_title": article_title,
                "chapter": chapter,
                "section": section,
                "parts": [body] if body else [],
                "blocks": [block],
            }
            continue
        if current and block.label in {"article_continuation", "table", "other", "doc_title"}:
            current["parts"].append(text)
            current["blocks"].append(block)

    flush()
    return units
