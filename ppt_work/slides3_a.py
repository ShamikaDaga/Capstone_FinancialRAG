# ================================================================ 1 Title
s = new_slide("Does the Architecture Matter?",
    "TIME 0:20. Greet the panel and Dr. Siba Panda. Our project asks one question: when AI answers questions from long Indian financial reports, "
    "does the design of the system matter, or is something simpler more important? We compared eleven designs, changing only the design.",
    title_size=38)
text(s, 0.5, 2.0, 9.0, 0.5, [P("B.Tech (Integrated) in Data Science  |  Capstone Project  |  Academic Year 2026-27", 16, True, MUTE, align=PP_ALIGN.CENTER)])
text(s, 0.8, 2.75, 8.4, 1.2, [P("A Controlled Comparison of Retrieval-Augmented and Agentic Question Answering over Indian Financial Disclosures", 20, True, RED, align=PP_ALIGN.CENTER)],
     anchor=MSO_ANCHOR.MIDDLE)
box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.2), Inches(4.35), Inches(7.6), Inches(2.0))
box.fill.solid(); box.fill.fore_color.rgb = GREY; box.line.fill.background(); box.shadow.inherit = False
fill_tf(box.text_frame, [
    P("Presented by", 14, True, RED, align=PP_ALIGN.CENTER),
    P("Ojas Sharma (E004)    Shamika Daga (E024)    Tanusha Daga (E025)", 17, True, INK, align=PP_ALIGN.CENTER, before=6),
    P("Project Mentor: Dr. Siba Panda, Head of Department, Data Science", 16, False, INK, align=PP_ALIGN.CENTER, before=10)],
    MSO_ANCHOR.MIDDLE, (0.1, 0.05, 0.1, 0.05))

# ================================================================ 2 Problem + RQs
s = new_slide("The Problem and Our Questions",
    "TIME 0:50. Indian listed companies file long, repetitive documents every year. An annual report gives about 460 passages of 512 words, and the "
    "same tables come back, slightly changed, in five consecutive years. Since 2022-23 SEBI also requires a BRSR sustainability report. Finding one "
    "figure means finding a needle among near-duplicates. Many RAG designs exist, but each paper tests its design against a plain baseline with its own "
    "retriever, prompt, model and grader, so the effect of the design itself is never isolated. We found no benchmark on Indian annual reports, BRSR and "
    "regulator reports, and no study that puts single-pass, structural, corrective, adaptive and agentic RAG side by side with cost. So we asked five "
    "research questions. Read them quickly; the conclusion answers each one.")
text(s, 0.5, 2.1, 9.0, 1.9, [
    L("Hard documents.  ", "An annual report gives about 460 passages, and the same tables repeat across five years of filings.", 16, 0),
    L("Unfair comparisons.  ", "Each RAG design [1] is tested with its own retriever, prompt, model and grader.", 16, 8),
    L("No Indian benchmark.  ", "No controlled study compares RAG designs on annual, BRSR and regulator reports, with cost [2], [3].", 16, 8)])
rq = [("RQ1", "Do elaborate RAG and agent designs beat single-pass retrieval?"),
      ("RQ2", "How much of the accuracy does finding the right passage explain?"),
      ("RQ3", "What does each design cost per correct answer?"),
      ("RQ4", "How robust are they, and can automatic grading be trusted?"),
      ("RQ5", "Do the findings hold with another model and unseen questions?")]
text(s, 0.5, 4.2, 9.0, 2.6, [L(a + "   ", b, 17, 9) for a, b in rq])

# ================================================================ 3 Data
s = new_slide("The Data We Built",
    "TIME 0:35. We built the corpus ourselves: 481 documents, cut into 141,606 passages of 512 words with 10 percent overlap. 253 annual reports and "
    "207 BRSR reports of the fifty NIFTY-50 companies for about five fiscal years each, 17 regulator reports from RBI, SEBI and CCI, and four review "
    "datasets from AmbitionBox and a start-up layoffs table. PDFs were parsed with PyMuPDF and spreadsheets with pandas. Tables were kept as flattened "
    "text because rebuilding them was about a hundred times slower and the text already contains every figure.")
table(s, 0.5, 2.15, [2.5, 1.2, 1.5, 3.8], [
    ["Annual reports", "253", "117,082", "NIFTY-50 companies, about 5 fiscal years each"],
    ["BRSR reports", "207", "20,215", "Sustainability reports of the same companies"],
    ["Regulator reports", "17", "3,453", "RBI annual and Financial Stability Reports, SEBI, CCI"],
    ["Review datasets", "4", "856", "AmbitionBox reviews, Top Indian Companies, start-up layoffs"],
    ["Total", "481", "141,606", "512-word passages, 10% overlap"]],
    header=["Source", "Documents", "Passages", "Coverage"], size=15, row_h=0.62)
text(s, 0.5, 5.9, 9.0, 0.9, [
    L("Parsing.  ", "PDFs with PyMuPDF, spreadsheets with pandas, tables kept as flattened text.", 15, 0)])

# ================================================================ 4 Questions
s = new_slide("The Questions We Tested",
    "TIME 0:45. Three question sets. First, 103 gold questions that we wrote and verified against the source text before running any system. 83 of them are "
    "the core set: answerable and needing retrieval. Another 14 need no retrieval and 6 are unanswerable, to test refusal. The categories are numerical, "
    "factual, multi-hop, corporate review, regulatory and BRSR. An example: the RBI Financial Stability Report question on the banking system's capital "
    "ratios has the evidence 16.8 per cent and 13.7 per cent, and every evidence string was checked against its source. Second, 356 adversarial variants: "
    "to each of 89 questions we appended four sentences that leave the correct answer unchanged: a distractor, a conflicting remark, an irrelevant question "
    "and a misleading hint. Third, 58 held-out questions written after the main results and never used to design anything.")
text(s, 0.5, 2.1, 4.4, 4.7, [
    P("103 gold questions", 20, True, RED),
    P("83 core (answerable, need retrieval), 14 need no retrieval, 6 unanswerable.", 15, before=6),
    P("Numerical 21, Factual 16, Multi-hop 10, Corporate review 21, Regulatory 11, BRSR 4.", 15, before=8),
    P("Example: RBI's Financial Stability Report asks for the banking system's capital ratios. The answer needs both 16.8 per cent and 13.7 per cent, checked against the source.", 15, before=8, color=MUTE)])
text(s, 5.1, 2.1, 4.4, 4.7, [
    P("356 adversarial variants", 20, True, RED),
    P("Four sentences that leave the answer unchanged were added to 89 questions:", 15, before=6),
    P("a distractor, a conflicting remark, an irrelevant question, a misleading hint.", 15, before=4, color=MUTE),
    P("58 held-out questions", 20, True, RED, before=20),
    P("Written after the main results and never used to design anything.", 15, before=6)])

# ================================================================ 5 Methodology
s = new_slide("Our Methodology",
    "TIME 1:15. This is the study end to end. We parsed the documents once, cut them into passages, and built every index from the same passages: BM25, "
    "dense embeddings, RAPTOR trees and a GraphRAG graph. We verified the questions before running anything. Then every system answered every question "
    "through one shared control layer, and each run was logged: 12,317 scored runs, none failed. The shared layer is the important part: the same "
    "scoping by company and fiscal year, the same eight passages, the same generator Qwen 3.8 27B at temperature zero, the same grounding and abstention "
    "prompt, and a judge from a different model family. Only the architecture changes. Why we insist on this: in our first protocol each architecture "
    "had its own prompt. Adaptive-RAG appeared to beat dense retrieval, 57.5 against 42.5 percent, but only because its no-retrieval route escaped a strict "
    "refusal rule. Without a shared abstention policy, comparing architectures is comparing prompts.")
steps(s, 2.15, [("Parse and chunk", "481 documents into 141,606 passages."),
                ("Shared indexes", "BM25, dense, RAPTOR and graph from the same passages."),
                ("Questions", "103 gold, 356 adversarial, 58 held-out."),
                ("Run", "11 designs and 2 controls: 12,317 scored runs."),
                ("Score", "Judge, key-match, evidence recall, cost."),
                ("Validate", "Human labels, bootstrap, Holm tests.")], desc_size=14, label_size=15, desc_h=1.5)
callout(s, 0.5, 4.3, 9.0, 1.15, [
    P("Identical for every system", 14, True, RED, align=PP_ALIGN.CENTER),
    P("company and fiscal-year scoping  |  8 passages  |  Qwen 3.8 27B, temperature 0  |  one grounding and abstention prompt  |  independent judge", 14, align=PP_ALIGN.CENTER, before=3)])
text(s, 0.5, 5.65, 9.0, 1.2, [
    L("Why this matters.  ", "With a separate prompt per architecture, Adaptive-RAG seemed to lead dense retrieval (57.5% vs 42.5%) only because its no-retrieval route escaped a strict refusal rule. Without a shared abstention policy, we would be comparing prompts, not architectures.", 15, 0)])

# ================================================================ 6 Baselines
s = new_slide("Retrieval Methods (1/3): Baselines",
    "TIME 1:00. Three baselines. BM25 is classic keyword search: it scores passages by how often the question's words appear, giving more weight to "
    "rare words. Dense retrieval turns the question and every passage into a 384-number vector with the bge-small model and ranks by cosine similarity. "
    "Hybrid takes the top 32 passages from each, merges the two rankings with reciprocal rank fusion, then a cross-encoder reads each question and passage "
    "pair together and keeps the best eight. All three first apply the company and fiscal-year filter. The two search styles are complementary: BM25 answered "
    "68.8 percent of factual questions, which contain names and identifiers, against 31.2 percent for dense; on numerical questions the order flipped, dense "
    "71.4 against 52.4 for BM25. The hybrid uses both.")
table(s, 0.5, 2.15, [2.0, 5.2, 1.8], [
    ["BM25 [4]", "Ranks passages by matching the question's words; rarer words count more", "top 8"],
    ["Dense [5], [6]", "Turns the question and passages into 384-number vectors and ranks by similarity of meaning", "bge-small"],
    ["Hybrid + Re-ranker [7], [8]", "Takes the top 32 of each, merges the rankings (RRF), then a cross-encoder re-reads each pair and keeps the best 8", "top 8"]],
    header=["Method", "How it finds passages", "Setting"], size=15, row_h=0.85)
text(s, 0.5, 5.2, 9.0, 1.6, [
    L("Exact words vs meaning.  ", "BM25 answered 68.8% of factual questions (names, identifiers) vs 31.2% for dense.", 16, 0),
    L("", "On numerical questions the order flipped: dense 71.4% vs BM25 52.4%. The hybrid uses both.", 16, 4),
    L("Shared first step.  ", "Every method filters by the company and fiscal year named in the question.", 16, 10)])

# ================================================================ 7 Structural
s = new_slide("Retrieval Methods (2/3): Smarter Indexes",
    "TIME 1:00. Three methods that change what is indexed or what is searched with. HyDE asks the language model to write a hypothetical passage that would "
    "answer the question and searches with the embedding of that passage instead of the question. RAPTOR builds a tree for each of the 481 documents: it "
    "clusters passages with a Gaussian mixture, summarises each cluster with a language model, and repeats up to three levels, so search can use both "
    "detailed passages and broad summaries. GraphRAG extracts entity and relation triples with a language model, builds a graph of companies and entities, matches "
    "the entities in the question and returns three passages per evidence document plus up to two community summaries. Because extraction costs one call per "
    "passage, our graph covers the documents referenced by the gold set plus a 2,000-passage sample, so we mark it with a dagger and do not rank it against "
    "full-corpus systems.")
table(s, 0.5, 2.15, [1.7, 5.3, 2.0], [
    ["HyDE [9]", "An LLM writes a hypothetical passage that answers the question; its embedding is used to search", "dense search"],
    ["RAPTOR [10]", "Passages are clustered and summarised, up to 3 levels, so search sees both detail and broad summaries", "tree per document"],
    ["GraphRAG [11]", "An LLM extracts entity-relation triples; entities named in the question are matched in the graph", "8,813 entities, 12,760 relations"]],
    header=["Method", "How it finds passages", "Built from"], size=15, row_h=0.95)
text(s, 0.5, 5.4, 9.0, 1.4, [
    L("Oracle coverage (†).  ", "GraphRAG indexes the gold-referenced documents plus a 2,000-passage sample, so it is not ranked against full-corpus systems.", 15, 0),
    L("RAPTOR summaries ", "were written by a different model (gpt-oss-20b) at index time only.", 15, 8)])

# ================================================================ 8 Self-checking and agentic
s = new_slide("Retrieval Methods (3/3): Checking and Agents",
    "TIME 1:15. Five methods that add checking or reasoning on top of dense retrieval. CRAG scores each retrieved passage for relevance; if the average falls "
    "below 0.5 it rewrites the query and searches again, and drops weak passages. Self-RAG retrieves sixteen passages, keeps up to eight relevant ones, then checks "
    "that the answer is supported and useful; an unsupported answer becomes a refusal. Adaptive-RAG uses a router that picks one of three routes: answer "
    "directly, search once, or split the question into two to four sub-questions. The multi-agent debate has three roles: a drafter answers from eight passages, "
    "an auditor lists problems, and a presiding judge writes the final answer. Program-of-Thought extracts the figures as JSON, writes a short pandas script and "
    "runs it in a sandbox with a ten-second limit. Be honest: CRAG, Self-RAG and Adaptive-RAG are prompt-based re-implementations, not the original trained "
    "components. We also kept two controls: closed-book with no retrieval, and Adaptive-RAG with its no-retrieval route switched off.")
table(s, 0.5, 2.1, [1.8, 7.2], [
    ["CRAG [12]", "Scores each passage; if the average relevance is below 0.5, rewrites the query and searches again; weak passages are dropped"],
    ["Self-RAG [13]", "Retrieves 16, keeps up to 8 relevant, then checks the answer is supported and useful; unsupported answers become refusals"],
    ["Adaptive-RAG [14]", "A router picks a route: answer directly, search once, or split into 2 to 4 sub-questions"],
    ["Multi-agent debate [15]", "A drafter answers from 8 passages, an auditor lists problems, a presiding judge writes the final answer"],
    ["Program-of-Thought [16]", "Extracts the figures as JSON, writes a pandas script and runs it in a sandbox (10 s limit)"]],
    header=["Method", "How it checks or reasons"], size=14, row_h=0.72)
text(s, 0.5, 6.05, 9.0, 0.8, [
    L("All start from dense retrieval. ", "Controls: closed-book (no retrieval) and Adaptive-RAG without its no-retrieval route. CRAG, Self-RAG and Adaptive-RAG are prompt-based re-implementations.", 13, 0)])

# ================================================================ 9 Measurement
s = new_slide("How We Measured",
    "TIME 1:00. We did not rely on one number. Accuracy comes from an independent judge, gpt-oss-120b, from a different model family than the generator, which "
    "sees the full retrieved context. Key-match is a judge-free rule: every key fact of the gold answer, for example 16.8 and 13.7, must appear in the answer. "
    "Evidence recall asks whether the retrieved passages themselves contain the needed facts; this separates retrieval failure from reasoning failure. We also "
    "track refusals, faithfulness, tokens, list-price cost per correct answer and latency. Because variants of one question are not independent, intervals come "
    "from a cluster bootstrap over base questions with 5,000 resamples, and pairwise tests use Holm correction. Finally, the automatic scores were checked "
    "against human labels: a 150-run audit and a fresh blind sample of 60 runs. A prompt revision was written down and its acceptance rule fixed before any run.")
table(s, 0.5, 2.15, [2.4, 6.6], [
    ["LLM judge [17]", "Is the answer correct? gpt-oss-120b, a different model family, sees the full retrieved context"],
    ["Key-match", "Judge-free: every key fact of the gold answer (e.g. 16.8 and 13.7) must appear in the answer"],
    ["Evidence recall", "Do the retrieved passages themselves contain the needed facts?"],
    ["Cost and effort", "Tokens, list-price cents per correct answer, latency; refusals and faithfulness"]],
    header=["Measure", "What it tells us"], size=15, row_h=0.62)
text(s, 0.5, 5.15, 9.0, 1.7, [
    L("Statistics.  ", "Cluster bootstrap over base questions (5,000 resamples) [18]; Holm-corrected paired tests [19].", 15, 0),
    L("Human check.  ", "A 150-run audit, then a fresh blind sample of 60 runs.", 15, 8),
    L("Pre-registered.  ", "The prompt revision and its acceptance rule were written before any run.", 15, 8)])
