"""Central configuration. Every knob the spec calls "fixed" lives here so all
11 pipelines provably share it."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CORPUS_DIR = ROOT / "data" / "India_Financial_Corpus"
if not CORPUS_DIR.exists():
    CORPUS_DIR = ROOT / "India_Financial_Corpus"
CACHE_DIR = ROOT / "data" / "cache"
TESTSETS_DIR = ROOT / "data" / "testsets"
RESULTS_PATH = TESTSETS_DIR / "benchmark_results.json"
GOLD_QA_PATH = TESTSETS_DIR / "indian_fin_qa_gold.json"
ASSETS_DIR = ROOT / "data" / "paper_assets"
for d in (CACHE_DIR, TESTSETS_DIR, ASSETS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# --- Fixed experimental controls (Section 3A) ---------------------------
# Small BGE model: on a 4GB-VRAM/CPU-only box the large variant is 5-10x
# slower to embed ~500 PDFs for no measurable retrieval-quality gain here.
# ponytail: CPU-only embedding, swap EMBEDDING_MODEL to bge-large-en-v1.5
# + a CUDA torch install if recall on the real corpus turns out to need it.
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_BATCH_SIZE = int(os.environ.get("EMBEDDING_BATCH_SIZE", "128"))
CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# page.find_tables() is ~100x the cost of plain text extraction and the raw text already
# contains every figure (unstructured) -- default off for the full-corpus build, opt in for
# clean markdown tables on a smaller run.
PARSE_EXTRACT_TABLES = os.environ.get("PARSE_EXTRACT_TABLES", "0") == "1"

CHUNK_SIZE_WORDS = 512          # spec: 512 tokens; word-approximated, no tokenizer dep needed
CHUNK_OVERLAP_RATIO = 0.10

LLM_MODEL = os.environ.get("GROQ_MODEL", "qwen/qwen3.8-27b")
LLM_TEMPERATURE = 0.0
LLM_SEED = 42
LLM_MAX_TOKENS = 1024

TOP_K = 8
RRF_K = 60  # reciprocal-rank-fusion constant

# PoT sandbox
SANDBOX_TIMEOUT_S = 10

# Cost model (USD / 1M tokens) — used only for Cost-per-Correct-Answer.
# ponytail: static table, replace with live pricing lookup if it drifts.
COST_PER_M_INPUT = 3.0
COST_PER_M_OUTPUT = 15.0

N_PROC = max(1, (os.cpu_count() or 4) - 1)

ARCHITECTURE_NAMES = [
    "bm25", "dense", "hybrid_rerank",
    "hyde", "raptor", "graphrag",
    "crag", "self_rag", "adaptive_rag",
    "multi_agent_debate", "program_of_thought",
]
