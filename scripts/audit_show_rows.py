"""Print full question / gold / answer for given SPREADSHEET row numbers of the audit sheet (local)."""
import sys
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = pd.read_excel(r"C:\Users\shami\Downloads\Capstone\data\paper_assets\primary\human_audit_sheet.xlsx")
for xl in map(int, sys.argv[1:]):
    r = d.iloc[xl - 2]
    h = "BLANK" if pd.isna(r.human_correct) else int(r.human_correct)
    print(f"=== xl{xl} {r.qid} [{r.arch}] judge={int(r.judge_correct)} human={h}")
    print("Q   :", r.question)
    print("GOLD:", r.gold_answer)
    print("ANS :", str(r.answer).strip())
    print()
