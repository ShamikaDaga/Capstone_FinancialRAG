"""Builds data/testsets/indian_fin_qa_gold_ext.json: a FRESH held-out extension of the gold set (split = "test_ext")
and VALIDATES every fact against the corpus text.

Why: the v2 headline population has 83 retrieval-required questions, so 95% CIs are about +/-10 points. This adds
questions to narrow them. Rules (pre-registered in paper/PREREGISTRATION_v2.1.md):
  * written and machine-verified BEFORE any system is run on them; never used to tune, select or revise anything;
  * every relevant source is already referenced by the v2 gold set, i.e. already inside the fixed GraphRAG index
    (oracle document coverage is therefore unchanged) and already has a RAPTOR tree -- no index is rebuilt;
  * the original gold file (indian_fin_qa_gold.json, q01-q103) is not modified.

Validation: every evidence group must occur (after the SAME normalisation the metrics use) in at least one of the
question's relevant sources; unanswerable questions' key terms must be absent from the corpus.

    python scripts/build_gold_ext.py            # validate + write
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
import find_fact as ff  # noqa: E402
from build_gold_v2 import (CCI24, DS_A, DS_B, DS_L, FSR_D23, FSR_J25, G, Q, RBI_AR, SEBI25, ar, brsr,  # noqa: E402
                           source_type)
from app.evaluation.metrics_engine import _norm  # noqa: E402  (the matcher the benchmark itself uses)

OUT = ROOT / "data/testsets/indian_fin_qa_gold_ext.json"
SEBI24 = "3_Regulators/SEBI/SEBI_AR_2023_24.pdf"
FIRST_ID = 104

NEW = [
    # ---------------------------------------------------------------- annual reports ------------------
    Q("q104", "factual", "According to HDFC Bank's Annual Report 2024-25, what were the bank's total deposits at March 31, 2025 and its net interest margin (NIM) for the year?",
      "Total deposits Rs. 27,14,714.9 crore; net interest margin 3.48 per cent", [ar("HDFCBANK")],
      G("2714714.9 crore", "3.48 per cent"), answer_keys=G(["2714714.9", "27.15 lakh crore"], "3.48")),
    Q("q105", "factual", "What net interest margin and total deposits (standalone) did ICICI Bank report for fiscal 2025 in its Annual Report 2024-25?",
      "Net interest margin 4.32%; total deposits Rs. 16,103.48 billion", [ar("ICICIBANK")],
      G("4.32%", "16103.48"), answer_keys=G("4.32", ["16103.48", "16.10 trillion", "16,103"])),
    Q("q106", "factual", "According to State Bank of India's Annual Report 2024-25, what was the Bank's CASA ratio at end March 2025, and what level did its gross NPA decline to?",
      "CASA ratio 39.97%; gross NPA declined by Rs. 7,396 crore to Rs. 76,880 crore", [ar("SBIN")],
      G("39.97%", "76880 crore"), answer_keys=G("39.97", "76880")),
    Q("q107", "factual", "What were Axis Bank's total deposits (in Rs. billion) and net interest margin for FY 2024-25, per its Integrated Annual Report 2024-25?",
      "Total deposits Rs. 11,729.52 billion; net interest margin 3.98%", [ar("AXISBANK")],
      G("11729.52 billion", ["net interest margin (%) 3.98 4.07", "net interest margin (%) | 3.98 | 4.07", "net interest margin (%) 3.98"]),
      answer_keys=G(["11729.52", "11,729"], "3.98")),
    Q("q108", "numerical", "What profit after tax did Hindustan Unilever report for 2024-25 in its Integrated Report 2024-25, in Rs. crore?",
      "Rs. 10,644 crore", [ar("HINDUNILVR")], G("10644 cr"), answer_keys=G("10644"), num=10644, tol=0.1),
    Q("q109", "factual", "How many stores and how much retail area (in sq. ft.) does Titan report in its Annual Report 2024-25?",
      "3,312 stores and 47 lakh sq. ft. of retail area", [ar("TITAN")],
      G(["3312 stores", "3312 | stores"], "47 lakh"), answer_keys=G("3312", "47 lakh")),
    Q("q110", "factual", "By what percent did Maruti Suzuki's overall sales volumes grow in FY 2024-25, and by what percent did its exports grow, per its Annual Report 2024-25?",
      "Overall sales volumes grew 4.6%, powered by a 17.5% increase in exports (domestic sales grew 0.1%)", [ar("MARUTI")],
      G("overall sales volumes grew by 4.6%", "17.5% increase in exports"), answer_keys=G("4.6", "17.5")),
    Q("q111", "factual", "In its Annual Report 2024-25, what mobile revenue market share (RMS) does Bharti Airtel report, and by how many basis points did it improve year-on-year?",
      "39.5% revenue market share, a 178 bps improvement year-on-year", [ar("BHARTIARTL")],
      G("39.5% rms", "178 bps improvement"), answer_keys=G("39.5", "178")),
    Q("q112", "numerical", "What consolidated EBITDA and profit after tax (PAT) did Reliance Industries report for FY 2024-25 in its Annual Report 2024-25, in Rs. crore?",
      "EBITDA Rs. 1,83,422 crore (up 2.9%); PAT Rs. 81,309 crore", [ar("RELIANCE")],
      G("183422", "81309"), answer_keys=G("183422", "81309")),
    Q("q113", "factual", "How many retail stores and how much retail area does Reliance Industries report in its Annual Report 2024-25?",
      "19,340 retail stores and 77.4 million sq. ft. of retail area", [ar("RELIANCE")],
      G(["19340 retail stores", "19340 | retail stores"], "77.4 million sq. ft."), answer_keys=G("19340", "77.4")),
    Q("q114", "factual", "According to TCS's Annual Report 2024-25, what was the IT services attrition rate (LTM) for FY 2025 and the Total Contract Value (TCV) of deals won?",
      "13.3% LTM attrition in IT services; TCV of US$ 39.4 billion", [ar("TCS")],
      G("it services at 13.3%", "us$ 39.4 billion"), answer_keys=G("13.3", "39.4")),
    Q("q115", "numerical", "What shareholder payout (in Rs. crore) and payout ratio did TCS report for FY 2024-25 in its Annual Report 2024-25?",
      "Shareholder payout Rs. 45,588 crore, a payout ratio of 94%", [ar("TCS")],
      G("45588 crore", "payout ratio of 94%"), answer_keys=G("45588", "94%")),
    Q("q116", "factual", "How large was Infosys's large deal total contract value (TCV, in US$ billion) in fiscal 2025, and how many US$50 million+ clients did it have, per its Annual Report 2024-25?",
      "Large deal TCV of US$ 11.6 billion; 85 clients of US$50 million+", [ar("INFY")],
      G(["(total contract value in us$ billion) 11.6", "(total contract value in us$ billion) | 11.6"],
        ["number of us$50 million + clients 85", "number of us$50 million + clients | 85"]), answer_keys=G("11.6", "85")),
    Q("q117", "factual", "What was Larsen & Toubro's order book at the end of FY 2024-25 and by what percent did it grow year-on-year, per its Annual Report 2024-25?",
      "Rs. 5.79 lakh crore, a growth of 22% year-on-year", [ar("LT")],
      G("5.79 lakh crore", "growth of 22% year-on"), answer_keys=G("5.79", "22%")),
    Q("q118", "factual", "According to Tech Mahindra's Annual Report 2024-25, what was the IT employee attrition rate and how many active clients did it have?",
      "IT employee attrition 11.8%; 1,162 active clients", [ar("TECHM")],
      G("it employee attrition : 11.8%", "active clients: 1162"), answer_keys=G("11.8", "1162")),
    Q("q119", "numerical", "What total dividend per share (final plus interim) did NTPC declare for FY 2024-25, per its Annual Report 2024-25?",
      "Rs. 8.35 per share (final dividend Rs. 3.35 plus interim dividends Rs. 5)", [ar("NTPC")],
      G("8.35 per share"), answer_keys=G("8.35"), num=8.35, tol=0.1),
    Q("q120", "factual", "What revenue (in Rs. crore) and growth did HCLSoftware report in HCLTech's Annual Report 2024-25?",
      "Rs. 12,049 crore, a growth of 5.2%", [ar("HCLTECH")],
      G("12049 crores, a growth of 5.2%"), answer_keys=G("12049", "5.2")),
    Q("q121", "numerical", "What Segment Revenue did ITC's FMCG businesses record in FY 2024-25, in Rs. crore, per its Annual Report 2024-25?",
      "Rs. 21,981.57 crore (previous year Rs. 20,966.83 crore)", [ar("ITC")],
      G("21981.57 crores"), answer_keys=G(["21981.57", "21,981.57"]), num=21981.57, tol=0.1),
    # ---------------------------------------------------------------- BRSR ---------------------------
    Q("q122", "brsr", "According to TCS's BRSR for FY 2024-25, what was the total number of employees (permanent plus other than permanent) and what percentage of them were female?",
      "6,36,833 total employees, of which 35.3% were female", [brsr("TCS")],
      G("636833", "225105"), answer_keys=G("636833", "35.3")),
    Q("q123", "brsr", "According to HDFC Bank's Annual Report / BRSR for FY 2024-25, how many total employees did the bank have and what share of its workforce were women?",
      "2,14,521 total employees; women were 26.1% of the workforce", [brsr("HDFCBANK")],
      G(["214521 total employees 26.1% women in workforce", "214521 | total employees | 26.1% | women in workforce", "214521"]),
      answer_keys=G("214521", "26.1")),
    Q("q124", "brsr", "According to Reliance Industries' BRSR for FY 2024-25, what was the total volume of water consumed, in kilolitres?",
      "20,84,65,383 kilolitres", [brsr("RELIANCE")], G("208465383"), answer_keys=G("208465383"), num=208465383, tol=0.1),
    # ---------------------------------------------------------------- regulators ---------------------
    Q("q125", "regulatory", "In its Annual Report 2024-25, what real GDP growth and CPI inflation did the Reserve Bank of India project for 2025-26?",
      "Real GDP growth projected at 6.5 per cent and CPI inflation at 4.0 per cent for 2025-26", [RBI_AR],
      G("real gdp growth for 2025-26 is projected at 6.5 per cent", "cpi inflation for 2025-26 is projected at 4.0 per cent"),
      answer_keys=G("6.5", "4.0")),
    Q("q126", "regulatory", "What was the size of the Reserve Bank of India's balance sheet as on March 31, 2025, and by what percent did it increase, per its Annual Report 2024-25?",
      "Rs. 76,25,421.93 crore, an increase of 8.20 per cent", [RBI_AR],
      G("7625421.93 crore", "8.20 per cent"), answer_keys=G("7625421.93", "8.20")),
    Q("q127", "regulatory", "According to RBI's Financial Stability Report (June 2025), what were the GNPA and NNPA ratios of scheduled commercial banks?",
      "GNPA ratio 2.3 per cent and NNPA ratio 0.5 per cent (multi-decadal lows)", [FSR_J25],
      G("2.3 per cent and 0.5 per cent, respectively"), answer_keys=G("2.3", "0.5")),
    Q("q128", "regulatory", "According to RBI's Financial Stability Report (December 2023), what were the GNPA and NNPA ratios of scheduled commercial banks in September 2023?",
      "GNPA ratio 3.2 per cent and NNPA ratio 0.8 per cent", [FSR_D23],
      G("3.2 per cent and 0.8 per cent, respectively"), answer_keys=G("3.2", "0.8")),
    Q("q129", "regulatory", "According to SEBI's Annual Report 2024-25, to what level did all-India market capitalisation expand at the end of March 2025, and by what percent?",
      "Rs. 414 trillion, an expansion of 6.9 per cent (ranking fifth in the world)", [SEBI25],
      G("414 trillion", "expanded by 6.9 per cent"), answer_keys=G("414", "6.9")),
    Q("q130", "regulatory", "According to SEBI's Annual Report 2024-25, how many unique mutual fund investors were there in March 2020 and by March 2025?",
      "Rose from 2.2 crore to over 5.4 crore", [SEBI25],
      G("from 2.2 crore to over 5.4 crore"), answer_keys=G("2.2", "5.4")),
    Q("q131", "regulatory", "By what percent did the market capitalisation of BSE and NSE each surge in 2023-24, according to SEBI's Annual Report 2023-24?",
      "49.9 per cent", [SEBI24], G("surged by 49.9 per cent"), answer_keys=G("49.9")),
    Q("q132", "regulatory", "According to the Competition Commission of India's Annual Report 2023-24, what amount of penalty (Rs. crore) did the Commission levy in 2023-24, and how many proposed combinations were approved or disposed of that year?",
      "Penalty levied Rs. 2.55 crore in 2023-24; 101 proposed combinations approved/disposed of", [CCI24],
      G(["1335.77 2672.48 2.55", "1335.77|2672.48|2.55"], ["93 99 101", "93|99|101"]), answer_keys=G("2.55", "101")),
    # ---------------------------------------------------------------- review datasets ----------------
    Q("q133", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what are Hindustan Unilever's employee rating and number of reviews?",
      "Rating 4.3 with about 4.4k reviews", [DS_A], G("hindustan unilever | 4.3 | 4.4k"), answer_keys=G("4.3", "4.4k")),
    Q("q134", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what are Titan Company's employee rating and number of reviews?",
      "Rating 4.4 with about 2k reviews", [DS_A], G("titan company | 4.4 | 2k"), answer_keys=G("4.4", "2k")),
    Q("q135", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what industry category is listed for Asian Paints, and what are its rating and number of reviews?",
      "Chemicals; rating 4.1 with about 5.4k reviews", [DS_A], G("asian paints | 4.1 | 5.4k | chemicals"), answer_keys=G("chemicals", "4.1", "5.4k")),
    Q("q136", "multi_hop", "According to the AmbitionBox company-reviews dataset (output.csv), which is rated higher: Tata Motors or Mahindra & Mahindra?",
      "Tata Motors (4.2) is rated higher than Mahindra & Mahindra (4.1)", [DS_A],
      G("tata motors | 4.2 | 9.9k", "mahindra & mahindra | 4.1 | 7.7k"), answer_keys=G("tata motors", "4.2", "4.1")),
    Q("q137", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what are Kotak Mahindra Bank's number of reviews and industry category?",
      "About 12.1k reviews; Banking", [DS_A], G("kotak mahindra bank | 3.8 | 12.1k | banking"), answer_keys=G("12.1k", "banking")),
    Q("q138", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what company age is listed for Hero MotoCorp?",
      "39 years old", [DS_A], G("hero motocorp | 4.1 | 3.6k | automobile"), answer_keys=G("39 years")),
    Q("q139", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what company age and industry category are listed for State Bank of India?",
      "217 years old; Banking", [DS_A], G("state bank of india | 3.8 | 2.8k | banking"), answer_keys=G("217 years", "banking")),
    Q("q140", "corporate_review", "According to the Top Indian Companies dataset (ambitionbox_companies.xlsx), what are Reliance Industries's rating and rating count?",
      "Rating 4.0 with a rating count of 21k", [DS_B], G(["reliance industries | 4 | 21k", "reliance industries | 4.0 | 21k"]), answer_keys=G("21k")),
    Q("q141", "corporate_review", "According to the Top Indian Companies dataset (ambitionbox_companies.xlsx), what are Cipla's rating and rating count?",
      "Rating 4.1 with a rating count of 8.9k", [DS_B], G("cipla | 4.1 | 8.9k"), answer_keys=G("4.1", "8.9k")),
    Q("q142", "corporate_review", "According to the Top Indian Companies dataset (ambitionbox_companies.xlsx), what are Tata Steel's rating and rating count?",
      "Rating 4.0 with a rating count of 10.3k", [DS_B], G(["tata steel | 4 | 10.3k", "tata steel | 4.0 | 10.3k"]), answer_keys=G("10.3k")),
    Q("q143", "multi_hop", "In the Top Indian Companies dataset (ambitionbox_companies.xlsx), which is rated highest among Tata Motors, Mahindra & Mahindra and Hero MotoCorp?",
      "Tata Motors (4.1), ahead of Mahindra & Mahindra (4.0) and Hero MotoCorp (4.0)", [DS_B],
      G("tata motors | 4.1 | 14.6k", ["mahindra & mahindra | 4 | 12.7k", "mahindra & mahindra | 4.0 | 12.7k"],
        ["hero motocorp | 4 | 5.7k", "hero motocorp | 4.0 | 5.7k"]), answer_keys=G("tata motors", "4.1")),
    Q("q144", "corporate_review", "In the Top Indian Companies dataset (ambitionbox_companies.xlsx), how many ratings does Kotak Mahindra Bank have, and what is its rating?",
      "23.4k ratings; rating 3.6", [DS_B], G("kotak mahindra bank | 3.6 | 23.4k"), answer_keys=G("23.4k", "3.6")),
    Q("q145", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Intel lay off and when, and what reason was given?",
      "15,000 employees in Aug 2024; reason: reduce costs by $10B by 2025", [DS_L],
      G("intel | semiconductor | 15000 | aug 2024 | reduce costs by $10b by 2025"), answer_keys=G("15000", "aug 2024")),
    Q("q146", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Cisco lay off and when, and what reason was given?",
      "5,600 employees in Aug 2024; reorganization and cost reduction", [DS_L],
      G("cisco | networking | 5600 | aug 2024 | reorganization and cost reduction"), answer_keys=G("5600", "aug 2024")),
    Q("q147", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Meta lay off and when, and what reason was given?",
      "3,600 employees in Jan 2025; remove low performers", [DS_L],
      G("meta | social media | 3600 | jan 2025 | remove low performers"), answer_keys=G("3600", "jan 2025")),
    Q("q148", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Tesla lay off and what was the stated reason?",
      "14,000 employees; post-pandemic cost-cutting", [DS_L],
      G("tesla | automotive | 14000 | 2024 | post-pandemic cost-cutting"), answer_keys=G("14000", "post-pandemic")),
    Q("q149", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Microsoft lay off in its gaming business and when?",
      "1,900 employees in Jan 2024 (post-acquisition restructuring)", [DS_L],
      G("microsoft | gaming | 1900 | jan 2024 | post-acquisition restructuring"), answer_keys=G("1900", "jan 2024")),
    Q("q150", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Block lay off and when?",
      "931 employees in Mar 2025", [DS_L],
      G("block | financial services | 931 | mar 2025 | reorganization"), answer_keys=G("931", "mar 2025")),
    # ---------------------------------------------------------------- multi-source -------------------
    Q("q151", "multi_hop", "Compare the total deposits of Axis Bank and ICICI Bank (standalone) at March 31, 2025 per their Annual Reports 2024-25 -- which is larger and what are the figures in Rs. billion?",
      "ICICI Bank's total deposits (Rs. 16,103.48 billion) are larger than Axis Bank's (Rs. 11,729.52 billion)", [ar("AXISBANK"), ar("ICICIBANK")],
      G("11729.52 billion", "16103.48"), answer_keys=G("11729.52", "16103.48", "icici")),
    Q("q152", "multi_hop", "Compare Larsen & Toubro's rating in the AmbitionBox company-reviews dataset (output.csv) with its rating in the Top Indian Companies dataset (ambitionbox_companies.xlsx). What does each say?",
      "4.0 in output.csv and 3.9 in ambitionbox_companies.xlsx", [DS_A, DS_B],
      G(["larsen & toubro limited | 4 | 16.4k", "larsen & toubro limited | 4.0 | 16.4k"], "larsen & toubro limited | 3.9 | 24.9k"),
      answer_keys=G("4.0", "3.9")),
    Q("q153", "multi_hop", "Compare HCLTech's total headcount at the end of FY 2024-25 (HCLTech Annual Report 2024-25) with the number of permanent employees TCS had on its rolls (TCS Annual Report 2024-25). Which is larger?",
      "TCS had 6,07,979 permanent employees versus HCLTech's headcount of 223,420, so TCS is larger", [ar("HCLTECH"), ar("TCS")],
      G("223420", "607979"), answer_keys=G("223420", "607979", "tcs")),
    Q("q154", "multi_hop", "Per the Indian startup layoffs dataset, compare the number of employees laid off by Tesla and by Meta -- which is larger and by how many?",
      "Tesla (14,000) is larger than Meta (3,600), by 10,400 employees", [DS_L],
      G("tesla | automotive | 14000", "meta | social media | 3600"), answer_keys=G("14000", "3600", "10400")),
    # ---------------------------------------------------------------- unanswerable -------------------
    Q("q155", "unanswerable", "What was Infosys's consolidated revenue for FY 2027-28 according to its annual report in this corpus?",
      "Insufficient documentation in provided reports -- the corpus holds annual reports only up to FY 2025-26.", [], ans=False, req=False),
    Q("q156", "unanswerable", "According to the Naukri employee-reviews dataset in this corpus, what is TCS's overall rating?",
      "Insufficient documentation in provided reports -- the corpus holds no Naukri dataset (only the AmbitionBox and layoffs datasets).", [], ans=False, req=False),
    Q("q157", "unanswerable", "What was ixigo's net profit for FY 2024-25 according to its annual report in this corpus?",
      "Insufficient documentation in provided reports -- the corpus holds no ixigo report.", [], ans=False, req=False),
    Q("q158", "unanswerable", "How many demat accounts did SEBI report as of March 31, 2030, according to its annual report in this corpus?",
      "Insufficient documentation in provided reports -- no SEBI report for that year exists in the corpus.", [], ans=False, req=False),
    # ---------------------------------------------------------------- no retrieval -------------------
    Q("q159", "direct_no_retrieval", "What does the financial ratio ROCE stand for?", "Return on Capital Employed", [],
      answer_keys=G("return on capital employed"), req=False),
    Q("q160", "direct_no_retrieval", "If a company's revenue is Rs. 400 crore and its net profit is Rs. 60 crore, what is its net profit margin?", "15%", [],
      answer_keys=G("15%"), num=15, tol=0.5, req=False),
    Q("q161", "direct_no_retrieval", "In banking, what does the abbreviation NPA stand for?", "Non-Performing Asset (or Assets)", [],
      answer_keys=G(["non-performing asset", "non performing asset", "nonperforming asset"]), req=False),
]

for i, q in enumerate(NEW):
    assert q["id"] == f"q{FIRST_ID + i}", (i, q["id"])

# terms an unanswerable question relies on being ABSENT from the corpus (checked against every parsed document)
ABSENT_TERMS = {"q156": ["naukri employee", "naukri.com employee review"], "q157": ["ixigo"]}


def main():
    idx = ff.build_index()
    text_cache, bad = {}, []

    def doc_text(s):
        if s not in text_cache:
            text_cache[s] = _norm(ff.load_text(idx[s]))
        return text_cache[s]

    for q in NEW:
        q["split"] = "test_ext"
        q["source_type"] = source_type(q["relevant_sources"])
        docs = []
        for s in q["relevant_sources"]:
            if s not in idx:
                bad.append((q["id"], "missing source", s))
            else:
                docs.append(doc_text(s))
        for grp in q["evidence"]:
            if not any(_norm(alt) in d for alt in grp for d in docs):
                bad.append((q["id"], "evidence not found", grp))
        for grp in (q.get("answer_keys") or []):
            pass  # answer keys are matched against model answers, not documents
    # unanswerable questions: key terms must be absent everywhere
    if ABSENT_TERMS:
        want = {t: [] for ts in ABSENT_TERMS.values() for t in ts}
        for s in idx:
            t = doc_text(s)
            for term in want:
                if _norm(term) in t:
                    want[term].append(s)
            text_cache.pop(s, None)
        for qid, terms in ABSENT_TERMS.items():
            for term in terms:
                if want[term]:
                    bad.append((qid, "term present in corpus", term, want[term][:3]))
    ids = [q["id"] for q in NEW]
    assert len(ids) == len(set(ids))
    # a gold question must not repeat an existing one verbatim
    old = json.loads((ROOT / "data/testsets/indian_fin_qa_gold.json").read_text(encoding="utf-8"))
    dup = {q["question"] for q in old} & {q["question"] for q in NEW}
    if dup:
        bad.append(("duplicate of an existing question", sorted(dup)))
    # every relevant source must already be referenced by the v2 gold set (GraphRAG / RAPTOR coverage unchanged)
    ref = {s for q in old for s in q.get("relevant_sources", [])}
    for q in NEW:
        for s in q["relevant_sources"]:
            if s not in ref:
                bad.append((q["id"], "source not referenced by the v2 gold set", s))
    if bad:
        print("VALIDATION FAILURES:")
        for b in bad:
            print("  ", b)
        sys.exit(1)
    OUT.write_text(json.dumps(NEW, indent=2, ensure_ascii=False), encoding="utf-8")
    n_ret = sum(q["requires_retrieval"] and q["answerable"] for q in NEW)
    print(f"wrote {len(NEW)} questions -> {OUT}")
    print(f"  retrieval-required answerable={n_ret}; no-retrieval={sum(not q['requires_retrieval'] and q['answerable'] for q in NEW)}; "
          f"unanswerable={sum(not q['answerable'] for q in NEW)}")
    print("  by source_type:", dict(Counter(q["source_type"] for q in NEW)))
    print("  by category   :", dict(Counter(q["category"] for q in NEW)))


if __name__ == "__main__":
    main()
