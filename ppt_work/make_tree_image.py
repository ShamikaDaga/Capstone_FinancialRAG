from PIL import Image, ImageDraw, ImageFont
import re

TREE = r"""Capstone/
│
├── README.md                          project overview and how to run
├── requirements.txt                   Python dependencies
├── PROGRESS.md / PROGRESS_v2.md       progress notes
├── PROJECT_STATE_AND_MEMORY.md (+_v2) project state notes
├── NEW_CHAT_PROMPT.md
├── backend_run.log                    log from the backend run
│
├── backend/                           ── RAG BACKEND (Python, FastAPI) ──
│   ├── run_server.py                  starts the server
│   ├── build_graphrag.py              builds the GraphRAG graph
│   ├── print_models.py
│   ├── requirements.txt
│   └── app/
│       ├── main.py                    FastAPI app
│       ├── api/routes.py              /api/architectures, /api/query, /api/questions
│       ├── core/                      config.py · llm.py · sandbox.py
│       ├── indexing/                  parser.py · chunker.py · stores.py
│       ├── pipelines/                 base.py · baselines.py · structural.py
│       │                              corrective.py · agentic.py · registry.py
│       └── evaluation/                evaluator.py · metrics_engine.py · adversarial_suite.py
│
├── frontend/
│   └── streamlit_app.py               results dashboard (Streamlit)
│
├── webui/                             ── WEB CHAT UI (JavaScript, no build) ──
│   ├── index.html · serve.py · start.bat · README.md
│   ├── assets/favicon.svg
│   ├── css/                           tokens.css · base.css · home.css · chat.css
│   └── js/
│       ├── main.js · config.js
│       ├── api/                       ragApi.js · mockApi.js
│       ├── components/                DotSphere · EmptyStateGraphic · ModelSelector
│       │                              Sidebar · MessageBubble · ChatHistory
│       │                              InputBox · SettingsModal
│       ├── lib/                       dom.js · format.js · markdown.js
│       ├── pages/                     HomePage.js · ChatPage.js
│       └── state/                     store.js · chatController.js
│
├── scripts/                           ── EXPERIMENT / ANALYSIS SCRIPTS (44) ──
│   ├── run_benchmark.py · run_full_v2.ps1 · run_phase.ps1 · run_llmrr_chain.ps1
│   ├── build_indexes.py · build_gold_v2.py · build_gold_ext.py · build_release.py
│   ├── analyze_results.py · analyze_v21.py · audit_*.py · score_audit.py
│   ├── score_validation.py · make_*_figures.py · generate_paper_assets.py
│   └── hybrid_k_sweep.py · llm_rerank_eval.py · measure_latency.py … and more
│
├── India_Financial_Corpus/            ── SOURCE DOCUMENTS (485 files) ──
│   ├── 1_NIFTY50_Annual_Reports/      253 files
│   ├── 2_NIFTY50_BRSR_Reports/        210 files
│   ├── 3_Regulators/                  CCI/ · RBI/ · SEBI/
│   └── 4_Corporate_Reviews/           Top_Indian_Companies · AmbitionBox · Startup_Layoff
│
├── data/                              ── GENERATED DATA (17,764 files) ──
│   ├── cache/
│   │   ├── parsed/                    970 parsed documents
│   │   ├── graphrag_extract/          15,786 GraphRAG extraction cache
│   │   ├── raptor_v2/                 481 RAPTOR trees (one per document)
│   │   └── ctx/                       18 context indexes
│   ├── testsets/                      104 files
│   │   ├── indian_fin_qa_gold.json · indian_fin_qa_gold_ext.json   question sets
│   │   ├── benchmark_runs_*.jsonl     every scored run (main, v21, gptoss, k16, llmrr, ext…)
│   │   ├── benchmark_results_*.json   summaries
│   │   └── _archive/                  first-protocol files
│   └── paper_assets/                  397 files: figures, tables, result summaries
│
├── logs/                              41 run logs (final_*, phase*, raptor_*)
│
├── paper/                             ── RESEARCH PAPER ──
│   ├── Manuscript_RAG_Indian_Financial_Disclosures.docx / .pdf
│   ├── manuscript_source.txt · PREREGISTRATION_v2.1.md
│   ├── AUDIT_NOTES_AND_FIXES.md · CITATION_VERIFICATION.md · DRAFT_*.md …
│   ├── build/                         build_manuscript.js · fig1_shapes.py · references.txt
│   └── long_version/                  52-page version (.docx, .pdf, source)
│
├── report/                            ── CAPSTONE REPORT ──
│   ├── Capstone_Project_Report_2026-27.docx / .pdf            (175 pages)
│   ├── …_shortened.docx / .pdf                                (133 pages)
│   ├── …_v3.docx / .pdf                                       (117 pages)
│   ├── source/                        00_front … 06_appendix  (.txt chapters)
│   └── build/                         build_report.js · diagrams.py · word_finalize.ps1
│       └── assets/                    logos, dashboard and web UI screenshots, paper_pages/
│
├── release/                           release package
│   └── india_fin_rag_release.zip · MANIFEST.json · prompts.json · alias_table.json
│
└── ppt_work/                          ── PRESENTATION (299 files) ──
    ├── Capstone_Presentation_v7.pptx  latest deck  (older: v2–v6 and first version)
    ├── PRESENTATION_PLAN.md           timing and likely questions
    ├── build_deck*.py · make_v*.py    scripts that generate each deck version
    ├── tmplA.pptx · tmplB.pptx        reference decks, used only for the template look
    └── img*/ · uA/ · paper.txt        slide preview images and working files
"""

FONT = "C:/Windows/Fonts/consola.ttf"
BOLD = "C:/Windows/Fonts/consolab.ttf"
SIZE = 20
f = ImageFont.truetype(FONT, SIZE)
fb = ImageFont.truetype(BOLD, SIZE)
cw = f.getlength("M")
lh = int(SIZE * 1.45)
lines = TREE.rstrip("\n").split("\n")
maxc = max(len(l) for l in lines)
pad = 40
W = int(maxc * cw + pad * 2)
H = lh * len(lines) + pad * 2 + 60

BG = (255, 255, 255)
INK = (26, 26, 26)
GREY = (120, 120, 120)
LINE = (170, 170, 170)
RED = (188, 49, 46)
BLUE = (31, 78, 140)
im = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(im)
d.text((pad, pad - 6), "Capstone project: folder structure", font=ImageFont.truetype(BOLD, 28), fill=RED)

y = pad + 46
for line in lines:
    # split into tree prefix, name, comment (comment starts after 2+ spaces)
    m = re.match(r"^([│├└─\s]*)(.*)$", line)
    prefix, rest = m.group(1), m.group(2)
    parts = re.split(r"\s{2,}", rest, maxsplit=1)
    name = parts[0]
    comment = parts[1] if len(parts) > 1 else ""
    # keep original column of the comment
    cpos = len(line) - len(comment) if comment else None
    x = pad
    d.text((x, y), prefix, font=f, fill=LINE)
    x += len(prefix) * cw
    is_dir = name.endswith("/") or name.startswith("Capstone/")
    if name.startswith("Capstone/"):
        d.text((x, y), name, font=fb, fill=RED)
    elif is_dir:
        d.text((x, y), name, font=fb, fill=BLUE)
    else:
        d.text((x, y), name, font=f, fill=INK)
    if comment:
        col = RED if comment.startswith("──") else GREY
        d.text((pad + cpos * cw, y), comment, font=fb if comment.startswith("──") else f, fill=col)
    y += lh

im.save("../folder_structure.png")
print(im.size)
