"""Builds data/testsets/indian_fin_qa_gold.json (v2) and VALIDATES it against the corpus text.

  * q01-q40 ("dev"): the original 40 questions, kept verbatim except (a) the three AmbitionBox
    questions now name their dataset file unambiguously (the corpus holds two AmbitionBox datasets
    that rate the same company differently, e.g. TCS 3.8 vs 3.2) and (b) new fields.
  * q41-q103 ("test"): 63 new questions, every fact hand-verified against the parsed source text
    (see scripts/find_fact.py); none was used while tuning any system.

Fields added to every question
  requires_retrieval  False if the answer is in the question itself or is general knowledge
  answerable          False for questions the corpus cannot answer (correct behaviour = abstain)
  evidence            list of groups (each a list of alternative strings); the retrieved passages
                      must contain every group for the question to be answerable from context
  answer_keys         same shape; judge-free correctness = every group appears in the answer
                      (defaults to `evidence`)
  source_type         annual_report | brsr | regulator | review_dataset | none
  split               dev (original 40) | test (new 63)

Validation: each evidence group must occur in at least one of the question's relevant_sources.
Run:  python scripts/build_gold_v2.py
"""
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import find_fact as ff  # noqa: E402

V1 = ROOT / "data/testsets/_archive/v1_final_2200runs/indian_fin_qa_gold.json"
OUT = ROOT / "data/testsets/indian_fin_qa_gold.json"

AR = "1_NIFTY50_Annual_Reports/{0}/{0}_AR_2025.pdf"
def ar(t, name=None): return f"1_NIFTY50_Annual_Reports/{t}/{name or t}_AR_2025.pdf"
def brsr(t): return f"2_NIFTY50_BRSR_Reports/{t}/{t}_BRSR_2024_25.pdf"
RBI_AR = "3_Regulators/RBI/ANNUAL REPORTS/RBI_AR_2024_25.pdf"
FSR_J25 = "3_Regulators/RBI/FINANCIAL STABILITY REPORTS/RBI_FSR_June_2025.pdf"
FSR_D23 = "3_Regulators/RBI/FINANCIAL STABILITY REPORTS/RBI_FSR_Dec_2023.pdf"
SEBI25 = "3_Regulators/SEBI/SEBI_AR_2024_25.pdf"
CCI24 = "3_Regulators/CCI/CCI_AR_2023_24.pdf"
DS_A = "4_Corporate_Reviews/2_AmbitionBox/output.csv"
DS_B = "4_Corporate_Reviews/1_Top_Indian_Companies_Dataset/ambitionbox_companies.xlsx"
DS_L = "4_Corporate_Reviews/3_Indian_Startup_Layoff/Layoffs_Dataset.csv"
NOT_DOC = "Insufficient documentation in provided reports -- "


def G(*groups):
    """evidence/answer_keys helper: each arg is a string or a list of alternatives."""
    return [[g] if isinstance(g, str) else list(g) for g in groups]


# --- dev-set overlays: id -> fields to set/override on the original question -----------------
DEV = {
    "q01": dict(evidence=G("255324")),
    "q02": dict(evidence=G("48797")),
    "q03": dict(requires_retrieval=False),
    "q04": dict(requires_retrieval=False),
    "q05": dict(evidence=G("(for 23 years)"), answer_keys=G(["23 years", "23 consecutive", "for 23"])),
    "q06": dict(evidence=G("(for 20 years)"), answer_keys=G(["20 years", "20 consecutive", "for 20"])),
    "q07": dict(evidence=G("(for 18 years)"), answer_keys=G(["18 years", "18 consecutive", "for 18"])),
    "q08": dict(evidence=G("paperboards, paper & packaging"),
                answer_keys=G("cigarettes", "agri", "paperboards")),
    "q09": dict(evidence=G("paytm | fintech | 3500 | 2024 | rbi ban"), answer_keys=G(["3500", "3,500"], "rbi")),
    "q10": dict(evidence=G("flipkart | e-commerce | 1100–1500"), answer_keys=G("flipkart")),
    "q11": dict(evidence=G("reserve bank of india"), answer_keys=G(["reserve bank of india", "rbi"])),
    "q12": dict(evidence=G("competition commission of india"), answer_keys=G(["competition commission", "cci"])),
    "q13": dict(evidence=G("securities and exchange board of india"),
                answer_keys=G(["sebi", "securities and exchange board"])),
    "q14": dict(evidence=G("255324", "paytm | fintech | 3500"), answer_keys=G(["5.99", "6.0%", "6%", "5.98"], "3500")),
    "q15": dict(requires_retrieval=False, answer_keys=G("earnings before interest")),
    "q16": dict(requires_retrieval=False, answer_keys=G(["year-over-year", "year over year"])),
    "q17": dict(answerable=False),
    "q18": dict(evidence=G("193159")),
    "q19": dict(requires_retrieval=False),
    "q20": dict(evidence=G("126 per share"), answer_keys=G("126")),
    "q21": dict(evidence=G("980136")),
    "q22": dict(evidence=G("69648")),
    "q23": dict(requires_retrieval=False),
    "q24": dict(evidence=G("162990")),
    "q25": dict(evidence=G("26713")),
    "q26": dict(requires_retrieval=False),
    "q27": dict(evidence=G("28055.11")),
    "q28": dict(requires_retrieval=False),
    "q29": dict(question="According to the AmbitionBox company-reviews dataset (output.csv), what is TCS's employee "
                         "rating and approximately how many reviews does it have?",
                evidence=G("tcs | 3.8 | 61.4k"), answer_keys=G("3.8", "61.4k")),
    "q30": dict(question="According to the AmbitionBox company-reviews dataset (output.csv), which of ICICI Bank, "
                         "HDFC Bank, or Axis Bank has the highest employee rating?",
                evidence=G("icici bank | 4 | 29.1k", "hdfc bank | 3.9 | 28.5k", "axis bank | 3.8 | 19.2k"),
                answer_keys=G("icici")),
    "q31": dict(evidence=G("980136", "162990")),
    "q32": dict(evidence=G("255324", "28055.11")),
    "q33": dict(evidence=G("scores 2.0"), answer_keys=G("scores 2.0")),
    "q34": dict(requires_retrieval=False, answer_keys=G("compound annual growth rate")),
    "q35": dict(answerable=False),
    "q36": dict(question="According to the AmbitionBox company-reviews dataset (output.csv), what industry category "
                         "and company age is listed for TCS?",
                evidence=G("tcs | 3.8 | 61.4k | it services & consulting"),
                answer_keys=G(["it services & consulting", "it services and consulting"], "55 years")),
    "q37": dict(evidence=G("64.50 8.3% growth"), answer_keys=G("64.50", "8.3%")),
    "q38": dict(evidence=G("1768 crores"), answer_keys=G("1768", "11%")),
    "q39": dict(evidence=G("48797", "69648")),
    "q40": dict(evidence=G("34549"), answer_keys=G("34549", "44.8%")),
}


def Q(qid, category, question, gold, rel, evidence=None, answer_keys=None, num=None, tol=0.5,
      exe=False, req=True, ans=True):
    return dict(
        id=qid, category=category, question=question, gold_answer=gold,
        is_numerical=num is not None, expected_value=num, tolerance_pct=tol if num is not None else None,
        is_executable=exe, relevant_sources=rel, is_adversarial=False,
        requires_retrieval=req, answerable=ans,
        evidence=evidence or [], **({"answer_keys": answer_keys} if answer_keys else {}),
    )


NEW = [
    # ---- annual reports: headline financials --------------------------------------------------
    Q("q41", "numerical", "What was HCLTech's consolidated revenue from operations for FY 2024-25, in Rs. crore, per its Annual Report 2024-25?",
      "Rs. 1,17,055 crore", [ar("HCLTECH")], G("117055"), num=117055),
    Q("q42", "numerical", "What was Hindustan Unilever's total revenue from operations for FY 2024-25, in Rs. crore, per its Annual Report 2024-25?",
      "Rs. 61,469 crore", [ar("HINDUNILVR")], G("61469"), num=61469),
    Q("q43", "numerical", "What was Titan Company's consolidated revenue from operations for FY 2024-25, in Rs. crore, per its Annual Report 2024-25?",
      "Rs. 60,456 crore", [ar("TITAN")], G("60456"), num=60456),
    Q("q44", "numerical", "What was Maruti Suzuki India's revenue from operations for FY 2024-25, in Rs. million, per its Annual Report 2024-25?",
      "Rs. 1,519,001 million (about Rs. 1.52 lakh crore)", [ar("MARUTI")], G("1519001"), num=1519001),
    Q("q45", "numerical", "What was Wipro's consolidated revenue from operations for FY 2024-25, in Rs. million, per its Annual Report 2024-25?",
      "Rs. 890,884 million (about Rs. 89,088 crore)", [ar("WIPRO")], G("890884"), num=890884),
    Q("q46", "numerical", "What was Nestle India's revenue from operations for the financial year ended 31 March 2025, in Rs. million, per its Annual Report?",
      "Rs. 202,015.6 million", [ar("NESTLEIND")], G("202015.6"), num=202015.6),
    Q("q47", "numerical", "What was ICICI Bank's standalone profit after tax for fiscal 2025, in Rs. billion, per its Annual Report 2024-25?",
      "Rs. 472.27 billion", [ar("ICICIBANK")], G("472.27"), num=472.27),
    Q("q48", "numerical", "What was State Bank of India's net profit for FY 2024-25 (FY2025), in Rs. crore, per its Annual Report?",
      "Rs. 70,901 crore", [ar("SBIN")], G("70901"), num=70901),
    Q("q49", "numerical", "What was Kotak Mahindra Bank's consolidated profit after tax for FY 2024-25, in Rs. crore, per its Integrated Annual Report 2024-25?",
      "Rs. 22,125.99 crore", [ar("KOTAKBANK")], G("22125.99"), num=22125.99),
    Q("q50", "numerical", "What was Larsen & Toubro's gross revenue from operations for 2024-25, in Rs. crore, per the ten-year financial summary in its Annual Report 2024-25?",
      "Rs. 1,42,509 crore", [ar("LT")], G("142509"), num=142509),
    Q("q51", "numerical", "What was Tech Mahindra's standalone revenue from operations for financial year 2024-25, in Rs. million, per its Annual Report 2024-25?",
      "Rs. 446,172 million", [ar("TECHM")], G("446172"), num=446172),
    # ---- annual reports: operational facts -----------------------------------------------------
    Q("q52", "factual", "According to TCS's Annual Report 2024-25, how many permanent employees were on the company's rolls?",
      "6,07,979 permanent employees", [ar("TCS")], G("607979"), num=607979, tol=0.1),
    Q("q53", "factual", "How many employees did Infosys have on a consolidated basis as of March 31, 2025, per its Annual Report 2024-25?",
      "3,23,578 employees (consolidated)", [ar("INFY")], G("323578"), num=323578, tol=0.1),
    Q("q54", "factual", "According to HDFC Bank's Annual Report 2024-25, how many branches does the bank have?",
      "9,455 branches", [ar("HDFCBANK")], G("9455 branches"), num=9455, tol=0.1),
    Q("q55", "factual", "How many branches did Axis Bank have in fiscal 2025 per its Integrated Annual Report 2024-25, and how many branches were opened during the year?",
      "5,876 branches, with a record 500 branches opened in fiscal 2025", [ar("AXISBANK")],
      G("5876 branches", "500 branches"), answer_keys=G("5876", "500")),
    Q("q56", "factual", "How many branches and ATMs/CRMs did ICICI Bank have at March 31, 2025, per its Annual Report 2024-25?",
      "6,983 branches and 16,285 ATMs/CRMs", [ar("ICICIBANK")], G("6983 branches", "16285 atms"),
      answer_keys=G("6983", "16285")),
    Q("q57", "factual", "In its Annual Report 2024-25, how large a customer base does Bharti Airtel cite when describing its collaboration with Bajaj Finance?",
      "375 million customers", [ar("BHARTIARTL")], G("customer base of 375 million"), answer_keys=G("375 million")),
    Q("q58", "factual", "According to NTPC's Annual Report 2024-25, what installed capacity has NTPC reached after doubling its capacity over the past ten years?",
      "83 GW", [ar("NTPC")], G("reached 83 gw"), answer_keys=G("83 gw")),
    Q("q59", "factual", "How many Jio True5G subscribers does Reliance Industries report in its Annual Report 2024-25?",
      "191 million Jio True5G subscribers", [ar("RELIANCE")], G("191 million jio true5g"), answer_keys=G("191 million")),
    Q("q60", "factual", "According to HDFC Bank's Annual Report 2024-25, by what percent did its profit after tax grow, and what was its GNPA ratio?",
      "Profit after tax grew 10.7 per cent; GNPA stood at 1.33 per cent", [ar("HDFCBANK")],
      G("grew by 10.7 per cent", "gnpa stood at 1.33 per cent"), answer_keys=G("10.7", "1.33")),
    # ---- BRSR sustainability reports -----------------------------------------------------------
    Q("q61", "brsr", "According to TCS's BRSR for FY 2024-25, by what percent had TCS reduced its Scope 1 and 2 emissions relative to the FY 2016 base year, and what was its renewable energy use in FY 2025?",
      "84% reduction from FY 2016 for Scope 1 and 2 emissions; renewable energy use at 79% in FY 2025", [brsr("TCS")],
      G("84% reduction from fy 2016", "renewable energy use at 79%"), answer_keys=G("84%", "79%")),
    Q("q62", "brsr", "What were ITC's total Scope 1 emissions in FY 2024-25 per its BRSR, in kilo tonnes of CO2 equivalent?",
      "1,101 kilo tonnes of CO2 equivalent (1,127 in FY 2023-24). Scope note (verified in the source): this is the BRSR's main "
      "entity-level figure and the report states it does not include the Hotels business, which is reported in a separate table "
      "(10 kilo tonnes for 1 Apr-31 Dec 2024).", [brsr("ITC")], G("1101 1127"), answer_keys=G("1101"), num=1101, tol=0.1),
    Q("q63", "brsr", "What were Reliance Industries' total Scope 1 emissions in FY 2024-25 per its BRSR, in metric tonnes of CO2 equivalent?",
      "3,64,59,294 metric tonnes of CO2 equivalent", [brsr("RELIANCE")], G("36459294"), num=36459294, tol=0.1),
    Q("q64", "brsr", "According to HDFC Bank's BRSR for FY 2024-25, what was its total energy consumption and by how much did it decrease from FY 2023-24?",
      "2.06 million GJ, a decrease of 0.97 million GJ", [brsr("HDFCBANK")],
      G("2.06 million gj", "0.97 million gj"), answer_keys=G("2.06", "0.97")),
    # ---- regulators ----------------------------------------------------------------------------
    Q("q65", "regulatory", "What overall surplus did the Reserve Bank of India report for the year ended March 2025 in its Annual Report 2024-25, and what was it in the previous year?",
      "Rs. 2,68,590.07 crore, versus Rs. 2,10,873.99 crore in the previous year (up 27.37%)", [RBI_AR],
      G("268590.07", "210873.99"), num=268590.07),
    Q("q66", "regulatory", "According to SEBI's Annual Report 2024-25, how many crore demat accounts were there as on March 31, 2025?",
      "19.2 crore demat accounts", [SEBI25], G("19.2 crore demat accounts"), answer_keys=G("19.2")),
    Q("q67", "regulatory", "How many companies were listed at BSE as of March 31, 2025, according to SEBI's Annual Report 2024-25?",
      "5,452 listed companies", [SEBI25], G("5452 listed companies"), answer_keys=G("5452"), num=5452, tol=0.1),
    Q("q68", "regulatory", "According to SEBI's Annual Report 2024-25, what was the mutual fund industry's AUM by March 2025, and what was it in March 2020?",
      "Rs. 65.7 lakh crore by March 2025, up from Rs. 22.3 lakh crore in March 2020", [SEBI25],
      G("65.7 lakh crore", "22.3 lakh crore"), answer_keys=G("65.7", "22.3")),
    Q("q69", "regulatory", "According to RBI's Financial Stability Report (June 2025), what was the provisioning coverage ratio (PCR) of scheduled commercial banks in March 2025?",
      "76.3 per cent", [FSR_J25], G("76.3 per cent in march 2025"), answer_keys=G("76.3")),
    Q("q70", "regulatory", "In RBI's June 2025 Financial Stability Report, what was the write-offs to GNPA ratio for SCBs in 2024-25, and what was it in the previous year?",
      "31.8 per cent, up from 29.5 per cent", [FSR_J25], G("31.8 per cent", "29.5 per cent"), answer_keys=G("31.8", "29.5")),
    Q("q71", "regulatory", "According to RBI's Financial Stability Report (December 2023), what were the SCBs' CRAR and CET1 ratios in September 2023?",
      "CRAR 16.8 per cent and CET1 13.7 per cent", [FSR_D23], G("16.8 per cent", "13.7 per cent"), answer_keys=G("16.8", "13.7")),
    Q("q72", "regulatory", "How many combinations did the Competition Commission of India receive during 2023-24, according to its Annual Report?",
      "112 combinations", [CCI24], G("received 112 combinations"),
      answer_keys=G(["112 combination", "112 notice", "received 112", "112 proposed"]), num=112, tol=0.1),
    # ---- company-review datasets: AmbitionBox company-reviews CSV (output.csv) ------------------
    Q("q73", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what are Infosys's employee rating and number of reviews?",
      "Rating 3.9 with about 26.9k reviews", [DS_A], G("infosys | 3.9 | 26.9k"), answer_keys=G("3.9", "26.9k")),
    Q("q74", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what are Wipro's employee rating and number of reviews?",
      "Rating 3.8 with about 29.4k reviews", [DS_A], G("wipro | 3.8 | 29.4k"), answer_keys=G("3.8", "29.4k")),
    Q("q75", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), which of Infosys, Wipro, HCLTech and Tech Mahindra has the highest employee rating?",
      "Infosys, with a rating of 3.9 (Wipro 3.8; HCLTech and Tech Mahindra 3.7)", [DS_A],
      G("infosys | 3.9 | 26.9k", "wipro | 3.8 | 29.4k", "hcltech | 3.7 | 22.5k", "tech mahindra | 3.7 | 23.5k"),
      answer_keys=G("infosys", "3.9")),
    Q("q76", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what industry category and company age are listed for Maruti Suzuki?",
      "Automobile; 40 years old", [DS_A], G("maruti suzuki | 4.2 | 6.6k | automobile"), answer_keys=G("automobile", "40 years")),
    Q("q77", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), what employee rating and industry category are listed for Larsen & Toubro Limited?",
      "Rating 4.0; Engineering & Construction", [DS_A], G("larsen & toubro limited | 4 | 16.4k | engineering & construction"),
      answer_keys=G(["engineering & construction", "engineering and construction"], ["4.0", "4 "])),
    Q("q78", "corporate_review", "According to the AmbitionBox company-reviews dataset (output.csv), which is rated higher: Maruti Suzuki or Larsen & Toubro Limited?",
      "Maruti Suzuki (4.2) is rated higher than Larsen & Toubro Limited (4.0)", [DS_A],
      G("maruti suzuki | 4.2 | 6.6k", "larsen & toubro limited | 4 | 16.4k"), answer_keys=G("maruti", "4.2")),
    # ---- company-review datasets: Top Indian Companies (ambitionbox_companies.xlsx) -------------
    Q("q79", "corporate_review", "According to the Top Indian Companies dataset (ambitionbox_companies.xlsx), what are Infosys's rating and rating count?",
      "Rating 3.5 with a rating count of 50.6k", [DS_B], G("infosys | 3.5 | 50.6k | it services & consulting"), answer_keys=G("3.5", "50.6k")),
    Q("q80", "corporate_review", "According to the Top Indian Companies dataset (ambitionbox_companies.xlsx), what are TCS's rating and rating count?",
      "Rating 3.2 with a rating count of 1.2L (about 1.2 lakh)", [DS_B], G("tcs | 3.2 | 1.2l | it services & consulting"),
      answer_keys=G("3.2", ["1.2l", "1.2 lakh", "120k", "120000", "1,20,000"])),
    Q("q81", "corporate_review", "In the Top Indian Companies dataset (ambitionbox_companies.xlsx), which is rated highest among Amazon, HDFC Bank and Infosys?",
      "Amazon (3.9), ahead of HDFC Bank (3.8) and Infosys (3.5)", [DS_B],
      G("amazon | 3.9 | 32.9k", "hdfc bank | 3.8 | 55k", "infosys | 3.5 | 50.6k"), answer_keys=G("amazon", "3.9")),
    Q("q82", "corporate_review", "In the Top Indian Companies dataset (ambitionbox_companies.xlsx), what industry is HDFC Bank listed under and what is its rating?",
      "Banking; rating 3.8", [DS_B], G("hdfc bank | 3.8 | 55k | banking"), answer_keys=G("banking", "3.8")),
    Q("q83", "corporate_review", "In the Top Indian Companies dataset (ambitionbox_companies.xlsx), which has the most ratings among Accenture, Cognizant and Capgemini, and how many?",
      "Accenture, with 76.4k ratings (Cognizant 63.6k, Capgemini 55.8k)", [DS_B],
      G("accenture | 3.7 | 76.4k", "cognizant | 3.7 | 63.6k", "capgemini | 3.6 | 55.8k"), answer_keys=G("accenture", "76.4k")),
    Q("q84", "multi_hop", "Compare TCS's rating in the AmbitionBox company-reviews dataset (output.csv) with its rating in the Top Indian Companies dataset (ambitionbox_companies.xlsx) -- state both.",
      "3.8 in the AmbitionBox company-reviews dataset (output.csv) versus 3.2 in the Top Indian Companies dataset (ambitionbox_companies.xlsx)",
      [DS_A, DS_B], G("tcs | 3.8 | 61.4k", "tcs | 3.2 | 1.2l"), answer_keys=G("3.8", "3.2")),
    # ---- company-review datasets: startup layoffs -----------------------------------------------
    Q("q85", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Unacademy lay off in 2024 and what was the stated reason?",
      "900 employees; high cash burn and operational costs", [DS_L], G("unacademy | edtech | 900 | 2024 | high cash burn"),
      answer_keys=G("900", "cash burn"), num=900, tol=0.1),
    Q("q86", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Ola Electric lay off and when?",
      "300-400 employees in Nov 2024 (cost-cutting drive)", [DS_L], G("ola electric | automotive | 300–400 | nov 2024"),
      answer_keys=G("300", ["nov 2024", "november 2024"])),
    Q("q87", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Swiggy lay off and what was the stated reason?",
      "400 employees; cost-cutting measures", [DS_L], G("swiggy | food delivery | 400 | 2024 | cost-cutting measures"),
      answer_keys=G("400", "cost"), num=400, tol=0.1),
    Q("q88", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Dunzo lay off and what was the stated reason?",
      "150 employees; a 75% workforce reduction", [DS_L], G("dunzo | logistics | 150 | 2024 | 75% workforce reduction"),
      answer_keys=G("150", "75%"), num=150, tol=0.1),
    Q("q89", "corporate_review", "Per the Indian startup layoffs dataset, how many employees did Byju's lay off in April 2024 and why?",
      "500 employees; financial crunch and legal disputes", [DS_L], G("byju's | edtech | 500 | apr 2024 | financial crunch and legal disputes"),
      answer_keys=G("500", "legal"), num=500, tol=0.1),
    # ---- multi-hop -----------------------------------------------------------------------------
    Q("q90", "multi_hop", "Compare the number of employees Unacademy laid off in 2024 (startup layoffs dataset) with the number of permanent employees TCS had on its rolls per its Annual Report 2024-25 -- state both.",
      "Unacademy laid off 900 employees; TCS had 6,07,979 permanent employees", [DS_L, ar("TCS")],
      G("unacademy | edtech | 900", "607979"), answer_keys=G("900", "607979")),
    Q("q91", "multi_hop", "Compare HDFC Bank's and ICICI Bank's branch counts as of March 31, 2025 -- which network is larger and by how many branches?",
      "HDFC Bank has 9,455 branches versus ICICI Bank's 6,983, so HDFC Bank's network is larger by 2,472 branches", [ar("HDFCBANK"), ar("ICICIBANK")],
      G("9455 branches", "6983 branches"), answer_keys=G("9455", "6983")),
    Q("q92", "multi_hop", "Compare Titan's consolidated revenue from operations with Hindustan Unilever's total revenue from operations for FY 2024-25, both in Rs. crore -- state both.",
      "Titan: Rs. 60,456 crore; Hindustan Unilever: Rs. 61,469 crore (HUL slightly higher)", [ar("TITAN"), ar("HINDUNILVR")],
      G("60456", "61469"), answer_keys=G("60456", "61469")),
    Q("q93", "multi_hop", "State the Reserve Bank of India's overall surplus for the year ended March 2025 (Annual Report 2024-25) and the number of demat accounts SEBI reports as on March 31, 2025 (Annual Report 2024-25).",
      "RBI overall surplus: Rs. 2,68,590.07 crore; SEBI: 19.2 crore demat accounts", [RBI_AR, SEBI25],
      G("268590.07", "19.2 crore demat accounts"), answer_keys=G("268590.07", "19.2")),
    Q("q94", "multi_hop", "Compare Axis Bank's consolidated net profit attributable to the group with Kotak Mahindra Bank's consolidated profit after tax, both for FY 2024-25 -- state both and which is larger.",
      "Axis Bank: Rs. 28,055.11 crore; Kotak Mahindra Bank: Rs. 22,125.99 crore; Axis Bank's is larger by about Rs. 5,929 crore", [ar("AXISBANK"), ar("KOTAKBANK")],
      G("28055.11", "22125.99"), answer_keys=G("28055.11", "22125.99")),
    # ---- unanswerable ---------------------------------------------------------------------------
    Q("q95", "unanswerable", "What was HDFC Bank's consolidated net profit for FY 2026-27, according to its annual report in this corpus?",
      NOT_DOC + "FY2026-27 has not been reported; the corpus's latest HDFC Bank annual report covers FY2025-26.", [], ans=False, req=False),
    Q("q96", "unanswerable", "What surplus did the Reserve Bank of India transfer to the Government for the year ended March 2028, per its annual report in this corpus?",
      NOT_DOC + "the corpus contains no RBI annual report for that year.", [], ans=False, req=False),
    Q("q97", "unanswerable", "According to the Glassdoor employee-reviews dataset in this corpus, what is Infosys's overall rating?",
      NOT_DOC + "the corpus contains AmbitionBox review datasets only, not a Glassdoor dataset.", [], ans=False, req=False),
    Q("q98", "unanswerable", "What was Swiggy's consolidated revenue from operations for FY 2024-25 per its annual report in this corpus?",
      NOT_DOC + "the corpus contains no Swiggy annual report.", [], ans=False, req=False),
    # ---- self-contained calculation / general knowledge (no retrieval needed) -------------------
    Q("q99", "numerical", "Using Hindustan Unilever's EBITDA of Rs. 14,289 crore and total revenue from operations of Rs. 61,469 crore for FY 2024-25, calculate the EBITDA margin as a percentage.",
      "approximately 23.25%", [ar("HINDUNILVR")], num=23.25, tol=1.0, exe=True, req=False),
    Q("q100", "numerical", "Using the Reserve Bank of India's overall surplus of Rs. 2,68,590.07 crore for the year ended March 2025 and Rs. 2,10,873.99 crore for the previous year, calculate the year-over-year growth percentage.",
      "approximately 27.37%", [RBI_AR], num=27.37, tol=1.0, exe=True, req=False),
    Q("q101", "numerical", "Using ICICI Bank's standalone profit after tax of Rs. 472.27 billion and consolidated profit after tax of Rs. 510.29 billion for fiscal 2025, by how many Rs. billion does consolidated profit after tax exceed standalone?",
      "Rs. 38.02 billion", [ar("ICICIBANK")], num=38.02, tol=1.0, exe=True, req=False),
    Q("q102", "direct_no_retrieval", "In financial statements, what does the abbreviation 'PAT' stand for?",
      "Profit After Tax", [], answer_keys=G("profit after tax"), req=False),
    Q("q103", "direct_no_retrieval", "What does the financial ratio ROE stand for?",
      "Return on Equity", [], answer_keys=G("return on equity"), req=False),
]

for i, q in enumerate(NEW):
    assert q["id"] == f"q{41 + i}", (i, q["id"])

# Questions whose SOURCE document supports more than one defensible answer (found during the human audit
# and verified in the source text). They stay in the benchmark but are flagged, and the analysis reports
# a sensitivity result without them.
AMBIGUOUS = {
    "q62": "The BRSR's main GHG table (1,101 kt Scope 1) carries the note that it does not include the Hotels "
           "business; a separate Hotels table (1 Apr-31 Dec 2024) reports 10 kt. 'Total' is therefore scope-dependent.",
    "q72": "The CCI report states 112 combination notices received in its narrative (four places) but its Table F1 "
           "shows 'Received 111' plus 'Suo Motu 01' (= 112 new matters). Both 111 and 112 appear in the source.",
}
for q in NEW:
    if q["id"] in AMBIGUOUS:
        q["ambiguous"] = True
        q["ambiguity_note"] = AMBIGUOUS[q["id"]]


def source_type(rel):
    if not rel:
        return "none"
    p = rel[0]
    return ("annual_report" if p.startswith("1_") else "brsr" if p.startswith("2_")
            else "regulator" if p.startswith("3_") else "review_dataset")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").lower().replace(",", "").replace("₹", " ")).strip()


def main():
    dev = json.loads(V1.read_text(encoding="utf-8"))
    out = []
    for q in dev:
        q = copy.deepcopy(q)
        q.update(DEV[q["id"]])
        q.setdefault("requires_retrieval", bool(q.get("relevant_sources")))
        q.setdefault("answerable", True)
        q.setdefault("evidence", [])
        q["split"] = "dev"
        out.append(q)
    for q in NEW:
        q["split"] = "test"
        out.append(q)
    for q in out:
        q["source_type"] = source_type(q["relevant_sources"])

    # ---- validation: every evidence group must occur in a relevant source ----
    idx = ff.build_index()
    text_cache = {}
    bad = []
    for q in out:
        if not q["evidence"]:
            continue
        docs = []
        for s in q["relevant_sources"]:
            if s not in idx:
                bad.append((q["id"], "missing source", s)); continue
            if s not in text_cache:
                text_cache[s] = norm(ff.load_text(idx[s]))
            docs.append(text_cache[s])
        for grp in q["evidence"]:
            if not any(norm(alt) in d for alt in grp for d in docs):
                bad.append((q["id"], "evidence not found", grp))
        # multi-source questions: each group should be in a *different-or-same* doc; fine as above
    ids = [q["id"] for q in out]
    assert len(ids) == len(set(ids))
    if bad:
        print("VALIDATION FAILURES:")
        for b in bad:
            print("  ", b)
        sys.exit(1)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    n_ret = sum(q["requires_retrieval"] and q["answerable"] for q in out)
    print(f"wrote {len(out)} questions -> {OUT}")
    print(f"  dev={sum(q['split']=='dev' for q in out)} test={sum(q['split']=='test' for q in out)}; "
          f"retrieval-required answerable={n_ret}; no-retrieval={sum(not q['requires_retrieval'] and q['answerable'] for q in out)}; "
          f"unanswerable={sum(not q['answerable'] for q in out)}")
    from collections import Counter
    print("  by source_type:", dict(Counter(q["source_type"] for q in out)))
    print("  by category   :", dict(Counter(q["category"] for q in out)))


if __name__ == "__main__":
    main()
