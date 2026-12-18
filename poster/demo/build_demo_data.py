"""Builds poster/demo/data.js from the saved benchmark files (no API calls, no keys, no corpus text).

    C:\\Users\\shami\\anaconda3\\python.exe poster\\demo\\build_demo_data.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
T = ROOT / "data" / "testsets"
OUT = Path(__file__).resolve().parent / "data.js"

ORDER = [  # (key, label, kind)
    ("hybrid_llmrerank", "Hybrid + LLM re-rank", "variant"),
    ("hybrid_rerank", "Hybrid + rerank", "design"),
    ("bm25", "BM25", "design"),
    ("adaptive_rag", "Adaptive-RAG", "design"),
    ("dense", "Dense", "design"),
    ("multi_agent_debate", "Agent debate", "design"),
    ("self_rag", "Self-RAG", "design"),
    ("hyde", "HyDE", "design"),
    ("crag", "CRAG", "design"),
    ("program_of_thought", "Program-of-Thought", "design"),
    ("raptor", "RAPTOR", "design"),
    ("graphrag", "GraphRAG", "design"),
    ("adaptive_rag_noskip", "Adaptive-RAG, no skip", "control"),
    ("closed_book", "Closed-book", "control"),
]

gold = json.loads((T / "indian_fin_qa_gold.json").read_text(encoding="utf-8"))
core = [q for q in gold if q.get("requires_retrieval") and q.get("answerable") and not q.get("is_adversarial")]
core.sort(key=lambda q: int(re.sub(r"\D", "", q["id"]) or 0))

res = json.loads((T / "benchmark_results.json").read_text(encoding="utf-8"))
res.update(json.loads((T / "benchmark_results_llmrr.json").read_text(encoding="utf-8")))


def tidy(text):
    text = re.sub(r"\[([^\]]*/)?([^\]/]+\.pdf)\]", r"[\2]", text or "")   # keep file name, drop folder path
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= 650 else text[:647].rsplit(" ", 1)[0] + "..."


questions = []
for q in core:
    row = {"id": q["id"], "q": q["question"], "gold": q["gold_answer"], "cat": q["category"],
           "src": q["source_type"], "r": {}}
    for key, _, _ in ORDER:
        r = res[key][q["id"]]
        m = r["metrics"]
        v = "c" if m["correct"] else "r" if m["refused"] else "w"
        row["r"][key] = {"v": v, "n": m.get("llm_calls"), "c": round((m.get("cost_usd") or 0) * 100, 2), "a": tidy(r["answer"])}
    questions.append(row)

acc = {k: round(100 * sum(1 for x in questions if x["r"][k]["v"] == "c") / len(questions), 1) for k, _, _ in ORDER}
data = {"systems": [{"key": k, "label": l, "kind": kind, "acc": acc[k]} for k, l, kind in ORDER], "questions": questions}
OUT.write_text("window.DEMO = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(len(questions), "questions;", OUT.stat().st_size // 1024, "KB")
print(acc)
