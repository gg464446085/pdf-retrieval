from __future__ import annotations

import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile

from .ops import daily_report
from .pipeline import run_pipeline
from .retrieval import get_article, search
from .schemas import SearchRequest
from .storage import artifact_path
from .utils import read_json

try:
    from fastapi import FastAPI, File, HTTPException, UploadFile
except ImportError:  # pragma: no cover - optional runtime dependency
    FastAPI = None
    File = None
    HTTPException = None
    UploadFile = None


def create_app():
    if FastAPI is None:
        raise RuntimeError("FastAPI is not installed. Install requirements.txt or use the CLI.")

    api = FastAPI(title="法律 PDF 条文级结构化检索系统", version="0.1.0")

    @api.post("/documents/upload")
    async def upload_document(file: UploadFile = File(...)):  # type: ignore[misc]
        suffix = Path(file.filename or "upload.pdf").suffix or ".pdf"
        with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = Path(tmp.name)
        try:
            return run_pipeline(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

    @api.get("/jobs/{job_id}")
    def get_job(job_id: str):
        # MVP jobs are synchronous; return the matching status file when found.
        from .storage import iter_doc_dirs

        for doc_path in iter_doc_dirs():
            status_path = doc_path / "job_status.json"
            if status_path.exists():
                status = read_json(status_path)
                if status.get("job_id") == job_id:
                    return status
        raise HTTPException(status_code=404, detail="job not found")  # type: ignore[operator]

    @api.get("/documents/{doc_id}/quality")
    def get_quality(doc_id: str):
        path = artifact_path(doc_id, "quality_gate_report.json")
        if not path.exists():
            raise HTTPException(status_code=404, detail="quality report not found")  # type: ignore[operator]
        return read_json(path)

    @api.post("/search")
    def search_articles(request: SearchRequest):
        return search(request.query, top_k=request.top_k, doc_id=request.doc_id).model_dump(mode="json")

    @api.get("/articles/{unit_id}")
    def get_article_json(unit_id: str):
        article = get_article(unit_id)
        if article is None:
            raise HTTPException(status_code=404, detail="article not found")  # type: ignore[operator]
        return article.model_dump(mode="json")

    @api.get("/articles/{unit_id}/source")
    def get_article_source(unit_id: str):
        article = get_article(unit_id)
        if article is None:
            raise HTTPException(status_code=404, detail="article not found")  # type: ignore[operator]
        return {"unit_id": unit_id, "source_pointer": [ptr.model_dump(mode="json") for ptr in article.source_pointer], "page_start": article.page_start, "page_end": article.page_end}

    @api.get("/reports/daily")
    def get_daily_report():
        return daily_report()

    return api


app = create_app() if FastAPI is not None else None

