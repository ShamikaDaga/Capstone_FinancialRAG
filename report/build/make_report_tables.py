"""Extra tables for the capstone report that are not in data/paper_assets/manuscript_tables.json.
Reads the cached chunk index (read only, never rebuilt) and the gold sets; no API calls.

    KMP_DUPLICATE_LIB_OK=TRUE python report/build/make_report_tables.py  ->  report/build/report_tables.json
"""
import collections
import json
import pickle
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT / "backend"))   # the pickled chunks are app.indexing objects
OUT = Path(__file__).with_name("report_tables.json")

chunks = pickle.load(open(next((ROOT / "data" / "cache").glob("chunks_*.pkl")), "rb"))
passages = collections.Counter(c.source for c in chunks)
company_of = {c.source: c.company for c in chunks}


def fy(source):
    stem = source.rsplit(".", 1)[0]
    m = re.search(r"_(\d{4})_(\d{2})$", stem)
    if m:
        return int(m.group(1)[:2] + m.group(2))
    m = re.search(r"_(\d{4})$", stem)
    return int(m.group(1)) if m else None


def fy_label(y):
    return f"FY{str(y)[2:]}"


# ---- per-company data sheet (NIFTY-50 annual reports and BRSR) ----
per = collections.OrderedDict()
for src in sorted(passages):
    low = src.lower()
    if not src.startswith(("1_", "2_")):
        continue
    kind = "brsr" if "brsr" in low else "ar"
    d = per.setdefault(company_of[src], {"ar": [], "brsr": [], "passages": 0})
    d[kind].append(fy(src))
    d["passages"] += passages[src]

rows = []
for comp, d in sorted(per.items()):
    def span(ys):
        ys = sorted(y for y in ys if y)
        return f"{len(ys)} ({fy_label(ys[0])}–{fy_label(ys[-1])})" if ys else "0"
    rows.append([comp, span(d["ar"]), span(d["brsr"]), f"{d['passages']:,}"])
tot_ar = sum(len(d["ar"]) for d in per.values())
tot_br = sum(len(d["brsr"]) for d in per.values())
tot_p = sum(d["passages"] for d in per.values())
rows.append(["Total", f"{tot_ar}", f"{tot_br}", f"{tot_p:,}"])
tables = {"companies": {"columns": ["Company folder", "Annual reports (fiscal years)", "BRSR reports (fiscal years)", "Passages"],
                        "rows": rows}}

# ---- regulator and dataset documents ----
rows = []
for src in sorted(passages):
    if src.startswith(("3_", "4_")):
        rows.append([src.split("/", 1)[1], f"{passages[src]:,}"])
tables["other_docs"] = {"columns": ["Document (path below the corpus folder)", "Passages"], "rows": rows}

# ---- gold-set summary by source type and split ----
gold = json.load(open(ROOT / "data/testsets/indian_fin_qa_gold.json", encoding="utf8"))
ext = json.load(open(ROOT / "data/testsets/indian_fin_qa_gold_ext.json", encoding="utf8"))
cnt = collections.Counter()
for q in gold + ext:
    cnt[(q.get("source_type") or "none", q["split"])] += 1
types = sorted({k[0] for k in cnt})
splits = ["dev", "test", "test_ext"]
rows = [[t.replace("_", " ")] + [str(cnt[(t, s)]) for s in splits] + [str(sum(cnt[(t, s)] for s in splits))] for t in types]
rows.append(["Total"] + [str(sum(cnt[(t, s)] for t in types)) for s in splits] + [str(sum(cnt.values()))])
tables["gold_source"] = {"columns": ["Source type", "Development", "Test", "Extension (test_ext)", "Total"], "rows": rows}

json.dump(tables, open(OUT, "w", encoding="utf8"), ensure_ascii=False, indent=1)
print("written", OUT, {k: len(v["rows"]) for k, v in tables.items()})
