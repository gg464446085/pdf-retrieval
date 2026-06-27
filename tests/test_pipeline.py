from __future__ import annotations

import unittest
from pathlib import Path

from scripts.create_sample_pdf import create_sample_pdf

from legal_pdf_retrieval.pipeline import run_pipeline
from legal_pdf_retrieval.retrieval import search


class PipelineTest(unittest.TestCase):
    def test_sample_pdf_pipeline_and_search(self) -> None:
        root = Path.cwd() / "tmp" / "test_pipeline"
        root.mkdir(parents=True, exist_ok=True)
        pdf = root / "sample_law.pdf"
        data = root / "data"
        create_sample_pdf(pdf)

        result = run_pipeline(pdf, doc_id="sample_law", base_dir=data)
        self.assertEqual(result["status"], "searchable")
        self.assertEqual(result["article_count"], 3)

        response = search("房东不退押金怎么办", doc_id="sample_law", base_dir=data)
        self.assertEqual(response.status, "matched")
        self.assertGreaterEqual(len(response.results), 1)
        self.assertEqual(response.results[0].article_no, "第一条")

        insufficient = search("？？？", doc_id="sample_law", base_dir=data)
        self.assertEqual(insufficient.status, "insufficient_query")


if __name__ == "__main__":
    unittest.main()
