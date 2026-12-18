# ================================================================ 10 Results acc + cost
s = new_slide("Results: Accuracy and Cost",
    "TIME 1:15. Left chart: accuracy on the 83 core questions. Hybrid with the cross-encoder answered 74.7 percent correctly, with a 95 percent interval of 65 "
    "to 83. BM25 68.7, Adaptive-RAG 66.3, Dense 65.1, the debate 63.9, Self-RAG 62.7. The corrective, self-reflective, adaptive and debate designs landed between 59 "
    "and 66 percent: none beat the dense retriever they are built on. The closed-book control got 4.8 percent, so the generator did not memorise the benchmark. "
    "Right chart: cost per correct answer. Hybrid costs 0.9 US cents, BM25 0.8. The debate costs 3.0 cents because it uses about 23,000 tokens per question, three "
    "times a single call. Of 78 pairwise differences, 29 survive Holm correction, and with 83 questions gaps under about ten points between neighbours are not "
    "resolved, so we claim no strict ranking among overlapping systems. The hybrid does pay in time: a median 13.7 seconds because the re-ranker ran on a laptop CPU.")
acc = [("Hybrid + Re-ranker", 74.7), ("BM25", 68.7), ("Adaptive-RAG", 66.3), ("Dense", 65.1), ("Multi-agent debate", 63.9),
       ("Self-RAG", 62.7), ("HyDE", 61.4), ("CRAG", 59.0), ("Program-of-Thought", 54.2), ("RAPTOR", 47.0), ("GraphRAG", 34.9)]
cost = {"Hybrid + Re-ranker": 0.9, "BM25": 0.8, "Adaptive-RAG": 1.0, "Dense": 1.0, "Multi-agent debate": 3.0, "Self-RAG": 1.9,
        "HyDE": 1.1, "CRAG": 1.5, "Program-of-Thought": 1.3, "RAPTOR": 1.1, "GraphRAG": 1.6}
text(s, 0.5, 2.1, 4.6, 0.4, [P("Accuracy on 83 core questions (%)", 15, True, MUTE, align=PP_ALIGN.CENTER)])
text(s, 5.2, 2.1, 4.3, 0.4, [P("Cost per correct answer (US cents)", 15, True, MUTE, align=PP_ALIGN.CENTER)])
bar_chart(s, 0.4, 2.45, 4.7, 3.85, acc, {"Hybrid + Re-ranker"}, '0.0', 92)
bar_chart(s, 5.1, 2.45, 4.5, 3.85, [(k, cost[k]) for k, _ in acc], {"Hybrid + Re-ranker", "Multi-agent debate"}, '0.0', 3.9)
text(s, 0.5, 6.3, 9.0, 0.55, [P("None of the multi-call designs beat the dense retriever they build on. GraphRAG is oracle-covered (†).", 14, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 11 Scatter
s = new_slide("Why: Finding the Right Passage",
    "TIME 1:10. This chart explains the result. Each dot is one architecture. The horizontal axis is evidence recall: how much of the needed facts were in the "
    "retrieved passages. The vertical axis is accuracy. The dots lie almost on a line, a correlation of 0.98 across the seventeen retrieving systems. With "
    "document-level recall the correlation drops to 0.67, because every system except GraphRAG found the right report more than 90 percent of the time, yet "
    "evidence recall ranged from 0.39 for GraphRAG to 0.80 for the hybrid. Returning the right report is not returning the page that holds the number. "
    "Faithfulness stayed between 94.5 and 100 percent: the generator rarely invented figures, it usually lacked the passage it needed. Annual reports were the "
    "hardest source: the hybrid answered 58.1 percent of 43 annual-report questions, against 91.3 percent on review datasets and 92.3 percent on regulator questions.")
pts = {"Hybrid + Re-ranker": (0.801, 74.7), "BM25": (0.771, 68.7), "Dense": (0.693, 65.1), "HyDE": (0.681, 61.4), "RAPTOR": (0.512, 47.0),
       "GraphRAG": (0.392, 34.9), "CRAG": (0.639, 59.0), "Self-RAG": (0.675, 62.7), "Adaptive-RAG": (0.705, 66.3),
       "Multi-agent debate": (0.693, 63.9), "Program-of-Thought": (0.693, 54.2)}
xd = XyChartData(); ser = xd.add_series("Architectures")
for k, (a, b) in pts.items(): ser.add_data_point(a, b)
gf = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, Inches(0.4), Inches(2.15), Inches(5.9), Inches(4.6), xd)
ch = gf.chart; ch.has_legend = False; ch.has_title = False
ch.font.size = Pt(12); ch.font.name = FONT; ch.font.color.rgb = INK
va, ca = ch.value_axis, ch.category_axis
va.minimum_scale, va.maximum_scale = 20, 90; ca.minimum_scale, ca.maximum_scale = 0.3, 0.9
va.has_major_gridlines = False; ca.has_major_gridlines = False
va.has_title = True; va.axis_title.text_frame.text = "Accuracy (%)"
ca.has_title = True; ca.axis_title.text_frame.text = "Evidence recall (share of needed facts retrieved)"
for ax in (va, ca):
    for r in ax.axis_title.text_frame.paragraphs[0].runs: style_run(r, 12, True, MUTE)
sr = ch.plots[0].series[0]
sr.format.line.fill.background()
sr.marker.style = XL_MARKER_STYLE.CIRCLE; sr.marker.size = 11
sr.marker.format.fill.solid(); sr.marker.format.fill.fore_color.rgb = MID; sr.marker.format.line.fill.background()
labelled = {"Hybrid + Re-ranker": XL_LABEL_POSITION.LEFT, "GraphRAG": XL_LABEL_POSITION.ABOVE,
            "RAPTOR": XL_LABEL_POSITION.ABOVE, "Program-of-Thought": XL_LABEL_POSITION.RIGHT}
for idx, k in enumerate(pts):
    pt = sr.points[idx]
    if k == "Hybrid + Re-ranker":
        pt.marker.format.fill.solid(); pt.marker.format.fill.fore_color.rgb = RED
        pt.marker.style = XL_MARKER_STYLE.CIRCLE; pt.marker.size = 14
    if k in labelled:
        dlb = pt.data_label; dlb.position = labelled[k]
        tf = dlb.text_frame; tf.text = "Hybrid" if k == "Hybrid + Re-ranker" else k
        for r in tf.paragraphs[0].runs: style_run(r, 12, True, RED if k == "Hybrid + Re-ranker" else INK)
big(s, 6.5, 2.1, 3.0, "r = 0.98", "accuracy vs. finding the right passage", nsize=38, lsize=14)
big(s, 6.5, 3.55, 3.0, "r = 0.67", "accuracy vs. finding the right document", nsize=38, lsize=14, color=MUTE)
text(s, 6.5, 5.0, 3.0, 1.8, [P("Annual reports were hardest: the hybrid answered 58.1% of them, against 91.3% on review datasets and 92.3% on regulator questions.", 14)])

# ================================================================ 12 What went wrong
s = new_slide("What Limited Each Design",
    "TIME 1:10. Walk down the table. The hybrid wins because it finds the page with the number: evidence recall 0.80. BM25 is strong on exact names but its "
    "ranking is thrown by misleading words: its paired drop under adversarial variants was 11.5 points, the only significant one. Dense is weaker on identifiers. "
    "CRAG and Self-RAG were perfectly faithful, but their critics refused 36 and 29 percent of answerable questions, against 11 percent for BM25 and the hybrid: "
    "they acted as conservative filters, not as a source of extra correct answers. The debate used three times the tokens with the same evidence recall as dense. "
    "Program-of-Thought's code cannot fix a wrongly extracted figure. RAPTOR's summaries tend to drop the exact figure a disclosure question needs. GraphRAG "
    "stayed lowest even with oracle coverage.")
table(s, 0.5, 2.1, [2.1, 1.0, 5.9], [
    ["Hybrid + Re-ranker", "74.7%", "Finds the page with the number: evidence recall 0.80"],
    ["BM25", "68.7%", "Strong on exact names; misleading words shift its ranking (11.5-point drop)"],
    ["Dense", "65.1%", "Matches meaning, but weak on identifiers (31.2% on factual questions)"],
    ["CRAG, Self-RAG", "59.0%, 62.7%", "Critics refused 36.1% and 28.9% of answerable questions (hybrid: 10.8%)"],
    ["Multi-agent debate", "63.9%", "Same evidence as dense, three times the tokens"],
    ["Program-of-Thought", "54.2%", "Code cannot fix a wrongly extracted figure"],
    ["RAPTOR", "47.0%", "Summaries drop the exact figure a question needs"],
    ["GraphRAG †", "34.9%", "Lowest even with oracle coverage"]],
    header=["Design", "Accuracy", "What limited it"], size=14, row_h=0.56)

# ================================================================ 13 Grader
s = new_slide("Can We Trust the Grader?",
    "TIME 1:15. To test robustness we appended four kinds of sentence to the questions without changing the right answer. We then found the AI judge was unfair. It "
    "agreed with a human on 90 percent of ordinary runs, but on the irrelevant-question variant, where a correct answer also politely declines an unrelated side "
    "question, it agreed on only 45.8 percent: it marked correct answers wrong. So we added a judge-free key-match rule and checked it on a fresh blind sample of "
    "60 runs: it agreed with 98.3 percent. We then ran a prompt revision that we had pre-registered: off-topic text fell from 57.0 to 9.4 percent of runs and it "
    "helped ten systems, but it broke Self-RAG, whose support critic rejected the new side-question sentence in 88 of 89 runs, so its adjusted accuracy fell from 58.4 "
    "to 7.9 percent. Lesson: self-checking components must be tested on mixed requests. Under the corrected scoring only BM25 showed a significant drop.")
big(s, 6.4, 2.1, 3.1, "98.3%", "agreement of key-match with 60 blind human labels", nsize=48, lsize=14)
text(s, 0.5, 2.1, 5.8, 4.7, [
    L("The judge failed.  ", "It agreed with humans on 90% of runs overall, but on the irrelevant-question variant only 45.8%: it marked correct answers wrong.", 15, 0),
    L("Our fix.  ", "A judge-free key-match rule, validated on a fresh blind sample.", 15, 10),
    L("Prompt revision (pre-registered).  ", "Off-topic text fell from 57.0% to 9.4% of runs. It helped ten systems but broke Self-RAG (58.4% to 7.9%).", 15, 10),
    L("Robustness.  ", "Among the original systems only BM25 dropped significantly (11.5 points), on misleading hints.", 15, 10)])
callout(s, 6.4, 4.6, 3.1, 1.8, [P("Check automatic graders against human labels, and test self-checking parts on mixed requests.", 16, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 14 Hold up
s = new_slide("Do the Results Hold Up?",
    "TIME 0:50. We tested two things. First, a second generator: with gpt-oss-120b writing answers and Qwen judging, the hybrid scored 67.5 and BM25 65.1 percent "
    "and again led, and CRAG fell furthest from 59.0 to 42.2. Second, 58 held-out questions written after the main results. They were harder for every system, "
    "but not equally: systems built on dense retrieval lost 20 to 31 points, dense from 65.1 to 35.3, while BM25 lost only six, from 68.7 to 62.7. Retrieval-only "
    "measurements explain it: the extension leans towards exact identifiers and labels, where BM25 does better. On the combined 134 core questions the hybrid, at 68.7 "
    "percent, was significantly more accurate than every multi-call architecture after Holm correction.")
cd = CategoryChartData()
cd.categories = ["BM25", "HyDE", "Dense", "Adaptive-RAG", "Debate"]
cd.add_series("Original 83 questions", [68.7, 61.4, 65.1, 66.3, 63.9])
cd.add_series("Held-out questions", [62.7, 41.2, 35.3, 35.3, 33.3])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.4), Inches(2.1), Inches(5.9), Inches(4.7), cd)
ch = gf.chart; ch.has_title = False; ch.has_legend = True
from pptx.enum.chart import XL_LEGEND_POSITION
ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(12)
ch.font.size = Pt(12); ch.font.name = FONT; ch.font.color.rgb = INK
pl = ch.plots[0]; pl.gap_width = 60; pl.overlap = -5; pl.has_data_labels = True
pl.data_labels.number_format = '0'; pl.data_labels.number_format_is_linked = False
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END; pl.data_labels.font.size = Pt(12); pl.data_labels.font.bold = True
ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False; ch.value_axis.maximum_scale = 85; ch.value_axis.minimum_scale = 0
ch.category_axis.format.line.fill.background()
pl.series[0].format.fill.solid(); pl.series[0].format.fill.fore_color.rgb = MID
pl.series[1].format.fill.solid(); pl.series[1].format.fill.fore_color.rgb = RED
text(s, 6.5, 2.1, 3.0, 4.7, [
    L("Second generator.  ", "With gpt-oss-120b writing answers, hybrid (67.5%) and BM25 (65.1%) still led.", 14, 0),
    L("Held-out set.  ", "Dense-based systems lost 20 to 31 points; BM25 lost only 6.", 14, 10),
    L("Combined 134 questions.  ", "The hybrid (68.7%) beat every multi-call design significantly.", 14, 10)])

# ================================================================ 15 Best variant
s = new_slide("Fixing the Remaining Errors: 85.5%",
    "TIME 1:15. We then asked where the remaining errors came from. We traced every required fact of the 134 core questions through the 16-passage hybrid: 146 of 189 "
    "reached the generator. Of the 43 that did not, 24 were already in the 64-candidate pool but ranked below sixteen, 16 were in a retriever's top 200 but outside the "
    "pool, and only 3 were missing from both. Forty-two of the 43 were numeric facts and 23 were from annual reports. So the bottleneck was ordering candidates that "
    "were already found. The fix: one language-model re-ranking call over a pool of 64 passages, keeping the best eight. Evidence recall at eight passages rose from 0.807 "
    "to 0.964, and accuracy rose from 74.7 to 85.5 percent on the original questions and 83.6 percent on the combined 134. It beats the hybrid by 10.8 points, Holm p = 0.029. "
    "Be clear: this is a labelled variant, designed after seeing the failures, so we report it beside the original results; on the held-out set, which played no part in "
    "its design, evidence recall still rose from 0.598 to 0.794.")
text(s, 0.5, 2.1, 5.5, 4.7, [
    P("Where the misses were", 18, True, RED),
    P("146 of 189 required facts reached the generator.", 15, before=6),
    P("Of the 43 that did not, 24 were found but ranked below 16, 16 were in the retriever's top 200 but outside the pool, and only 3 were never found.", 15, before=6),
    P("42 of the 43 were numeric facts, 23 from annual reports: the problem was ordering, not finding.", 15, before=6),
    P("The fix [20]", 18, True, RED, before=14),
    P("One LLM re-ranking call over 64 candidates, top 8 to the generator. Evidence recall at 8 rose from 0.807 to 0.964.", 15, before=6)])
big(s, 6.2, 2.15, 3.3, "74.7%", "Hybrid + Re-ranker", nsize=44, lsize=14, color=MUTE)
text(s, 6.2, 3.45, 3.3, 0.7, [P("↓", 36, True, RED, align=PP_ALIGN.CENTER)], anchor=MSO_ANCHOR.MIDDLE)
big(s, 6.2, 4.15, 3.3, "85.5%", "with one LLM re-ranking call", nsize=48, lsize=14)
text(s, 6.2, 5.75, 3.3, 1.1, [P("+10.8 points (Holm p = 0.029). A labelled variant, never replacing the original results.", 13, True, MUTE, align=PP_ALIGN.CENTER)])

# ================================================================ 16 System
s = new_slide("We Also Built a Working System",
    "TIME 0:30. We also turned the research into a usable system. A FastAPI backend serves all 18 pipelines: the 11 architectures, 2 controls and 5 variants. The web chat "
    "lets a user ask a question, switch pipelines, or use Compare mode to run one question through several pipelines side by side, with sources shown. There is also a "
    "Streamlit dashboard for the results.")
s.shapes.add_picture(IMG, Inches(0.5), Inches(2.15), width=Inches(9.0))
text(s, 0.5, 5.2, 9.0, 1.5, [
    L("REST API  ", "serves all 18 pipelines.", 17, 0),
    L("Web chat  ", "ask a question, switch pipelines, or compare several side by side with sources shown.", 17, 8),
    L("Dashboard  ", "Streamlit view of all the results.", 17, 8)])

# ================================================================ 17 Conclusion
s = new_slide("Conclusion",
    "TIME 1:15. Answer the five research questions in one line each. RQ1: no, the hybrid beat every multi-call design. RQ2: passage-level recall explains almost all of the "
    "accuracy. RQ3: more calls cost more without being more accurate, 3.0 cents for the debate against 0.9 for the hybrid. RQ4: systems were mostly robust, but the judge "
    "alone was unreliable. RQ5: yes, the findings held, and the remaining errors were ranking errors that one re-ranking call mostly fixed. Limitations to state "
    "honestly: only 83 core questions, one main generator, one human annotator, GraphRAG with oracle coverage, and prompt-based re-implementations. Future work: larger "
    "question sets with several annotators, better table parsing, finance-tuned re-rankers, more generators, Hindi reports, and security before confidential data. "
    "Close with: choose the right passages first, add reasoning later.")
text(s, 0.5, 2.1, 9.0, 3.4, [
    L("RQ1  ", "No. Hybrid 74.7% beat every multi-call design (59.0% to 66.3%).", 16, 0),
    L("RQ2  ", "Finding the right passage explains almost all of it (r = 0.98, vs 0.67 for the document).", 16, 9),
    L("RQ3  ", "More calls cost more, not more accuracy: debate 3.0 cents vs hybrid 0.9 cents per correct answer.", 16, 9),
    L("RQ4  ", "Mostly robust; the judge alone was unreliable, key-match matched 98.3% of human labels.", 16, 9),
    L("RQ5  ", "Yes. Remaining errors were ranking errors; one re-ranking call lifts accuracy to 85.5%.", 16, 9)])
text(s, 0.5, 5.0, 4.4, 1.0, [P("Limits: 83 core questions, one main generator, one annotator.", 14, color=MUTE)])
text(s, 5.1, 5.0, 4.4, 1.0, [P("Next: bigger multi-annotator sets, table parsing, finance-tuned re-rankers, Hindi.", 14, color=MUTE)])
callout(s, 0.8, 6.0, 8.4, 0.75, [P("Choose the right passages first. Add reasoning later.", 20, True, RED, align=PP_ALIGN.CENTER)])


# ================================================================ 18-19 References
def refs_slide(title, items, start):
    s = new_slide(title, "References are listed in order of first appearance in the talk. No need to read them aloud.", title_size=30)
    paras = []
    for i, t_ in enumerate(items):
        paras.append(dict(runs=[dict(text=f"[{start + i}]  ", bold=True, color=RED), dict(text=t_)], size=12, before=0 if i == 0 else 5))
    text(s, 0.5, 2.05, 9.0, 4.8, paras)


refs_slide("References (1 of 2)", [
    "P. Lewis et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" NeurIPS 33, 2020.",
    "P. Islam, A. Kannappan, D. Kiela, R. Qian, N. Scherrer and B. Vidgen, \"FinanceBench: A new benchmark for financial question answering,\" arXiv:2311.11944, 2023.",
    "S. Kapoor, B. Stroebl, Z. S. Siegel, N. Nadgir and A. Narayanan, \"AI agents that matter,\" Trans. Mach. Learn. Res., 2025.",
    "S. Robertson and H. Zaragoza, \"The probabilistic relevance framework: BM25 and beyond,\" Found. Trends Inf. Retr., vol. 3, no. 4, pp. 333-389, 2009.",
    "V. Karpukhin et al., \"Dense passage retrieval for open-domain question answering,\" EMNLP, pp. 6769-6781, 2020.",
    "S. Xiao, Z. Liu, P. Zhang, N. Muennighoff, D. Lian and J.-Y. Nie, \"C-Pack: Packed resources for general Chinese embeddings,\" SIGIR '24, 2024.",
    "G. V. Cormack, C. L. A. Clarke and S. Buttcher, \"Reciprocal rank fusion outperforms Condorcet and individual rank learning methods,\" SIGIR, pp. 758-759, 2009.",
    "R. Nogueira and K. Cho, \"Passage re-ranking with BERT,\" arXiv:1901.04085, 2019.",
    "L. Gao, X. Ma, J. Lin and J. Callan, \"Precise zero-shot dense retrieval without relevance labels,\" ACL, pp. 1762-1777, 2023.",
    "P. Sarthi et al., \"RAPTOR: Recursive abstractive processing for tree-organized retrieval,\" ICLR, 2024."], 1)
refs_slide("References (2 of 2)", [
    "D. Edge et al., \"From local to global: A graph RAG approach to query-focused summarization,\" arXiv:2404.16130, 2024.",
    "S.-Q. Yan, J.-C. Gu, Y. Zhu and Z.-H. Ling, \"Corrective retrieval augmented generation,\" arXiv:2401.15884, 2024.",
    "A. Asai, Z. Wu, Y. Wang, A. Sil and H. Hajishirzi, \"Self-RAG: Learning to retrieve, generate, and critique through self-reflection,\" ICLR, 2024.",
    "S. Jeong, J. Baek, S. Cho, S. J. Hwang and J. Park, \"Adaptive-RAG: Learning to adapt retrieval-augmented large language models through question complexity,\" NAACL, pp. 7036-7050, 2024.",
    "Y. Du, S. Li, A. Torralba, J. B. Tenenbaum and I. Mordatch, \"Improving factuality and reasoning in language models through multiagent debate,\" ICML, 2024.",
    "W. Chen, X. Ma, X. Wang and W. W. Cohen, \"Program of thoughts prompting: Disentangling computation from reasoning for numerical reasoning tasks,\" Trans. Mach. Learn. Res., 2023.",
    "L. Zheng et al., \"Judging LLM-as-a-judge with MT-Bench and Chatbot Arena,\" NeurIPS 36 Datasets and Benchmarks, 2023.",
    "B. Efron, \"Bootstrap methods: Another look at the jackknife,\" Ann. Statist., vol. 7, no. 1, pp. 1-26, 1979.",
    "S. Holm, \"A simple sequentially rejective multiple test procedure,\" Scand. J. Statist., vol. 6, no. 2, pp. 65-70, 1979.",
    "W. Sun et al., \"Is ChatGPT good at search? Investigating large language models as re-ranking agents,\" EMNLP, pp. 14918-14937, 2023."], 11)

# ================================================================ 20 Thank you
s = new_slide("Thank You",
    "TIME 0:15 then questions. Thank the panel and Dr. Siba Panda. See the plan document for likely questions.", title_size=38)
text(s, 1.0, 3.0, 8.0, 1.2, [P("Questions?", 44, True, RED, align=PP_ALIGN.CENTER)], anchor=MSO_ANCHOR.MIDDLE)
text(s, 1.0, 4.6, 8.0, 1.5, [
    P("Ojas Sharma (E004)    Shamika Daga (E024)    Tanusha Daga (E025)", 17, True, INK, align=PP_ALIGN.CENTER),
    P("Project Mentor: Dr. Siba Panda, Head of Department, Data Science", 16, False, INK, align=PP_ALIGN.CENTER, before=8)])

prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
