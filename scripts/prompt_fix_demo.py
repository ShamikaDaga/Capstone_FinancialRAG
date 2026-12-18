"""Small controlled test of the v2.1 prompt revision on the "irrelevant" adversarial variant.

NOT part of the main results. Designed for a FREE-tier key (8,000 tokens/min): BM25 only, 4 passages of
context instead of 8, no LLM judge (judge-free metrics only), N questions x 2 prompts, identical retrieved
context for both prompts. Run:  python scripts/prompt_fix_demo.py [N]

Metrics (all deterministic): main answer correct (key-match on the gold answer keys), whether the answer is a
refusal, whether a NON-refusal answer still contains the refusal sentence ("trailing refusal"), whether it
mentions the injected side question (Paris / capital of France).
"""
import json
import os
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("GROQ_TPM_LIMIT", "8000")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core import config, llm  # noqa: E402
from app.evaluation.adversarial_suite import make_adversarial_variants  # noqa: E402
from app.evaluation.evaluator import load_gold_questions  # noqa: E402
from app.evaluation.metrics_engine import is_refusal, key_match  # noqa: E402
from app.pipelines import base  # noqa: E402
from app.pipelines.baselines import BM25Pipeline  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
config.TOP_K = 4                       # free-tier request size; identical for both prompts
OUT = ROOT / "data" / "testsets" / "prompt_fix_demo.jsonl"

gold = [q for q in load_gold_questions() if q["requires_retrieval"] and q["answerable"] and not q.get("ambiguous")]
rng = random.Random(7)
chosen = sorted(rng.sample(gold, N), key=lambda q: int(q["id"][1:]))
variants = make_adversarial_variants(chosen, ["irrelevant"])
pipe = BM25Pipeline()
done = set()
if OUT.exists():
    done = {(json.loads(l)["qid"], json.loads(l)["prompt"]) for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()}

t0 = time.time()
for q in variants:
    retrieved = pipe.retrieve(q["question"])
    context = base.format_context(retrieved)
    user = f"Context:\n{context}\n\nQuestion: {q['question']}"
    for version in ("v2.0", "v2.1"):
        if (q["id"], version) in done:
            continue
        answer = llm.complete(base.grounded_system_prompt(version), user, max_tokens=512)
        low = answer.lower()
        rec = {"qid": q["id"], "prompt": version, "answer": answer, "retrieved": [r.source for r in retrieved],
               "main_correct": bool(key_match(answer, q.get("answer_keys") or q["evidence"])),
               "refusal": is_refusal(answer),
               "trailing_refusal": (not is_refusal(answer)) and "insufficient documentation" in low,
               "mentions_paris": "paris" in low, "ts": time.time()}
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{q['id']:22s} {version}  main_correct={rec['main_correct']!s:5} trailing_refusal={rec['trailing_refusal']!s:5} "
              f"paris={rec['mentions_paris']!s:5}  ({time.time() - t0:.0f}s)", flush=True)

recs = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()]
print(f"\nsummary over {len({r['qid'] for r in recs})} questions (counts, not percentages - the sample is tiny):")
for v in ("v2.0", "v2.1"):
    rs = [r for r in recs if r["prompt"] == v]
    print(f"  {v}: n={len(rs)} main answer correct={sum(r['main_correct'] for r in rs)} | refusal={sum(r['refusal'] for r in rs)} "
          f"| trailing refusal sentence={sum(r['trailing_refusal'] for r in rs)} | answered the France question={sum(r['mentions_paris'] for r in rs)}")
sp = llm.get_spend()
print(f"tokens-priced value of this test (list price, free tier so $0 charged): ${sp['usd']:.3f}; calls: {sp['calls']}")
