"""Results dashboard for the India financial RAG/agentic benchmark (v2 schema).

Everything here is READ from the project's result files -- nothing is recomputed or hand-edited:
  * data/paper_assets/<tag>/summary_*.csv, robustness*.csv, ... written by `scripts/analyze_results.py`
  * data/paper_assets/v21/*.csv written by `scripts/analyze_v21.py`
  * data/testsets/benchmark_runs*.jsonl (append-only run records) for the per-question inspector
The "Live query" tab needs the FastAPI backend (`python backend/run_server.py`); the other tabs work without it.

    cd frontend && streamlit run streamlit_app.py
"""
import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "data" / "paper_assets"
TESTSETS = ROOT / "data" / "testsets"
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

RUN_FILES = {
    "primary (qwen3.8-27b generator, prompt v2.0)": TESTSETS / "benchmark_runs_v2.jsonl",
    "second generator (gpt-oss-120b)": TESTSETS / "benchmark_runs_gptoss.jsonl",
    "prompt v2.1 (irrelevant variant + clean subset)": TESTSETS / "benchmark_runs_v21.jsonl",
    "extension questions (test_ext)": TESTSETS / "benchmark_runs_ext.jsonl",
    "task-C variants": TESTSETS / "benchmark_runs_variants.jsonl",
}
GOLD_FILES = [TESTSETS / "indian_fin_qa_gold.json", TESTSETS / "indian_fin_qa_gold_ext.json"]
POP_LABELS = {"core": "core: clean, retrieval-required, answerable", "clean": "all clean questions", "adv": "adversarial variants"}
COLS = [("arch", "System"), ("n", "n"), ("acc", "Judge acc %"), ("acc_lo", "CI lo"), ("acc_hi", "CI hi"), ("acc_adj", "Audit-adj. acc %"),
        ("acc_strict", "Strict acc %"), ("key_match", "Key-match %"), ("refusal", "Refusal %"), ("ev_recall", "Evidence recall"),
        ("doc_recall", "Doc recall"), ("faith", "Faithfulness %"), ("halluc", "Halluc. %"), ("calls", "LLM calls"),
        ("tokens", "Tokens"), ("cost_per_correct", "$/correct")]

st.set_page_config(page_title="India Financial RAG Benchmark", layout="wide")
st.title("India financial RAG / agentic benchmark")
st.caption("11 architectures + 2 controls (+ 2 labelled fixed variants) on 481 Indian financial documents. "
           "† GraphRAG indexes only the gold-referenced documents plus a 2,000-chunk sample (oracle document coverage): do not rank it against full-corpus systems. "
           "The top systems are statistically tied (see CIs); do not read the table as a strict ranking.")


def tags() -> list[str]:
    return sorted(p.parent.name for p in ASSETS.glob("*/summary_core.csv"))


@st.cache_data
def read_csv(path: str):
    p = Path(path)
    return pd.read_csv(p) if p.exists() else None


def label(a: str) -> str:
    return a + (" †" if a.startswith("graphrag") else "")


tab_lb, tab_adv, tab_v21, tab_q, tab_pareto, tab_live = st.tabs(
    ["Leaderboard", "Adversarial robustness", "Prompt v2.0 vs v2.1", "Question inspector", "Cost / latency", "Live query"])

with tab_lb:
    ts = tags()
    if not ts:
        st.info("No analysis output yet: run `python scripts/analyze_results.py`.")
    else:
        c1, c2 = st.columns(2)
        tag = c1.selectbox("Result set", ts, index=ts.index("primary") if "primary" in ts else 0,
                           help="primary = the published main run; *_ext adds the held-out extension questions; gptoss = second generator")
        pop = c2.selectbox("Population", list(POP_LABELS), format_func=POP_LABELS.get)
        df = read_csv(str(ASSETS / tag / f"summary_{pop}.csv"))
        if df is None or df.empty:
            st.warning("No rows for this population.")
        else:
            show = df[[c for c, _ in COLS if c in df.columns]].rename(columns=dict(COLS))
            show["System"] = show["System"].map(label)
            st.dataframe(show.round(3), use_container_width=True, hide_index=True)
            best = df.sort_values("acc", ascending=False).head(1).iloc[0]
            st.caption(f"Best judge accuracy in this table: {best.arch} {best.acc:.1f}% [{best.acc_lo:.1f}, {best.acc_hi:.1f}] (cluster-bootstrap 95% CI over base questions).")
            fig = px.bar(df.sort_values("acc"), x="acc", y="arch", orientation="h", error_x=df.sort_values("acc").acc_hi - df.sort_values("acc").acc,
                         error_x_minus=df.sort_values("acc").acc - df.sort_values("acc").acc_lo, labels={"acc": "judge accuracy %", "arch": ""}, height=460)
            st.plotly_chart(fig, use_container_width=True)
        if pop == "core":
            for name, caption in (("acc_by_source_type.csv", "Core accuracy by source type (%)"), ("pairwise_core.csv", "Pairwise differences (Holm-corrected)")):
                t = read_csv(str(ASSETS / tag / name))
                if t is not None:
                    with st.expander(caption):
                        st.dataframe(t.round(3), use_container_width=True)

with tab_adv:
    ts = tags()
    tag = st.selectbox("Result set ", ts, index=ts.index("primary") if "primary" in ts else 0, key="adv_tag") if ts else None
    if tag:
        for name, caption in (("robustness_audit_adjusted.csv", "Paired accuracy drop, audit-adjusted (key-match on the 'irrelevant' variant)"),
                              ("adv_by_type_correct_adj.csv", "Accuracy by perturbation type (audit-adjusted)"),
                              ("irrelevant_variant_behaviour.csv", "Behaviour on the 'irrelevant' variant (% of runs)")):
            t = read_csv(str(ASSETS / tag / name))
            if t is not None:
                st.markdown(f"**{caption}**")
                st.dataframe(t.round(2), use_container_width=True, hide_index=True)
        st.info("Judge-based adversarial drops are NOT shown as results: the audit found the LLM judge too strict on the 'irrelevant' variant.")

with tab_v21:
    d = ASSETS / "v21"
    t = read_csv(str(d / "irrelevant_v20_vs_v21.csv"))
    if t is None:
        st.info("Run `python scripts/analyze_v21.py` after the v2.1 runs.")
    else:
        st.markdown("**'irrelevant' variant, same 89 base questions, v2.0 vs v2.1 prompt** (metric definitions: `paper/PREREGISTRATION_v2.1.md`)")
        st.dataframe(t.round(1), use_container_width=True, hide_index=True)
        for name, caption in (("paired_irrelevant_clean.csv", "Paired change in `clean` (pp)"), ("pooled_irrelevant.csv", "Pooled changes"),
                              ("nonregression_clean.csv", "Non-regression on clean questions"), ("pilot_acceptance.csv", "Dev pilot acceptance check")):
            x = read_csv(str(d / name))
            if x is not None:
                with st.expander(caption):
                    st.dataframe(x.round(3), use_container_width=True, hide_index=True)

with tab_q:
    gold = {}
    for gp in GOLD_FILES:
        if gp.exists():
            gold.update({q["id"]: q for q in json.loads(gp.read_text(encoding="utf-8"))})
    run_name = st.selectbox("Run file", [k for k, v in RUN_FILES.items() if v.exists()])
    path = RUN_FILES[run_name]

    @st.cache_resource(show_spinner="Indexing run file (one pass)...")
    def build_index(p: str):
        idx: dict[str, dict[str, int]] = {}
        with open(p, "rb") as f:
            while True:
                off = f.tell()
                line = f.readline()
                if not line:
                    break
                try:
                    head = json.loads(line)
                except ValueError:
                    continue
                idx.setdefault(head["qid"], {})[head["arch"]] = off      # later lines supersede earlier ones
        return idx

    idx = build_index(str(path))
    qids = sorted(idx, key=lambda s: (len(s.split("_")[0]), s))
    qid = st.selectbox("Run id", qids, format_func=lambda i: f"{i}: {gold.get(i.split('_adv_')[0], {}).get('question', '')[:90]}")
    base = gold.get(qid.split("_adv_")[0], {})
    st.markdown(f"**Question:** {base.get('question', '(unknown)')}")
    st.markdown(f"**Gold answer:** {base.get('gold_answer', '(n/a)')}")
    if "_adv_" in qid:
        st.caption(f"Adversarial variant: {qid.split('_adv_')[1]} (a fixed suffix is appended to the question; see adversarial_suite.py)")
    for arch, off in sorted(idx[qid].items()):
        with open(path, "rb") as f:
            f.seek(off)
            rec = json.loads(f.readline())
        m = rec.get("metrics") or {}
        status = "ERROR" if rec.get("error") else ("correct" if m.get("correct") else "incorrect")
        with st.expander(f"{label(arch)}: {status}" + (f" (prompt {rec.get('prompt_version')})" if rec.get("prompt_version") else "")):
            if rec.get("error"):
                st.error(rec["error"])
                continue
            st.markdown(f"**Answer:** {rec['answer']}")
            st.caption(f"latency {m.get('latency_s', 0):.1f}s (contended, parallel run) | {m.get('llm_calls')} LLM calls | evidence recall {m.get('evidence_recall')}")
            with st.expander("Retrieved passages"):
                for r in rec.get("retrieved", []):
                    st.markdown(f"`{r.get('source')}` (rank {r.get('rank')}, score {r.get('score'):.3f})")
                    st.text((r.get("text") or "")[:700])
            with st.expander("Trace and metrics"):
                st.json(rec.get("trace", {}))
                st.json(m)

with tab_pareto:
    ts = tags()
    tag = st.selectbox("Result set  ", ts, index=ts.index("primary") if "primary" in ts else 0, key="par_tag") if ts else None
    if tag:
        df = read_csv(str(ASSETS / tag / "summary_core.csv"))
        lat = read_csv(str(ASSETS / "primary" / "latency_unloaded.csv"))
        if lat is not None:
            ll = lat.groupby("arch").latency_s.median().rename("latency_unloaded_median_s")
            df = df.merge(ll, left_on="arch", right_index=True, how="left")
        if df is not None:
            st.plotly_chart(px.scatter(df, x="cost_per_correct", y="acc", text="arch", log_x=True, height=440,
                                       labels={"cost_per_correct": "USD per correct answer (list price)", "acc": "judge accuracy % (core)"}), use_container_width=True)
            st.plotly_chart(px.scatter(df, x="calls", y="acc", text="arch", height=440, labels={"calls": "LLM calls per query", "acc": "judge accuracy % (core)"}),
                            use_container_width=True)
            st.plotly_chart(px.scatter(df, x="ev_recall", y="acc", text="arch", height=440, labels={"ev_recall": "evidence recall", "acc": "judge accuracy % (core)"}),
                            use_container_width=True)
            if "latency_unloaded_median_s" in df.columns:
                st.plotly_chart(px.scatter(df, x="latency_unloaded_median_s", y="acc", text="arch", height=440,
                                           labels={"latency_unloaded_median_s": "median unloaded latency (s, sequential run)", "acc": "judge accuracy % (core)"}),
                                use_container_width=True)
        st.caption("Costs are Groq list-price estimates (not invoices). Latencies in the main run were measured under parallel load; "
                   "use the unloaded latency plot for any latency claim.")

with tab_live:
    def backend_get(path):
        try:
            return requests.get(f"{BACKEND_URL}{path}", timeout=5).json()
        except requests.RequestException:
            return None

    archs = backend_get("/api/architectures")
    if not (isinstance(archs, dict) and "architectures" in archs):
        st.warning(f"Backend not reachable at {BACKEND_URL}. Start it with `python backend/run_server.py` (never bare `uvicorn --reload`).")
    else:
        query = st.text_input("Question", "What was HDFC Bank's net interest margin in FY 2024-25 per its Annual Report?")
        selected = st.multiselect("Architectures", archs["architectures"], default=archs["architectures"][:3])
        if st.button("Run") and query:
            with st.spinner("Running..."):
                resp = requests.post(f"{BACKEND_URL}/api/query", json={"query": query, "architectures": selected}, timeout=600)
            if resp.ok:
                for name, result in resp.json().items():
                    with st.expander(f"{name}: {result['latency_s']:.1f}s, {result['total_tokens']} tokens"):
                        st.markdown(result["answer"])
                        st.caption(f"Citations: {', '.join(result['citations']) or '(none)'}")
                        st.json(result["trace"])
            else:
                st.error(resp.text)
