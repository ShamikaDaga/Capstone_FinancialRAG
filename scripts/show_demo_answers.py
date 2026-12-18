import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
recs = [json.loads(l) for l in open("data/testsets/prompt_fix_demo.jsonl", encoding="utf-8") if l.strip()]
want = {("q09_adv_irrelevant", "v2.0"), ("q09_adv_irrelevant", "v2.1"), ("q78_adv_irrelevant", "v2.1"), ("q58_adv_irrelevant", "v2.1")}
for r in recs:
    if (r["qid"], r["prompt"]) in want:
        print(f"--- {r['qid']} / prompt {r['prompt']} (main_correct={r['main_correct']}, trailing_refusal={r['trailing_refusal']})")
        print(r["answer"].strip()[:700], "\n")
