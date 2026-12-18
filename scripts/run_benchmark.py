"""CLI runner for the checkpointed benchmark (run from anywhere).

    python scripts/run_benchmark.py --pilot 3 --architectures dense bm25 --out data/testsets/pilot.jsonl
    python scripts/run_benchmark.py --adversarial --max-spend 400
    python scripts/run_benchmark.py --generator openai/gpt-oss-120b --judge qwen/qwen3.8-27b \
        --out data/testsets/benchmark_runs_gptoss.jsonl --clean-only

Resumable: re-running the same command skips completed runs and retries errored ones.
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--architectures", nargs="*", default=None, help="default: the 11 studied + 2 controls")
    ap.add_argument("--pilot", type=int, default=None, help="only the first N gold questions")
    ap.add_argument("--ids", nargs="*", default=None, help="only these gold question ids")
    ap.add_argument("--adversarial", action="store_true", help="also run adversarial variants")
    ap.add_argument("--adv-types", nargs="*", default=None)
    ap.add_argument("--clean-only", action="store_true", help="with --adversarial: skip the clean questions")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--max-spend", type=float, default=None, help="hard USD cap for this process")
    ap.add_argument("--out", default=None, help="results JSONL path")
    ap.add_argument("--consolidated", default=None, help="consolidated JSON export path")
    ap.add_argument("--generator", default=None, help="generator model (default qwen/qwen3.8-27b)")
    ap.add_argument("--judge", default=None, help="judge model (default openai/gpt-oss-120b)")
    ap.add_argument("--gold", default=None)
    ap.add_argument("--dry-run", action="store_true", help="print run counts + estimated cost, call nothing")
    ap.add_argument("--adv-only", action="store_true", help="only the adversarial variants (alias of --adversarial --clean-only)")
    ap.add_argument("--adv-skip-noretrieval", action="store_true",
                    help="build variants only from questions that need retrieval or are unanswerable "
                         "(skips self-contained calculation / general-knowledge items)")
    args = ap.parse_args()
    if args.max_spend is None and not args.dry_run:
        sys.exit("Refusing to start: pass --max-spend <USD> (a hard cap you have approved) or --dry-run. "
                 "Paid runs must never start without an explicit cap.")

    if args.max_spend is not None:
        os.environ["MAX_SPEND_USD"] = str(args.max_spend)
    if args.out:
        os.environ["RESULTS_JSONL"] = str(Path(args.out).resolve())
    if args.consolidated:
        os.environ["RESULTS_FILE"] = str(Path(args.consolidated).resolve())
    if args.generator:
        os.environ["GROQ_MODEL"] = args.generator
    if args.judge:
        os.environ["JUDGE_MODEL"] = args.judge
    if args.gold:
        os.environ["GOLD_FILE"] = str(Path(args.gold).resolve())
    if args.workers:
        os.environ["BENCH_WORKERS"] = str(args.workers)

    from app.core import config, llm  # noqa: E402  (after env is set)
    from app.evaluation.adversarial_suite import make_adversarial_variants  # noqa: E402
    from app.evaluation.evaluator import load_gold_questions, run_benchmark, summarize  # noqa: E402

    gold = load_gold_questions()
    if args.ids:
        gold = [q for q in gold if q["id"] in set(args.ids)]
    if args.pilot:
        gold = gold[: args.pilot]
    questions = list(gold)
    if args.adv_only:
        args.adversarial = args.clean_only = True
    if args.adversarial:
        base = [q for q in gold if q["requires_retrieval"] or not q["answerable"]] if args.adv_skip_noretrieval else gold
        variants = make_adversarial_variants(base, args.adv_types)
        questions = variants if args.clean_only else questions + variants

    archs = args.architectures or list(config.ARCHITECTURE_NAMES)
    from app.evaluation.evaluator import estimate_cost, pending_runs  # noqa: E402
    pend = pending_runs(archs, questions)
    est = estimate_cost(pend)
    print("pre-flight (runs still to do -> est. USD at Groq list prices):")
    for a in archs:
        print(f"  {a:22s} {pend[a]:5d} runs  ~${pend[a] * config.EST_COST_PER_RUN_USD.get(a, 0.01):6.2f}")
    print(f"  TOTAL {sum(pend.values())} runs ~${est:.2f}  (cap: "
          f"{'none' if not config.MAX_SPEND_USD else '$%.2f' % config.MAX_SPEND_USD}; allow up to ~1.5x for retries/judge variance)", flush=True)
    if args.dry_run:
        return
    if config.MAX_SPEND_USD and est > config.MAX_SPEND_USD:
        print(f"NOTE: estimate ${est:.2f} exceeds the cap ${config.MAX_SPEND_USD:.2f}; the run will stop at the cap and can be resumed.")
    print(f"generator={config.LLM_MODEL} judge={config.JUDGE_MODEL} spend_cap=${config.MAX_SPEND_USD}\n"
          f"{len(questions)} questions x {len(archs)} systems = {len(questions) * len(archs)} runs -> {config.RESULTS_JSONL}",
          flush=True)
    run_benchmark(architectures=archs, questions=questions, workers=args.workers)

    sp = llm.get_spend()
    print(f"\nspend this process: ${sp['usd']:.2f} over {sp['calls']} calls; by model: "
          + ", ".join(f"{m}=${v:.2f}" for m, v in sp["by_model"].items()))
    print("\n=== Leaderboard (accuracy %) ===")
    for arch, m in summarize().items():
        if m:
            print(f"{arch:22s} acc={m['answer_accuracy_pct']:5.1f} key={m['key_match_pct'] or 0:5.1f} "
                  f"refuse={m['refusal_rate_pct']:5.1f} n={m['n_questions']}")


if __name__ == "__main__":
    main()
