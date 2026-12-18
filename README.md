# Does the Architecture Matter? RAG vs Agentic QA on Indian Financial Reports

This is our B.Tech (Integrated) Data Science capstone project (2026-27) at MPSTME, NMIMS Mumbai.

We wanted to check one simple thing: if you keep everything else the same, does the design of a question answering system actually change how well it answers questions on Indian financial reports?

So we built 11 different RAG and agentic designs and tested all of them on the same documents, the same search setup, the same language model and the same prompt. Only the design changed.

## What we used

- **Documents:** 481 public documents from 2021-22 to 2025-26. These are annual reports and BRSR reports of NIFTY-50 companies, reports from RBI, SEBI and CCI, and a few review datasets.
- **Parsing:** PDFs are read page by page with PyMuPDF. Excel and CSV files are read with pandas.
- **Chunking:** 512-word passages with 10% overlap, which gives 141,606 passages.
- **Search:** BM25 keyword search and a vector index (bge-small-en-v1.5 embeddings). The best design mixes both with Reciprocal Rank Fusion and then re-ranks with bge-reranker-base.
- **LLM:** qwen3.8-27b through the Groq API, temperature 0, one shared prompt for every design.
- **Grading:** a separate LLM judge (gpt-oss-120b), key-fact matching and a human check.

## The 11 designs

- Simple search: BM25, Dense, Hybrid + re-rank
- Structured: HyDE, RAPTOR, GraphRAG
- Self-checking: CRAG, Self-RAG, Adaptive-RAG
- Agentic: Multi-Agent Debate, Program-of-Thought

Plus two controls: a closed-book model (no documents) and Adaptive-RAG without skipping.

## Main results

- Hybrid search with a re-ranker got the most answers right: 74.7% on our 83 core questions, with just one LLM call.
- Designs that make many LLM calls (up to 18 per question) did not do better. They often refused questions that could be answered.
- Accuracy depends on whether the right passage was found (r = 0.98), not just the right document (r = 0.67).
- Adding one extra LLM re-ranking step pushed accuracy up to 85.5%.
- The results held with a second model and on 58 new questions.

In total we scored more than 12,000 answers.

## Folder structure

```
backend/      FastAPI backend, all 11 pipelines, indexing and evaluation code
frontend/     Streamlit dashboard
webui/        FinRAG-IN, our web chat app
scripts/      benchmark runs, analysis, figures, audit scripts
data/
  testsets/      question sets (gold answers) and all raw benchmark results
  paper_assets/  tables, figures and summaries used in the report
report/       final capstone report (PDF and Word)
ppt_work/     presentation slides
poster/       REL Symposium 2026 poster
release/      alias table and prompts used in the runs
docs/         detailed technical notes and the list of corpus files
```

## How to run it

We used Python 3.13 (Anaconda) on Windows 11. No GPU is needed.

**1. Clone the repo**

```
git clone https://github.com/ShamikaDaga/Capstone_FinancialRAG.git
cd Capstone_FinancialRAG
```

Note: one of the result files (`data/testsets/benchmark_runs_v2.jsonl`) is stored with Git LFS because it is bigger than 100 MB. If it shows up as a small text pointer file, run:

```
git lfs install
git lfs pull
```

**2. Install the packages**

```
pip install -r requirements.txt
```

**3. Add your Groq API key**

Copy `.env.example` to `.env` and paste your key after `GROQ_API_KEY=`.

**4. Add the documents**

The raw PDFs are about 5 GB, so they are not in this repo. All of them are public and can be downloaded from the company websites, NSE/BSE, and the RBI, SEBI and CCI websites. Put them in a folder called `India_Financial_Corpus/` in the same structure as shown in `docs/corpus_file_list.tsv`.

**5. Start the backend**

```
python backend/run_server.py
```

The first time, it reads all the documents and builds the chunks, BM25 index and embeddings in `data/cache/`. This takes a while, but it only happens once.

RAPTOR and GraphRAG need their own indexes, which use the API and cost money:

```
python scripts/build_indexes.py --raptor --max-spend 150
python scripts/build_indexes.py --graphrag --max-spend 150
```

**6. Open the web app or the dashboard**

```
python webui/serve.py 5173
```

Then open http://127.0.0.1:5173 in your browser. You can also add `?mock=1` to the link to try it without the backend.

For the dashboard:

```
streamlit run frontend/streamlit_app.py
```

**7. Re-create the results (no API needed)**

```
python scripts/analyze_results.py
```

This reads the saved runs and writes the tables and figures to `data/paper_assets/`.

If you want to run the benchmark again, note that it costs money, so the script always needs a spending limit:

```
python scripts/run_benchmark.py --adversarial --max-spend 60
```

More detailed notes on the evaluation and all the commands are in `docs/TECHNICAL_DETAILS.md`.

## Team

- Ojas Sharma (70382100032)
- Shamika Daga (70382100022)
- Tanusha Daga (70382100026)

Mentor: Dr. Siba Panda
