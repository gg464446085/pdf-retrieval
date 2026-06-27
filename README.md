# 法律 PDF 条文级结构化检索系统 MVP

本项目根据 `法律PDF条文级结构化检索系统_项目任务书_讨论稿.pdf` 实现一个可运行 MVP：上传或导入 PDF 后，系统按 Stage 0-8 生成准入报告、页面块、结构化 ArticleUnit、保守清洗结果、指针报告、索引 manifest、自动评测结果、质量门禁报告和发布清单。

## 已覆盖的任务书要求

- 文档准入：计算 `doc_id`、`sha256`、页数和可提取文本量，输出 `preflight_report.json`。
- 结构化主对象：以 ArticleUnit JSONL 作为检索主数据，不使用随机 chunk。
- 指针追溯：每条 ArticleUnit 绑定页码、block_id、bbox，输出 `pointer_report.json`。
- 保守清洗：保留 `text_raw`、`text_norm`、`text_clean`、`text_index` 四层文本，patch 必须命中原文并经过风险控制。
- 检索：实现 BM25、稀疏向量余弦、字段匹配的混合检索，返回结构化 Top-K ArticleUnit。
- 拒答机制：语义不足返回 `insufficient_query`，低相关性返回 `no_match`，未过质量门禁返回 `blocked`。
- 质量门禁：检查 schema、重复条号、空正文、指针有效率、索引一致性和自动评测指标。
- 交付物：源码、schema、部署脚本、样例 PDF 生成脚本、样例评测、测试脚本和操作文档。

## 快速运行

当前 Codex 运行环境已包含 `pydantic`、`pdfplumber`、`numpy`、`reportlab`，因此可以直接运行 CLI。

```powershell
& 'C:\Users\guojx\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' scripts/create_sample_pdf.py
& 'C:\Users\guojx\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m legal_pdf_retrieval ingest samples/sample_law.pdf --doc-id sample_law
& 'C:\Users\guojx\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m legal_pdf_retrieval search "房东不退押金怎么办" --doc-id sample_law
```

也可以导入任务书 PDF 本身，观察系统如何从可识别的“第 X 条”内容中生成 ArticleUnit：

```powershell
& 'C:\Users\guojx\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m legal_pdf_retrieval ingest .\法律PDF条文级结构化检索系统_项目任务书_讨论稿.pdf --doc-id task_book
```

## 主要命令

```powershell
python -m legal_pdf_retrieval ingest <PDF路径> --doc-id <文档ID>
python -m legal_pdf_retrieval search "<问题>" --doc-id <文档ID> --top-k 5
python -m legal_pdf_retrieval quality <文档ID>
python -m legal_pdf_retrieval article <unit_id>
python -m legal_pdf_retrieval source <unit_id>
python -m legal_pdf_retrieval daily-report
```

## API 服务

任务书推荐 FastAPI。当前源码已提供 `legal_pdf_retrieval.api:app`，安装 `requirements.txt` 后可启动：

```powershell
pip install -r requirements.txt
uvicorn legal_pdf_retrieval.api:app --host 0.0.0.0 --port 8000
```

接口包括：

- `POST /documents/upload`
- `GET /jobs/{job_id}`
- `GET /documents/{doc_id}/quality`
- `POST /search`
- `GET /articles/{unit_id}`
- `GET /articles/{unit_id}/source`
- `GET /reports/daily`

## 流水线产物

每个文档的产物位于 `data/documents/<doc_id>/`：

- `preflight_report.json`
- `input_manifest.json`
- `marker_output.json`
- `marker_output.md`
- `page_blocks.jsonl`
- `classified_blocks.jsonl`
- `article_units.raw.jsonl`
- `schema_report.json`
- `article_stats.json`
- `repair_patch.jsonl`
- `article_units.clean.jsonl`
- `pointer_report.json`
- `bm25_manifest.json`
- `vector_manifest.json`
- `eval_set.auto.jsonl`
- `eval_result.json`
- `quality_gate_report.json`
- `publish_manifest.json`

## 测试

```powershell
python -m unittest discover -s tests
```

## MVP 边界

- Marker 未内置在当前环境中，MVP 使用 `pdfplumber` 生成 Marker-compatible 的页面块产物；接口和产物名称保留，后续可替换为真实 Marker 高质量解析。
- 向量检索采用本地稀疏 token cosine，便于无模型环境跑通；后续可替换为 FAISS/Qdrant 和本地 embedding/reranker。
- OCR 修复为保守 patch 框架和少量启发式示例；本地 LLM HTTP patch 服务可按相同 edit list 协议接入。
