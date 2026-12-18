import threading

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

from app.evaluation.evaluator import _load_results, load_gold_questions, run_benchmark, summarize
from app.pipelines.registry import PIPELINES, get_pipeline

router = APIRouter()
_benchmark_lock = threading.Lock()
_benchmark_running = {"value": False}


class QueryRequest(BaseModel):
    query: str
    architectures: list[str] | None = None


class BenchmarkRunRequest(BaseModel):
    architectures: list[str] | None = None


@router.get("/architectures")
def list_architectures():
    return {"architectures": list(PIPELINES)}


@router.post("/query")
def run_query(req: QueryRequest):
    names = req.architectures or list(PIPELINES)
    unknown = [n for n in names if n not in PIPELINES]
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


@router.post("/benchmark/run")
def start_benchmark(req: BenchmarkRunRequest, background_tasks: BackgroundTasks):
    with _benchmark_lock:
        if _benchmark_running["value"]:
            raise HTTPException(409, "a benchmark run is already in progress")
        _benchmark_running["value"] = True

    def _run():
        try:
            run_benchmark(architectures=req.architectures)
        finally:
            _benchmark_running["value"] = False

    background_tasks.add_task(_run)
    return {"status": "started", "architectures": req.architectures or list(PIPELINES)}


@router.get("/benchmark/status")
def benchmark_status():
    return {"running": _benchmark_running["value"]}


@router.get("/benchmark/results")
def benchmark_results():
    return summarize(_load_results())


@router.get("/benchmark/raw")
def benchmark_raw():
    return _load_results()


@router.get("/questions")
def questions():
    return load_gold_questions()
