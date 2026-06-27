from __future__ import annotations

import re
from copy import deepcopy

from .schemas import ArticleUnit, CleaningInfo
from .utils import stable_hash


HIGH_RISK_TERMS = {"不", "未", "不得", "可以", "应当", "必须", "以上", "以下", "日期", "金额"}
COMMON_OCR_PATCHES = {
    "履衍": "履行",
    "权刮": "权利",
    "义务人巳": "义务人已",
}


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff，。；、：])\n(?=[\u4e00-\u9fff（《])", "", text)
    return text.strip()


def _high_risk(old: str, new: str) -> bool:
    return any(term in old or term in new for term in HIGH_RISK_TERMS)


def suggest_heuristic_patches(text_norm: str) -> list[dict]:
    edits: list[dict] = []
    for old, new in COMMON_OCR_PATCHES.items():
        if old in text_norm:
            edits.append({"old": old, "new": new, "type": "ocr_correction", "confidence": 0.96})
    return edits


def validate_and_apply_patches(text_norm: str, edits: list[dict], max_edit_ratio: float = 0.03) -> tuple[str, CleaningInfo]:
    accepted: list[dict] = []
    rejected = False
    high_risk_count = 0
    edited_chars = 0
    text_clean = text_norm

    for edit in edits:
        old = str(edit.get("old", ""))
        new = str(edit.get("new", ""))
        if not old or old not in text_clean:
            rejected = True
            continue
        high_risk = _high_risk(old, new)
        if high_risk:
            high_risk_count += 1
            rejected = True
            continue
        edited_chars += len(old)
        if len(text_norm) and edited_chars / len(text_norm) > max_edit_ratio:
            rejected = True
            continue
        text_clean = text_clean.replace(old, new)
        accepted.append(edit)

    if rejected and not accepted:
        status = "low_confidence"
        text_clean = text_norm
    else:
        status = "accepted"

    ratio = edited_chars / max(len(text_norm), 1)
    return text_clean, CleaningInfo(status=status, edit_count=len(accepted), edit_ratio=ratio, high_risk_edit_count=high_risk_count, patches=accepted)


def clean_articles(articles: list[ArticleUnit]) -> tuple[list[ArticleUnit], list[dict]]:
    cleaned: list[ArticleUnit] = []
    patch_rows: list[dict] = []
    for article in articles:
        item = deepcopy(article)
        text_norm = normalize_text(item.text_raw)
        edits = suggest_heuristic_patches(text_norm)
        text_clean, cleaning = validate_and_apply_patches(text_norm, edits)
        item.text_norm = text_norm
        item.text_clean = text_clean
        item.text_index = normalize_text(" ".join([item.doc_title, item.law_name, item.chapter, item.section, item.article_no, item.article_title, text_clean]))
        item.content_hash = stable_hash(text_clean)
        item.cleaning = cleaning
        cleaned.append(item)
        patch_rows.append({"unit_id": item.unit_id, "edits": edits, "accepted": cleaning.patches, "status": cleaning.status})
    return cleaned, patch_rows
