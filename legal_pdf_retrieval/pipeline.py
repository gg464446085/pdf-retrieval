from __future__ import annotations

import shutil
from pathlib import Path

from .cleaning import clean_articles
from .eval import generate_eval_set, run_eval
from .index import build_index_manifests
from .parser import blocks_to_markdown, parse_pdf_blocks
from .preflight import run_preflight
from .quality import article_stats, pointer_report, quality_gate, schema_report
from .schemas import ArticleUnit
from .storage import doc_dir
from .structure import build_article_units, classify_blocks
from .utils import safe_doc_id, sha256_file, utc_now, write_json, write_jsonl


PIPELINE_VERSION = "parse_v0.1.0"


def derive_doc_id(pdf_path: Path) -> str:
    return safe_doc_id(f"doc_{sha256_file(pdf_path)[:12]}")


def run_pipeline(pdf_path: str | Path, doc_id: str | None = None, base_dir: str | Path | None = None) -> dict:
    pdf_path = Path(pdf_path)
    if doc_id is None:
        doc_id = derive_doc_id(pdf_path)
    doc_id = safe_doc_id(doc_id)
    out_dir = doc_dir(doc_id, base_dir)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_pdf = raw_dir / pdf_path.name
    if pdf_path.resolve() != raw_pdf.resolve():
        shutil.copy2(pdf_path, raw_pdf)

    job_id = f"job_{doc_id}_{utc_now().replace(':', '').replace('.', '')}"
    write_json(out_dir / "job_status.json", {"job_id": job_id, "doc_id": doc_id, "status": "processing", "stage": "stage_0_preflight", "updated_at": utc_now()})

    preflight = run_preflight(raw_pdf, doc_id)
    write_json(out_dir / "preflight_report.json", preflight)
    write_json(out_dir / "input_manifest.json", {"doc_id": doc_id, "job_id": job_id, "source_pdf": str(raw_pdf), "pipeline_version": PIPELINE_VERSION, "created_at": utc_now()})
    if not preflight["accepted"]:
        write_json(out_dir / "job_status.json", {"job_id": job_id, "doc_id": doc_id, "status": "blocked", "stage": "stage_0_preflight", "updated_at": utc_now(), "issues": preflight["issues"]})
        return {"doc_id": doc_id, "job_id": job_id, "status": "blocked", "issues": preflight["issues"], "output_dir": str(out_dir)}

    blocks = parse_pdf_blocks(raw_pdf, doc_id)
    write_jsonl(out_dir / "page_blocks.jsonl", blocks)
    write_json(out_dir / "page_blocks.json", [block.model_dump(mode="json") for block in blocks])
    write_json(out_dir / "marker_output.json", {"doc_id": doc_id, "parser": "pdfplumber_marker_compatible_v0", "page_block_count": len(blocks)})
    (out_dir / "marker_output.md").write_text(blocks_to_markdown(blocks), encoding="utf-8")

    classified = classify_blocks(blocks)
    write_jsonl(out_dir / "classified_blocks.jsonl", classified)
    raw_articles = build_article_units(doc_id, classified)
    write_jsonl(out_dir / "article_units.raw.jsonl", raw_articles)

    raw_rows = [article.model_dump(mode="json") for article in raw_articles]
    schema = schema_report(raw_rows)
    write_json(out_dir / "schema_report.json", schema)
    write_json(out_dir / "article_stats.json", article_stats(raw_articles))

    clean, patches = clean_articles(raw_articles)
    for article in clean:
        article.pipeline_version = PIPELINE_VERSION
    write_jsonl(out_dir / "repair_patch.jsonl", patches)
    write_jsonl(out_dir / "article_units.clean.jsonl", clean)

    pointers = pointer_report(clean)
    write_json(out_dir / "pointer_report.json", pointers)
    (out_dir / "highlighted_samples").mkdir(exist_ok=True)

    bm25_manifest, vector_manifest = build_index_manifests(doc_id, clean)
    write_json(out_dir / "bm25_manifest.json", bm25_manifest)
    write_json(out_dir / "vector_manifest.json", vector_manifest)

    eval_set = generate_eval_set(clean)
    write_jsonl(out_dir / "eval_set.auto.jsonl", eval_set)
    eval_result = run_eval(clean, eval_set)
    write_json(out_dir / "eval_result.json", eval_result)

    quality = quality_gate(doc_id, clean, index_count=bm25_manifest["article_count"], eval_result=eval_result)
    write_json(out_dir / "quality_gate_report.json", quality)
    publish = {"doc_id": doc_id, "status": quality.status, "searchable": quality.status == "searchable", "article_count": len(clean), "published_at": utc_now() if quality.status == "searchable" else None}
    write_json(out_dir / "publish_manifest.json", publish)
    write_json(out_dir / "job_status.json", {"job_id": job_id, "doc_id": doc_id, "status": quality.status, "stage": "stage_8_quality_gate", "updated_at": utc_now(), "output_dir": str(out_dir)})

    return {"doc_id": doc_id, "job_id": job_id, "status": quality.status, "article_count": len(clean), "output_dir": str(out_dir)}


def load_clean_articles(doc_id: str, base_dir: str | Path | None = None) -> list[ArticleUnit]:
    from .utils import read_jsonl

    rows = read_jsonl(doc_dir(doc_id, base_dir) / "article_units.clean.jsonl")
    return [ArticleUnit.model_validate(row) for row in rows]
