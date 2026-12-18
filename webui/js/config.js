// Main settings. API_BASE is the address of the backend. Change it here if the
// backend runs on another port.
/**
 * Front-end configuration. This is the ONLY file you normally need to edit to connect the UI to the backend.
 *
 * The backend (backend/app/api/routes.py, mounted under /api) exposes:
 *   GET  /api/architectures  -> { architectures: ["bm25", "dense", ...] }
 *   POST /api/query          -> body { query, architectures: [...] }
 *                               reply { <arch>: { answer, citations[], trace{}, latency_s, total_tokens } }
 *   GET  /api/questions      -> gold question list (used for the suggestion cards)
 * The backend is not streaming, so "streaming" text is revealed client-side (see state/chatController.js).
 */
export const CONFIG = {
  /** Base URL of the FastAPI app including the /api prefix. Can also be changed at runtime in Settings. */
  API_BASE: "http://127.0.0.1:8000/api",

  ENDPOINTS: {
    architectures: "/architectures",
    query: "/query",
    questions: "/questions",
  },

  /**
   * Optional. If you add a streaming route to the backend, set its path here (e.g. "/query/stream").
   * Expected reply: newline-delimited JSON, one object per line:
   *   {"type":"delta","arch":"dense","text":"partial answer..."}
   *   {"type":"result","arch":"dense","data":{answer,citations,trace,latency_s,total_tokens}}
   * Leave null to use the plain POST /query above.
   */
  STREAM_ENDPOINT: null,

  /** Architecture selected for a brand-new chat. */
  DEFAULT_ARCH: "hybrid_rerank",
  /** Every selected architecture makes its own LLM calls, so compare mode is capped. */
  MAX_COMPARE: 4,

  BRAND: { name: "India Financial RAG", short: "FinRAG·IN" },
};

// The groups shown in the model list: the 11 architectures, the controls and the variants.
/**
 * Display names for the pipelines in backend/app/pipelines/registry.py. Unknown names that the backend
 * reports are still shown (title-cased, under "Other"), so adding a pipeline needs no front-end change.
 */
export const ARCH_GROUPS = [
  { id: "arch", label: "Architectures" },
  { id: "control", label: "Controls" },
  { id: "variant", label: "Labelled variants" },
  { id: "other", label: "Other" },
];

// The name and a one line description for each system, shown in the model selector.
export const ARCH_CATALOG = {
  bm25: { label: "BM25", group: "arch", blurb: "Keyword search (BM25) over the corpus." },
  dense: { label: "Dense", group: "arch", blurb: "Embedding similarity search." },
  hybrid_rerank: { label: "Hybrid + Rerank", group: "arch", blurb: "BM25 and dense fused with RRF, then re-ranked by a cross-encoder." },
  hyde: { label: "HyDE", group: "arch", blurb: "Retrieves with a model-written hypothetical answer." },
  raptor: { label: "RAPTOR", group: "arch", blurb: "Searches a tree of recursive summaries and the original passages." },
  graphrag: { label: "GraphRAG †", group: "arch", blurb: "Entity-graph retrieval. † Indexes only a subset of the corpus, so it is not comparable with full-corpus systems." },
  crag: { label: "CRAG", group: "arch", blurb: "Corrective RAG: checks the evidence and corrects retrieval when it is weak." },
  self_rag: { label: "Self-RAG", group: "arch", blurb: "Self-reflective RAG: the model critiques its own retrieval and answer." },
  adaptive_rag: { label: "Adaptive RAG", group: "arch", blurb: "Routes each question to a strategy, including answering without retrieval." },
  multi_agent_debate: { label: "Multi-agent debate", group: "arch", blurb: "Several agents draft and debate before a final answer." },
  program_of_thought: { label: "Program of thought", group: "arch", blurb: "Writes and runs code for the arithmetic." },

  closed_book: { label: "Closed book", group: "control", blurb: "No retrieval: the bare LLM, for comparison." },
  adaptive_rag_noskip: { label: "Adaptive (no skip)", group: "control", blurb: "Adaptive RAG without its no-retrieval route." },

  graphrag_scoped: { label: "GraphRAG scoped †", group: "variant", blurb: "GraphRAG honouring a named dataset or regulator scope. † Subset index." },
  raptor_leafpref: { label: "RAPTOR leaf-pref", group: "variant", blurb: "RAPTOR with leaves only inside tabular sources." },
  bm25_k16: { label: "BM25 (16 passages)", group: "variant", blurb: "BM25 giving the generator 16 passages instead of 8." },
  hybrid_rerank_k16: { label: "Hybrid + Rerank (16)", group: "variant", blurb: "Hybrid + Rerank keeping the top 16 instead of 8." },
  hybrid_llmrerank: { label: "Hybrid + LLM rerank", group: "variant", blurb: "Hybrid pool re-ranked by one LLM call." },
};

// Gets the display name of a system. If the name is not in the list we make one
// from the id, so a new system still shows up.
export function archInfo(name) {
  const known = ARCH_CATALOG[name];
  if (known) return known;
  const label = String(name).replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  return { label, group: "other", blurb: "Pipeline reported by the backend." };
}

// Example questions shown if the backend cannot give us the real ones.
/** Prompts shown on the empty chat when /questions is unavailable. */
export const FALLBACK_SUGGESTIONS = [
  "Summarise the main climate-related disclosures in a recent BRSR report.",
  "How have net NPAs trended in the annual reports of large Indian banks?",
  "What does the RBI say about the growth of digital payments?",
  "Compare the dividend declared by two companies in the same sector.",
];
