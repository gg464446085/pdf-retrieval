from __future__ import annotations

from pathlib import Path

from .storage import iter_doc_dirs
from .utils import read_json, utc_now


def daily_report(base_dir: str | Path | None = None) -> dict:
    docs: list[dict] = []
    for path in iter_doc_dirs(base_dir):
        quality_path = path / "quality_gate_report.json"
        if not quality_path.exists():
            continue
        quality = read_json(quality_path)
        docs.append(
            {
                "doc_id": path.name,
                "status": quality.get("status"),
                "article_count": quality.get("article_count"),
                "issues": quality.get("issues", []),
                "pointer_valid_rate": quality.get("pointer_valid_rate"),
                "recall_at_3": quality.get("recall_at_3"),
                "no_match_precision": quality.get("no_match_precision"),
            }
        )
    return {"generated_at": utc_now(), "document_count": len(docs), "documents": docs}

