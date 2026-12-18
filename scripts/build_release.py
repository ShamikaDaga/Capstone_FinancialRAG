"""Build the reproducibility / release package (NOT a backup of the project folder).

Included: code (backend, scripts, frontend), README + requirements, gold sets, run records (gzip-compressed JSONL), analysis outputs
(`data/paper_assets`), the pre-registration / audit / citation notes in `paper/`, and machine-readable dumps of everything a reader needs to
re-implement the protocol: every system prompt (`prompts.json`), the hand-built entity alias table (`alias_table.json`), the adversarial suffixes.
Excluded on purpose: `.env` (API key), `data/cache` (re-creatable indexes, large), the source corpus `India_Financial_Corpus/` (third-party documents:
check their redistribution terms), `logs/`, `data/testsets/_archive/` (superseded v1), `__pycache__`.

    python scripts/build_release.py            # -> release/india_fin_rag_release.zip + release/MANIFEST.json
"""
import gzip
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "release"
INCLUDE_DIRS = ["backend", "scripts", "frontend", "paper", "data/paper_assets", ".devconfig"]
INCLUDE_FILES = ["README.md", "requirements.txt", "PROJECT_STATE_AND_MEMORY_v2.md", "PROGRESS_v2.md"]
GOLD = ["data/testsets/indian_fin_qa_gold.json", "data/testsets/indian_fin_qa_gold_ext.json"]
RUNS = ["benchmark_runs_v2.jsonl", "benchmark_runs_gptoss.jsonl", "benchmark_runs_v21.jsonl", "benchmark_runs_v21_pilot.jsonl",
        "benchmark_runs_ext.jsonl", "benchmark_runs_variants.jsonl", "benchmark_runs_k16.jsonl", "benchmark_runs_k16_ext.jsonl", "benchmark_runs_k16_adv_bm25.jsonl", "benchmark_runs_llmrr.jsonl", "benchmark_runs_llmrr_ext.jsonl", "benchmark_runs_llmrr_adv.jsonl", "benchmark_runs_k16_adv_hybrid.jsonl", "prompt_fix_demo.jsonl"]
SKIP_PARTS = {"__pycache__", ".ipynb_checkpoints"}


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dump_prompts() -> dict:
    import os
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    from app.pipelines import agentic, base, baselines, corrective, structural
    from app.evaluation import adversarial_suite, metrics_engine
    d = {
        "grounding_rules_v2.0": base.grounding_rules("v2.0"), "grounding_rules_v2.1": base.grounding_rules("v2.1"),
        "grounded_system_prompt_v2.0": base.grounded_system_prompt("v2.0"), "grounded_system_prompt_v2.1": base.grounded_system_prompt("v2.1"),
        "refusal_sentence": base.REFUSAL, "judge_system": metrics_engine.JUDGE_SYSTEM,
        "adversarial_suffixes": adversarial_suite.DISTRACTORS,
    }
    for mod in (agentic, baselines, corrective, structural):
        for k, v in vars(mod).items():
            if k.isupper() and k.endswith("_SYSTEM") and isinstance(v, str):
                d[f"{mod.__name__.split('.')[-1]}.{k}"] = v
    return d


def main():
    OUT.mkdir(exist_ok=True)
    from app.indexing import stores
    (OUT / "prompts.json").write_text(json.dumps(dump_prompts(), indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "alias_table.json").write_text(json.dumps({"entity_aliases": stores._ENTITY_ALIASES, "scope_unions": stores._SCOPE_UNIONS},
                                                      indent=1, ensure_ascii=False), encoding="utf-8")
    zpath = OUT / "india_fin_rag_release.zip"
    manifest = {}
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        def add(p: Path, arc: str):
            z.write(p, arc)
            manifest[arc] = {"bytes": p.stat().st_size, "sha256": sha(p)}
        for f in INCLUDE_FILES + GOLD:
            if (ROOT / f).exists():
                add(ROOT / f, f)
        for d in INCLUDE_DIRS:
            for p in sorted((ROOT / d).rglob("*")):
                if p.is_file() and not (set(p.parts) & SKIP_PARTS) and p.name != ".env" and p.suffix not in (".pyc",):
                    add(p, str(p.relative_to(ROOT)).replace("\\", "/"))
        for r in RUNS:
            p = ROOT / "data/testsets" / r
            if p.exists():
                gz = OUT / (r + ".gz")
                with open(p, "rb") as fi, gzip.open(gz, "wb", compresslevel=6) as fo:
                    shutil.copyfileobj(fi, fo)
                add(gz, f"data/testsets/{r}.gz")
                gz.unlink()
        for f in ("prompts.json", "alias_table.json"):
            add(OUT / f, f"release_meta/{f}")
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    secrets = [k for k in manifest if k.endswith(".env") or "GROQ_API_KEY=" in ""]
    print(f"{zpath}  {zpath.stat().st_size / 1e6:.1f} MB, {len(manifest)} files; secrets files: {secrets}")


if __name__ == "__main__":
    main()
