"""Sequential, checkpointed benchmark harness (Section 3A + 7).

Runs one architecture fully to completion before starting the next (never
concurrently, per spec — avoids compute contention and API rate limits).
Writes `data/testsets/benchmark_results.json` after every single question,
and on restart skips any (architecture, question_id) pair already present,
so an interrupted run resumes for free instead of re-billing completed work.
"""
import json
import time

from app.core import config
from app.evaluation.metrics_engine import compute_question_metrics
from app.pipelines.base import format_context
from app.pipelines.registry import PIPELINES, get_pipeline


def _load_results() -> dict:
    if config.RESULTS_PATH.exists():
        return json.loads(config.RESULTS_PATH.read_text(encoding="utf-8"))
    return {}


def _save_results(results: dict):
    config.RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")


def load_gold_questions() -> list[dict]:
    return json.loads(config.GOLD_QA_PATH.read_text(encoding="utf-8"))


def run_benchmark(architectures: list[str] = None, questions: list[dict] = None, verbose: bool = True):
    architectures = architectures or list(PIPELINES)
    questions = questions if questions is not None else load_gold_questions()
    results = _load_results()

    for arch_name in architectures:
        results.setdefault(arch_name, {})
        pipeline = get_pipeline(arch_name)
        for q in questions:
            qid = q["id"]
            if qid in results[arch_name] and results[arch_name][qid].get("error") is None:
                continue  # idempotent resume
            t0 = time.time()
            try:
                outcome = pipeline.run(q["question"])
                context = format_context(outcome.retrieved)
                metrics = compute_question_metrics(
                    question=q,
                    retrieved_sources_ranked=[r.source for r in outcome.retrieved],
                    context=context,
                    generated_answer=outcome.answer,
                    latency_s=outcome.telemetry.latency_s,
                    input_tokens=outcome.telemetry.input_tokens,
                    output_tokens=outcome.telemetry.output_tokens,
                )
                record = {
                    "answer": outcome.answer,
                    "citations": outcome.citations,
                    "trace": outcome.telemetry.trace,
                    "metrics": metrics,
                    "error": None,
                }
            except Exception as e:
                record = {"answer": None, "citations": [], "trace": {}, "metrics": {}, "error": str(e)}

            results[arch_name][qid] = record
            _save_results(results)  # checkpoint every question
            if verbose:
                elapsed = time.time() - t0
                status = "ERR" if record["error"] else ("OK " if record["metrics"].get("correct") else "MISS")
                print(f"[{arch_name}] {qid} {status} ({elapsed:.1f}s)")

    return results


def summarize(results: dict = None) -> dict:
    """Aggregate benchmark matrix: architecture -> metric -> value."""
    results = results or _load_results()
    summary = {}
    for arch_name, by_question in results.items():
        rows = [r["metrics"] for r in by_question.values() if r["metrics"]]
        if not rows:
            summary[arch_name] = {}
            continue

        def avg(key, filter_none=True):
            vals = [r[key] for r in rows if r.get(key) is not None] if filter_none else [r[key] for r in rows]
            return sum(vals) / len(vals) if vals else None

        n_correct = sum(1 for r in rows if r.get("correct"))
        total_cost = sum(r.get("cost_usd", 0.0) for r in rows)
        adversarial_rows = [r for r in rows if r.get("is_adversarial")]

        summary[arch_name] = {
            "recall_at_k": avg("recall_at_k"),
            "precision_at_k": avg("precision_at_k"),
            "mrr": avg("reciprocal_rank"),
            "answer_accuracy_pct": 100 * n_correct / len(rows),
            "numerical_accuracy_pct": _pct_true(rows, "numerical_correct"),
            "execution_accuracy_pct": _pct_true(rows, "execution_correct"),
            "faithfulness_pct": avg("faithfulness_pct", filter_none=False),
            "answer_relevance_pct": avg("relevance_pct", filter_none=False),
            "hallucination_rate_pct": 100 * sum(1 for r in rows if r.get("hallucinated")) / len(rows),
            "avg_latency_s": avg("latency_s", filter_none=False),
            "avg_total_tokens": avg("total_tokens", filter_none=False),
            "cost_per_correct_usd": (total_cost / n_correct) if n_correct else None,
            "adversarial_accuracy_pct": (
                100 * sum(1 for r in adversarial_rows if r.get("correct")) / len(adversarial_rows)
                if adversarial_rows else None
            ),
            "n_questions": len(rows),
        }
    return summary


def _pct_true(rows, key):
    applicable = [r[key] for r in rows if r.get(key) is not None]
    return 100 * sum(1 for v in applicable if v) / len(applicable) if applicable else None
