"""Local evidence that the recorded results came from real Groq API calls (makes NO API call)."""
import json, re, collections, datetime, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
recs = {}
for l in open(ROOT / "data/testsets/benchmark_runs_v2.jsonl", encoding="utf-8"):
    l = l.strip()
    if l:
        r = json.loads(l); recs[(r["arch"], r["qid"])] = r
ok = [r for r in recs.values() if r["metrics"]]
print(f"completed runs recorded: {len(ok)}")
print(f"generator calls recorded (llm_calls summed): {sum(r['metrics']['llm_calls'] for r in ok):,}")
print(f"prompt+completion tokens returned by the API for generation: {sum(r['metrics']['total_tokens'] for r in ok):,}")
judged = [r for r in ok if r['metrics']['judged_by'] != 'rule']
print(f"answers graded by an LLM judge call (judged_by != rule): {len(judged):,}  | by model: {dict(collections.Counter(r['metrics']['judged_by'] for r in judged))}")
print(f"judge cost recorded from API usage: ${sum(r['metrics']['judge_cost_usd'] for r in ok):.2f} | generation cost: ${sum(r['metrics']['cost_usd'] for r in ok):.2f}")
ts = sorted(r["ts"] for r in ok)
fmt = lambda t: datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
print(f"run timestamps (local time): first {fmt(ts[0])}, last {fmt(ts[-1])}")
by_day = collections.Counter(datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d") for t in ts)
print("runs per day:", dict(by_day))

def tail(k): return f"...{k[-4:]} (length {len(k)})" if k else "none"
envkey = ""
for line in open(ROOT / ".env", encoding="utf-8"):
    if line.startswith("GROQ_API_KEY="): envkey = line.split("=", 1)[1].strip()
# optional: path to an old launcher script that held the key, to check it is the same key
launcher = Path(sys.argv[1]) if len(sys.argv) > 1 else None
lk = ""
if launcher and launcher.exists():
    m = re.search(r'GROQ_API_KEY\s*=\s*["\']?([^"\'\s;]+)', launcher.read_text(encoding="utf-8", errors="ignore"))
    lk = m.group(1) if m else ""
print(f"key in .env now      : {tail(envkey)}")
print(f"key in old launcher  : {tail(lk)}")
print("same key?            :", envkey == lk if envkey and lk else "n/a")
