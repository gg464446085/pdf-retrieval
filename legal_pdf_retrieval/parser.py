from __future__ import annotations

from pathlib import Path
from typing import Any

import pdfplumber

from .schemas import PageBlock


def _line_dicts(page: Any) -> list[dict[str, Any]]:
    try:
        lines = page.extract_text_lines(layout=True, strip=True, return_chars=False)
        if lines:
            return lines
    except Exception:
        pass

    words = page.extract_words(use_text_flow=True, keep_blank_chars=False)
    if words:
        grouped: dict[int, list[dict[str, Any]]] = {}
        for word in words:
            key = round(float(word.get("top", 0)) / 3)
            grouped.setdefault(key, []).append(word)
        lines = []
        for key in sorted(grouped):
            row = sorted(grouped[key], key=lambda item: float(item.get("x0", 0)))
            text = "".join(item.get("text", "") for item in row).strip()
            if text:
                lines.append(
                    {
                        "text": text,
                        "x0": min(float(item.get("x0", 0)) for item in row),
                        "top": min(float(item.get("top", 0)) for item in row),
                        "x1": max(float(item.get("x1", page.width)) for item in row),
                        "bottom": max(float(item.get("bottom", page.height)) for item in row),
                    }
                )
        return lines

    text = page.extract_text() or ""
    return [
        {"text": line.strip(), "x0": 0.0, "top": 0.0, "x1": float(page.width), "bottom": float(page.height)}
        for line in text.splitlines()
        if line.strip()
    ]


def parse_pdf_blocks(pdf_path: Path, doc_id: str) -> list[PageBlock]:
    blocks: list[PageBlock] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_index, page in enumerate(pdf.pages, start=1):
            for block_index, line in enumerate(_line_dicts(page), start=1):
                text = str(line.get("text", "")).strip()
                if not text:
                    continue
                bbox = [
                    float(line.get("x0", 0.0)),
                    float(line.get("top", 0.0)),
                    float(line.get("x1", page.width)),
                    float(line.get("bottom", page.height)),
                ]
                blocks.append(
                    PageBlock(
                        doc_id=doc_id,
                        page=page_index,
                        block_id=f"p{page_index:04d}_b{block_index:04d}",
                        text=text,
                        bbox=bbox,
                        block_type="text",
                    )
                )
    return blocks


def blocks_to_markdown(blocks: list[PageBlock]) -> str:
    pages: dict[int, list[PageBlock]] = {}
    for block in blocks:
        pages.setdefault(block.page, []).append(block)
    lines: list[str] = []
    for page in sorted(pages):
        lines.append(f"\n<!-- page: {page} -->")
        lines.extend(block.text for block in pages[page])
    return "\n".join(lines).strip() + "\n"

