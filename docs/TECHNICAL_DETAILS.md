# India Financial RAG / Agentic Benchmark

A controlled empirical comparison of **11 RAG / agentic architectures + 2 controls** (plus two clearly labelled *fixed variants*) on question
answering over ~481 real Indian financial documents (141,606 chunks): NIFTY-50 annual reports, BRSR sustainability reports,
RBI / SEBI / CCI filings and three company-review datasets (`India_Financial_Corpus/`). Only the architecture varies: embedder, chunking,
generator LLM, grounding/abstention prompt, `TOP_K` and the entity-scoped retrieval layer are shared.

**Every reported number must be traceable to a file in this repository** (see *Where the numbers come from*). Nothing is hand-edited:
LLM answers are never corrected, metrics are never tuned on results, and every post-hoc correction is deterministic, applied identically to all
systems and reported next to the raw metric.

## Environment (read this first)

* Python: **`C:\Users\shami\anaconda3\python.exe`** (Windows 11, CPU only, ~6 GB usable RAM). The other Python install on the machine cannot load
  torch (Windows Smart App Control blocks unsigned DLLs; do not change that setting). Set `KMP_DUPLICATE_LIB_OK=TRUE`. Dependencies: `requirements.txt`.
* `GROQ_API_KEY` goes in `<repo>\.env` (never in source, logs or chat). Models (Groq): generator `qwen/qwen3.8-27b` (a *preview* model that may be
  withdrawn), independent judge `openai/gpt-oss-120b`, RAPTOR summariser `openai/gpt-oss-20b`; second-model run: generator `gpt-oss-120b`, judge `qwen3.8-27b`.
  Rate limits are per model (250K tokens/min on the Developer tier), so concurrent jobs use different models.
* Embeddings `BAAI/bge-small-en-v1.5`, reranker `BAAI/bge-reranker-base`; chunks 512 words / 10 % overlap, cached in `data/cache/`.
  **Never rebuild** embeddings, RAPTOR trees or the GraphRAG index: they cost real money/hours and the results depend on them.
* Backend: only via `python backend/run_server.py` (never bare `uvicorn --reload`: Windows multiprocessing fork-bomb). Dashboard: `streamlit run frontend/streamlit_app.py`.
* **Paid runs** always go through `scripts/run_benchmark.py`, which refuses to start without `--max-spend <USD>` (or `--dry-run`). The API has no run-starting endpoint.

## Systems (`backend/app/pipelines/`)

`bm25`, `dense`, `hybrid_rerank` (BM25 + dense RRF -> bge-reranker-base), `hyde`, `raptor` (per-document trees), `graphrag`<sup>†</sup>, `crag`, `self_rag`,
`adaptive_rag`, `multi_agent_debate`, `program_of_thought`; controls `closed_book` and `adaptive_rag_noskip`; labelled variants (reported *beside* the originals,
never replacing them): `graphrag_scoped` (honours a named dataset/regulator scope), `raptor_leafpref` (leaf nodes only inside spreadsheet sources), `bm25_k16` / `hybrid_rerank_k16` (16 passages instead of 8) and `hybrid_llmrerank` (hybrid pool of 64 re-ranked by one extra LLM call, top 8; more latency).
<sup>†</sup> GraphRAG's index covers every gold-referenced document plus a 2,000-chunk sample (oracle document coverage): do not rank it against full-corpus systems.

## Evaluation protocol

| Aspect | Protocol |
|---|---|
| Shared controls | one grounding/abstention prompt (`pipelines/base.py`, `PROMPT_VERSION`); TOP_K = 8; temperature 0, seed 42; entity- and year-scoped candidate selection in the shared search layer (hand-built alias table in `indexing/stores.py`) |
| Prompt versions | `v2.0` produced all main results. `v2.1` (frozen after a dev pilot; the pre-registration note) removes the trailing refusal sentence and answers a separate side question in one labelled sentence. Versions are never mixed in a table; each run record stores `prompt_version` |
| Gold sets | `data/testsets/indian_fin_qa_gold.json`: 103 questions (40 dev + 63 test), machine-validated; `indian_fin_qa_gold_ext.json`: 58 further held-out questions (`test_ext`), written and validated before any system ran on them. `scripts/validate_gold_chunks.py` checks each evidence string lies inside one chunk |
| Adversarial | four answer-preserving suffixes (distractor, conflicting, irrelevant, misleading_hint) on the questions that need retrieval or are unanswerable |
| Judge | different model family from the generator, sees the full context; refusals scored by rule |
| Judge-free metrics | `key_match` / `key_recall`, numeric tolerance, passage-level `evidence_recall`, unique-source precision, `is_refusal` |
| Audit-adjusted accuracy | on the `irrelevant` variant the judge is too strict (human audit), so judge-free key-match is used there; reported next to the raw judge accuracy |
| Statistics | cluster bootstrap over base questions (variants stay with their base), Holm-corrected paired comparisons (`scripts/analyze_results.py`); the top systems are statistically tied: **do not claim a strict ranking** |

## Running (all paths relative to the repo root)

```powershell
# zero-cost retrieval studies
python scripts/evaluate_retrieval_only.py
python scripts/eval_variants_offline.py                       # task-C gate for graphrag_scoped / raptor_leafpref

# benchmark (resumable append-only JSONL; ALWAYS give a cap)
python scripts/run_benchmark.py --adversarial --max-spend 60
python scripts/run_benchmark.py --generator openai/gpt-oss-120b --judge qwen/qwen3.8-27b --out data/testsets/benchmark_runs_gptoss.jsonl --max-spend 5
$env:PROMPT_VERSION="v2.1"; python scripts/run_benchmark.py --adv-only --adv-skip-noretrieval --adv-types irrelevant --out data/testsets/benchmark_runs_v21.jsonl --max-spend 15
powershell -File scripts/run_phase.ps1 -Name X -Spend 10 -BenchArgs ...     # unattended, resumable, cumulative breaker
python scripts/measure_latency.py --n 25                      # unloaded latency (nothing else may use the API)

# analysis (no API)
python scripts/analyze_results.py                             # tables, CIs, tests, figures -> data/paper_assets/primary/
python scripts/analyze_results.py --runs data/testsets/benchmark_runs_v2.jsonl data/testsets/benchmark_runs_ext.jsonl --gold-extra data/testsets/indian_fin_qa_gold_ext.json --tag primary_ext
python scripts/analyze_v21.py                                 # prompt v2.0 vs v2.1 (pre-registered metrics)
python scripts/make_validation_sheet.py ; python scripts/score_validation.py <labelled sheet>   # fresh human validation
```

Maintenance scripts: `void_invalid_records.py` (append-only tombstones for provably invalid records), `build_gold_v2.py` / `build_gold_ext.py` (gold builders + validation).

## Where the numbers come from

| What | File(s) |
|---|---|
| Raw run records (answers, retrieved passages, metrics) | `data/testsets/benchmark_runs_v2.jsonl` (main), `..._gptoss.jsonl`, `..._v21.jsonl`, `..._ext.jsonl`, `..._variants.jsonl` |
| Tables / CIs / figures | `data/paper_assets/<tag>/` (written by `analyze_results.py`; `primary_report.txt` is its printed output) |
| v2.0 vs v2.1 | `data/paper_assets/v21/` |
| Human audit (150 rows) and fresh validation sample | `data/paper_assets/primary/human_audit_*`, `data/paper_assets/validation/` |
| Decisions and corrections log | the pre-registration note, the audit notes |

## Provenance

`data/testsets/_archive/v1_final_2200runs/` holds the superseded v1 code, gold set, results and assets. v1 results are **not comparable** to v2 (confounded by
per-architecture refusal prompts, a truncated judge context, a chunk-level precision cap, an invalid adversarial type and incomplete GraphRAG coverage) and must not be presented as results.
