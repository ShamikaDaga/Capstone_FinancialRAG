from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.evaluation.evaluator import _load_results, load_gold_questions, summarize
from app.pipelines.registry import ALL_PIPELINES, get_pipeline

router = APIRouter()


# What the UI sends: the question and, if wanted, the list of architectures to run.
class QueryRequest(BaseModel):
    query: str
    architectures: list[str] | None = None


# Gives the names of all 18 systems. The UI uses this for its model selector.
@router.get("/architectures")
def list_architectures():
    return {"architectures": list(ALL_PIPELINES)}


# Runs the question on each chosen architecture and returns the answer, sources,
# the trace and the time and token numbers for each one.
@router.post("/query")
def run_query(req: QueryRequest):
    names = req.architectures or list(ALL_PIPELINES)
    unknown = [n for n in names if n not in ALL_PIPELINES]
    if unknown:
        raise HTTPException(400, f"unknown architectures: {unknown}")

    out = {}
    for name in names:
        result = get_pipeline(name).run(req.query)
        out[name] = {
            "answer": result.answer,
            "citations": result.citations,
            "trace": result.telemetry.trace,
            "latency_s": result.telemetry.latency_s,
            "total_tokens": result.telemetry.input_tokens + result.telemetry.output_tokens,
        }
    return out


# NOTE: there is deliberately no endpoint that starts a benchmark run. A benchmark run spends real money and must go through
# `scripts/run_benchmark.py`, which refuses to start without an explicit --max-spend cap.


@router.get("/benchmark/status")
def benchmark_status():
    return {"running": False, "note": "benchmark runs are started from the CLI only (scripts/run_benchmark.py)"}


# Returns the summary table of the benchmark results.
@router.get("/benchmark/results")
def benchmark_results():
    return summarize(_load_results())


# Returns every saved run.
@router.get("/benchmark/raw")
def benchmark_raw():
    return _load_results()


# Returns the gold questions.
@router.get("/questions")
def questions():
    return load_gold_questions()
