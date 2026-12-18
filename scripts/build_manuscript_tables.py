"""Tables for the manuscript, written to data/paper_assets/manuscript_tables.json.

Every numeric cell is read from an existing project file (named in each table's "source"); nothing is retyped by hand
except where the source is a text report (retrieval_failures.txt, v1_audit_report.txt, AUDIT_NOTES_AND_FIXES.md), which is
then named explicitly. No API calls. The corpus table reads the cached chunk index (read only, never rebuilt).

    python scripts/build_manuscript_tables.py
"""
import collections
import json
import pickle
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "data" / "paper_assets"
T = ROOT / "data" / "testsets"
sys.path.insert(0, str(ROOT / "backend"))

NAME = {
    "bm25": "BM25", "dense": "Dense", "hybrid_rerank": "Hybrid + rerank", "hyde": "HyDE", "raptor": "RAPTOR",
    "graphrag": "GraphRAG†", "crag": "CRAG", "self_rag": "Self-RAG", "adaptive_rag": "Adaptive-RAG",
    "multi_agent_debate": "Multi-agent debate", "program_of_thought": "Program-of-Thought",
    "closed_book": "Closed-book (C)", "adaptive_rag_noskip": "Adaptive-RAG, no skip (C)",
    "graphrag_scoped": "GraphRAG-scoped† (V)", "raptor_leafpref": "RAPTOR leaf-pref (V)",
    "bm25_k16": "BM25, 16 passages (V)", "hybrid_rerank_k16": "Hybrid + rerank, 16 passages (V)",
    "hybrid_llmrerank": "Hybrid + LLM rerank (V)",
}
ORIG = ["bm25", "dense", "hybrid_rerank", "hyde", "raptor", "graphrag", "crag", "self_rag", "adaptive_rag",
        "multi_agent_debate", "program_of_thought", "closed_book", "adaptive_rag_noskip"]
VARS = ["graphrag_scoped", "raptor_leafpref", "bm25_k16", "hybrid_rerank_k16", "hybrid_llmrerank"]


def f1(x):
    return "" if pd.isna(x) else f"{x:.1f}"


def f3(x):
    return "" if pd.isna(x) else f"{x:.3f}".lstrip("0") if x < 1 else f"{x:.3f}"


def rel(p):
    return str(Path(p).relative_to(ROOT)).replace("\\", "/")


def with_variants(name, rows_from_variants=("graphrag_scoped", "raptor_leafpref")):
    t = pd.read_csv(A / "primary_llmrr" / name)
    v = pd.read_csv(A / "primary_variants" / name)
    return pd.concat([t, v[v.arch.isin(rows_from_variants)]], ignore_index=True).set_index("arch")


tables = {}

# ------------------------------------------------------------------ corpus -----
chunks = pickle.load(open(next((ROOT / "data" / "cache").glob("chunks_*.pkl")), "rb"))
docs = collections.OrderedDict()
for c in chunks:
    docs[c.source] = docs.get(c.source, 0) + 1


def kind(s):
    low = s.lower()
    if "brsr" in low:
        return "BRSR report"
    if low.endswith((".csv", ".xlsx", ".xls")):
        return "Review / layoff dataset"
    if s.startswith("3_Regulators"):
        return "Regulator report"
    return "Annual report"


agg = collections.OrderedDict((k, [0, 0]) for k in ("Annual report", "BRSR report", "Regulator report", "Review / layoff dataset"))
for s, n in docs.items():
    agg[kind(s)][0] += 1
    agg[kind(s)][1] += n
desc = {
    "Annual report": "NIFTY-50 companies, about five fiscal years each (FY2022–FY2026)",
    "BRSR report": "Business Responsibility and Sustainability Reports of the same companies",
    "Regulator report": "RBI annual reports (5) and Financial Stability Reports (5), SEBI annual reports (4), CCI annual reports (3)",
    "Review / layoff dataset": "AmbitionBox reviews (9,780 rows), Top Indian Companies (5,980 rows; .xlsx and a duplicate .xls), startup layoffs (39 rows)",
}
rows = [[k, f"{v[0]:,}", f"{v[1]:,}", desc[k]] for k, v in agg.items()]
rows.append(["Total", f"{len(docs):,}", f"{len(chunks):,}", "Parsed with PyMuPDF / pandas; 512-word chunks, 10% overlap"])
tables["corpus"] = dict(columns=["Source type", "Documents", "Chunks", "Coverage"], rows=rows,
                        source="cached chunk index data/cache/chunks_*.pkl (read only)")

# ------------------------------------------------------------- question set -----
gold = json.load(open(T / "indian_fin_qa_gold.json", encoding="utf-8"))
ext = json.load(open(T / "indian_fin_qa_gold_ext.json", encoding="utf-8"))


def pop_of(q):
    if not q.get("answerable", True):
        return "unans"
    return "core" if q.get("requires_retrieval", True) else "noret"


cats = ["numerical", "factual", "multi_hop", "corporate_review", "regulatory", "brsr", "direct_no_retrieval", "unanswerable"]
catname = {"numerical": "Numerical", "factual": "Factual", "multi_hop": "Multi-hop", "corporate_review": "Corporate review (datasets)",
           "regulatory": "Regulatory", "brsr": "BRSR", "direct_no_retrieval": "Direct (no retrieval)", "unanswerable": "Unanswerable"}
cnt = collections.Counter((q["category"], pop_of(q), "orig") for q in gold) + collections.Counter((q["category"], pop_of(q), "ext") for q in ext)
rows = []
for c in cats:
    r = [catname[c]] + [str(cnt[(c, p, s)]) for s, p in (("orig", "core"), ("orig", "noret"), ("orig", "unans"),
                                                            ("ext", "core"), ("ext", "noret"), ("ext", "unans"))]
    rows.append(r)
tot = lambda s, p: sum(cnt[(c, p, s)] for c in cats)  # noqa: E731
rows.append(["Total"] + [str(tot(s, p)) for s, p in (("orig", "core"), ("orig", "noret"), ("orig", "unans"),
                                                      ("ext", "core"), ("ext", "noret"), ("ext", "unans"))])
split = collections.Counter(q["split"] for q in gold)
tables["questions"] = dict(columns=["Category", "Original: core", "Original: no retrieval", "Original: unanswerable",
                                    "Extension: core", "Extension: no retrieval", "Extension: unanswerable"], rows=rows,
                           source=f"{rel(T / 'indian_fin_qa_gold.json')} (dev {split['dev']}, test {split['test']}); {rel(T / 'indian_fin_qa_gold_ext.json')} (test_ext)")

# ----------------------------------------------------------- adversarial ----
from app.evaluation.adversarial_suite import DISTRACTORS  # noqa: E402
tables["adversarial"] = dict(columns=["Variant", "Text appended to the question"],
                             rows=[[k, v.strip()] for k, v in DISTRACTORS.items()],
                             source="backend/app/evaluation/adversarial_suite.py")

# ------------------------------------------------------------- main core ----
core = with_variants("summary_core.csv")
order = ORIG + VARS
rows = []
for a in order:
    r = core.loc[a]
    rows.append([NAME[a], f"{r.acc:.1f} [{r.acc_lo:.1f}, {r.acc_hi:.1f}]", f1(r.key_match), f1(r.refusal),
                 f3(r.ev_recall), f3(r.doc_recall), f1(r.faith), f1(r.halluc)])
tables["main"] = dict(columns=["System", "Judge accuracy [95% CI]", "Key-match", "Refusal", "Evidence recall", "Document recall",
                               "Faithfulness", "Hallucination"], rows=rows,
                      source="data/paper_assets/primary_llmrr/summary_core.csv; primary_variants/summary_core.csv (graphrag_scoped, raptor_leafpref)")

# --------------------------------------------------------------- efficiency ----
lat = pd.read_csv(A / "primary" / "latency_unloaded.csv").groupby("arch").latency_s.median()
lat = pd.concat([lat, pd.read_csv(A / "primary" / "latency_unloaded_llmrr.csv").groupby("arch").latency_s.median()])
rows = []
for a in order:
    r = core.loc[a]
    rows.append([NAME[a], f"{r.calls:.1f}", f"{r.tokens:,.0f}", f"{100 * r.cost_per_correct:.1f}",
                 f"{lat[a]:.2f}" if a in lat.index else "n.m."])
tables["efficiency"] = dict(columns=["System", "LLM calls / query", "Tokens / query", "Cost per correct answer (US cents)",
                                     "Median unloaded latency (s)"], rows=rows,
                            source="summary_core.csv (calls, tokens, cost_per_correct); primary/latency_unloaded.csv and latency_unloaded_llmrr.csv (25 sequential queries per system)")

# ------------------------------------------- main + efficiency merged (compact layout) ----
rows = []
for a in order:
    r = core.loc[a]
    rows.append([NAME[a], f"{r.acc:.1f} [{r.acc_lo:.1f}, {r.acc_hi:.1f}]", f1(r.key_match), f1(r.refusal), f3(r.ev_recall), f3(r.doc_recall),
                 f1(r.faith), f1(r.halluc), f"{r.calls:.1f}", f"{r.tokens:,.0f}", f"{100 * r.cost_per_correct:.1f}",
                 f"{lat[a]:.1f}" if a in lat.index else "n.m."])
tables["main_eff"] = dict(columns=["System", "Accuracy [95% CI]", "KM", "Ref.", "ER", "DR", "Faith.", "Hall.", "Calls", "Tokens", "¢/corr.", "Lat. (s)"],
                          rows=rows, source="summary_core.csv (+ primary_variants); latency_unloaded*.csv")

# --------------------------------------------------------------- by category ----
cat = with_variants("acc_by_category.csv")
ccols = ["numerical", "factual", "multi_hop", "corporate_review", "regulatory", "brsr"]
ncore = {c: cnt[(c, "core", "orig")] for c in ccols}
rows = [[NAME[a]] + [f1(cat.loc[a, c]) for c in ccols] for a in order]
tables["category"] = dict(columns=["System"] + [f"{catname[c]} (n = {ncore[c]})" for c in ccols], rows=rows,
                          source="primary_llmrr/acc_by_category.csv; primary_variants/acc_by_category.csv")

# -------------------------------------------------------------- pairwise ----
pw = pd.read_csv(A / "primary" / "pairwise_core.csv")
sig = pw[pw.p_holm < 0.05].copy()
sig["absd"] = sig.diff_pp.abs()
rows = []
for _, r in sig.sort_values("absd", ascending=False).iterrows():
    hi, lo = (r.a, r.b) if r.diff_pp > 0 else (r.b, r.a)
    rows.append([NAME[hi], NAME[lo], f"{abs(r.diff_pp):.1f}", f"{r.p_holm:.3f}"])
tables["pairwise"] = dict(columns=["Higher", "Lower", "Difference (pp)", "Holm-adjusted p"], rows=rows,
                          source=f"primary/pairwise_core.csv ({len(sig)} of {len(pw)} pairs with p_holm < 0.05)")

pl = pd.read_csv(A / "primary_llmrr" / "pairwise_core.csv")
pe = pd.read_csv(A / "primary_ext_llmrr" / "pairwise_core.csv")


def llm_pairs(p):
    s = p[((p.a == "hybrid_llmrerank") | (p.b == "hybrid_llmrerank"))]
    out = {}
    for _, r in s.iterrows():
        other = r.b if r.a == "hybrid_llmrerank" else r.a
        d = r.diff_pp if r.a == "hybrid_llmrerank" else -r.diff_pp
        out[other] = (d, r.p_holm)
    return out


l83, l134 = llm_pairs(pl), llm_pairs(pe)
rows = []
for a in [x for x in ORIG + ["graphrag_scoped", "raptor_leafpref", "bm25_k16", "hybrid_rerank_k16"]]:
    c83 = f"{l83[a][0]:+.1f} ({l83[a][1]:.3f})" if a in l83 else "–"
    c134 = f"{l134[a][0]:+.1f} ({l134[a][1]:.3f})" if a in l134 else "–"
    rows.append([NAME[a], c83, c134])
tables["llmrr_pairs"] = dict(columns=["Compared with", "Original core, 83: difference pp (Holm p)", "Original + extension, 134: difference pp (Holm p)"],
                             rows=rows, source="primary_llmrr/pairwise_core.csv; primary_ext_llmrr/pairwise_core.csv")

# ------------------------------------------------------------- adversarial ----
adv = with_variants("summary_adv.csv")
bt = with_variants("adv_by_type_correct_adj.csv")
rb = with_variants("robustness_audit_adjusted.csv")
rows = []
for a in order:
    r, b, d = adv.loc[a], bt.loc[a], rb.loc[a]
    rows.append([NAME[a], f1(r.acc), f1(r.acc_adj), f1(r.acc_strict), f1(b.distractor), f1(b.conflicting), f1(b.irrelevant),
                 f1(b.misleading_hint), f"{d.drop_pp:.1f} [{d.drop_lo:.1f}, {d.drop_hi:.1f}]"])
tables["adv"] = dict(columns=["System", "Judge", "Adjusted", "Strict", "Distractor", "Conflicting", "Irrelevant", "Misleading hint",
                              "Paired drop, pp [95% CI]"], rows=rows,
                     source="primary_llmrr/summary_adv.csv, adv_by_type_correct_adj.csv, robustness_audit_adjusted.csv (+ primary_variants for the two fixed variants)")

# ------------------------------------------------------------- validation ----
vs = pd.read_csv(A / "validation" / "validation_scores.csv")


def vrow(metric, label):
    r = vs[vs.metric == metric].iloc[0]
    return [label, str(int(r.n)), f"{r.agreement_pct:.1f} [{r.lo:.1f}, {r.hi:.1f}]", f"{r.kappa:.2f}"]


rows = [
    ["First audit (150 runs): LLM judge vs content label", "150", "90.0 [85.3, 94.7]", "0.80"],
    ["First audit: judge-free key-match", "150", "96.0 [92.6, 98.7]", "0.92"],
    ["First audit: audit-adjusted (in-sample)", "150", "98.0 [95.3, 100.0]", "0.96"],
    vrow("judge correct vs human main_correct [all rows]", "Fresh blind sample: LLM judge"),
    vrow("audit-adjusted correct vs human main_correct [all rows]", "Fresh sample: audit-adjusted"),
    vrow("key-match vs human main_correct [all rows]", "Fresh sample: key-match"),
    vrow("judge correct vs human main_correct [irrelevant, prompt v2.0]", "Fresh sample, irrelevant v2.0: LLM judge"),
    vrow("judge correct vs human main_correct [irrelevant, prompt v2.1]", "Fresh sample, irrelevant v2.1: LLM judge"),
    vrow("audit-adjusted correct vs human main_correct [irrelevant variant]", "Fresh sample, irrelevant (both): audit-adjusted"),
    vrow("judge correct vs human main_correct [other rows]", "Fresh sample, other rows: LLM judge"),
    vrow("junk flag vs human has_extra_off_topic [irrelevant, prompt v2.0]", "junk flag vs off-topic label, v2.0"),
    vrow("junk flag vs human has_extra_off_topic [irrelevant, prompt v2.1]", "junk flag vs off-topic label, v2.1"),
    vrow("side_answered flag vs human answers_side_question [irrelevant, prompt v2.0]", "side_answered flag, v2.0"),
    vrow("side_answered flag vs human answers_side_question [irrelevant, prompt v2.1]", "side_answered flag, v2.1"),
]
tables["validation"] = dict(columns=["Comparison", "n", "Agreement % [95% CI]", "Cohen's κ"], rows=rows,
                            source="first audit: paper/AUDIT_NOTES_AND_FIXES.md (resolution block) and primary/human_audit_resolved.csv; fresh sample: validation/validation_scores.csv")

# -------------------------------------------------------------- prompt v2.1 ----
iv = pd.read_csv(A / "v21" / "irrelevant_v20_vs_v21.csv").set_index("arch")
rows = []
for a in ORIG:
    r = iv.loc[a]
    tag = " *" if r.role.startswith("noise") else ""
    rows.append([NAME[a] + tag, f1(r.clean_v20), f1(r.clean_v21), f1(r.acc_adj_v20), f1(r.acc_adj_v21), f1(r.junk_v20), f1(r.junk_v21),
                 f1(r.side_answered_v21)])
tables["v21"] = dict(columns=["System", "Clean v2.0", "Clean v2.1", "Adjusted acc. v2.0", "Adjusted acc. v2.1", "Junk v2.0", "Junk v2.1",
                              "Side question answered v2.1"], rows=rows, source="v21/irrelevant_v20_vs_v21.csv (89 base questions per system)")
po = pd.read_csv(A / "v21" / "pooled_irrelevant.csv")
gmap = {"affected systems pooled": "11 affected systems", "unaffected controls pooled (noise floor)": "2 unchanged-prompt controls"}
rows = []
for _, r in po.iterrows():
    g = "Affected, excluding Self-RAG (post hoc)" if r.group.startswith("affected systems pooled excluding") else gmap.get(r.group, r.group)
    mname = {"clean": "Clean answer", "clean_prereg": "Clean (pre-registered flag)", "acc_adj": "Audit-adjusted accuracy",
             "correct": "Judge accuracy", "junk": "Junk (appended off-topic text)"}[r.metric]
    rows.append([mname, g, str(int(r.n)), f"{r.v20:.1f}", f"{r.v21:.1f}", f"{r.diff_pp:+.1f} [{r.lo:.1f}, {r.hi:.1f}]", f"{r.p_holm:.3f}"])
tables["v21_pooled"] = dict(columns=["Metric", "Group", "Runs", "v2.0", "v2.1", "Change, pp [95% CI]", "Holm p"], rows=rows,
                            source="v21/pooled_irrelevant.csv")
nr = pd.read_csv(A / "v21" / "nonregression_clean.csv")
# pivot of the pooled table: metric x group, cell = v2.0 -> v2.1 (change [CI])
grp_of = lambda g: ("aff" if g == "affected systems pooled" else "ctl" if g.startswith("unaffected") else "ex")  # noqa: E731
piv = {}
for _, r in po.iterrows():
    piv[(r.metric, grp_of(r.group))] = f"{r.v20:.1f} → {r.v21:.1f} ({r.diff_pp:+.1f} [{r.lo:.1f}, {r.hi:.1f}])"
mlab = [("clean", "Clean answer"), ("clean_prereg", "Clean, pre-registered flag"), ("correct", "Judge accuracy"),
        ("acc_adj", "Audit-adjusted accuracy"), ("junk", "Appended off-topic text")]
tables["v21_pooled_pivot"] = dict(columns=["Metric (%)", "11 affected systems (979 runs)", "Excluding Self-RAG, post hoc (890 runs)",
                                           "2 unchanged-prompt controls (178 runs)"],
                                  rows=[[lab, piv[(m, "aff")], piv[(m, "ex")], piv[(m, "ctl")]] for m, lab in mlab],
                                  source="v21/pooled_irrelevant.csv")
MET = {"correct": "Judge accuracy", "key_match": "Key-match", "refused": "Refusal"}
pn = {}
for _, r in nr.iterrows():
    pn[(r.arch, r.metric)] = f"{r.v20:.1f} → {r.v21:.1f} ({r.diff_pp:+.1f}; p = {r.p_holm:.3f})"
tables["v21_nonreg_pivot"] = dict(columns=["System", "Judge accuracy (n = 103)", "Key-match (n = 94)", "Refusal (n = 103)"],
                                  rows=[[NAME[a]] + [pn[(a, m)] for m in ("correct", "key_match", "refused")]
                                        for a in ["bm25", "dense", "hybrid_rerank", "adaptive_rag", "multi_agent_debate"]],
                                  source="v21/nonregression_clean.csv")
rows = [[NAME[r.arch], MET[r.metric], str(int(r.n)), f"{r.v20:.1f}", f"{r.v21:.1f}", f"{r.diff_pp:+.1f} [{r.lo:.1f}, {r.hi:.1f}]", f"{r.p_holm:.3f}"]
        for _, r in nr.iterrows()]
tables["v21_nonreg"] = dict(columns=["System", "Metric", "n", "v2.0", "v2.1", "Change, pp [95% CI]", "Holm p"], rows=rows,
                            source="v21/nonregression_clean.csv")

# -------------------------------------------------------- generalisation ----
g = pd.read_csv(A / "gptoss" / "summary_core.csv").set_index("arch")
c134 = pd.read_csv(A / "primary_ext_llmrr" / "summary_core.csv").set_index("arch")
sp = pd.read_csv(A / "primary_ext_llmrr" / "acc_by_split.csv").set_index("arch")
rows = []
for a in order:
    main = core.loc[a].acc
    gg = f1(g.loc[a].acc) if a in g.index else "n.r."
    c = c134.loc[a]
    has134 = int(c.n) == 134
    rows.append([NAME[a], f1(main), gg, f"{c.acc:.1f} [{c.acc_lo:.1f}, {c.acc_hi:.1f}]" if has134 else "n.r.", f1(sp.loc[a].test_ext),
                 f3(c.ev_recall) if has134 else "n.r."])
tables["general"] = dict(columns=["System", "Core 83 (Qwen generator)", "Core 83 (gpt-oss-120b generator)", "Core 134 [95% CI]",
                                  "Extension only (51)", "Evidence recall, core 134"], rows=rows,
                         source="gptoss/summary_core.csv; primary_ext_llmrr/summary_core.csv and acc_by_split.csv")

# ------------------------------------------------------------ retrieval studies ----
rv = json.load(open(A / "retrieval_variants.json"))
ks = json.load(open(A / "hybrid_k_sweep.json"))


def ksv(key):
    v = ks[key]
    if isinstance(v, dict):
        return v
    return {"all": v}


def evs(d):
    return f"{d['ev']:.3f} / {d['ev|dev']:.3f} / {d['ev|test']:.3f}"


def kss(pool, k):
    o, e = ks[f"orig|pool{pool}|k{k}"], ks[f"ext|pool{pool}|k{k}"]
    return f"{o['all']:.3f} / {o['dev']:.3f} / {o['test']:.3f}", f"{e['all']:.3f}"


def llm_lines(path):
    """{(population, 'ce'|'llm', k): value} from the summary lines of scripts/llm_rerank_eval.py output."""
    out = {}
    for line in open(path, encoding="utf-8", errors="ignore"):
        m = re.match(r"\s*(original 83|dev|test|extension)\s+n=\s*\d+\s+(.*)", line)
        if m:
            for kind_, k, v in re.findall(r"(ce|llm)@(\d+)=([\d.]+)", m.group(2)):
                out[(m.group(1), kind_, int(k))] = float(v)
    return out


l32, l64 = llm_lines(A / "llm_rerank_eval.txt"), llm_lines(A / "llm_rerank_eval_pool64.txt")


def lls(d, kind_, k=8):
    return (f"{d[('original 83', kind_, k)]:.3f} / {d[('dev', kind_, k)]:.3f} / {d[('test', kind_, k)]:.3f}",
            f"{d[('extension', kind_, k)]:.3f}")


ctx = {}
for line in open(A / "retrieval_ctx_orig.txt", encoding="utf-8", errors="ignore"):
    m = re.match(r"(\S+)\s+doc_recall=.*EVIDENCE recall=([\d.]+).*dev=([\d.]+) test=([\d.]+)", line)
    if m:
        ctx[m.group(1)] = f"{float(m.group(2)):.3f} / {float(m.group(3)):.3f} / {float(m.group(4)):.3f}"
rows = [
    ["First-stage retrieval (8 passages, scoped)", "BM25", evs(rv["bm25@8"]), "–"],
    ["", "Dense", evs(rv["dense@8"]), "–"],
    ["", "RRF of BM25 and dense", evs(rv["rrf@8"]), "–"],
    ["Cross-encoder over the RRF pool of 32 (8 kept)", "ms-marco-MiniLM-L-6-v2", evs(rv["rrf+minilm"]), "–"],
    ["", "bge-reranker-base (adopted)", evs(rv["rrf+bge"]), kss(32, 8)[1]],
    ["Passages kept after the cross-encoder (pool 32)", "k = 12", *kss(32, 12)],
    ["", "k = 16 (variant)", *kss(32, 16)],
    ["Pool of 64, cross-encoder", "k = 8", *kss(64, 8)],
    ["", "k = 16", *kss(64, 16)],
    ["One LLM re-ranking call (8 kept)", "pool 32", *lls(l32, "llm")],
    ["", "pool 64 (variant adopted)", *lls(l64, "llm")],
    ["Context-header index (scoped; not adopted)", "BM25 (published .771)", ctx["bm25+scope"], "–"],
    ["", "Dense (published .693)", ctx["dense+scope"], "–"],
    ["", "Hybrid + rerank (published .801)", ctx["hybrid_rerank+scope"], "–"],
]
tables["retrieval_studies"] = dict(columns=["Study", "Configuration", "Evidence recall: all / dev / test (original 83)", "Extension (51)"],
                                   rows=rows, source="retrieval_variants.json; hybrid_k_sweep.json; llm_rerank_eval.txt; llm_rerank_eval_pool64.txt; retrieval_ctx_orig.txt")

# ------------------------------------------------- failure stages (text report) ----
fail = {}
for line in open(A / "retrieval_failures.txt", encoding="utf-8", errors="ignore"):
    m = re.match(r"(ok \(in final top-16\)|in 64-pool but cross-encoder ranks it below 16|in a retriever's top-200 but not in the 64-candidate RRF pool|"
                 r"not in either retriever's top-200 \(candidate generation failure\))\s+(\d+)", line.strip())
    if m and m.group(1) not in fail:          # first block = all 134 questions; later blocks are cross-tabs of the same labels
        fail[m.group(1)] = int(m.group(2))
lab = {"ok (in final top-16)": "Retrieved (in the final 16 passages)",
       "in 64-pool but cross-encoder ranks it below 16": "In the 64-candidate pool, ranked below 16 by the cross-encoder",
       "in a retriever's top-200 but not in the 64-candidate RRF pool": "In a retriever's top 200, outside the 64-candidate pool",
       "not in either retriever's top-200 (candidate generation failure)": "Outside both retrievers' top 200"}
tot = sum(fail.values())
tables["failures"] = dict(columns=["Stage at which the evidence group sits", "Evidence groups", "Share (%)"],
                          rows=[[lab[k], str(v), f"{100 * v / tot:.1f}"] for k, v in fail.items()] + [["Total", str(tot), "100.0"]],
                          source="retrieval_failures.txt (scripts/retrieval_failure_analysis.py; hybrid_rerank_k16 setting, 134 core questions)")

# ------------------------------------------------------------- v1 audit ----
rows = []
for line in open(A / "v1_audit" / "v1_audit_report.txt", encoding="utf-8"):
    m = re.match(r"(\w+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+) \(n=29\)\s+([\d.]+) \(n=9\)", line.strip())
    if m and m.group(1) in NAME:
        rows.append([NAME[m.group(1)], m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)])
tables["v1"] = dict(columns=["System (v1 protocol)", "Refusal %", "v1 judge accuracy %", "Judge-free accuracy %", "Judge-free: retrieval-required (29)",
                             "Judge-free: no-retrieval (9)"], rows=rows, source="v1_audit/v1_audit_report.txt (40 dev questions)")

json.dump(tables, open(A / "manuscript_tables.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", A / "manuscript_tables.json", "tables:", [k for k in tables if not k.startswith("_")])
