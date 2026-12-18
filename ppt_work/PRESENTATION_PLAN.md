# 15-minute presentation plan (v7)

Deck: `Capstone_Presentation_v7.pptx` (19 slides, NMIMS template). Each slide's Notes (View > Notes) holds the full speaking script and its target time.
Earlier versions (`..._Does_Architecture_Matter.pptx`, `..._v2.pptx`, `..._v3.pptx`, `..._v4.pptx`, `..._v5.pptx`, `..._v6.pptx`) are kept.

| # | Slide | Time | Say this |
|---|---|---|---|
| 1 | Title | 0:20 | Does the design of the AI system matter, or is something simpler more important? |
| 2 | Problem and 5 questions | 0:50 | Long, repetitive filings; unfair past comparisons; five research questions. |
| 3 | The data | 0:35 | 481 documents, 141,606 passages. |
| 4 | The questions | 0:45 | 103 gold (83 core), 356 adversarial variants, 58 held-out. |
| 5 | Methodology | 1:15 | Six steps, one shared set of rules. The Adaptive-RAG story. |
| 6 | Retrieval 1/3: BM25, Dense, Hybrid | 1:00 | Words vs meaning vs both plus a cross-encoder. |
| 7 | Retrieval 2/3: HyDE, RAPTOR, GraphRAG | 1:00 | Imaginary-answer search, summary trees, entity map. |
| 8 | Retrieval 3/3: CRAG, Self-RAG, Adaptive, Debate, PoT | 1:15 | How each checks or reasons. |
| 9 | How we measured | 1:00 | Judge, key-match, evidence recall, cost; statistics; human checks. |
| 10 | Results: accuracy and cost | 1:15 | Hybrid 74.7% at 0.9 cents; debate 63.9% at 3.0 cents. |
| 11 | Why: finding the right passage | 1:10 | r = 0.98 vs 0.67; annual reports hardest. |
| 12 | What limited each design | 1:10 | One line per design. |
| 13 | Can we trust the grader? | 1:15 | Judge unfair on side questions; key-match 98.3%; prompt revision. |
| 14 | Fixing the remaining errors | 1:15 | Ordering errors; one re-rank call gives 85.5%. |
| 15 | Working system | 0:30 | API, web chat with Compare mode, dashboard. |
| 16 | Conclusion | 1:15 | Five points in full sentences, each answers one research question. |
| 17-18 | References | 0:00 | Not read aloud. |
| 19 | Thank you | 0:15 | Questions. |

Total about 15:00 if you read each script at a steady pace.

The old "Do the results hold up?" slide was removed. Its evidence (second generator, held-out questions) is now in conclusion point 5 and in that slide's Notes.

## Plain words to use
- "Passage" = a chunk of about 512 words from a report.
- "Evidence recall" = how many of the needed facts the retrieved passages contained.
- "Re-ranker" = a model that re-sorts retrieved passages from best to worst.
- "Refusal" = the system answering "Insufficient documentation".

## Likely questions and short answers
1. **Why is the hybrid best?** It finds the page with the number most often (evidence recall 0.80 vs 0.69 dense, 0.39 GraphRAG).
2. **Why did CRAG, Self-RAG and the debate not help?** Their critics refused 36.1% and 28.9% of answerable questions (hybrid 10.8%), and more calls did not retrieve better passages.
3. **Is 83 questions enough?** Gaps under about 10 points between neighbours are not resolved. It is a stated limitation.
4. **Did the results hold?** Yes: with gpt-oss-120b as generator the hybrid (67.5%) and BM25 (65.1%) still led. On 58 held-out questions dense-based systems lost 20 to 31 points and BM25 lost 6, because that set favours exact identifiers. On the combined 134 questions the hybrid (68.7%) beat every multi-call design significantly.
5. **Is the 85.5% variant fair?** It was designed after the failure analysis, so it is a labelled variant reported beside the originals. On the held-out set its evidence recall still rose from 0.598 to 0.794.
6. **How do you know the grading is right?** Key-match agreed with 98.3% of a fresh blind sample of 60 runs (one annotator, stated as a limitation).
7. **Are CRAG and Self-RAG the originals?** No. They are prompt-based re-implementations under shared controls.
8. **Why is GraphRAG not ranked?** Its graph covers only the gold documents plus a 2,000-passage sample (extra coverage, marked with a dagger).
9. **What is the multi-agent part?** The debate pipeline: drafter, auditor, presiding judge. 63.9% at 3.0 cents per correct answer.
10. **Is it deployed?** No. Backend, web chat and dashboard run locally.
