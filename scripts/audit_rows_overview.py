"""Compact overview of every audit row so notes can be matched to rows (local, no API).

    python scripts/audit_rows_overview.py [path-to-xlsx-or-csv]
"""
import datetime
import os
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CANDIDATES = [Path(r"C:\Users\shami\Downloads\Capstone\data\paper_assets\primary\human_audit_sheet.xlsx"),
              Path(r"C:\Users\shami\Downloads\human_audit_sheet.xlsx")]


def load(p: Path) -> pd.DataFrame:
    return pd.read_excel(p) if p.suffix == ".xlsx" else pd.read_csv(p, encoding="utf-8-sig")


if len(sys.argv) > 1:
    paths = [Path(sys.argv[1])]
else:
    paths = CANDIDATES
    for p in paths:
        if p.exists():
            d = load(p)
            print(f"{p}  modified {datetime.datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d %H:%M}  "
                  f"rows={len(d)} human labels={int(d.human_correct.notna().sum())} columns={list(d.columns)}")
    paths = [max((p for p in paths if p.exists()), key=lambda p: p.stat().st_mtime)]
p = paths[0]
d = load(p)
print(f"\nUSING {p}\n")
for i, r in d.iterrows():
    a = str(r.answer)
    low = a.lower()
    flags = [f for f, k in (("PARIS", "paris"), ("INSUFF", "insufficient"), ("COLLEAGUE", "colleague")) if k in low]
    h = "" if pd.isna(r.human_correct) else int(r.human_correct)
    print(f"idx{i+1:3d} xl{i+2:3d} {r.qid:28s} {r.arch:19s} J={int(r.judge_correct)} H={h!s:>2} {','.join(flags):18s} {a[:68]!r}")
