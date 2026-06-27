from __future__ import annotations

import os
from pathlib import Path

from .utils import ensure_dir, safe_doc_id


DEFAULT_DATA_DIR = Path(os.environ.get("LEGAL_PDF_DATA_DIR", "data/documents"))


def data_dir(path: str | Path | None = None) -> Path:
    return Path(path) if path is not None else DEFAULT_DATA_DIR


def doc_dir(doc_id: str, base_dir: str | Path | None = None) -> Path:
    safe = safe_doc_id(doc_id)
    return ensure_dir(data_dir(base_dir) / safe)


def artifact_path(doc_id: str, name: str, base_dir: str | Path | None = None) -> Path:
    return doc_dir(doc_id, base_dir) / name


def iter_doc_dirs(base_dir: str | Path | None = None) -> list[Path]:
    root = data_dir(base_dir)
    if not root.exists():
        return []
    return sorted([p for p in root.iterdir() if p.is_dir()])

