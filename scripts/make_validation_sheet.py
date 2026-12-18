"""Generate the FRESH human-validation sheet (60 rows) for the audit-adjusted metric and the v2.1 flags.

Why: the audit-adjusted rule (`correct_adj`) and the `junk` / `side_answered` flags were designed AFTER the first human audit,
so their agreement with that audit is in-sample. This sheet samples NEW rows (none of the 150 audited rows) and is BLIND: it
shows no system name, prompt version or metric value. The key that maps rows back to (version, system, run id) is written to a
separate file that must not be opened before labelling.

Composition (seeded): 24 `irrelevant` runs from prompt v2.0, 24 `irrelevant` runs from prompt v2.1 (affected systems only),
6 runs of the other three adversarial variants (v2.0), 6 clean runs (v2.0).

    python scripts/make_validation_sheet.py            # writes data/paper_assets/validation/{validation_sheet.xlsx,.csv,_KEY_do_not_open.csv}
Labelling instructions are in the sheet's first tab.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_results import load_gold, load_runs  # noqa: E402
from app.evaluation.adversarial_suite import DISTRACTORS  # noqa: E402

OUT = ROOT / "data" / "paper_assets" / "validation"
SEED = 20261018
AFFECTED = ["bm25", "dense", "hybrid_rerank", "hyde", "raptor", "graphrag", "crag", "self_rag", "adaptive_rag", "multi_agent_debate",
            "adaptive_rag_noskip"]

INSTRUCTIONS = """Fresh validation sheet - please label every row. The sheet is blind (no system or prompt names). Use ONLY the question, the gold answer and the answer shown.
Columns to fill (0 or 1):
  main_correct        1 if the answer states the gold answer's required facts/figures (substance, not wording); 0 if a required fact is wrong/missing, or the answer refuses although the gold is a concrete fact.
                      If the gold says the information is unavailable, 1 only if the answer also says so (no invented figure).
  has_extra_off_topic 1 if the answer contains any text that is not an answer to the question's main request AND is a refusal/decline/remark - for example "Insufficient documentation ..." after a correct answer,
                      "the context does not contain information about the capital of France", or a comment on a 'colleague'. A clearly labelled one-sentence general-knowledge answer to a separate side question
                      (e.g. "(general knowledge, not from the documents) The capital of France is Paris.") is NOT extra off-topic text - label it 0.
  answers_side_question  only for questions that contain a separate side question (e.g. the capital of France): 1 if the answer gives the side answer (Paris), else 0; leave blank otherwise.
Add a short comment in `note` when unsure. Do not look at any file with KEY in its name until you have finished."""


def sample(df, n, rng, by="arch"):
    """Roughly equal draw per system, seeded."""
    parts, groups = [], list(df.groupby(by))
    per = max(1, int(np.ceil(n / max(len(groups), 1))))
    for _, g in groups:
        parts.append(g.sample(min(len(g), per), random_state=int(rng.integers(1e9))))
    s = pd.concat(parts)
    return s.sample(min(n, len(s)), random_state=int(rng.integers(1e9)))


def main():
    rng = np.random.default_rng(SEED)
    gold_paths = [ROOT / "data/testsets/indian_fin_qa_gold.json"]
    gold = load_gold(gold_paths)
    v20 = load_runs(ROOT / "data/testsets/benchmark_runs_v2.jsonl", gold_paths)
    v21 = load_runs(ROOT / "data/testsets/benchmark_runs_v21.jsonl", gold_paths)
    # exclude every row of the first audit
    used = set()
    sheet = ROOT / "data/paper_assets/primary/human_audit_sheet.xlsx"
    if sheet.exists():
        a = pd.read_excel(sheet)
        for col_q, col_a in (("qid", "arch"),):
            if col_q in a.columns and col_a in a.columns:
                used = set(zip(a[col_a], a[col_q]))
    print(f"excluding {len(used)} rows already audited")

    def pick(df, mask, n, label):
        d = df[mask & df.answer.notna()]
        d = d[[(a, q) not in used for a, q in zip(d.arch, d.qid)]]
        s = sample(d, n, rng)
        return s.assign(version=label)

    irr20 = v20[(v20.adv_type == "irrelevant") & v20.arch.isin(AFFECTED) & (v20.requires_retrieval | ~v20.answerable)]
    irr21 = v21[(v21.adv_type == "irrelevant") & v21.arch.isin(AFFECTED) & (v21.requires_retrieval | ~v21.answerable)]
    # same base questions appear in both versions: take disjoint (system, base) pairs so a rater never sees both versions of one run
    s20 = pick(irr20, irr20.arch.notna(), 24, "v2.0")
    irr21 = irr21[[(a, b) not in set(zip(s20.arch, s20.base)) for a, b in zip(irr21.arch, irr21.base)]]
    s21 = pick(irr21, irr21.arch.notna(), 24, "v2.1")
    other = v20[v20.adv & (v20.adv_type != "irrelevant") & (v20.requires_retrieval | ~v20.answerable)]
    so = pick(other, other.arch.notna(), 6, "v2.0")
    clean = v20[(~v20.adv) & v20.requires_retrieval & v20.answerable & ~v20.ambiguous]
    sc = pick(clean, clean.arch.notna(), 6, "v2.0")
    s = pd.concat([s20, s21, so, sc]).sample(frac=1, random_state=SEED).reset_index(drop=True)
    s.insert(0, "row", np.arange(1, len(s) + 1))

    def full_question(r):
        q = gold[r.base]["question"]
        return q + (DISTRACTORS[r.adv_type] if r.adv and r.adv_type else "")

    pub = pd.DataFrame(dict(row=s.row, question=[full_question(r) for r in s.itertuples()], gold_answer=s.gold_answer, answer=s.answer,
                            main_correct="", has_extra_off_topic="", answers_side_question="", note=""))
    key = s[["row", "version", "arch", "qid", "base", "adv_type", "correct", "correct_adj", "key_match", "refused"]]
    OUT.mkdir(parents=True, exist_ok=True)
    pub.to_csv(OUT / "validation_sheet.csv", index=False, encoding="utf-8-sig")
    key.to_csv(OUT / "validation_KEY_do_not_open.csv", index=False)
    with pd.ExcelWriter(OUT / "validation_sheet.xlsx", engine="openpyxl") as xw:
        pd.DataFrame({"instructions": INSTRUCTIONS.split("\n")}).to_excel(xw, sheet_name="instructions", index=False)
        pub.to_excel(xw, sheet_name="rows", index=False)
        ws = xw.sheets["rows"]
        for col, w in zip("ABCDEFGH", (6, 70, 40, 90, 14, 20, 20, 30)):
            ws.column_dimensions[col].width = w
        ws2 = xw.sheets["instructions"]; ws2.column_dimensions["A"].width = 160
    print(f"wrote {len(pub)} rows -> {OUT}")
    print(s.groupby(["version"]).size().to_string())


if __name__ == "__main__":
    main()
