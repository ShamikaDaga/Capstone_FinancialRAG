# What is in `data/paper_assets/` (index written 2026-10-18)

**Authoritative (final):**
| Path | Content | Produced by |
|---|---|---|
| `FINAL_RESULTS_SUMMARY.md` | every headline table, printed from the CSVs below | `scripts/build_final_summary.py` |
| `primary/` + `primary_report_final.txt` | main run (qwen3.8-27b, prompt v2.0, 103 clean + 356 adversarial): tables (CSV/LaTeX), figures, human audit files, `latency_unloaded.csv` | `scripts/analyze_results.py`, `scripts/measure_latency.py` |
| `primary_ext/` + `primary_ext_report.txt` | original 83 core + held-out extension (134 core), all 15 systems | `analyze_results.py --runs ... --gold-extra ...` |
| `primary_variants/` + `primary_variants_report.txt` | originals beside `graphrag_scoped` / `raptor_leafpref` (original gold) | idem |
| `gptoss/` + `gptoss_report.txt` | second generator (gpt-oss-120b), clean questions | idem |
| `v21/`, `v21_report.txt` | prompt v2.0 vs v2.1 (irrelevant variant; clean non-regression; pilot acceptance) | `scripts/analyze_v21.py` |
| `validation/` | fresh 60-row blind human-validation sheet (+ KEY file; do not open before labelling) | `scripts/make_validation_sheet.py`, `scripts/score_validation.py` |
| `final_figures/` | taxonomy, latency-vs-accuracy, variants before/after, original-vs-extension, judge-vs-adjusted | `scripts/make_final_figures.py` |
| `variants_offline.json`, `retrieval_variants.json`, `retrieval_only_ext.txt` | free (no-LLM) retrieval studies: variant gate, reranker selection, extension retrieval | `eval_variants_offline.py`, `retrieval_variants.py`, `evaluate_retrieval_only.py` |
| `v1_audit/` | judge-free re-scoring of the superseded v1 run (the "audit of the old protocol") | `scripts/rescore_v1_free.py` |
| `primary_report.txt` | the printed report of the main analysis as first published (identical tables to `primary_report_final.txt`; this file is console-wrapped UTF-16) | - |

**Stale / scratch - do not cite:** `benchmark_results.tex`, `pareto_*.png|pdf` in this folder's root (v1-era outputs of `generate_paper_assets.py`), `clean_prelim/`, `v2_partial/`, `dryrun/` (partial or scratch outputs from earlier phases).

Costs in every table are Groq list-price estimates from token counts, not invoices. Latencies in run files are measured under parallel load; only `primary/latency_unloaded.csv` is an unloaded measurement.
