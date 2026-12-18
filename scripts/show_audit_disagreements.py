"""Print the human-vs-judge disagreements from the filled audit sheet (local, no API)."""
import sys
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = pd.read_csv("data/paper_assets/primary/human_audit_sheet.csv", encoding="utf-8-sig")
print("columns:", list(d.columns))
lab = d[d.human_correct.notna()]
print(f"rows {len(d)} | labelled {len(lab)}")
dis = lab[lab.human_correct != lab.judge_correct]
print(f"DISAGREEMENTS: {len(dis)}")
for _, r in dis.iterrows():
    print(f"- {r.qid} [{r.arch}] judge={int(r.judge_correct)} human={int(r.human_correct)} | gold: {str(r.gold_answer)[:70]} | ans: {str(r.answer)[:140]!r}")
extra = [c for c in d.columns if c not in ("qid", "arch", "question", "gold_answer", "answer", "judge_correct", "human_correct")]
for c in extra:
    notes = d[d[c].notna()]
    print(f"\nNOTES in column '{c}': {len(notes)}")
    for _, r in notes.iterrows():
        print(f"- {r.qid} [{r.arch}]: {r[c]}")
