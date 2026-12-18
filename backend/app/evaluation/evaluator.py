"""Checkpointed benchmark harness.

v2 protocol
  * Architectures run one after another; the questions of one architecture run on a thread pool
    (config.BENCH_WORKERS). Each worker thread owns its own pipeline instances (pipelines keep
    per-query scratch state). Latency measured under this concurrency is therefore a *loaded*
    latency; unloaded latency comes from `scripts/measure_latency.py` (sequential).
  * The source of truth is an append-only JSONL (`config.RESULTS_JSONL`), one self-contained
    record per run including the retrieved passages, so any metric can be re-scored offline
    without re-running retrieval or generation. Checkpointing is O(1) per run (v1 rewrote the
    whole JSON after every question). On restart, a run is skipped iff its latest record has no
    error; errored runs are retried.
  * `export_consolidated()` writes the arch -> question -> record view the dashboard and asset
    scripts read (`config.RESULTS_PATH`).
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.core import config, llm
from app.evaluation.metrics_engine import compute_question_metrics
from app.pipelines.registry import ALL_PIPELINES, get_pipeline

_write_lock = threading.Lock()
_tls = threading.local()


# ------------------------------------------------------------------ data ---

# Loads the gold question file and fills in default values for missing fields.
def load_gold_questions() -> list[dict]:
    gold = json.loads(config.GOLD_QA_PATH.read_text(encoding="utf-8"))
    for q in gold:
        q.setdefault("requires_retrieval", bool(q.get("relevant_sources")))
        q.setdefault("answerable", True)
        q.setdefault("evidence", [])
        q.setdefault("split", "dev")
    return gold


# Reads the results file. If a question was run more than once we keep the latest record.
def _read_jsonl(path=None) -> dict:
    """(arch, qid) -> latest record."""
    path = path or config.RESULTS_JSONL
    latest = {}
    if not path.exists():
        return latest
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue          # a torn final line from a killed process
            latest[(rec["arch"], rec["qid"])] = rec
    return latest


# Rearranges the saved runs as architecture -> question -> record.
# The passage text is dropped here to keep it small.
def _load_results() -> dict:
    """arch -> question id -> record (retrieved passages reduced to id/source/score)."""
    latest = _read_jsonl()
    if not latest and config.RESULTS_PATH.exists():
        return json.loads(config.RESULTS_PATH.read_text(encoding="utf-8"))
    out: dict = {}
    for (arch, qid), rec in latest.items():
        slim = {k: v for k, v in rec.items() if k not in ("arch", "qid", "retrieved")}
        slim["retrieved"] = [{k: v for k, v in r.items() if k != "text"} for r in rec.get("retrieved", [])]
        out.setdefault(arch, {})[qid] = slim
    return out


# Saves the combined results file that the dashboard reads.
def export_consolidated():
    config.RESULTS_PATH.write_text(json.dumps(_load_results(), indent=1), encoding="utf-8")


# Adds one finished run to the results file. The lock stops two threads writing together.
def _append(rec: dict):
    line = json.dumps(rec, ensure_ascii=False)
    with _write_lock, open(config.RESULTS_JSONL, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ------------------------------------------------------------------- run ---

# Each thread keeps its own pipeline objects because a pipeline stores
# temporary values while it runs a question.
def _thread_pipeline(arch: str):
    if not hasattr(_tls, "pipes"):
        _tls.pipes = {}
    if arch not in _tls.pipes:
        _tls.pipes[arch] = get_pipeline(arch)
    return _tls.pipes[arch]


# Runs one question on one architecture, scores it, and returns the full record.
# If something fails the error is saved and the run is tried again next time.
def _run_one(arch: str, q: dict) -> dict:
    from app.pipelines.base import PROMPT_VERSION
    base = {"arch": arch, "qid": q["id"], "gen_model": config.LLM_MODEL, "prompt_version": PROMPT_VERSION,
            "index_variant": __import__("os").environ.get("INDEX_VARIANT", "base"), "ts": time.time()}
    try:
        out = _thread_pipeline(arch).run(q["question"])
        tel = out.telemetry
        metrics = compute_question_metrics(
            question=q, retrieved=out.retrieved, generated_answer=out.answer, latency_s=tel.latency_s,
            input_tokens=tel.input_tokens, output_tokens=tel.output_tokens,
            llm_calls=tel.llm_calls, gen_cost_usd=tel.cost_usd,
        )
        return {**base, "answer": out.answer, "citations": out.citations, "trace": tel.trace,
                "retrieved": [{"chunk_id": r.chunk_id, "source": r.source, "score": r.score,
                               "rank": r.rank, "text": r.text} for r in out.retrieved],
                "metrics": metrics, "error": None}
    except llm.SpendCapExceeded:
        raise
    except Exception as e:  # noqa: BLE001 - recorded, retried on resume
        return {**base, "answer": None, "citations": [], "trace": {}, "retrieved": [], "metrics": {},
                "error": f"{type(e).__name__}: {str(e)[:300]}"}


# Counts how many questions are still left for each architecture.
def pending_runs(architectures: list[str], questions: list[dict]) -> dict:
    """arch -> number of runs still to do (no record, or latest record errored)."""
    done = {k for k, r in _read_jsonl().items() if r.get("error") is None}
    return {a: sum(1 for q in questions if (a, q["id"]) not in done) for a in architectures}


# Rough dollar cost of the remaining runs. We check this before starting a big run.
def estimate_cost(pending: dict) -> float:
    """Pre-flight dollar estimate from measured per-run costs (config.EST_COST_PER_RUN_USD)."""
    return sum(n * config.EST_COST_PER_RUN_USD.get(a, 0.01) for a, n in pending.items())


# Main loop of the benchmark. Goes through each architecture, runs its questions
# in parallel, and saves every result as soon as it finishes so it can be resumed.
def run_benchmark(architectures: list[str] = None, questions: list[dict] = None, verbose: bool = True,
                  workers: int = None) -> dict:
    architectures = architectures or list(config.ARCHITECTURE_NAMES)
    questions = questions if questions is not None else load_gold_questions()
    workers = workers or config.BENCH_WORKERS
    unknown = [a for a in architectures if a not in ALL_PIPELINES]
    if unknown:
        raise ValueError(f"unknown architectures: {unknown}")
    config.RESULTS_JSONL.parent.mkdir(parents=True, exist_ok=True)

    done = {k for k, r in _read_jsonl().items() if r.get("error") is None}
    stopped = False
    for arch in architectures:
        todo = [q for q in questions if (arch, q["id"]) not in done]
        if verbose:
            print(f"[{arch}] {len(questions) - len(todo)} done, {len(todo)} to run "
                  f"(spend so far ${llm.get_spend()['usd']:.2f})", flush=True)
        if not todo:
            continue
        n_ok = n_err = 0
        t_arch = time.time()
        ex = ThreadPoolExecutor(workers)
        try:
            futs = {ex.submit(_run_one, arch, q): q for q in todo}
            for f in as_completed(futs):
                try:
                    rec = f.result()
                except llm.SpendCapExceeded as e:
                    print(f"SPEND CAP HIT: {e}. Checkpointed; rerun to resume.", flush=True)
                    stopped = True
                    break
                _append(rec)
                if rec["error"]:
                    n_err += 1
                else:
                    n_ok += 1
                if verbose and (n_ok + n_err) % 20 == 0:
                    print(f"  [{arch}] {n_ok + n_err}/{len(todo)} ok={n_ok} err={n_err} "
                          f"{time.time() - t_arch:.0f}s spend=${llm.get_spend()['usd']:.2f}", flush=True)
        finally:
            ex.shutdown(wait=not stopped, cancel_futures=True)
        if verbose:
            print(f"[{arch}] finished: ok={n_ok} err={n_err} in {time.time() - t_arch:.0f}s", flush=True)
        if stopped:
            break
    export_consolidated()
    return _load_results()


# --------------------------------------------------------------- summary ---

# Average that ignores missing values.
def _mean(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


# Percentage of rows where the value is true, ignoring rows where it does not apply.
def _pct_true(rows, key):
    applicable = [r[key] for r in rows if r.get(key) is not None]
    return 100 * sum(1 for v in applicable if v) / len(applicable) if applicable else None


# Turns all the runs into one table: for each architecture, the accuracy, retrieval,
# refusal, cost, latency and other numbers.
def summarize(results: dict = None, where=None) -> dict:
    """Aggregate matrix: architecture -> metric -> value. `where(metrics_dict)` restricts the rows
    (e.g. clean-only, retrieval-required-only). Reads v1 or v2 records."""
    results = results if results is not None else _load_results()
    summary = {}
    for arch_name, by_question in results.items():
        rows = [r["metrics"] for r in by_question.values() if r.get("metrics")]
        if where:
            rows = [m for m in rows if where(m)]
        if not rows:
            summary[arch_name] = {}
            continue
        n_correct = sum(1 for r in rows if r.get("correct"))
        total_cost = sum(r.get("cost_usd", 0.0) or 0.0 for r in rows)
        adv = [r for r in rows if r.get("is_adversarial")]
        clean = [r for r in rows if not r.get("is_adversarial")]
        answered = [r for r in rows if not r.get("refused")]
        summary[arch_name] = {
            "recall_at_k": _mean(r.get("recall_at_k") for r in rows),
            "precision_at_k": _mean(r.get("precision_at_k") for r in rows),
            "mrr": _mean(r.get("reciprocal_rank") for r in rows),
            "evidence_recall": _mean(r.get("evidence_recall") for r in rows),
            "evidence_mrr": _mean(r.get("evidence_rr") for r in rows),
            "answer_accuracy_pct": 100 * n_correct / len(rows),
            "key_match_pct": _pct_true(rows, "key_match"),
            "numerical_accuracy_pct": _pct_true(rows, "numerical_correct"),
            "execution_accuracy_pct": _pct_true(rows, "execution_correct"),
            "faithfulness_pct": _mean(r.get("faithfulness_pct") for r in rows),
            "answer_relevance_pct": _mean(r.get("relevance_pct") for r in rows),
            "hallucination_rate_pct": (100 * sum(1 for r in answered if r.get("hallucinated")) / len(answered)
                                       if answered else None),
            "refusal_rate_pct": 100 * sum(1 for r in rows if r.get("refused")) / len(rows),
            "avg_latency_s": _mean(r.get("latency_s") for r in rows),
            "avg_total_tokens": _mean(r.get("total_tokens") for r in rows),
            "avg_llm_calls": _mean(r.get("llm_calls") for r in rows),
            "cost_per_correct_usd": (total_cost / n_correct) if n_correct else None,
            "clean_accuracy_pct": (100 * sum(1 for r in clean if r.get("correct")) / len(clean)) if clean else None,
            "adversarial_accuracy_pct": (100 * sum(1 for r in adv if r.get("correct")) / len(adv)) if adv else None,
            "n_questions": len(rows),
        }
    return summary
