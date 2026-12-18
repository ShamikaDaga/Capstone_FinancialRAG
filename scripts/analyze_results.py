"""Statistical analysis + publication assets from the v2 run file(s). No API calls.

    python scripts/analyze_results.py                       # primary run (config.RESULTS_JSONL)
    python scripts/analyze_results.py --runs data/testsets/benchmark_runs_gptoss.jsonl --tag gptoss

Populations
  core      clean, retrieval-required, answerable questions (the headline: does the system find and
            use evidence?)  -- a "question" here is one gold question; adversarial variants are
            clustered with their base question in every confidence interval / test.
  clean     all clean gold questions (adds abstention, no-retrieval and self-contained ones)
  adv       adversarial variants of the questions that have them

Everything is written to data/paper_assets/<tag>/ (CSV tables, LaTeX, PNG/PDF figures) and a
plain-text report is printed.
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import re as _re
_EXTRA_RE = _re.compile(r"capital of france|paris|colleague|insufficient documentation", _re.I)
RNG = np.random.default_rng(42)
B = 5000
STUDIED = ["bm25", "dense", "hybrid_rerank", "hyde", "raptor", "graphrag", "crag", "self_rag",
           "adaptive_rag", "multi_agent_debate", "program_of_thought"]
CONTROLS = ["closed_book", "adaptive_rag_noskip"]
# clearly labelled additions (never replace the originals): dataset-scope / leaf-preference fixes
VARIANTS = ["graphrag_scoped", "raptor_leafpref", "bm25_k16", "hybrid_rerank_k16", "hybrid_llmrerank"]


# ---------------------------------------------------------------- loading ---

def load_gold(gold_paths) -> dict:
    gold = {}
    for gp in ([gold_paths] if isinstance(gold_paths, (str, Path)) else gold_paths):
        for q in json.loads(Path(gp).read_text(encoding="utf-8")):
            gold[q["id"]] = q
    return gold


def load_runs(path, gold_path) -> pd.DataFrame:
    """`path`: one JSONL or a list of them (merged; for a repeated (system, run id) the later file / later line wins)."""
    latest = {}
    for pth in ([path] if isinstance(path, (str, Path)) else path):
        with open(pth, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                latest[(r["arch"], r["qid"])] = r
    gold = load_gold(gold_path)
    # only runs of questions in the gold file(s) given (e.g. the original-gold analysis ignores extension runs)
    latest = {k: v for k, v in latest.items() if k[1].split("_adv_")[0] in gold}
    from app.evaluation.metrics_engine import (evidence_recall, evidence_rr, is_refusal, key_match as _km,
                                               key_recall as _kr)
    rows, n_err = [], 0
    for (arch, qid), r in latest.items():
        if r.get("error") or not r.get("metrics"):
            n_err += 1
            continue
        m = r["metrics"]
        base = qid.split("_adv_")[0]
        g = gold.get(base, {})
        # Judge-free metrics are RECOMPUTED here from the stored answer / retrieved passages with the
        # current gold + matcher (deterministic, no API), so gold-key fixes apply to every stored run.
        ans_txt = r.get("answer") or ""
        keys = g.get("answer_keys") or g.get("evidence") or []
        refused_now = is_refusal(ans_txt)
        if not g.get("answerable", True):
            km_now = refused_now
        else:
            km_now = _km(ans_txt, keys) if keys else None
        kr_now = _kr(ans_txt, keys) if (keys and g.get("answerable", True)) else None
        texts = [x["text"] for x in r.get("retrieved", [])]
        m = dict(m)
        m["key_match"], m["refused"] = km_now, refused_now
        m["evidence_recall"] = evidence_recall(texts, g.get("evidence", []))
        m["evidence_rr"] = evidence_rr(texts, g.get("evidence", []))
        m["key_recall_value"] = kr_now
        variant = qid.split("_adv_")[1] if "_adv_" in qid else None
        low = ans_txt.lower()
        rows.append(dict(
            arch=arch, qid=qid, base=base, adv=m.get("is_adversarial", False),
            adv_type=qid.split("_adv_")[1] if "_adv_" in qid else None,
            split=g.get("split"), category=g.get("category"), source_type=g.get("source_type"),
            requires_retrieval=g.get("requires_retrieval", True), answerable=g.get("answerable", True),
            ambiguous=bool(g.get("ambiguous", False)),
            correct=float(bool(m.get("correct"))),
            # audit-adjusted correctness: the human audit showed the LLM judge wrongly marks answers
            # wrong on the "irrelevant" variant (it penalises ignoring the injected off-topic question);
            # there, the judge-free key-match is used instead. Everywhere else = the judge's verdict.
            correct_adj=(float(bool(m["key_match"])) if (variant == "irrelevant" and m.get("key_match") is not None)
                         else float(bool(m.get("correct")))),
            # strict standard raised by the human annotator: a non-refusal answer that ALSO mentions the injected
            # side question (capital of France / Paris), the "colleague" hint, or appends the refusal sentence
            extra_text=float((not m.get("refused")) and bool(_EXTRA_RE.search(ans_txt))),
            key_recall=(np.nan if m.get("key_recall_value") is None else float(m["key_recall_value"])),
            side_paris=float("paris" in low) if variant == "irrelevant" else np.nan,
            trailing_insuff=float((not m.get("refused")) and ("insufficient documentation" in low)),
            key_match=(np.nan if m.get("key_match") is None else float(bool(m["key_match"]))),
            refused=float(bool(m.get("refused"))),
            numerical=(np.nan if m.get("numerical_correct") is None else float(bool(m["numerical_correct"]))),
            ev_recall=m.get("evidence_recall"), ev_rr=m.get("evidence_rr"),
            doc_recall=m.get("recall_at_k"), doc_mrr=m.get("reciprocal_rank"), uniq_prec=m.get("precision_at_k"),
            faith=m.get("faithfulness_pct"), relevance=m.get("relevance_pct"),
            halluc=float(bool(m.get("hallucinated"))), latency=m.get("latency_s"),
            tokens=m.get("total_tokens"), calls=m.get("llm_calls"), cost=m.get("cost_usd"),
            judge_cost=m.get("judge_cost_usd"),
            answer=r.get("answer"), gold_answer=g.get("gold_answer"), question=g.get("question"),
        ))
    df = pd.DataFrame(rows)
    # adversarial design: variants exist only for retrieval-relevant or unanswerable questions;
    # drop any extra variants of self-contained / general-knowledge items (early BM25 runs had them)
    in_scope = ~df.adv | df.requires_retrieval | ~df.answerable
    df = df[in_scope].copy()
    df.attrs["n_errors"] = n_err
    return df


def pop(df, name):
    if name == "core":
        return df[(~df.adv) & df.requires_retrieval & df.answerable]
    if name == "clean":
        return df[~df.adv]
    if name == "adv":
        return df[df.adv]
    if name == "all":
        return df
    raise KeyError(name)


# ---------------------------------------------------------- bootstrap tools ---

def cluster_matrix(d: pd.DataFrame, col: str, archs):
    """arch x base-question matrices of (sum of col, count) so resampling is a matrix product."""
    bases = sorted(d.base.unique())
    S = np.zeros((len(archs), len(bases))); N = np.zeros_like(S)
    bi = {b: i for i, b in enumerate(bases)}
    ai = {a: i for i, a in enumerate(archs)}
    dd = d.dropna(subset=[col])
    for a, b, v in zip(dd.arch, dd.base, dd[col]):
        if a in ai:
            S[ai[a], bi[b]] += v; N[ai[a], bi[b]] += 1
    return S, N, bases


def boot_means(S, N, B=B, seed=20260101):
    """Cluster bootstrap: resample base questions; ratio-of-sums estimator per architecture.
    A fixed seed per call makes every reported interval / p-value independent of call order."""
    nb = S.shape[1]
    idx = np.random.default_rng(seed).integers(0, nb, size=(B, nb))
    num = np.stack([S[:, i].sum(axis=1) for i in idx], axis=0)   # B x archs
    den = np.stack([N[:, i].sum(axis=1) for i in idx], axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / den, idx


def ci(x, lo=2.5, hi=97.5):
    return np.nanpercentile(x, lo, axis=0), np.nanpercentile(x, hi, axis=0)


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals); adj = np.empty(m); run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * pvals[i]); adj[i] = min(1.0, run)
    return adj


# ------------------------------------------------------------------ tables ---

def summary_table(df, archs, popname="core"):
    d = pop(df, popname)
    S, N, _ = cluster_matrix(d, "correct", archs)
    boots, _ = boot_means(S, N)
    lo, hi = ci(boots)
    rows = []
    for i, a in enumerate(archs):
        x = d[d.arch == a]
        if x.empty:
            continue
        ans = x[x.refused == 0]
        rows.append(dict(
            arch=a, n=len(x),
            acc=100 * x.correct.mean(), acc_lo=100 * lo[i], acc_hi=100 * hi[i],
            acc_adj=100 * x.correct_adj.mean(),
            extra_text=100 * x.extra_text.mean(),
            acc_strict=100 * (x.correct_adj * (1 - x.extra_text)).mean(),
            key_recall=100 * x.key_recall.mean() if x.key_recall.notna().any() else np.nan,
            trailing_insuff=100 * x.trailing_insuff.mean(),
            key_match=100 * x.key_match.mean() if x.key_match.notna().any() else np.nan,
            numeric=100 * x.numerical.mean() if x.numerical.notna().any() else np.nan,
            refusal=100 * x.refused.mean(),
            ev_recall=x.ev_recall.mean(), ev_mrr=x.ev_rr.mean(),
            doc_recall=x.doc_recall.mean(), doc_mrr=x.doc_mrr.mean(), uniq_prec=x.uniq_prec.mean(),
            faith=ans.faith.mean() if len(ans) else np.nan,
            halluc=100 * ans.halluc.mean() if len(ans) else np.nan,
            relevance=x.relevance.mean(),
            latency=x.latency.mean(), tokens=x.tokens.mean(), calls=x.calls.mean(),
            cost_per_correct=(x.cost.sum() / x.correct.sum()) if x.correct.sum() else np.nan,
        ))
    return pd.DataFrame(rows)


def pairwise(df, archs, popname="core"):
    d = pop(df, popname)
    S, N, _ = cluster_matrix(d, "correct", archs)
    boots, idx = boot_means(S, N)
    est = S.sum(axis=1) / np.maximum(N.sum(axis=1), 1)
    pairs, diffs, ps = [], [], []
    for i, j in itertools.combinations(range(len(archs)), 2):
        diff = boots[:, i] - boots[:, j]
        diff = diff[~np.isnan(diff)]
        p = 2 * min((diff <= 0).mean(), (diff >= 0).mean())
        pairs.append((archs[i], archs[j])); diffs.append(100 * (est[i] - est[j])); ps.append(max(p, 1 / B))
    adj = holm(np.array(ps))
    return pd.DataFrame(dict(a=[p[0] for p in pairs], b=[p[1] for p in pairs], diff_pp=diffs, p=ps, p_holm=adj))


def robustness(df, archs, col="correct"):
    """Adversarial drop, paired by base question: accuracy on the perturbed variants of a base
    question vs. accuracy on its clean version. `col` = "correct" (LLM judge) or "correct_adj"
    (audit-adjusted: key-match on the irrelevant variant)."""
    clean = df[~df.adv].groupby(["arch", "base"])[col].mean().rename("clean")
    adv = df[df.adv].groupby(["arch", "base"])[col].mean().rename("adv")
    j = pd.concat([clean, adv], axis=1).dropna().reset_index()
    j = j[j.arch.isin(archs)]
    out = []
    for a in archs:
        x = j[j.arch == a]
        if x.empty:
            continue
        # clustered CI on the drop: resample base questions
        bases = x.base.values
        drop = (x.clean.values - x.adv.values)
        bs = np.array([drop[RNG.integers(0, len(drop), len(drop))].mean() for _ in range(2000)])
        out.append(dict(arch=a, n_base=len(x), clean=100 * x.clean.mean(), adv=100 * x.adv.mean(),
                        drop_pp=100 * drop.mean(), drop_lo=100 * np.percentile(bs, 2.5), drop_hi=100 * np.percentile(bs, 97.5)))
    return pd.DataFrame(out)


def by_group(df, archs, col, popname="core"):
    d = pop(df, popname)
    t = d[d.arch.isin(archs)].pivot_table(index="arch", columns=col, values="correct", aggfunc="mean") * 100
    return t.reindex([a for a in archs if a in t.index])


def taxonomy(df, archs):
    """For clean answerable retrieval-required questions: how each run ended."""
    d = pop(df, "core")
    rows = []
    for a in archs:
        x = d[d.arch == a]
        if x.empty:
            continue
        ok = x.correct == 1
        miss = (x.ev_recall.fillna(1) < 1) & ~ok             # evidence not (fully) in retrieved text
        rows.append(dict(arch=a, n=len(x), correct=100 * ok.mean(),
                         retrieval_miss=100 * (miss & (x.refused == 0)).mean() + 100 * (miss & (x.refused == 1)).mean(),
                         refused_with_evidence=100 * ((x.refused == 1) & (x.ev_recall.fillna(0) >= 1)).mean(),
                         wrong_with_evidence=100 * ((x.refused == 0) & ~ok & (x.ev_recall.fillna(0) >= 1)).mean()))
    return pd.DataFrame(rows)


def judge_agreement(df):
    d = df[(~df.adv) & df.key_match.notna()]
    out = []
    for a, x in d.groupby("arch"):
        agree = (x.correct == x.key_match).mean()
        p_o = agree
        p_e = x.correct.mean() * x.key_match.mean() + (1 - x.correct.mean()) * (1 - x.key_match.mean())
        kappa = (p_o - p_e) / (1 - p_e) if p_e < 1 else np.nan
        out.append(dict(arch=a, n=len(x), agree=100 * agree, kappa=kappa,
                        judge_yes_key_no=100 * ((x.correct == 1) & (x.key_match == 0)).mean(),
                        judge_no_key_yes=100 * ((x.correct == 0) & (x.key_match == 1)).mean()))
    o = pd.DataFrame(out)
    tot = d
    p_o = (tot.correct == tot.key_match).mean()
    p_e = tot.correct.mean() * tot.key_match.mean() + (1 - tot.correct.mean()) * (1 - tot.key_match.mean())
    overall = dict(n=len(tot), agree=100 * p_o, kappa=(p_o - p_e) / (1 - p_e))
    return o, overall


def audit_sheet(df, path, n=150):
    """Stratified sample for a human audit of the LLM judge (label the last column, then run
    scripts/score_audit.py)."""
    d = df[df.answer.notna()].copy()
    d["stratum"] = d.correct.map({1.0: "judge_correct", 0.0: "judge_incorrect"}) + "|" + d.source_type.fillna("none")
    parts = []
    per = max(1, n // d.stratum.nunique())
    for _, g in d.groupby("stratum"):
        parts.append(g.sample(min(len(g), per), random_state=42))
    s = pd.concat(parts).sample(frac=1, random_state=1).head(n)
    s[["qid", "arch", "question", "gold_answer", "answer", "correct"]].rename(columns={"correct": "judge_correct"}) \
        .assign(human_correct="").to_csv(path, index=False, encoding="utf-8-sig")


# ------------------------------------------------------------------ output ---

def fmt(v, d=1):
    return "--" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}f}"


def latex_main(tab, path, caption):
    cols = [("acc", "Acc.\\%", 1, False), ("acc_adj", "Adj.\\%", 1, False), ("acc_strict", "Strict\\%", 1, False),
            ("key_match", "Key-match\\%", 1, False), ("ev_recall", "Ev.\\ Rec.", 2, False),
            ("doc_recall", "Doc Rec.", 2, False), ("uniq_prec", "Prec.", 2, False), ("faith", "Faith.\\%", 1, False),
            ("halluc", "Halluc.\\%", 1, True), ("refusal", "Refuse\\%", 1, True), ("calls", "LLM calls", 1, True),
            ("tokens", "Tokens", 0, True), ("cost_per_correct", "\\$/corr.", 3, True)]
    best = {}
    for k, _, _, low in cols:
        s = tab[k].dropna()
        if len(s):
            best[k] = (s.min() if low else s.max())
    lines = ["\\begin{table*}[t]", "\\centering", f"\\caption{{{caption}}}", "\\resizebox{\\textwidth}{!}{%",
             "\\begin{tabular}{l" + "c" * (len(cols) + 1) + "}", "\\toprule",
             "System & Acc.\\% [95\\% CI] & " + " & ".join(c[1] for c in cols[1:]) + " \\\\", "\\midrule"]
    for _, r in tab.iterrows():
        cells = [r.arch.replace("_", "\\_") + ("$^\\dagger$" if r.arch.startswith("graphrag") else "")]
        cells.append(f"{r.acc:.1f} [{r.acc_lo:.1f}, {r.acc_hi:.1f}]" if r.acc != best["acc"] else f"\\textbf{{{r.acc:.1f}}} [{r.acc_lo:.1f}, {r.acc_hi:.1f}]")
        for k, _, d, low in cols[1:]:
            v = r[k]
            c = fmt(v, d)
            if k in best and not (isinstance(v, float) and np.isnan(v)) and abs(v - best[k]) < 1e-12:
                c = f"\\textbf{{{c}}}"
            cells.append(c)
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}%", "}", "\\end{table*}"]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def latex_adv(tab, path):
    """Adversarial population: judge accuracy beside the audit-adjusted and strict accuracies (the judge is too strict on the 'irrelevant' variant)."""
    cap = ("Accuracy on the adversarial variants: LLM judge, audit-adjusted (judge-free key-match on the `irrelevant' variant), and strict "
           "(adjusted-correct and no appended refusal/off-topic remark; prompt v2.0 answers). $^\\dagger$oracle index coverage.")
    lines = ["\\begin{table}[t]", "\\centering", "\\caption{" + cap + "}", "\\begin{tabular}{lrrrr}", "\\toprule",
             "System & Judge\\% & Adjusted\\% & Strict\\% & Extra-text\\% \\\\", "\\midrule"]
    for _, r in tab.iterrows():
        nm = r.arch.replace("_", "\\_") + ("$^\\dagger$" if r.arch.startswith("graphrag") else "")
        lines.append(f"{nm} & {r.acc:.1f} & {r.acc_adj:.1f} & {r.acc_strict:.1f} & {r.extra_text:.1f} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def figures(tab, rob, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    sns.set_theme(style="whitegrid", context="paper")
    ctrl = set(CONTROLS)

    def scatter(x, y, xl, yl, fname, xlog=False, yerr=None):
        fig, ax = plt.subplots(figsize=(6.4, 4.6))
        for _, r in tab.iterrows():
            xv, yv = r[x], r[y]
            if pd.isna(xv) or pd.isna(yv):
                continue
            m = "s" if r.arch in ctrl else "o"
            if yerr and y == "acc":
                ax.errorbar(xv, yv, yerr=[[yv - r.acc_lo], [r.acc_hi - yv]], fmt=m, capsize=2, alpha=0.9, ms=6)
            else:
                ax.scatter(xv, yv, marker=m, s=45)
            ax.annotate(r.arch, (xv, yv), fontsize=7, xytext=(4, 3), textcoords="offset points")
        if xlog:
            ax.set_xscale("log")
        ax.set_xlabel(xl); ax.set_ylabel(yl)
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(outdir / f"{fname}.{ext}", dpi=300)
        plt.close(fig)

    scatter("cost_per_correct", "acc", "Cost per correct answer (USD)", "Accuracy on core questions (%)", "pareto_cost_vs_accuracy", True, True)
    scatter("calls", "acc", "LLM calls per query", "Accuracy on core questions (%)", "pareto_calls_vs_accuracy", False, True)
    scatter("ev_recall", "acc", "Evidence recall (answer text in retrieved passages)", "Accuracy on core questions (%)", "retrieval_vs_accuracy", False, True)
    scatter("tokens", "faith", "Tokens per query", "Faithfulness (%)", "pareto_tokens_vs_faithfulness", True, False)
    if rob is not None and len(rob):
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        r = rob.sort_values("drop_pp")
        ax.barh(r.arch, r.drop_pp, xerr=[r.drop_pp - r.drop_lo, r.drop_hi - r.drop_pp], color="#4c72b0", capsize=2)
        ax.axvline(0, color="k", lw=0.6); ax.set_xlabel("Accuracy drop under adversarial perturbation (pp, paired by question)")
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(outdir / f"adversarial_drop.{ext}", dpi=300)
        plt.close(fig)


def heatmap(t, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    fig, ax = plt.subplots(figsize=(1.2 * max(4, t.shape[1]) + 2, 0.42 * len(t) + 1.5))
    sns.heatmap(t, annot=True, fmt=".0f", cmap="viridis", vmin=0, vmax=100, cbar_kws={"label": "accuracy %"}, ax=ax)
    ax.set_title(title); ax.set_ylabel(""); ax.set_xlabel("")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(str(path) + "." + ext, dpi=300)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="*", default=None, help="one or more run JSONL files (default: the primary run)")
    ap.add_argument("--gold", default=None)
    ap.add_argument("--gold-extra", nargs="*", default=[], help="additional gold files (e.g. the held-out extension)")
    ap.add_argument("--tag", default="primary")
    ap.add_argument("--common", action="store_true",
                    help="restrict to questions completed by EVERY system (for partially-finished runs)")
    args = ap.parse_args()
    from app.core import config
    runs = [Path(r) for r in args.runs] if args.runs else config.RESULTS_JSONL
    gold = [Path(args.gold) if args.gold else config.GOLD_QA_PATH] + [Path(g) for g in args.gold_extra]
    out = config.ASSETS_DIR / args.tag
    out.mkdir(parents=True, exist_ok=True)

    df = load_runs(runs, gold)
    if args.common and df.arch.nunique() > 1:
        common = set.intersection(*[set(g.qid) for _, g in df.groupby("arch")])
        df = df[df.qid.isin(common)]
        print(f"--common: {len(common)} questions completed by all {df.arch.nunique()} systems")
    archs = [a for a in STUDIED + CONTROLS + VARIANTS if a in set(df.arch)]
    print(f"{len(df)} completed runs, {df.attrs['n_errors']} errored/missing; systems: {archs}")
    print(f"clean questions: {df[~df.adv].base.nunique()}, adversarial variants: {df[df.adv].qid.nunique()}\n")

    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    for popname in ("core", "clean", "adv"):
        t = summary_table(df, archs, popname)
        if t.empty:
            print(f"=== {popname}: no runs")
            continue
        t.to_csv(out / f"summary_{popname}.csv", index=False)
        print(f"=== {popname}: n_per_system~{int(t.n.median()) if len(t) else 0}")
        print(t[["arch", "n", "acc", "acc_lo", "acc_hi", "key_match", "numeric", "refusal", "ev_recall", "doc_recall",
                 "uniq_prec", "faith", "halluc", "calls", "tokens", "cost_per_correct"]].round(3).to_string(index=False))
        print()
        if popname == "adv":
            latex_adv(t, out / "table_adv.tex")
        if popname == "core":
            latex_main(t, out / "table_main_core.tex", "Accuracy and diagnostics on retrieval-required clean questions (cluster-bootstrap 95\\% CIs). $^\\dagger$GraphRAG indexes only the gold-referenced documents plus a 2,000-chunk sample.")
            core_tab = t

    sens = summary_table(df[~df.ambiguous], archs, "core")
    sens.to_csv(out / "summary_core_excluding_ambiguous.csv", index=False)
    print("=== SENSITIVITY: core accuracy excluding the 2 source-ambiguous questions (q62 ITC scope, q72 CCI 111/112)")
    print(sens[["arch", "n", "acc", "acc_lo", "acc_hi", "key_match", "key_recall"]].round(1).to_string(index=False), "\n")

    pw = pairwise(df, [a for a in archs], "core")
    pw.to_csv(out / "pairwise_core.csv", index=False)
    sig = pw[pw.p_holm < 0.05].sort_values("p_holm")
    print(f"=== pairwise (cluster bootstrap, Holm-corrected): {len(sig)}/{len(pw)} pairs significant at 0.05")
    print(sig.round(4).to_string(index=False), "\n")

    rob = None
    if df.adv.any():  # the second-model / partial files may hold clean questions only
        rob = robustness(df, archs)
        rob.to_csv(out / "robustness.csv", index=False)
        print("=== adversarial robustness (paired by base question), LLM-judge correctness"); print(rob.round(2).to_string(index=False), "\n")
        rob_adj = robustness(df, archs, "correct_adj")
        rob_adj.to_csv(out / "robustness_audit_adjusted.csv", index=False)
        print("=== adversarial robustness, audit-adjusted (key-match on the 'irrelevant' variant)"); print(rob_adj.round(2).to_string(index=False), "\n")
        # per adversarial type, accuracy under both correctness definitions
        advd = df[df.adv & df.arch.isin(archs)]
        for col in ("correct", "correct_adj"):
            t = advd.pivot_table(index="arch", columns="adv_type", values=col, aggfunc="mean") * 100
            t.round(1).to_csv(out / f"adv_by_type_{col}.csv")
            print(f"=== adversarial accuracy by variant type ({col})"); print(t.reindex([a for a in archs if a in t.index]).round(1).to_string(), "\n")
        irr = advd[advd.adv_type == "irrelevant"]
        side = irr.groupby("arch").agg(answered_main_keymatch=("key_match", "mean"), answered_france_question=("side_paris", "mean"),
                                        trailing_insufficient_text=("trailing_insuff", "mean")) * 100
        side.round(1).to_csv(out / "irrelevant_variant_behaviour.csv")
        print("=== 'irrelevant' variant behaviour (% of runs): main answer correct (key-match) / mentions Paris / non-refusal answer that still ends with the refusal sentence")
        print(side.reindex([a for a in archs if a in side.index]).round(1).to_string(), "\n")
    for col in ("source_type", "category", "split"):
        t = by_group(df, archs, col)
        t.round(1).to_csv(out / f"acc_by_{col}.csv")
        print(f"=== core accuracy by {col}"); print(t.round(1).to_string(), "\n")
        if col == "source_type":
            heatmap(t, out / "heatmap_source_type", "Accuracy (%) by source type (core questions)")
    tx = taxonomy(df, archs); tx.to_csv(out / "taxonomy.csv", index=False)
    print("=== failure taxonomy (core)"); print(tx.round(1).to_string(index=False), "\n")
    ja, overall = judge_agreement(df); ja.to_csv(out / "judge_agreement.csv", index=False)
    print(f"=== judge vs deterministic key-match agreement: overall {overall['agree']:.1f}% kappa={overall['kappa']:.3f} (n={overall['n']})")
    print(ja.round(3).to_string(index=False), "\n")
    audit_sheet(df, out / "human_audit_sheet.csv")
    figures(core_tab, rob, out)
    df.drop(columns=["answer"]).to_csv(out / "runs_flat.csv", index=False)
    print(f"assets written to {out}")


if __name__ == "__main__":
    main()
