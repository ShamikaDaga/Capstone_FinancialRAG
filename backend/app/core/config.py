"""Central configuration. Every knob the spec calls "fixed" lives here so all
11 pipelines provably share it."""
import os
from pathlib import Path

# Main project folder. All other paths are built from this.
ROOT = Path(__file__).resolve().parents[3]

# Load <repo>/.env (KEY=VALUE lines) into the environment without overriding variables that are
# already set. Keeps GROQ_API_KEY out of source files and launcher scripts.
_env_file = ROOT / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            if _v.strip() and _k.strip() not in os.environ:
                os.environ[_k.strip()] = _v.strip().strip('"').strip("'")

# Folder that has all the source documents (annual reports, BRSR, regulators, reviews).
CORPUS_DIR = ROOT / "data" / "India_Financial_Corpus"
if not CORPUS_DIR.exists():
    CORPUS_DIR = ROOT / "India_Financial_Corpus"
# Folder where parsed text, embeddings and indexes are saved so we do not rebuild them.
CACHE_DIR = ROOT / "data" / "cache"
TESTSETS_DIR = ROOT / "data" / "testsets"
# v2 protocol: append-only JSONL is the source of truth (one record per run, O(1) checkpoint);
# RESULTS_PATH is a consolidated arch->question->record export for the dashboard/asset scripts.
RESULTS_PATH = Path(os.environ.get("RESULTS_FILE", TESTSETS_DIR / "benchmark_results.json"))
RESULTS_JSONL = Path(os.environ.get("RESULTS_JSONL", TESTSETS_DIR / "benchmark_runs_v2.jsonl"))
GOLD_QA_PATH = Path(os.environ.get("GOLD_FILE", TESTSETS_DIR / "indian_fin_qa_gold.json"))
ASSETS_DIR = ROOT / "data" / "paper_assets"
for d in (CACHE_DIR, TESTSETS_DIR, ASSETS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# --- Fixed experimental controls (Section 3A) ---------------------------
# Small BGE model: on a 4GB-VRAM/CPU-only box the large variant is 5-10x
# slower to embed ~500 PDFs for no measurable retrieval-quality gain here.
# ponytail: CPU-only embedding, swap EMBEDDING_MODEL to bge-large-en-v1.5
# + a CUDA torch install if recall on the real corpus turns out to need it.
# Small embedding model used for dense search. It runs fine on a CPU.
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_BATCH_SIZE = int(os.environ.get("EMBEDDING_BATCH_SIZE", "128"))
# hybrid_rerank's reranker. ms-marco-MiniLM-L-6-v2 (the original choice) scored 0.584 passage-level
# evidence recall on the gold set and collapsed on table rows (0.39 on review datasets);
# bge-reranker-base scores 0.801 (dev 0.862 / held-out test 0.769) -- see scripts/retrieval_variants.py.
# Model used by the hybrid system to re-score passages. It gave much better
# evidence recall than the smaller model we tried first.
CROSS_ENCODER_MODEL = os.environ.get("CROSS_ENCODER_MODEL", "BAAI/bge-reranker-base")

# Measured mean cost per run (generation + judge, USD, Groq list prices) used for pre-flight estimates.
# Average cost of one run for each system. Used to estimate the cost before a big run.
EST_COST_PER_RUN_USD = {
    "bm25": 0.0065, "dense": 0.0078, "hybrid_rerank": 0.0068, "hyde": 0.0080, "raptor": 0.0078,
    "graphrag": 0.0078, "crag": 0.0101, "self_rag": 0.0133, "adaptive_rag": 0.0053,
    "multi_agent_debate": 0.0207, "program_of_thought": 0.0076, "closed_book": 0.0007,
    "adaptive_rag_noskip": 0.0076,
    "graphrag_scoped": 0.0075, "raptor_leafpref": 0.0065,
    "hybrid_llmrerank": 0.0150, "bm25_k16": 0.0105, "hybrid_rerank_k16": 0.0110,   # ~2x the context tokens of the TOP_K=8 systems   # variants (task C): estimated from graphrag / raptor
}

# page.find_tables() is ~100x the cost of plain text extraction and the raw text already
# contains every figure (unstructured) -- default off for the full-corpus build, opt in for
# clean markdown tables on a smaller run.
PARSE_EXTRACT_TABLES = os.environ.get("PARSE_EXTRACT_TABLES", "0") == "1"

# Passages are 512 words long and each one overlaps the previous one by 10%.
CHUNK_SIZE_WORDS = 512          # spec: 512 tokens; word-approximated, no tokenizer dep needed
CHUNK_OVERLAP_RATIO = 0.10

# The model that writes the answers. Temperature 0 and a fixed seed keep the answers repeatable.
LLM_MODEL = os.environ.get("GROQ_MODEL", "qwen/qwen3.8-27b")
LLM_TEMPERATURE = 0.0
LLM_SEED = 42
LLM_MAX_TOKENS = 1024

# Number of passages every system gives to the model. Same for all systems.
TOP_K = 8
# Constant used in reciprocal rank fusion. 60 is the usual value.
RRF_K = 60  # reciprocal-rank-fusion constant

# PoT sandbox
# Time limit in seconds for the code that Program of Thought writes.
SANDBOX_TIMEOUT_S = 10

# Independent judge: a different model family from the generator, so the benchmark is not
# graded by the model it is grading (self-preference bias). Override via env JUDGE_MODEL.
# The model that marks the answers. It is from a different family than the answer model.
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "openai/gpt-oss-120b")
# Index-time summarizer for RAPTOR trees. Groq rate limits are per model (250K tokens/min each), so
# building ~20k summaries on a third model keeps the generator/judge buckets free; the tree is a
# fixed index artifact shared by every query, not part of any per-query comparison.
# Model used to write the RAPTOR summaries while building the trees.
RAPTOR_MODEL = os.environ.get("RAPTOR_MODEL", "openai/gpt-oss-20b")

# Real Groq list prices (USD / 1M tokens: input, output), from console.groq.com/docs/models.
# Used for actual spend tracking / the hard spend cap AND for Cost-per-Correct-Answer.
# Price per million tokens for each model, input and output. Used for the cost numbers.
MODEL_PRICES = {
    "qwen/qwen3.8-27b": (0.80, 4.00),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
}
COST_PER_M_INPUT, COST_PER_M_OUTPUT = MODEL_PRICES.get(LLM_MODEL, (0.80, 4.00))

# Hard ceiling on cumulative spend (USD) within one process; the run aborts and checkpoints
# when it would be exceeded. 0 disables. Set per-launch via env MAX_SPEND_USD.
# Spending limit in dollars. If it is reached, the run stops and saves its progress.
MAX_SPEND_USD = float(os.environ.get("MAX_SPEND_USD", "0"))

N_PROC = max(1, (os.cpu_count() or 4) - 1)

# The 11 architectures and the 2 controls that the benchmark runs by default.
ARCHITECTURE_NAMES = [
    "bm25", "dense", "hybrid_rerank",
    "hyde", "raptor", "graphrag",
    "crag", "self_rag", "adaptive_rag",
    "multi_agent_debate", "program_of_thought",
    # controls added in v2 (not among the 11 studied architectures):
    "closed_book", "adaptive_rag_noskip",
]

# Concurrency for the benchmark harness (architectures stay sequential; questions within
# one architecture run in parallel). Groq developer plan: 250K TPM / 1K RPM per model.
# How many questions run at the same time during the benchmark.
BENCH_WORKERS = int(os.environ.get("BENCH_WORKERS", "6"))
