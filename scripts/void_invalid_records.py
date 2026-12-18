"""Void run records that are provably invalid, WITHOUT deleting anything (the JSONL is append-only).

A voided record is superseded by an appended tombstone record (same arch/qid, `error` set, `voided_record_ts`
pointing at the original), so the harness treats the run as pending and the analysis skips it.

Currently implemented rule (the only invalid-record class found in the audit of the v2 result files):
  program_of_thought records with ZERO LLM calls. Program-of-Thought's error handler used to swallow API
  failures; during the Groq billing restriction (HTTP 400) its extraction call failed, the failure was recorded
  as a refusal, and the record looked complete. A pipeline run that made no API call cannot be a valid answer.

    python scripts/void_invalid_records.py --runs data/testsets/benchmark_runs_gptoss.jsonl          # report only
    python scripts/void_invalid_records.py --runs data/testsets/benchmark_runs_gptoss.jsonl --apply  # append tombstones
"""
import argparse
import json
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    path = Path(args.runs)
    latest = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            latest[(r["arch"], r["qid"])] = r
    bad = [r for r in latest.values()
           if r["arch"] == "program_of_thought" and not r.get("error")
           and (r.get("metrics") or {}).get("llm_calls", 1) == 0]
    print(f"{len(latest)} latest records; {len(bad)} invalid (program_of_thought with 0 LLM calls)")
    if not args.apply:
        return
    with open(path, "a", encoding="utf-8") as f:
        for r in bad:
            tomb = {"arch": r["arch"], "qid": r["qid"], "gen_model": r.get("gen_model"),
                    "prompt_version": r.get("prompt_version"), "ts": time.time(),
                    "answer": None, "citations": [], "trace": {}, "retrieved": [], "metrics": {},
                    "voided_record_ts": r.get("ts"),
                    "error": "VoidedInvalid: zero LLM calls (API failure swallowed by the pipeline's error handler during the "
                             "Groq billing restriction); superseded so the run is retried"}
            f.write(json.dumps(tomb, ensure_ascii=False) + "\n")
    print(f"appended {len(bad)} tombstone records to {path}")


if __name__ == "__main__":
    main()
