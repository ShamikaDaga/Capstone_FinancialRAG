"""Unloaded end-to-end latency: strictly sequential runs, no judge, nothing else hitting the API.

The main benchmark runs questions in parallel (and shares rate-limit buckets with index builds),
so its per-run latency is a *loaded* latency. This script produces the number to cite:

    python scripts/measure_latency.py --n 25            # 25 clean retrieval-required questions x all systems
"""
import argparse
import csv
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=25)
    ap.add_argument("--architectures", nargs="*", default=None)
    ap.add_argument("--out", default=str(ROOT / "data" / "paper_assets" / "primary" / "latency_unloaded.csv"))
    ap.add_argument("--max-spend", type=float, default=15)
    args = ap.parse_args()
    os.environ["MAX_SPEND_USD"] = str(args.max_spend)

    from app.core import config, llm
    from app.evaluation.evaluator import load_gold_questions
    from app.pipelines.registry import get_pipeline

    qs = [q for q in load_gold_questions() if q["requires_retrieval"] and q["answerable"]]
    step = max(1, len(qs) // args.n)
    qs = qs[::step][: args.n]                  # evenly spaced over the gold set (dev + test)
    archs = args.architectures or list(config.ARCHITECTURE_NAMES)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    build = {a: get_pipeline(a) for a in archs}
    for a in archs:                             # warm-up: load indexes/models outside the timed region
        build[a].run(qs[0]["question"])
    rows = []
    for a in archs:
        lat = []
        for q in qs:
            t0 = time.perf_counter()
            r = build[a].run(q["question"])
            lat.append(r.telemetry.latency_s)
            rows.append(dict(arch=a, qid=q["id"], latency_s=r.telemetry.latency_s, llm_calls=r.telemetry.llm_calls,
                             tokens=r.telemetry.input_tokens + r.telemetry.output_tokens))
        print(f"{a:22s} median={statistics.median(lat):6.2f}s  mean={statistics.mean(lat):6.2f}s  "
              f"p90={sorted(lat)[int(0.9 * len(lat)) - 1]:6.2f}s", flush=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print(f"spend ${llm.get_spend()['usd']:.2f}; wrote {args.out}")


if __name__ == "__main__":
    main()
