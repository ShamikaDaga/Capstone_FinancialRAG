// Names of the 18 systems for demo mode.
/**
 * Demo mode: lets the interface be explored without the backend and without spending any API credit.
 * Nothing here is real. Every answer says so, and the sources are placeholders.
 */
const NAMES = [
  "bm25", "dense", "hybrid_rerank", "hyde", "raptor", "graphrag", "crag", "self_rag", "adaptive_rag",
  "multi_agent_debate", "program_of_thought", "closed_book", "adaptive_rag_noskip",
  "graphrag_scoped", "raptor_leafpref", "bm25_k16", "hybrid_rerank_k16", "hybrid_llmrerank",
];

export const listArchitectures = async () => { await sleep(250); return NAMES; };

const sleep = (ms, signal) => new Promise((resolve, reject) => {
  const t = setTimeout(resolve, ms);
  signal?.addEventListener("abort", () => { clearTimeout(t); reject(new DOMException("Aborted", "AbortError")); });
});

// Fake answer for demo mode. No model is called, so it costs nothing.
export async function query({ query, architectures, signal }) {
  await sleep(1100 + Math.random() * 1500, signal);
  if (/error|fail/i.test(query)) throw new Error("Demo error: a question containing “error” or “fail” triggers this on purpose.");
  const out = {};
  architectures.forEach((arch, i) => {
    const refuse = /insufficient|unknown|nothing/i.test(query);
    out[arch] = {
      answer: refuse
        ? "Insufficient documentation in provided reports."
        : [
            `**Demo response** from \`${arch}\` — no model was called and nothing below comes from the filings.`,
            "",
            `You asked: “${query}”`,
            "",
            "In a live session the answer is generated only from retrieved passages, and each claim ends with its source, for example [demo/annual_report_FY24.pdf] or [demo/brsr_FY24.pdf; demo/rbi_report.pdf].",
            "",
            "- Passages are retrieved by the selected architecture",
            "- The answer cites the files it used",
            "- Latency and token use are shown under every answer",
            "",
            "| Metric | Example |",
            "| --- | --- |",
            "| Revenue | ₹ 1,234 crore |",
            "| Net profit | ₹ 210 crore |",
          ].join("\n"),
      citations: refuse ? [] : ["demo/annual_report_FY24.pdf", "demo/brsr_FY24.pdf", "demo/rbi_report.pdf"].slice(0, 2 + (i % 2)),
      trace: { retrieved_sources: ["demo/annual_report_FY24.pdf", "demo/brsr_FY24.pdf"], mode: "demo" },
      latency_s: 1.1 + Math.random() * 2.4 + i * 0.6,
      total_tokens: Math.round(2800 + Math.random() * 2600),
    };
  });
  return out;
}
