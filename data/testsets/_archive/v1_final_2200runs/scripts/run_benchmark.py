"""CLI runner for the sequential batch evaluation.

Usage (from backend/, so `app` is importable):
    python ../scripts/run_benchmark.py --pilot 5
    python ../scripts/run_benchmark.py --architectures bm25 dense
    python ../scripts/run_benchmark.py --adversarial
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.evaluation.adversarial_suite import make_adversarial_variants  # noqa: E402
from app.evaluation.evaluator import load_gold_questions, run_benchmark, summarize  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--architectures", nargs="*", default=None)
    parser.add_argument("--pilot", type=int, default=None, help="only run the first N gold questions")
    parser.add_argument("--adversarial", action="store_true", help="also run adversarial variants")
    args = parser.parse_args()

    questions = load_gold_questions()
    if args.pilot:
        questions = questions[: args.pilot]
    if args.adversarial:
        questions = questions + make_adversarial_variants(questions)

    print(f"Running {len(questions)} questions x {len(args.architectures or [1]*11)} architectures, sequentially.")
    run_benchmark(architectures=args.architectures, questions=questions)

    print("\n=== Leaderboard ===")
    for arch, metrics in summarize().items():
        print(arch, metrics)


if __name__ == "__main__":
    main()
