// Builds the capstone project report (MPSTME format, 2026-27):
//   report/source/*.txt + data/paper_assets/manuscript_tables.json + report/build/report_tables.json + figures + release/prompts.json
//   -> report/build/_stage.docx; then report/build/diagrams.py inserts the editable diagrams and Word updates the TOC fields.
// Run:  NODE_PATH=<folder with node_modules> node report/build/build_report.js
const fs = require("fs");
const path = require("path");
const d = require("docx");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, BorderStyle, AlignmentType,
  TabStopType, Header, Footer, PageNumber, VerticalAlign, PageOrientation, NumberFormat, TableOfContents, StyleLevel,
  ShadingType, HeightRule, LeaderType,
  Math: OMath, MathRun, MathFraction, MathSum, MathSubScript, MathSuperScript, MathSubSuperScript,
} = d;

const ROOT = path.resolve(__dirname, "..", "..");
const SRCDIR = path.join(ROOT, "report", "source");
const OUT = path.join(__dirname, "_stage.docx");
const TABLES = JSON.parse(fs.readFileSync(path.join(ROOT, "data/paper_assets/manuscript_tables.json"), "utf8"));
const RTABLES = JSON.parse(fs.readFileSync(path.join(__dirname, "report_tables.json"), "utf8"));
const PROMPTS = JSON.parse(fs.readFileSync(path.join(ROOT, "release/prompts.json"), "utf8"));
const LOGO = fs.readFileSync(path.join(__dirname, "assets", "nmims_logo.png"));

// ------------------------------------------------------------------ page geometry (twips) -------------------------------
const FONT = "Times New Roman", MONO = "Consolas";
const PW = 11906, PH = 16838;                         // A4
const ML = 2160, MR = 1440, MT = 1440, MB = 1440;     // left 1.5", others 1"
const TW_P = PW - ML - MR;                            // 8306
const TW_L = PH - ML - MR;                            // 13238 (landscape)
const LINE = 360;                                     // 1.5 line spacing
const BODY = 24, CAP = 20, NOTE = 20;                 // 12 pt text, 10 pt captions and notes
// Layout switches. The guideline note "Each table should be included on separate page" (guidelines p. 31) sits under the
// List of Figures / List of Tables / Abbreviations templates, so those three lists start on their own pages. Data tables sit in
// the text (caption above, never split across pages). TABLE_OWN_PAGE=1 puts every data table on a page of its own instead.
const TABLE_OWN_PAGE = process.env.TABLE_OWN_PAGE === "1";
const TABLE_SIZE = 20, WIDE_TABLE_SIZE = 18;          // 10 pt table text; 9 pt for former landscape tables (all pages portrait)
const FIG_MAX_H_CM = 8, FIG_SCALE = 0.72;             // figures share pages with text

// ------------------------------------------------------------------ front matter -----------------------------------------
const FRONT = fs.readFileSync(path.join(SRCDIR, "00_front.txt"), "utf8");
const meta = {};
for (const m of FRONT.matchAll(/^@(\w+) (.+)$/gm)) meta[m[1]] = m[2].trim();
const block = (name) => { const m = FRONT.match(new RegExp(`@${name}\\r?\\n([\\s\\S]*?)\\r?\\n@END`)); return m ? m[1].trim() : ""; };
const student = (k) => { const [name, roll, sap, email] = meta[k].split("|"); return { name, roll, sap, email }; };
const STUDENTS = ["STUDENT1", "STUDENT2", "STUDENT3"].map(student);
const TITLE = meta.TITLE, YEAR = meta.YEAR;

// ------------------------------------------------------------------ chapter sources and numbering --------------------------
const SRC = fs.readdirSync(SRCDIR).filter(f => /^0[1-9].*\.txt$/.test(f)).sort()
  .map(f => fs.readFileSync(path.join(SRCDIR, f), "utf8").replace(/\\u2020/g, "†")).join("\n");
const LINES = SRC.split(/\r?\n/);

const LABELS = {};                       // "tab:key" -> "Table 4.2", "fig:x" -> "Fig. 4.1", "eq:x" -> "(3.1)"
const CITE_ORDER = [];
(function firstPass() {
  let ch = null; const cnt = {};
  const next = (kind) => { const k = `${kind}${ch}`; cnt[k] = (cnt[k] || 0) + 1; return `${ch}.${cnt[k]}`; };
  for (const line of LINES) {
    let m;
    if ((m = line.match(/^# (?:Chapter (\d+)|Appendix ([A-Z]))\|/))) { ch = m[1] || m[2]; continue; }
    if ((m = line.match(/^\[\[TABLE:(\w+)\|/))) LABELS[`tab:${m[1]}`] = `Table ${next("t")}`;
    else if ((m = line.match(/^\[\[FIG:[^|]+\|[^|]+\|[^|]*\|[^|]*\|(\w+)\]\]$/))) LABELS[`fig:${m[1]}`] = `Fig. ${next("f")}`;
    else if ((m = line.match(/^\[\[DIAG:(\w+)\|/))) LABELS[`fig:${m[1]}`] = `Fig. ${next("f")}`;
    else if ((m = line.match(/^\[\[EQ:(\w+)\]\]$/))) LABELS[`eq:${m[1]}`] = `(${next("e")})`;
    for (const c of line.matchAll(/\[(@[^\]]+)\]/g))
      for (const key of c[1].split(/;\s*/).map(s => s.replace(/^@/, "").trim())) if (!CITE_ORDER.includes(key)) CITE_ORDER.push(key);
  }
})();

const REFDB = Object.fromEntries(fs.readFileSync(path.join(__dirname, "references_ieee.txt"), "utf8").split(/\r?\n/)
  .filter(x => x.trim()).map(x => { const i = x.indexOf("|"); return [x.slice(0, i).trim(), x.slice(i + 1).trim()]; }));
for (const k of CITE_ORDER) if (!REFDB[k]) throw new Error("citation without reference: " + k);
const unused = Object.keys(REFDB).filter(k => !CITE_ORDER.includes(k));
if (unused.length) console.log("references not cited (left out):", unused.join(", "));
const REFNO = Object.fromEntries(CITE_ORDER.map((k, i) => [k, i + 1]));

function citeGroup(keys) {
  const ns = keys.map(k => REFNO[k]).sort((a, b) => a - b);
  const parts = []; let i = 0;
  while (i < ns.length) {
    let j = i; while (j + 1 < ns.length && ns[j + 1] === ns[j] + 1) j++;
    if (j - i >= 2) { parts.push(`[${ns[i]}]–[${ns[j]}]`); i = j + 1; }
    else { parts.push(`[${ns[i]}]`); i++; }
  }
  return parts.join(", ");
}
function resolve(text) {
  return text
    .replace(/\[(@[^\]]+)\]/g, (_, g) => citeGroup(g.split(/;\s*/).map(s => s.replace(/^@/, "").trim())))
    .replace(/@(tab|fig|eq):(\w+)/g, (all, k, n) => { const v = LABELS[`${k}:${n}`]; if (!v) throw new Error("unknown label " + all); return v; });
}

// ------------------------------------------------------------------ text runs ---------------------------------------------
const PLACEHOLDER = /(\[(?![\d.,\s–−\-]+\])[^\]\[]+\])/;
function runs(text, base = {}, { placeholders = false } = {}) {
  text = resolve(text);
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*(?=\S)[^*]+?\*|_\{[^}]+\}|\^\{[^}]+\})/g;
  const push = (t, extra) => {
    if (!t) return;
    if (!placeholders) { out.push(new TextRun({ text: t, ...base, ...extra })); return; }
    for (const piece of t.split(PLACEHOLDER))
      if (piece) out.push(new TextRun({ text: piece, ...base, ...extra, ...(PLACEHOLDER.test(piece) && /^\[/.test(piece) ? { highlight: "yellow" } : {}) }));
  };
  let last = 0, m;
  while ((m = re.exec(text))) {
    push(text.slice(last, m.index), {});
    const t = m[0];
    if (t.startsWith("**")) push(t.slice(2, -2), { bold: true });
    else if (t.startsWith("_{")) push(t.slice(2, -1), { subScript: true });
    else if (t.startsWith("^{")) push(t.slice(2, -1), { superScript: true });
    else push(t.slice(1, -1), { italics: true });
    last = m.index + t.length;
  }
  push(text.slice(last), {});
  return out;
}

// page-break bookkeeping: tables must sit on their own page
let breakNext = false;
const takeBreak = () => { const b = breakNext; breakNext = false; return b; };

const P = (text, o = {}) => new Paragraph({
  alignment: o.align ?? AlignmentType.JUSTIFIED, style: o.style,
  spacing: { line: o.line ?? LINE, after: o.after ?? 60, before: o.before ?? 0 },
  indent: o.indent, keepNext: o.keepNext, keepLines: o.keepLines, pageBreakBefore: o.pageBreakBefore ?? takeBreak(),
  tabStops: o.tabStops, border: o.border, shading: o.shading,
  children: runs(text, { font: o.font ?? FONT, size: o.size ?? BODY, ...(o.run || {}) }, { placeholders: o.placeholders }),
});

// ------------------------------------------------------------------ tables ------------------------------------------------
const LINEB = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const ALLB = { top: LINEB, bottom: LINEB, left: LINEB, right: LINEB };

function scale(ws, tw) {
  const sum = ws.reduce((a, b) => a + b, 0);
  const out = ws.map(x => Math.floor(x * tw / sum));
  out[0] += tw - out.reduce((a, b) => a + b, 0);
  return out;
}
function autoWidths(columns, rows, tw) {
  return scale(columns.map((c, i) => {
    const longest = Math.max(...rows.map(r => String(r[i] ?? "").length), 4);
    const head = Math.max(...c.split(/\s+/).map(x => x.length));
    return Math.min(Math.max(longest, head, 5), i === 0 ? 34 : 28);
  }), tw);
}
const isNum = (s) => /^[\s\-–+−]*[\d.,]+/.test(String(s)) || /^(n\.r\.|n\.m\.|–|-)$/.test(String(s).trim());

// Plain black-and-white tables: single black grid lines, bold header text, no shading anywhere.
function cell(text, width, { header = false, align = AlignmentType.LEFT, size = 20, font = FONT, bold = false,
  placeholders = false, valign = VerticalAlign.CENTER, keepNext = false } = {}) {
  const lines = String(text).split("\n");
  return new TableCell({
    width: { size: width, type: WidthType.DXA }, margins: { top: 12, bottom: 12, left: 60, right: 60 },
    verticalAlign: valign, borders: ALLB,
    children: lines.map(l => new Paragraph({ alignment: align, keepNext, spacing: { line: 240, after: 0 },
      children: runs(l, { font, size, bold: header || bold }, { placeholders }) })),
  });
}

function buildTable(columns, rows, { widths, tw, size = 20, monoCol = -1, monoSize = 15, boldLastRow = false, placeholders = false } = {}) {
  const ws = widths ? scale(widths, tw) : autoWidths(columns, rows, tw);
  const together = rows.length <= 32;                // keep a table on one page; very long lists may continue
  const head = new TableRow({ tableHeader: true, cantSplit: true, children: columns.map((c, i) => cell(c, ws[i], { header: true, size,
    align: AlignmentType.CENTER, keepNext: together })) });
  const body = rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((v, i) => cell(v, ws[i], {
    size: i === monoCol ? monoSize : size, font: i === monoCol ? MONO : FONT, placeholders,
    bold: boldLastRow && ri === rows.length - 1, keepNext: together && ri < rows.length - 1,
    align: i === 0 || i === monoCol ? AlignmentType.LEFT : (isNum(v) ? AlignmentType.CENTER : AlignmentType.LEFT),
  })) }));
  return new Table({ width: { size: tw, type: WidthType.DXA }, columnWidths: ws, rows: [head, ...body] });
}

// ------------------------------------------------------------------ static tables ---------------------------------------
const calls = Object.fromEntries(TABLES.efficiency.rows.map(r => [r[0], r[1]]));
const sysRow = (n, g, ret, add) => [n, g, ret, add, calls[n] ?? ""];
const SRCLINES = (rel) => fs.readFileSync(path.join(ROOT, rel), "utf8").split(/\r?\n/).length.toLocaleString("en-US");
const FILELINES = (rel) => { try { return fs.readFileSync(path.join(ROOT, rel), "utf8").split(/\n/).filter(x => x.trim()).length.toLocaleString("en-US"); } catch { return "–"; } };

const STATIC = {
  concept: {
    columns: ["Study", "Documents", "What is compared", "Shared controls", "Robustness probes", "Cost or latency", "Human check of automatic scores"],
    widths: [1500, 1350, 1500, 1350, 1250, 1050, 1300],
    rows: [
      ["Chen et al. (2021), FinQA [@chen2021]", "Earnings reports", "Numerical-reasoning QA models", "Common dataset", "–", "–", "–"],
      ["Zhu et al. (2021), TAT-QA [@zhu2021]", "Financial reports, tables and text", "Hybrid table–text QA models", "Common dataset", "–", "–", "–"],
      ["Islam et al. (2023), FinanceBench [@islam2023]", "Public company filings", "16 model and retrieval configurations", "Same questions", "–", "–", "Manual review of 2,400 answers"],
      ["Reddy et al. (2024), DocFinQA [@reddy2024]", "Full-length filings", "Models on long financial context", "Same questions", "–", "–", "–"],
      ["Xie et al. (2024), FinBen [@xie2024]", "42 financial datasets", "21 LLMs", "Common protocol", "–", "–", "–"],
      ["Chen et al. (2024b), RGB [@chen2024b]", "General news (EN/ZH)", "LLMs within one RAG setting", "Fixed retrieved documents", "Noise, negative rejection, counterfactuals", "–", "–"],
      ["Saad-Falcon et al. (2023), ARES [@saadfalcon2023]", "General-domain RAG tasks", "RAG system configurations", "–", "–", "–", "Small human set calibrates judges"],
      ["Friel et al. (2024), RAGBench [@friel2024]", "Five industry domains", "RAG evaluators", "–", "–", "–", "Evaluator comparison"],
      ["Setty et al. (2024) [@setty2024]", "Financial filings", "Retrieval improvements", "One base pipeline", "–", "–", "–"],
      ["Dadopoulos et al. (2025) [@dadopoulos2025]", "Financial filings", "Metadata-driven RAG stages", "One base pipeline", "–", "Cost-effective re-ranker", "–"],
      ["Kapoor et al. (2025) [@kapoor2025]", "Agent benchmarks", "Agents and simple baselines", "–", "–", "Joint cost–accuracy", "–"],
      ["This project", "Indian annual, BRSR and regulator reports; review datasets", "11 architectures, 2 controls, 5 labelled variants", "Corpus, chunks, embedder, generator, prompt, K, scoping", "4 answer-preserving types (356 variants)", "Calls, tokens, list-price cost, latency", "150-run audit; 60-run blind validation"],
    ],
  },
  controls: {
    columns: ["Component", "Shared setting"], widths: [2400, 9000],
    rows: [
      ["Parsing and chunking", "PyMuPDF (PDF) and pandas (CSV, Excel); tables as flattened text; 512-word passages, 10% overlap; 141,606 passages"],
      ["Dense retrieval", "BAAI/bge-small-en-v1.5 (384 dimensions), exact cosine similarity over all passages, CPU"],
      ["Lexical retrieval", "Okapi BM25 (k₁ = 1.5, b = 0.75) over lower-cased alphanumeric tokens"],
      ["Scoping", "Hand-built aliases for 50 companies, RBI, SEBI, CCI and 3 datasets; one entity restricts candidates, several share an interleaved quota; named fiscal year ranked first"],
      ["Passages to the generator", "8 for every original system"],
      ["Generator", "qwen/qwen3.8-27b via Groq (preview), temperature 0, seed 42, at most 1,024 output tokens; US$0.80 / 4.00 per million input / output tokens"],
      ["Prompt", "One grounding and abstention prompt (v2.0, Appendix B.4) for every system that generates from context"],
      ["Judge", "openai/gpt-oss-120b (different family), full retrieved context, JSON verdict, low reasoning effort; US$0.15 / 0.60 per million tokens"],
      ["Other models", "RAPTOR summaries: openai/gpt-oss-20b (index time only). Second-generator run: gpt-oss-120b generator, Qwen judge"],
    ],
  },
  systems: {
    columns: ["System", "Group", "First-stage retrieval", "What the architecture adds", "Calls"],
    widths: [2050, 1300, 2600, 3088, 600],
    rows: [
      sysRow("BM25", "Baseline", "BM25, top 8", "Single pass"),
      sysRow("Dense", "Baseline", "Dense, top 8", "Single pass"),
      sysRow("Hybrid + rerank", "Baseline", "BM25 top 32 + dense top 32, fused by RRF", "Cross-encoder (bge-reranker-base) keeps the top 8"),
      sysRow("HyDE", "Structural", "Dense, with the embedding of an LLM-written hypothetical excerpt", "Query expansion by generation"),
      sysRow("RAPTOR", "Structural", "Collapsed tree of leaves and summaries per document", "Recursive cluster summaries (up to 3 levels)"),
      sysRow("GraphRAG†", "Structural", "Entity match in an LLM-built graph; 3 passages per evidence document", "Up to 2 community summaries; dense fill-up"),
      sysRow("CRAG", "Corrective", "Dense, top 8", "LLM relevance score per passage; rewrite and re-search if mean < 0.5; weak passages dropped"),
      sysRow("Self-RAG", "Corrective", "Dense, top 16", "Prompted relevance filter (≤ 8 kept); support and usefulness critiques; unsupported answer → refusal"),
      sysRow("Adaptive-RAG", "Adaptive", "Dense", "Prompted router: direct, single-hop, or multi-hop with 2–4 sub-questions"),
      sysRow("Multi-agent debate", "Agentic", "Dense, top 8", "Drafter, auditor and presiding judge"),
      sysRow("Program-of-Thought", "Agentic", "Dense, top 8", "Figures extracted as JSON; pandas code run in a sandbox"),
      sysRow("Closed-book (C)", "Control", "None", "Generator's own knowledge"),
      sysRow("Adaptive-RAG, no skip (C)", "Control", "Dense", "Direct route disabled"),
      sysRow("GraphRAG-scoped† (V)", "Variant", "As GraphRAG", "Respects a named dataset or regulator scope"),
      sysRow("RAPTOR leaf-pref (V)", "Variant", "As RAPTOR", "Leaves only inside spreadsheet sources"),
      sysRow("BM25, 16 passages (V)", "Variant", "BM25, top 16", "More context"),
      sysRow("Hybrid + rerank, 16 passages (V)", "Variant", "As the hybrid", "Cross-encoder keeps the top 16"),
      sysRow("Hybrid + LLM rerank (V)", "Variant", "BM25 top 64 + dense top 64, RRF pool of 64, cross-encoder order", "One gpt-oss-120b re-ranking call; top 8 to the generator"),
    ],
  },
  hardware: {
    columns: ["Component", "Specification"], widths: [2600, 5700],
    rows: [
      ["Processor", "Intel Core Ultra 5 225H, 14 cores"],
      ["Memory", "15.5 GB RAM (about 6 GB usable by the experiments)"],
      ["Storage", "512 GB solid-state drive; cached indexes and artefacts about 3.0 GB"],
      ["Graphics processor", "None used (all local computation on the CPU)"],
      ["Operating system", "Microsoft Windows 11 Home Single Language (64-bit)"],
      ["Python environment", "Anaconda Python 3.13.9 (64-bit)"],
      ["Model inference", "Groq API (cloud), Developer tier: 250,000 tokens per minute per model"],
      ["Network", "Broadband internet connection for API calls"],
    ],
  },
  software: {
    columns: ["Library", "Version", "Role in the project"], widths: [2500, 1100, 4700],
    rows: [
      ["PyMuPDF", "1.28.2", "Text extraction from PDF annual, BRSR and regulator reports"],
      ["pandas, openpyxl, xlrd", "2.3.3, 3.1.5, 2.0.2", "Reading CSV and Excel datasets; tabular analysis"],
      ["sentence-transformers", "6.1.0", "bge-small-en-v1.5 embeddings and bge-reranker-base cross-encoder"],
      ["PyTorch (CPU build)", "2.13.0", "Inference back end for the embedding and re-ranking models"],
      ["NumPy", "2.3.5", "Exact dense search over the memory-mapped embedding matrix; statistics"],
      ["SciPy", "1.16.3", "Sparse BM25 term-weight matrix"],
      ["scikit-learn", "1.7.2", "PCA and Gaussian mixture clustering for RAPTOR trees"],
      ["networkx", "3.5", "GraphRAG entity graph and community detection"],
      ["groq", "1.7.0", "Client for the Groq API (generator, judge, summariser, re-ranker)"],
      ["tenacity", "9.1.2", "Retry with back-off for transient API errors"],
      ["matplotlib, seaborn", "3.10.6, 0.13.2", "Figures"],
      ["FastAPI, uvicorn, pydantic", "0.141.1, 0.52.4, 2.12.4", "REST API service"],
      ["Streamlit, plotly, requests", "1.51.0, 6.3.0, 2.34.2", "Results dashboard"],
      ["HTML, CSS, JavaScript (ES modules)", "–", "Web chat interface (no build step, no extra library; served by Python's http.server)"],
    ],
  },
  standards: {
    columns: ["Standard", "Title", "How it was used in this project"], widths: [1900, 2600, 3800],
    rows: [
      ["IEEE Std 1016-2009 [@ieee1016]", "Software Design Descriptions", "Structure of the design description: context and composition (block diagram), interface (pipeline base class, REST API), algorithm (Algorithms 3.1–3.2, Appendix A)"],
      ["IEEE Std 1012-2016 [@ieee1012]", "System, Software and Hardware Verification and Validation", "Separation of verification (gold evidence checks, dry runs, noise-floor controls) from validation (human audit, blind sample, held-out set)"],
      ["ISO/IEC/IEEE 29119-1:2022 [@iso29119]", "Software Testing: General Concepts", "Gold answers as test oracle; questions and variants as test cases; development/test split; independent held-out test set"],
      ["ISO/IEC 25010:2023 [@iso25010]", "Product Quality Model", "Mapping of metrics to quality characteristics: correctness, appropriateness, time behaviour, resource utilisation, fault tolerance"],
      ["IEEE Std 754-2019 [@ieee754]", "Floating-Point Arithmetic", "Double-precision computation of all statistics; numeric answers compared with a relative tolerance, not exact equality"],
    ],
  },
  runs: {
    columns: ["Experiment", "Systems", "Questions per system", "Scored runs"], widths: [3000, 2000, 2400, 900],
    rows: [
      ["Main run (prompt v2.0)", "13 original", "103 clean + 356 adversarial", "5,967"],
      ["Second generator (gpt-oss-120b; Qwen judge)", "13 original", "103 clean", "1,339"],
      ["Prompt v2.1", "13 original; 5 chosen in advance", "89 irrelevant variants; 103 clean", "1,672"],
      ["Held-out extension", "13 original + 2 structural variants", "58", "870"],
      ["Labelled variants", "5", "103 clean, 356 adversarial and/or 58 extension", "2,469"],
      ["Total", "", "", "12,317"],
    ],
  },
  models: {
    columns: ["Model", "Source", "Role", "Settings", "Price (US$ per M tokens)"], widths: [2700, 1900, 3200, 3300, 1500],
    rows: [
      ["qwen/qwen3.8-27b", "Groq API (preview model)", "Generator of the main run; judge of the second-generator run", "Temperature 0, seed 42, at most 1,024 output tokens", "0.80 / 4.00"],
      ["openai/gpt-oss-120b", "Groq API (open-weight)", "Independent judge; generator of the second run; LLM re-ranker of the variant", "Low reasoning effort; JSON output; extra output headroom", "0.15 / 0.60"],
      ["openai/gpt-oss-20b", "Groq API (open-weight)", "RAPTOR cluster summariser (index time only)", "4–6 sentence summaries preserving figures", "index time only"],
      ["BAAI/bge-small-en-v1.5", "Hugging Face; local CPU", "Dense embedding of passages and questions", "384 dimensions, normalised; exact cosine search", "free (local)"],
      ["BAAI/bge-reranker-base", "Hugging Face; local CPU", "Cross-encoder re-ranker (adopted)", "Pool of 32 (variant: 64) → top 8 or 16", "free (local)"],
      ["cross-encoder/ms-marco-MiniLM-L-6-v2", "Hugging Face; local CPU", "Cross-encoder evaluated on development questions, not adopted", "Evidence recall 0.655 (dev) vs 0.862 for bge-reranker-base", "free (local)"],
    ],
  },
  comp_hw: {
    columns: ["S No", "Component", "Description", "Quantity"], widths: [700, 2300, 4500, 800],
    rows: [
      ["1", "Laptop workstation", "Intel Core Ultra 5 225H (14 cores), 15.5 GB RAM, Windows 11", "1"],
      ["2", "Solid-state drive", "512 GB; holds the corpus, the cached indexes (about 3.0 GB) and the run records", "1"],
      ["3", "Internet connection", "Broadband connection for the Groq API and model downloads", "1"],
      ["4", "Groq API account", "Developer tier, 250,000 tokens per minute per model", "1"],
      ["5", "Pre-trained models (local)", "bge-small-en-v1.5 embedder and bge-reranker-base cross-encoder", "2"],
      ["6", "Hosted models (cloud)", "qwen3.8-27b, gpt-oss-120b, gpt-oss-20b", "3"],
    ],
  },
  comp_sw: {
    columns: ["S No", "Package", "Version", "Purpose"], widths: [700, 2200, 1100, 4300],
    rows: [["groq", "1.7.0", "Groq API client"], ["tenacity", "9.1.2", "Retries with back-off"], ["sentence-transformers", "6.1.0", "Embedding and cross-encoder models"],
      ["torch", "2.13.0", "Model inference (CPU)"], ["numpy", "2.3.5", "Arrays, dense search, statistics"], ["scipy", "1.16.3", "Sparse BM25 matrix"],
      ["scikit-learn", "1.7.2", "PCA and Gaussian mixtures (RAPTOR)"], ["networkx", "3.5", "Graph and communities (GraphRAG)"],
      ["PyMuPDF", "1.28.2", "PDF parsing"], ["pandas", "2.3.3", "Tabular data and analysis"], ["openpyxl", "3.1.5", ".xlsx reading"],
      ["xlrd", "2.0.2", ".xls reading"], ["matplotlib", "3.10.6", "Figures"], ["seaborn", "0.13.2", "Figure styling"],
      ["fastapi", "0.141.1", "REST API"], ["uvicorn", "0.52.4", "API server"], ["pydantic", "2.12.4", "Request and response models"],
      ["streamlit", "1.51.0", "Dashboard"], ["plotly", "6.3.0", "Dashboard charts"], ["requests", "2.34.2", "HTTP client"]]
      .map((r, i) => [String(i + 1), ...r]),
  },
  comp_code: {
    columns: ["Module", "Lines", "Purpose"], widths: [3600, 700, 4000],
    rows: [
      ["backend/app/core/config.py", "Paths, model names and prices, TOP_K = 8, RRF constant, list of architectures"],
      ["backend/app/core/llm.py", "Single Groq wrapper: token and cost accounting, spending cap, rate pacer, retries, JSON repair"],
      ["backend/app/core/sandbox.py", "Sandboxed subprocess for Program-of-Thought scripts"],
      ["backend/app/indexing/parser.py", "PDF and spreadsheet parsing with caching"],
      ["backend/app/indexing/stores.py", "Index bundle, sparse BM25, dense search, entity and year scoping layer, alias table"],
      ["backend/app/pipelines/base.py", "Base pipeline class, shared grounding prompt (v2.0/v2.1), context formatting"],
      ["backend/app/pipelines/baselines.py", "BM25, dense, hybrid, closed-book; 16-passage and LLM re-ranking variants"],
      ["backend/app/pipelines/structural.py", "HyDE, RAPTOR (tree building and retrieval), GraphRAG (graph building and retrieval) and their variants"],
      ["backend/app/pipelines/corrective.py", "CRAG, Self-RAG, Adaptive-RAG and the no-skip control"],
      ["backend/app/pipelines/agentic.py", "Multi-agent debate and Program-of-Thought"],
      ["backend/app/pipelines/registry.py", "Registry of systems, controls and variants"],
      ["backend/app/evaluation/metrics_engine.py", "Judge call, refusal rule, key-match, numeric tolerance, evidence and document recall"],
      ["backend/app/evaluation/adversarial_suite.py", "Deterministic generator of the four adversarial variants"],
      ["backend/app/evaluation/evaluator.py", "Append-only, resumable benchmark harness"],
      ["backend/app/api/routes.py", "FastAPI routes (query, architectures, results, questions)"],
      ["frontend/streamlit_app.py", "Results dashboard"],
      ["webui/js/api/ragApi.js", "Web chat interface: the only module that calls the REST API (and the demo-mode client)"],
      ["webui/js/state/store.js", "Web chat interface: chat sessions, preferences and saved history"],
      ["webui/js/state/chatController.js", "Web chat interface: send, stop and retry; progressive display of answers"],
      ["webui/js/components/MessageBubble.js", "Web chat interface: answer view with citations, latency, tokens and trace"],
      ["webui/js/components/ModelSelector.js", "Web chat interface: choice of architecture and compare mode"],
      ["webui/js/components/DotSphere.js", "Web chat interface: animated dot-sphere graphic and loading indicator"],
      ["webui/js/pages/HomePage.js, ChatPage.js", "Web chat interface: landing page and chat page"],
      ["webui/serve.py", "Local static server for the web chat interface"],
      ["scripts/run_benchmark.py", "Command-line runner; refuses to start without a spending cap"],
      ["scripts/build_gold_v2.py", "Builds and validates the original 103-question gold set"],
      ["scripts/build_gold_ext.py", "Builds and validates the 58-question extension"],
      ["scripts/analyze_results.py", "Tables, bootstrap intervals, Holm-corrected tests, figures"],
      ["scripts/analyze_v21.py", "Pre-registered comparison of prompt v2.0 and v2.1"],
      ["scripts/retrieval_failure_analysis.py", "Traces each evidence group through the retrieval stages"],
      ["scripts/llm_rerank_eval.py", "Offline study of LLM re-ranking"],
      ["scripts/make_validation_sheet.py", "Draws the blind validation sample"],
      ["scripts/score_validation.py", "Scores the human labels against the automatic metrics"],
      ["scripts/void_invalid_records.py", "Appends tombstones for provably invalid records"],
    ].map(([f, p]) => [f, f.includes(", ") ? f.split(", ").map((x, i) => i ? f.slice(0, f.lastIndexOf("/") + 1) + x : x).map(SRCLINES).map(n => +n.replace(/,/g, "")).reduce((a, b) => a + b, 0).toLocaleString("en-US") : SRCLINES(f), p]),
  },
  comp_data: {
    columns: ["File or folder", "Content", "Lines / size"], widths: [3600, 3600, 1100],
    rows: [
      ["data/testsets/indian_fin_qa_gold.json", "Original gold set (103 questions)", "103 questions"],
      ["data/testsets/indian_fin_qa_gold_ext.json", "Held-out extension (58 questions)", "58 questions"],
      ["data/testsets/benchmark_runs_v2.jsonl", "Main run records", FILELINES("data/testsets/benchmark_runs_v2.jsonl") + " lines"],
      ["data/testsets/benchmark_runs_gptoss.jsonl", "Second-generator run", FILELINES("data/testsets/benchmark_runs_gptoss.jsonl") + " lines"],
      ["data/testsets/benchmark_runs_v21.jsonl", "Prompt v2.1 run", FILELINES("data/testsets/benchmark_runs_v21.jsonl") + " lines"],
      ["data/testsets/benchmark_runs_ext.jsonl", "Extension run", FILELINES("data/testsets/benchmark_runs_ext.jsonl") + " lines"],
      ["data/testsets/benchmark_runs_variants.jsonl, _k16*, _llmrr*", "Labelled-variant runs", "7 files"],
      ["data/cache/", "Parsed text, chunks, BM25 matrix, embeddings, RAPTOR trees, GraphRAG graph", "about 3.0 GB"],
      ["data/paper_assets/", "Analysis outputs: tables, figures, validation sheets and scores", "–"],
      ["release/india_fin_rag_release.zip", "Code, question sets, prompts, alias table and run records (no corpus, cache or key)", "about 99 MB"],
    ],
  },
  papers: {
    columns: ["S No", "Title", "Authors", "Status", "Venue"], widths: [600, 3300, 1900, 1500, 1000],
    rows: [["1", TITLE, "Ojas Sharma, Shamika Daga, Tanusha Daga, Siba Panda", "Draft complete (24 pages); not yet submitted", "[Target journal or conference]"]],
    placeholders: true,
  },
  prompts: (() => {
    const v20 = PROMPTS["grounding_rules_v2.0"];
    return {
      columns: ["Component", "Prompt text"], widths: [1900, 6400], size: 16, monoCol: 1, monoSize: 14,
      rows: [
        ["1. Grounded system prompt, v2.0 (all main results)", PROMPTS["grounded_system_prompt_v2.0"]],
        ["2. Rules added in v2.1", PROMPTS["grounding_rules_v2.1"].slice(v20.length).trim()],
        ["3. Independent judge", PROMPTS["judge_system"]],
        ["4. Closed-book control", PROMPTS["baselines.CLOSED_BOOK_SYSTEM"]],
        ["5. LLM re-ranker (variant)", PROMPTS["baselines.RERANK_SYSTEM"]],
        ["6. HyDE", PROMPTS["structural.HYDE_SYSTEM"]],
        ["7. RAPTOR summariser", PROMPTS["structural.RAPTOR_SUMMARY_SYSTEM"]],
        ["8. GraphRAG extraction; community summary", PROMPTS["structural.GRAPH_EXTRACT_SYSTEM"] + " || " + PROMPTS["structural.COMMUNITY_SUMMARY_SYSTEM"]],
        ["9. CRAG scorer; query rewriter", PROMPTS["corrective.CRAG_EVAL_SYSTEM"] + " || " + PROMPTS["corrective.QUERY_REFINE_SYSTEM"]],
        ["10. Self-RAG critics", [PROMPTS["corrective.ISREL_SYSTEM"], PROMPTS["corrective.ISSUP_SYSTEM"], PROMPTS["corrective.ISUSE_SYSTEM"]].join(" || ")],
        ["11. Adaptive-RAG router; decomposer", PROMPTS["corrective.CLASSIFY_SYSTEM"] + " || " + PROMPTS["corrective.DECOMPOSE_SYSTEM"]],
        ["12. Debate auditor; presiding judge", PROMPTS["agentic.AUDITOR_SYSTEM"] + " || " + PROMPTS["agentic.JUDGE_SYSTEM"]],
        ["13. Program-of-Thought extraction; code", PROMPTS["agentic.EXTRACT_SYSTEM"] + " || " + PROMPTS["agentic.CODE_SYSTEM"]],
      ],
    };
  })(),
  pairwise: (() => {
    const pw = TABLES.pairwise.rows, half = Math.ceil(pw.length / 2), rows = [];
    for (let i = 0; i < half; i++) rows.push([...(pw[i] || ["", "", "", ""]), ...(pw[i + half] || ["", "", "", ""])]);
    return { columns: ["Higher", "Lower", "Diff. (pp)", "Holm p", "Higher", "Lower", "Diff. (pp)", "Holm p"], rows,
      widths: [2300, 2300, 900, 900, 2300, 2300, 900, 900] };
  })(),
};
STATIC.prompts_core = { ...STATIC.prompts, rows: STATIC.prompts.rows.slice(0, 3) };   // Appendix B.4 shows the three core prompts
const WIDTHS = {
  main_eff: [2500, 1450, 520, 520, 560, 560, 600, 560, 520, 720, 620, 608],
  adv: [2300, 620, 760, 620, 840, 920, 860, 880, 1500],
  v21: [2300, 900, 900, 1000, 1000, 900, 900, 1100],
  v21_pooled_pivot: [2100, 2513, 2513, 2512],
  general: [2500, 1300, 1450, 1700, 1300, 1388],
  retrieval_studies: [3300, 2600, 2400, 1338],
  validation: [4600, 700, 2600, 1100],
  v1: [2200, 1100, 1300, 1400, 1800, 1838],
  questions: [2400, 1200, 1200, 1300, 1200, 1200, 1138],
  corpus: [2000, 1100, 1100, 4100],
  category: [2600, 1100, 1100, 1100, 1500, 1200, 1000],
  adversarial: [1600, 6700],
  failures: [5300, 1500, 1500],
  llmrr_pairs: [2900, 2700, 2700],
  companies: [2600, 2200, 2200, 1300],
  other_docs: [6500, 1800],
  gold_source: [2300, 1500, 1500, 1800, 1200],
  v21_nonreg_pivot: [2000, 2100, 2100, 2100],
};
const getTable = (key) => STATIC[key] || TABLES[key] || RTABLES[key];

// ------------------------------------------------------------------ captions, notes, figures -----------------------------
function captionPara(label, text, { style, pageBreakBefore = false, before = 120 }) {
  return new Paragraph({ style, keepNext: true, pageBreakBefore, alignment: AlignmentType.CENTER, spacing: { before, after: 60, line: 240 },
    children: [new TextRun({ text: `${label}: `, bold: true, font: FONT, size: CAP }), ...runs(text, { font: FONT, size: CAP })] });
}
const notePara = (text) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { before: 40, after: 100, line: 240 },
  children: [new TextRun({ text: "Note: ", italics: true, font: FONT, size: NOTE }), ...runs(text, { font: FONT, size: NOTE })] });

function pngSize(buf) { return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) }; }
function figureBlock(rel, widthCm, cap, note, label) {
  const buf = fs.readFileSync(path.join(ROOT, rel));
  const { w, h } = pngSize(buf);
  let width = Math.round(widthCm * FIG_SCALE * 37.795), height = Math.round(width * h / w);
  const maxH = FIG_MAX_H_CM * 37.795; if (height > maxH) { width = Math.round(width * maxH / height); height = Math.round(maxH); }
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 20 }, keepNext: true, pageBreakBefore: takeBreak(),
      children: [new ImageRun({ type: "png", data: buf, transformation: { width, height }, altText: { title: cap, description: cap, name: label } })] }),
    captionPara(LABELS[`fig:${label}`], cap, { style: "FigCap", before: 20 }), ...(note ? [notePara(note)] : [])];
}
function diagramBlock(name, cap, note) {
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, pageBreakBefore: takeBreak(), children: [new TextRun(`@@DIAG:${name}@@`)] }),
    captionPara(LABELS[`fig:${name}`], cap, { style: "FigCap", before: 20 }), ...(note ? [notePara(note)] : [])];
}

// ------------------------------------------------------------------ equations --------------------------------------------
const R = (t) => new MathRun(t);
const sub = (base, s) => new MathSubScript({ children: [R(base)], subScript: [R(s)] });
const frac = (n, dd) => new MathFraction({ numerator: n, denominator: dd });
const EQ = {
  bm25: [R("score(q, d) = "), new MathSum({ subScript: [R("t ∈ q")], children: [R("IDF(t) · "),
    frac([R("f(t, d) · ("), sub("k", "1"), R(" + 1)")], [R("f(t, d) + "), sub("k", "1"), R(" · (1 − b + b · "), frac([R("|d|")], [R("avgdl")]), R(")")])] })],
  cos: [R("sim(q, d) = "), frac([sub("e", "q"), R(" · "), sub("e", "d")], [R("‖"), sub("e", "q"), R("‖ ‖"), sub("e", "d"), R("‖")])],
  rrf: [R("RRF(d) = "), new MathSum({ subScript: [R("r ∈ R")], children: [frac([R("1")], [R("k + "), sub("rank", "r"), R("(d)")])] })],
  km: [R("KM(q) = "), new MathSubScript({ children: [R("∏")], subScript: [R("g ∈ "), sub("K", "q")] }),
    R(" 𝟙[∃ a ∈ g : norm(a) ⊑ norm("), sub("ŷ", "q"), R(")]")],
  er: [R("ER(q) = "), frac([R("1")], [R("|"), sub("G", "q"), R("|")]), new MathSum({ subScript: [R("g ∈ "), sub("G", "q")],
    children: [R(" 𝟙[∃ a ∈ g : norm(a) ⊑ norm("), sub("P", "q"), R(")]")] })],
  adj: [sub("c", "adj"), R("(r) = I(r) · KM(r) + (1 − I(r)) · "), sub("c", "judge"), R("(r)")],
  cpc: [sub("CPC", "a"), R(" = "), frac([new MathSum({ subScript: [R("r ∈ "), sub("R", "a")], children: [R("cost(r)")] })],
    [new MathSum({ subScript: [R("r ∈ "), sub("R", "a")], children: [R("c(r)")] })])],
  boot: [new MathSubSuperScript({ children: [R("Acc")], subScript: [R("a,b")], superScript: [R("*")] }), R(" = "),
    frac([new MathSum({ subScript: [R("j ∈ "), sub("S", "b")], children: [sub("s", "a,j")] })],
         [new MathSum({ subScript: [R("j ∈ "), sub("S", "b")], children: [sub("n", "a,j")] })])],
  pval: [R("p = 2 · min{ Pr*(Δ ≤ 0), Pr*(Δ ≥ 0) },   Δ = "),
    new MathSuperScript({ children: [sub("Acc", "a")], superScript: [R("*")] }), R(" − "),
    new MathSuperScript({ children: [sub("Acc", "a′")], superScript: [R("*")] })],
  holm: [sub("p̃", "(i)"), R(" = "), new MathSubScript({ children: [R("max")], subScript: [R("j ≤ i")] }),
    R(" min{1, (m − j + 1) · "), sub("p", "(j)"), R("}")],
  drop: [sub("Drop", "a"), R(" = "), frac([R("1")], [R("|Q|")]), new MathSum({ subScript: [R("j ∈ Q")],
    children: [R("( "), new MathSubSuperScript({ children: [R("c̄")], subScript: [R("a,j")], superScript: [R("clean")] }), R(" − "),
      new MathSubSuperScript({ children: [R("c̄")], subScript: [R("a,j")], superScript: [R("adv")] }), R(" )")] })],
  kappa: [R("κ = "), frac([sub("p", "o"), R(" − "), sub("p", "e")], [R("1 − "), sub("p", "e")])],
};
const equation = (id) => new Paragraph({ tabStops: [{ type: TabStopType.CENTER, position: Math.round(TW_P / 2) }, { type: TabStopType.RIGHT, position: TW_P }],
  spacing: { before: 20, after: 40 }, keepLines: true, children: [new TextRun({ text: "\t", font: FONT, size: BODY }), new OMath({ children: EQ[id] }),
    new TextRun({ text: `\t${LABELS[`eq:${id}`]}`, font: FONT, size: BODY })] });

// ------------------------------------------------------------------ headings ---------------------------------------------
function chapterHeading(top, title, pageBreakBefore = true) {
  return new Paragraph({ style: "Heading1", pageBreakBefore, keepNext: true, children: [
    new TextRun({ text: top, font: FONT, size: 36, bold: true }),
    ...(title ? [new TextRun({ text: title, font: FONT, size: 36, bold: true, break: 1 })] : [])] });
}
let lastHeading = null;                  // a heading directly before a table moves onto the table's page
const heading = (text, level, pageBreakBefore = takeBreak()) => {
  const p = new Paragraph({ style: level === 2 ? "Heading2" : "Heading3", keepNext: true, pageBreakBefore,
    children: [new TextRun({ text, font: FONT, bold: true, size: level === 2 ? 28 : 24 })] });
  lastHeading = { p, text, level };
  return p;
};
const frontHead = (text, inToc = true, o = {}) => new Paragraph({ style: inToc ? "FrontHead" : "FrontTitle", pageBreakBefore: o.pageBreakBefore ?? true,
  alignment: AlignmentType.CENTER, spacing: { after: 360 }, children: [new TextRun({ text, font: FONT, size: o.size ?? 36, bold: true, underline: o.underline ? {} : undefined })] });

// ------------------------------------------------------------------ algorithm boxes ---------------------------------------
const BOX = { top: LINEB, bottom: LINEB, left: LINEB, right: LINEB };
function algoBlock(title, lines) {
  return [new Paragraph({ border: BOX, keepNext: true, pageBreakBefore: takeBreak(),
      spacing: { before: 120, after: 0, line: 250 }, children: [new TextRun({ text: resolve(title), bold: true, font: FONT, size: 22 })] }),
    ...lines.map((l, i) => new Paragraph({ border: BOX, keepNext: i < lines.length - 1,
      keepLines: true, spacing: { before: 0, after: i === lines.length - 1 ? 160 : 0, line: 230 },
      indent: { left: 120, right: 120 }, children: [new TextRun({ text: l.replace(/ /g, " ").replace(/^ +/, m => m), font: MONO, size: 17 })] }))];
}

// ------------------------------------------------------------------ header and footer -------------------------------------
function makeHeader(tw) {
  return new Header({ children: [new Table({ width: { size: tw, type: WidthType.DXA }, columnWidths: [tw - 1300, 1300],
    borders: { top: NONE, left: NONE, right: NONE, bottom: NONE, insideHorizontal: NONE, insideVertical: NONE },
    rows: [new TableRow({ children: [
      new TableCell({ width: { size: tw - 1300, type: WidthType.DXA }, borders: { top: NONE, left: NONE, right: NONE, bottom: LINEB },
        margins: { left: 0, right: 80, bottom: 40 },
        children: [new Paragraph({ spacing: { line: 220, after: 0 }, children: [new TextRun({ text: TITLE, italics: true, font: FONT, size: 17 })] })] }),
      new TableCell({ width: { size: 1300, type: WidthType.DXA }, borders: { top: NONE, left: NONE, right: NONE, bottom: LINEB },
        verticalAlign: VerticalAlign.BOTTOM, margins: { left: 80, right: 0, bottom: 40 },
        children: [new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { line: 220, after: 0 }, children: [new TextRun({ text: YEAR, font: FONT, size: 20, bold: true })] })] }),
    ] })] }), new Paragraph({ spacing: { after: 0, line: 120 }, children: [] })] });
}
const makeFooter = () => new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
  children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 22 })] })] });

// ------------------------------------------------------------------ sections -------------------------------------------
const sections = [];
let cur = { orient: "P", children: [], pageNumbers: undefined };
function newSection(orient, pageNumbers) {
  if (cur.children.length) sections.push(cur);
  cur = { orient, children: [], pageNumbers };
}
const add = (...xs) => cur.children.push(...xs);

const SKIP = (process.env.REPORT_SKIP || "").split(",").filter(Boolean);     // debugging aid: leave out named tables
function tableBlock(key, cap, note, orient) {
  if (SKIP.includes(key)) return;
  const t = getTable(key);
  if (!t) throw new Error("unknown table " + key);
  const wide = orient === "L" || t.columns.length >= 7;     // former landscape tables: same page width, smaller type
  const tw = TW_P;                                         // every page is portrait
  const label = LABELS[`tab:${key}`];
  const size = t.size ?? (wide ? WIDE_TABLE_SIZE : TABLE_SIZE);
  const tbl = buildTable(t.columns, t.rows, { widths: WIDTHS[key] || t.widths, tw, size, monoCol: t.monoCol ?? -1, monoSize: t.monoSize,
    boldLastRow: ["corpus", "questions", "runs", "companies", "gold_source", "failures"].includes(key), placeholders: t.placeholders });
  if (!TABLE_OWN_PAGE) {
    add(captionPara(label, cap, { style: "TabCap", before: 100 }), tbl, ...(note ? [notePara(note)] : [new Paragraph({ spacing: { after: 60, line: 240 }, children: [] })]));
    return;
  }
  let moved = null;
  if (lastHeading && cur.children.at(-1) === lastHeading.p) { cur.children.pop(); moved = lastHeading; }
  {
    if (moved) add(heading(moved.text, moved.level, true));
    add(captionPara(label, cap, { style: "TabCap", pageBreakBefore: !moved, before: 0 }), tbl, ...(note ? [notePara(note)] : []));
    breakNext = true;
  }
}

// ================================================================== FRONT MATTER =========================================
const C = (text, size, o = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: o.after ?? 80, before: o.before ?? 0, line: o.line ?? 252 },
  children: runs(text, { font: FONT, size, bold: o.bold, underline: o.underline ? {} : undefined }, { placeholders: true }) });
const logo = (cx, cy) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 },
  children: [new ImageRun({ type: "png", data: LOGO, transformation: { width: cx, height: cy }, altText: { title: "NMIMS logo", description: "SVKM's NMIMS logo", name: "logo" } })] });

// --- cover page (section 1: no header or page number) ---
add(C(TITLE, 44, { bold: true, after: 360, line: 276 }));
add(C("Project Report submitted in the partial fulfilment", 28, { bold: true }));
add(C("of", 24, { bold: true }));
add(C(meta.PROGRAM, 28));
add(C("in", 24));
add(C(meta.STREAM, 28));
add(C("by", 24, { after: 200 }));
for (const s of STUDENTS) add(C(`${s.name} (Roll No. ${s.roll})`, 27, { after: 60 }));
add(C("Under the supervision of", 24, { before: 300 }));
add(C(meta.MENTOR, 28, { bold: true, underline: true }));
add(C(`(${meta.MENTOR_DESIG}, Department of Data Science, MPSTME)`, 28, { after: 360 }));
add(C("SVKM's NMIMS University", 36, { bold: true, after: 40 }));
add(C("(Deemed-to-be University)", 24));
add(logo(156, 133));
add(C("MUKESH PATEL SCHOOL OF TECHNOLOGY MANAGEMENT & ENGINEERING (MPSTME)", 32, { bold: true, line: 276 }));
add(C("Vile Parle (W), Mumbai-56", 28, { bold: true }));
add(C(YEAR, 28));
newSection("P", { start: 2, formatType: NumberFormat.LOWER_ROMAN });

// --- certificate (page ii) ---
add(new Paragraph({ style: "FrontTitle", alignment: AlignmentType.CENTER, spacing: { after: 200 },
  children: [new TextRun({ text: "CERTIFICATE", bold: true, underline: {}, font: FONT, size: 48 })] }));
add(logo(169, 144));
const names = STUDENTS.map(s => `${s.name} (Roll No. ${s.roll})`);
add(P(`This is to certify that the project entitled "${TITLE}", has been done by ${names.slice(0, -1).join(", ")} and ${names.at(-1)} under my guidance and supervision & has been submitted in partial fulfilment of the degree of ${meta.PROGRAM} in ${meta.STREAM} of MPSTME, SVKM's NMIMS (Deemed-to-be University), Mumbai, India.`,
  { placeholders: true, before: 240, after: 240 }));
const sigTable = (rows) => new Table({ width: { size: TW_P, type: WidthType.DXA }, columnWidths: [TW_P / 2, TW_P / 2],
  borders: { top: NONE, left: NONE, right: NONE, bottom: NONE, insideHorizontal: NONE, insideVertical: NONE },
  rows: rows.map(([l, r]) => new TableRow({ children: [l, r].map((t, i) => new TableCell({ width: { size: TW_P / 2, type: WidthType.DXA },
    borders: { top: NONE, left: NONE, right: NONE, bottom: NONE },
    children: t.split("\n").map(x => new Paragraph({ alignment: i ? AlignmentType.RIGHT : AlignmentType.LEFT, spacing: { line: 276, after: 0 },
      children: runs(x, { font: FONT, size: 24 }, { placeholders: true }) })) })) })) });
add(new Paragraph({ spacing: { before: 900 }, children: [] }));
add(sigTable([["_______________________\nProject Mentor\n" + meta.MENTOR + "\n(Name and Signature)\n(Internal Guide)", "_______________________\nExaminer\n(Name and Signature)"]]));
add(new Paragraph({ spacing: { before: 900 }, children: [] }));
add(sigTable([["", "_______________________\n(HoD)\n" + meta.HOD + "\n(Name and Signature)"]]));
add(new Paragraph({ spacing: { before: 500, after: 0 }, children: [new TextRun({ text: "Date: ____________", font: FONT, size: 24 })] }));
add(new Paragraph({ spacing: { before: 200 }, children: [new TextRun({ text: "Place: Mumbai", font: FONT, size: 24 })] }));

// --- acknowledgement ---
add(frontHead("ACKNOWLEDGEMENT", false, { underline: true }));
for (const para of block("ACK").split(/\r?\n\s*\r?\n/)) add(P(para.replace(/\r?\n/g, " "), { placeholders: true }));
add(new Paragraph({ spacing: { before: 240 }, children: [] }));
add(buildTable(["NAME", "ROLL NO.", "SAP ID"], STUDENTS.map(s => [s.name, s.roll, s.sap]), { widths: [3400, 2400, 2500], tw: TW_P, size: 24, placeholders: true }));

// --- abstract ---
add(frontHead("ABSTRACT", false));
for (const para of block("ABSTRACT").split(/\r?\n\s*\r?\n/)) add(P(para.replace(/\r?\n/g, " ")));

// --- table of contents and lists ---
add(frontHead("Table of Contents", false));
const listHeader = (l, r) => new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: TW_P }], spacing: { after: 160 },
  children: [new TextRun({ text: l, bold: true, font: FONT, size: 24 }), new TextRun({ text: "\t" + r, bold: true, font: FONT, size: 24 })] });
add(listHeader("Topics", "Page"));
add(new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2", stylesWithLevels: [new StyleLevel("FrontHead", 1)] }));
add(frontHead("List of Figures"));
add(listHeader("Figure No. and Name", "Page No."));
add(new TableOfContents("List of Figures", { hyperlink: true, stylesWithLevels: [new StyleLevel("FigCap", 3)] }));
add(frontHead("List of Tables"));
add(listHeader("Table No. and Name", "Page No."));
add(new TableOfContents("List of Tables", { hyperlink: true, stylesWithLevels: [new StyleLevel("TabCap", 3)] }));
add(frontHead("Abbreviations"));
add(buildTable(["Abbreviation", "Full form"], block("ABBREV").split(/\r?\n/).filter(x => x.trim()).map(x => x.split("|")),
  { widths: [2200, 6100], tw: TW_P, size: 20 }));

// ================================================================== BODY =================================================
newSection("P", { start: 1, formatType: NumberFormat.DECIMAL });
let firstChapter = true;
for (let li = 0; li < LINES.length; li++) {
  const line = LINES[li].trimEnd();
  if (!line.trim()) continue;
  let m;
  if ((m = line.match(/^# (Chapter \d+|Appendix [A-Z])\|(.*)$/))) {
    add(chapterHeading(m[1], m[2], !firstChapter)); firstChapter = false; breakNext = false; continue;
  }
  if ((m = line.match(/^(#{2,3})\s+(.*)$/))) { add(heading(m[2], m[1].length)); continue; }
  if ((m = line.match(/^\[\[TABLE:(\w+)\|([^|]*)\|([^|]*)(?:\|(\w))?\]\]$/))) { tableBlock(m[1], m[2], m[3], m[4]); continue; }
  if ((m = line.match(/^\[\[FIG:([^|]+)\|([\d.]+)\|([^|]*)\|([^|]*)\|(\w+)\]\]$/))) { add(...figureBlock(m[1], parseFloat(m[2]), m[3], m[4], m[5])); continue; }
  if ((m = line.match(/^\[\[DIAG:(\w+)\|([^|]*)\|([^|]*)\]\]$/))) { add(...diagramBlock(m[1], m[2], m[3])); continue; }
  if ((m = line.match(/^\[\[EQ:(\w+)\]\]$/))) { add(equation(m[1])); continue; }
  if ((m = line.match(/^\[\[ALGO:(.*)\]\]$/))) {
    const body = []; li++;
    while (!LINES[li].startsWith("[[/ALGO]]")) body.push(LINES[li++].trimEnd());
    add(...algoBlock(m[1], body)); continue;
  }
  if (line === "@REFERENCES") {
    add(chapterHeading("References", null));
    breakNext = false;
    CITE_ORDER.forEach((k, i) => add(new Paragraph({ alignment: AlignmentType.LEFT, spacing: { line: 276, after: 60 },
      indent: { left: 680, hanging: 680 }, tabStops: [{ type: TabStopType.LEFT, position: 680 }],
      children: [new TextRun({ text: `[${i + 1}]\t`, font: FONT, size: 22 }), ...runs(REFDB[k], { font: FONT, size: 22 })] })));
    continue;
  }
  if ((m = line.match(/^- (.*)$/))) {
    add(P("•\t" + m[1], { indent: { left: 567, hanging: 340 }, tabStops: [{ type: TabStopType.LEFT, position: 567 }], after: 30 })); continue;
  }
  if ((m = line.match(/^(\d+\))\s+(.*)$/))) {
    add(P(m[1] + "\t" + m[2], { indent: { left: 567, hanging: 425 }, tabStops: [{ type: TabStopType.LEFT, position: 567 }], after: 30 })); continue;
  }
  if ((m = line.match(/^\*([^*].*)\*$/)) && !line.startsWith("**")) { add(P(m[1], { run: { italics: true }, indent: { left: 567, right: 567 } })); continue; }
  add(P(line));
}

// ================================================================== ANNEXURES ============================================
const annex = (n, title) => { add(chapterHeading(`Annexure ${n}`, title)); breakNext = false; };
const formHead = (title) => [C("Mukesh Patel School of Technology Management & Engineering", 28, { bold: true, after: 60 }), C(title, 26, { bold: true, after: 240 })];
const kv = (k, v) => new Paragraph({ spacing: { after: 80, line: 300 }, children: [new TextRun({ text: k + " ", bold: true, font: FONT, size: 24 }), ...runs(v, { font: FONT, size: 24 }, { placeholders: true })] });
const subhead = (t) => new Paragraph({ spacing: { before: 240, after: 120 }, keepNext: true, children: [new TextRun({ text: t, bold: true, font: FONT, size: 24 })] });
const formTable = (cols, rows, widths, o = {}) => buildTable(cols, rows, { widths, tw: TW_P, size: o.size ?? 22, placeholders: true });
function boxTable(rows, widths) {          // label | value rows, label column bold
  const ws = scale(widths, TW_P);
  return new Table({ width: { size: TW_P, type: WidthType.DXA }, columnWidths: ws, rows: rows.map(([k, v, h]) => new TableRow({
    height: h ? { value: h, rule: HeightRule.ATLEAST } : undefined, cantSplit: true,
    children: [cell(k, ws[0], { bold: true, size: 22, valign: VerticalAlign.TOP }),
      cell(v, ws[1], { size: 22, placeholders: true, valign: VerticalAlign.TOP })] })) });
}
const TEAM = STUDENTS.map((s, i) => [String(i + 1), s.sap, s.roll, s.name, ""]);

annex(1, "Project Registration Form");
add(...formHead("Project registration form"));
add(kv("Department:", "Data Science"), kv("Program:", meta.PROGRAM), kv("Semester:", "[Semester]"));
add(subhead("Project Team details"));
add(formTable(["S No", "SAP ID", "Roll No", "Name", "Signature"], TEAM, [700, 1900, 1200, 2600, 1900]));
add(subhead("Three broad domains in which the project team intends to work"));
add(formTable(["S No", "Domain", "Project idea in brief"], [
  ["1", "Natural Language Processing and Generative AI in Finance", "Question answering over Indian annual reports, BRSR reports and regulator publications with retrieval-augmented generation, and a controlled comparison of RAG and agentic architectures"],
  ["2", "[Domain 2]", "[Project idea in brief]"],
  ["3", "[Domain 3]", "[Project idea in brief]"]], [700, 2800, 4800]));

annex(2, "Topic Approval Form");
add(...formHead("Topic approval form"));
add(kv("Department:", "Data Science"), kv("Program:", meta.PROGRAM), kv("Semester:", "[Semester]"));
add(subhead("Project Team details"));
add(formTable(["S No", "SAP ID", "Roll No", "Name", "Signature"], TEAM, [700, 1900, 1200, 2600, 1900]));
add(subhead("Type of Project (Tick any one)"));
add(formTable(["Type of project", "Application", "Product", "Research"], [["", "☐", "☐", "☑"]], [2600, 1900, 1900, 1900], { size: 24 }));
add(subhead("Project details"));
add(boxTable([
  ["Project Title", TITLE],
  ["Project Objectives", "1) Assemble and parse a corpus of Indian financial disclosures and build shared lexical, dense, tree and graph indexes.\n2) Write a gold question set verified against the source text, with adversarial variants and a held-out extension.\n3) Implement eleven RAG and agentic architectures and two controls under shared experimental controls.\n4) Measure accuracy, retrieval quality, refusal, faithfulness, cost, latency and robustness with confidence intervals and corrected tests.\n5) Validate the automatic grading against human labels.\n6) Locate the remaining errors and test targeted improvements."],
  ["Domain", "Natural Language Processing; Generative AI; Financial Information Retrieval"],
  ["Motivation", "Indian annual reports, BRSR reports and regulator publications are long and repetitive, and many RAG architectures have been proposed to read them. Published comparisons change the retriever, prompt, model and grader together, so it is not known whether the architecture itself matters. No benchmark exists for Indian disclosures."],
  ["Expected outcomes", "A verified benchmark of Indian financial disclosures; a controlled comparison of RAG and agentic architectures on accuracy, cost, latency and robustness; validated evaluation metrics; design guidance for financial question-answering systems; a research paper."],
], [2300, 6000]));
add(subhead("Latest References"));
add(formTable(["S No", "Publication (Author, \"Title\", Journal/Book/Conference, Date, Page, Volume, year)"],
  ["islam2023", "jeong2024", "asai2024", "kapoor2025", "dadopoulos2025"].map((k, i) => [String(i + 1), REFDB[k]]), [700, 7600], { size: 20 }));
add(subhead("Status of the project after Review 1"));
add(boxTable([["Comments/Remarks", "", 1400], ["Name and Signature of the guide", "", 700], ["Name and signature of panel members for review 1", "", 900], ["Signature of HoD", "", 700]], [3300, 5000]));
add(subhead("If any change in project title after review 1 presentation as per comments received from panel and areas of concern to be noted here"));
add(boxTable([["Remarks", "", 1600]], [2000, 6300]));

annex(3, "Log Book for Capstone Project");
add(...formHead("Log Book for Capstone Project"));
add(kv("Department:", "Data Science"), kv("Program:", meta.PROGRAM), kv("Semester:", "[Semester]"), kv("TITLE OF THE PROJECT:", TITLE),
  kv("Name of the Faculty Mentor:", meta.MENTOR));
add(subhead("STUDENT DETAILS"));
add(formTable(["", "NAME", "ROLL NO.", "CONTACT"], [...STUDENTS.map((s, i) => [`Student ${i + 1}`, s.name, s.roll, s.email || "[Contact]"]), ["Student 4", "–", "–", "–"]], [1400, 3000, 1600, 2300]));
add(subhead("Name of group members:"));
add(formTable(["Roll No.", "Name", "Sign (Students)", "Grades (By Faculty Mentor)"], STUDENTS.map(s => [s.roll, s.name, "", ""]), [1400, 3000, 1800, 2100]));
const WEEKS = [
  "Finalised the topic with the mentor. Reviewed literature on retrieval-augmented generation, agentic RAG and financial question answering benchmarks; identified the research gaps.",
  "Collected the corpus: NIFTY-50 annual reports and BRSR reports (FY2022–FY2026), RBI, SEBI and CCI reports, and the AmbitionBox and start-up layoff datasets.",
  "Wrote the PDF and spreadsheet parsers (PyMuPDF, pandas) and the 512-word chunker; built the BM25 index and the bge-small embedding matrix (141,606 passages).",
  "Implemented the baseline pipelines (BM25, dense, hybrid with RRF and cross-encoder) and the single Groq wrapper with token accounting and a spending cap.",
  "Implemented HyDE, RAPTOR (per-document trees) and GraphRAG (entity graph, communities); built the RAPTOR trees and the GraphRAG index.",
  "Implemented CRAG, Self-RAG, Adaptive-RAG, the multi-agent debate and Program-of-Thought with its sandbox; added the closed-book and no-skip controls.",
  "Wrote the first gold question set and ran the first protocol; found that per-architecture prompts, a truncated judge context and other defects confounded the comparison.",
  "Redesigned the protocol: one shared grounding prompt, entity and year scoping layer, full-context judge, verified 103-question gold set, adversarial generator.",
  "Ran the main benchmark (13 systems, 5,967 runs) with the append-only harness; checked records for errors and retried failed runs.",
  "Analysed the results: cluster bootstrap, Holm-corrected tests, figures; carried out the 150-run human audit and introduced the audit-adjusted metric.",
  "Ran the second-generator experiment and wrote and validated the 58-question held-out extension; ran all systems on it.",
  "Pre-registered prompt v2.1, ran the pilot on development questions and then the full v2.1 run; analysed the pre-registered metrics.",
  "Traced evidence groups through the retrieval stages (failure analysis); ran offline retrieval studies and the labelled variants, including LLM re-ranking.",
  "Labelled the 60-run blind validation sample and scored it; measured unloaded latency; built the release archive and the results dashboard.",
  "Wrote the research manuscript: literature review, methodology, results, tables and figures; checked every number against the result files.",
  "Prepared the capstone project report and the presentation for the final review.",
];
WEEKS.forEach((w, i) => {
  const t = new Table({ width: { size: TW_P, type: WidthType.DXA }, columnWidths: [2600, TW_P - 2600], rows: [
    new TableRow({ cantSplit: true, children: [cell(`Week No: ${i + 1}`, 2600, { bold: true, size: 22, keepNext: true }),
      cell("Date of Reporting: From DD/MM/YYYY to DD/MM/YYYY", TW_P - 2600, { size: 22, keepNext: true })] }),
    new TableRow({ cantSplit: true, height: { value: 1700, rule: HeightRule.ATLEAST }, children: [cell("Work carried out", 2600, { bold: true, size: 22, valign: VerticalAlign.TOP, keepNext: true }),
      cell(w, TW_P - 2600, { size: 22, valign: VerticalAlign.TOP, keepNext: true })] }),
    new TableRow({ cantSplit: true, height: { value: 1000, rule: HeightRule.ATLEAST }, children: [cell("Faculty Remark", 2600, { bold: true, size: 22, valign: VerticalAlign.TOP, keepNext: true }), cell("", TW_P - 2600, { keepNext: true })] }),
    new TableRow({ cantSplit: true, height: { value: 600, rule: HeightRule.ATLEAST }, children: [cell("Faculty Signature with date", 2600, { bold: true, size: 22 }), cell("", TW_P - 2600)] }),
  ] });
  // two weekly blocks per page, as in the guideline's log book format (pp. 21-22)
  add(new Paragraph({ pageBreakBefore: i % 2 === 0, spacing: { before: 120, after: 0 }, keepNext: true, children: [] }), t);
});

annex(4, "Plagiarism Report");
add(P("The plagiarism report of this project report, generated with the similarity-checking tool prescribed by the university, is attached on the following page(s). As per the capstone guidelines, the similarity, including AI similarity, should be less than 10%."));
add(boxTable([["Tool used", "[Name of the plagiarism-checking tool]"], ["Date of check", "[DD/MM/YYYY]"], ["Overall similarity", "[ ]%"], ["AI similarity", "[ ]%"], ["Checked by", "[Name and signature]"]], [3000, 5300]));
add(new Paragraph({ spacing: { before: 400 }, alignment: AlignmentType.CENTER, children: [new TextRun({ text: "[Attach the plagiarism report here]", italics: true, highlight: "yellow", font: FONT, size: 24 })] }));

annex(5, "Draft Research Paper");
add(P(`The research paper prepared from this project, "${TITLE}", by Ojas Sharma, Shamika Daga, Tanusha Daga and Siba Panda, has not yet been published or presented. As required by the guidelines, the complete draft paper (24 pages) is attached below. Proof of submission, acceptance or presentation (registration e-mail, receipt or certificate) will be added here once available.`, { placeholders: true }));
const pages = fs.readdirSync(path.join(__dirname, "assets", "paper_pages")).filter(f => f.endsWith(".jpg")).sort();
for (const f of pages) {
  const buf = fs.readFileSync(path.join(__dirname, "assets", "paper_pages", f));
  const hCm = 21.0, wCm = hCm * 210 / 297;
  add(new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 0, after: 0 },
    border: { top: LINEB, bottom: LINEB, left: LINEB, right: LINEB },
    children: [new ImageRun({ type: "jpg", data: buf, transformation: { width: Math.round(wCm * 37.795), height: Math.round(hCm * 37.795) },
      altText: { title: `Draft paper page ${f.slice(1, 3)}`, description: "Page of the draft research paper", name: f } })] }));
}
sections.push(cur);

// ================================================================== DOCUMENT ============================================
function sectionProps(s, idx) {
  const land = s.orient === "L";
  return {
    properties: {
      page: { size: { width: PW, height: PH, orientation: land ? PageOrientation.LANDSCAPE : PageOrientation.PORTRAIT },
        margin: { top: MT, bottom: MB, left: ML, right: MR, header: 708, footer: 708 },
        pageNumbers: s.pageNumbers ?? { formatType: NumberFormat.DECIMAL } },
    },
    ...(idx === 0 ? {} : { headers: { default: makeHeader(land ? TW_L : TW_P) }, footers: { default: makeFooter() } }),
    children: s.children,
  };
}
const doc = new Document({
  creator: "Ojas Sharma, Shamika Daga, Tanusha Daga", title: TITLE, description: "Capstone project report, B.Tech Integrated Data Science, MPSTME, 2026-27",
  styles: {
    default: { document: { run: { font: FONT, size: BODY }, paragraph: { spacing: { line: LINE, after: 120 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 0, after: 240, line: 300 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 28, bold: true },
        paragraph: { spacing: { before: 180, after: 60, line: 276 }, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 24, bold: true },
        paragraph: { spacing: { before: 120, after: 40, line: 276 }, outlineLevel: 2 } },
      { id: "FrontHead", name: "FrontHead", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 36, bold: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { after: 360 } } },
      { id: "FrontTitle", name: "FrontTitle", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 36, bold: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { after: 360 } } },
      { id: "FigCap", name: "FigCap", basedOn: "Normal", next: "Normal", run: { font: FONT, size: CAP },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { line: 240 } } },
      { id: "TabCap", name: "TabCap", basedOn: "Normal", next: "Normal", run: { font: FONT, size: CAP },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { line: 240 } } },
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 24, bold: true },
        paragraph: { spacing: { before: 60, after: 20, line: 240 }, tabStops: [{ type: TabStopType.RIGHT, position: TW_P, leader: LeaderType.DOT }] } },
      { id: "TOC2", name: "toc 2", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 24 },
        paragraph: { indent: { left: 440 }, spacing: { before: 0, after: 0, line: 240 }, tabStops: [{ type: TabStopType.RIGHT, position: TW_P, leader: LeaderType.DOT }] } },
      { id: "TOC3", name: "toc 3", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 22 },
        paragraph: { indent: { left: 0 }, spacing: { before: 0, after: 30, line: 240 }, tabStops: [{ type: TabStopType.RIGHT, position: TW_P, leader: LeaderType.DOT }] } },
    ],
  },
  sections: sections.map(sectionProps),
});
Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync(OUT, buf);
  console.log("stage written", OUT, "| sections:", sections.length, "| references:", CITE_ORDER.length,
    "| tables:", Object.keys(LABELS).filter(k => k.startsWith("tab:")).length, "| figures:", Object.keys(LABELS).filter(k => k.startsWith("fig:")).length);
});
