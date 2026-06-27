from __future__ import annotations

from pathlib import Path

import pdfplumber

from .utils import sha256_file, utc_now


def run_preflight(pdf_path: Path, doc_id: str) -> dict:
    pdf_path = Path(pdf_path)
    sha256 = sha256_file(pdf_path)
    pages = 0
    text_chars = 0
    sample_pages: list[dict] = []

    with pdfplumber.open(str(pdf_path)) as pdf:
        pages = len(pdf.pages)
        for index, page in enumerate(pdf.pages[:5], start=1):
            text = page.extract_text() or ""
            text_chars += len(text.strip())
            sample_pages.append(
                {
                    "page": index,
                    "width": float(page.width),
                    "height": float(page.height),
                    "text_chars": len(text.strip()),
                }
            )

    accepted = pages > 0 and text_chars > 20
    issues: list[str] = []
    if pages == 0:
        issues.append("pdf_has_no_pages")
    if text_chars <= 20:
        issues.append("too_little_extractable_text")

    return {
        "doc_id": doc_id,
        "filename": pdf_path.name,
        "sha256": sha256,
        "page_count": pages,
        "sample_text_chars": text_chars,
        "sample_pages": sample_pages,
        "accepted": accepted,
        "issues": issues,
        "created_at": utc_now(),
    }

