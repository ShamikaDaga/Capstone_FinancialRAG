s = open('build_deck3.py', encoding='utf8').read()
s = s[s.index('# ================================================================ 1 Title'):]
a = s.index("# ================================================================ 14 Hold up")
b = s.index("# ================================================================ 15 Best variant")
s = s[:a] + s[b:]


def r(old, new):
    global s
    assert old in s, old[:80]
    s = s.replace(old, new)


# slide 2
r('"An annual report gives about 460 passages, and the same tables repeat across five years of filings."', '"Annual reports are long. One report has about 460 passages, and the same tables repeat for five years."')
r('"Each RAG design [1] is tested with its own retriever, prompt, model and grader."', '"Earlier studies tested each RAG design [1] with a different retriever, prompt, model and grader."')
r('"No controlled study compares RAG designs on annual, BRSR and regulator reports, with cost [2], [3]."', '"No fair comparison exists for Indian annual, BRSR and regulator reports, and cost is rarely reported [2], [3]."')
r('"Do elaborate RAG and agent designs beat single-pass retrieval?"', '"Are complex RAG and agent designs more accurate than a simple search?"')
r('"How much of the accuracy does finding the right passage explain?"', '"How much of the accuracy is explained by finding the right passage?"')
r('"What does each design cost per correct answer?"', '"How much does each design cost for every correct answer?"')
r('"How robust are they, and can automatic grading be trusted?"', '"Are the designs robust, and can we trust automatic grading?"')
r('"Do the findings hold with another model and unseen questions?"', '"Do the results stay true with another model and new questions?"')
# slide 3
r('"PDFs with PyMuPDF, spreadsheets with pandas, tables kept as flattened text."', '"We read PDFs with PyMuPDF and spreadsheets with pandas. Tables were kept as plain text."')
r('"NIFTY-50 companies, about 5 fiscal years each"', '"NIFTY-50 companies, about five years each"')
# slide 4
r('P("83 core (answerable, need retrieval), 14 need no retrieval, 6 unanswerable.", 17, before=8)', 'P("We wrote 103 questions and checked every answer against the source. 83 are core questions: they can be answered and need retrieval. 14 need no retrieval and 6 cannot be answered.", 16, before=8)')
r('P("Numerical 21, Factual 16, Multi-hop 10, Corporate review 21, Regulatory 11, BRSR 4.", 17, before=12)', 'P("The types are numerical (21), factual (16), multi-hop (10), corporate review (21), regulatory (11) and BRSR (4).", 16, before=12)')
r('P("Example: RBI\'s Financial Stability Report asks for the banking system\'s capital ratios. The answer needs both 16.8 per cent and 13.7 per cent, checked against the source.", 16, before=14, color=MUTE)', 'P("Example: one question asks for the banking system\'s capital ratios in an RBI report. The answer needs both 16.8 per cent and 13.7 per cent.", 15, before=14, color=MUTE)')
r('P("Four sentences that leave the answer unchanged were added to 89 questions:", 17, before=8)', 'P("We added one extra sentence to 89 questions. The correct answer stays the same. That gives 356 variants.", 16, before=8)')
r('P("a distractor, a conflicting remark, an irrelevant question, a misleading hint.", 17, before=6, color=MUTE)', 'P("The four kinds are a distractor, a conflicting remark, an irrelevant question and a misleading hint.", 16, before=8, color=MUTE)')
r('P("Written after the main results and never used to design anything.", 17, before=8)', 'P("We wrote 58 more questions after the main results. We never used them to design anything.", 16, before=8)')
# slide 5
r('("Parse and chunk", "481 documents into 141,606 passages.")', '("Parse and chunk", "We cut 481 documents into 141,606 passages.")')
r('("Shared indexes", "BM25, dense, RAPTOR and graph from the same passages.")', '("Shared indexes", "Every index uses the same passages.")')
r('("Run", "11 designs and 2 controls: 12,317 scored runs.")', '("Run", "11 designs and 2 controls answered every question.")')
r('("Score", "Judge, key-match, evidence recall, cost.")', '("Score", "We used a judge, key-match, evidence recall and cost.")')
r('("Validate", "Human labels, bootstrap, Holm tests.")', '("Validate", "We checked the scores against human labels.")')
r('P("Identical for every system", 14, True, RED, align=PP_ALIGN.CENTER)', 'P("Every system gets the same", 14, True, RED, align=PP_ALIGN.CENTER)')
r('"company and fiscal-year scoping  |  8 passages  |  Qwen 3.8 27B, temperature 0  |  one grounding and abstention prompt  |  independent judge"', '"company and year filter  |  8 passages  |  Qwen 3.8 27B, temperature 0  |  one prompt and refusal rule  |  independent judge"')
r('"With a separate prompt per architecture, Adaptive-RAG seemed to lead dense retrieval (57.5% vs 42.5%) only because its no-retrieval route escaped a strict refusal rule. Without a shared abstention policy, we would be comparing prompts, not architectures."', '"In our first test, each design had its own prompt. Adaptive-RAG looked better than dense retrieval (57.5% vs 42.5%) only because it skipped retrieval and avoided a strict refusal rule. Without shared rules, we would be comparing prompts, not designs."')
# slide 6
r('"Ranks passages by matching the question\'s words; rarer words count more"', '"Matches the words in the question. Rarer words count more."')
r('"Turns the question and passages into 384-number vectors and ranks by similarity of meaning"', '"Turns the question and passages into number vectors. It ranks by similar meaning."')
r('"Takes the top 32 of each, merges the rankings (RRF), then a cross-encoder re-reads each pair and keeps the best 8"', '"Takes the top 32 from each search and merges them. A cross-encoder then re-reads each pair and keeps the best 8."')
r('L("Exact words vs meaning.  ", "BM25 answered 68.8% of factual questions (names, identifiers) vs 31.2% for dense.", 16, 0)', 'L("Exact words versus meaning.  ", "BM25 answered 68.8% of factual questions, which use names and identifiers. Dense answered only 31.2%.", 16, 0)')
r('"On numerical questions the order flipped: dense 71.4% vs BM25 52.4%. The hybrid uses both."', '"On numerical questions it was the other way round: dense 71.4% and BM25 52.4%. The hybrid uses both."')
r('"Every method filters by the company and fiscal year named in the question."', '"Every method first filters by the company and year in the question."')
# slide 7
r('"An LLM writes a hypothetical passage that answers the question; its embedding is used to search"', '"The AI first writes an imaginary answer passage. We then search with that passage."')
r('"Passages are clustered and summarised, up to 3 levels, so search sees both detail and broad summaries"', '"Passages are grouped and summarised in up to 3 levels. Search can use detail or summaries."')
r('"An LLM extracts entity-relation triples; entities named in the question are matched in the graph"', '"The AI builds a map of entities and their links. We match the entities named in the question."')
r('L("Oracle coverage (†).  ", "GraphRAG indexes the gold-referenced documents plus a 2,000-passage sample, so it is not ranked against full-corpus systems.", 15, 0)', 'L("Extra coverage (†).  ", "GraphRAG covers only the gold documents plus a 2,000-passage sample, so we do not rank it against the other systems.", 15, 0)')
r('"were written by a different model (gpt-oss-20b) at index time only."', '"were written by a different model (gpt-oss-20b) while building the index."')
# slide 8
r('"Scores each passage; if the average relevance is below 0.5, rewrites the query and searches again; weak passages are dropped"', '"Scores every passage. If the average score is below 0.5, it rewrites the query and searches again."')
r('"Retrieves 16, keeps up to 8 relevant, then checks the answer is supported and useful; unsupported answers become refusals"', '"Fetches 16 passages and keeps up to 8. It then checks the answer is supported and useful, or refuses."')
r('"A router picks a route: answer directly, search once, or split into 2 to 4 sub-questions"', '"A router picks one route: answer directly, search once, or split the question into 2 to 4 parts."')
r('"A drafter answers from 8 passages, an auditor lists problems, a presiding judge writes the final answer"', '"A drafter answers from 8 passages. An auditor lists problems. A presiding judge writes the final answer."')
r('"Extracts the figures as JSON, writes a pandas script and runs it in a sandbox (10 s limit)"', '"Pulls out the numbers as JSON, then writes and runs a short pandas script in a sandbox."')
r('"All start from dense retrieval. "', '"All five start from dense retrieval. "')
# slide 9
r('"Is the answer correct? gpt-oss-120b, a different model family, sees the full retrieved context"', '"Checks if the answer is correct. We used gpt-oss-120b, from a different model family."')
r('"Judge-free: every key fact of the gold answer (e.g. 16.8 and 13.7) must appear in the answer"', '"Checks that every key fact (for example 16.8 and 13.7) appears in the answer. No AI judge is used."')
r('"Do the retrieved passages themselves contain the needed facts?"', '"Checks whether the retrieved passages contain the needed facts."')
r('"Tokens, list-price cents per correct answer, latency; refusals and faithfulness"', '"We also record tokens, cost per correct answer, time, refusals and faithfulness."')
r('"Cluster bootstrap over base questions (5,000 resamples) [18]; Holm-corrected paired tests [19]."', '"We used a cluster bootstrap with 5,000 resamples [18] and Holm-corrected tests [19]."')
r('"A 150-run audit, then a fresh blind sample of 60 runs."', '"A person checked 150 runs, then a new blind sample of 60 runs."')
r('"The prompt revision and its acceptance rule were written before any run."', '"We wrote the prompt revision and its acceptance rule before running it."')
# slide 10
r('"None of the multi-call designs beat the dense retriever they build on. GraphRAG is oracle-covered (†)."', '"No complex design beat the dense retriever it is built on. GraphRAG covers only some documents (†)."')
# slide 11
r('"Annual reports were hardest: the hybrid answered 58.1% of them, against 91.3% on review datasets and 92.3% on regulator questions."', '"Annual reports were the hardest. The hybrid answered 58.1% of them, but 91.3% of review-dataset questions and 92.3% of regulator questions."')
# slide 12
r('"Finds the page with the number: evidence recall 0.80"', '"It finds the page with the number (evidence recall 0.80)."')
r('"Strong on exact names; misleading words shift its ranking (11.5-point drop)"', '"Strong on exact names, but misleading words change its ranking (11.5-point drop)."')
r('"Matches meaning, but weak on identifiers (31.2% on factual questions)"', '"Matches meaning well, but misses names and identifiers (31.2% on factual questions)."')
r('"Critics refused 36.1% and 28.9% of answerable questions (hybrid: 10.8%)"', '"Their critics refused 36.1% and 28.9% of answerable questions. The hybrid refused 10.8%."')
r('"Same evidence as dense, three times the tokens"', '"It found the same evidence as dense but used three times the tokens."')
r('"Code cannot fix a wrongly extracted figure"', '"Code cannot fix a figure that was extracted wrongly."')
r('"Summaries drop the exact figure a question needs"', '"Its summaries lose the exact figure a question needs."')
r('"Lowest even with oracle coverage"', '"It scored lowest even with extra document coverage."')
# slide 13
r('L("The judge failed.  ", "It agreed with humans on 90% of runs overall, but on the irrelevant-question variant only 45.8%: it marked correct answers wrong.", 15, 0)', 'L("The judge made mistakes.  ", "It agreed with humans on 90% of all runs. But on the irrelevant-question variant it agreed only 45.8%, and it marked correct answers as wrong.", 15, 0)')
r('L("Our fix.  ", "A judge-free key-match rule, validated on a fresh blind sample.", 15, 10)', 'L("Our fix.  ", "We added a key-match rule with no AI judge. It matched 98.3% of 60 blind human labels.", 15, 10)')
r('L("Prompt revision (pre-registered).  ", "Off-topic text fell from 57.0% to 9.4% of runs. It helped ten systems but broke Self-RAG (58.4% to 7.9%).", 15, 10)', 'L("Prompt revision.  ", "We fixed it in advance. Off-topic text fell from 57.0% to 9.4% of runs. It helped ten systems but broke Self-RAG (58.4% to 7.9%).", 15, 10)')
r('"Among the original systems only BM25 dropped significantly (11.5 points), on misleading hints."', '"Among the original systems, only BM25 dropped significantly (11.5 points), on misleading hints."')
r('"Check automatic graders against human labels, and test self-checking parts on mixed requests."', '"Always check an automatic grader against human labels. Test self-checking parts on mixed questions."')
# slide 14 (fixing errors)
r('P("146 of 189 required facts reached the generator.", 15, before=6)', 'P("146 of 189 needed facts reached the generator.", 15, before=6)')
r('P("Of the 43 that did not, 24 were found but ranked below 16, 16 were in the retriever\'s top 200 but outside the pool, and only 3 were never found.", 15, before=6)', 'P("43 did not. 24 were found but ranked below 16. 16 were in the top 200 but outside the pool. Only 3 were never found.", 15, before=6)')
r('P("42 of the 43 were numeric facts, 23 from annual reports: the problem was ordering, not finding.", 15, before=6)', 'P("42 of the 43 were numbers, and 23 came from annual reports. So the problem was ordering, not finding.", 15, before=6)')
r('P("One LLM re-ranking call over 64 candidates, top 8 to the generator. Evidence recall at 8 rose from 0.807 to 0.964.", 15, before=6)', 'P("We added one LLM re-ranking call over 64 candidates and sent the top 8 to the generator. Evidence recall at 8 rose from 0.807 to 0.964.", 15, before=6)')
r('"+10.8 points (Holm p = 0.029). A labelled variant, never replacing the original results."', '"+10.8 points (Holm p = 0.029). It is a labelled variant and never replaces the original results."')
# system
r('L("REST API  ", "serves all 18 pipelines.", 17, 0)', 'L("REST API.  ", "One API serves all 18 pipelines.", 17, 0)')
r('L("Web chat  ", "ask a question, switch pipelines, or compare several side by side with sources shown.", 17, 8)', 'L("Web chat.  ", "Ask a question, switch pipelines, or compare several side by side with sources.", 17, 8)')
r('L("Dashboard  ", "Streamlit view of all the results.", 17, 8)', 'L("Dashboard.  ", "A Streamlit page shows all the results.", 17, 8)')
# conclusion
a = s.index('text(s, 0.5, 2.1, 9.0, 3.4, [\n    L("RQ1  "')
b = s.index('callout(s, 0.8, 6.0, 8.4, 0.75')
new = '''text(s, 0.5, 2.05, 9.0, 3.3, [
    L("1.  ", "The design mattered less than the retrieval under it. A hybrid retriever with a re-ranker answered 74.7% of questions, and no complex design beat the dense retriever it was built on.", 15, 0),
    L("2.  ", "Accuracy followed whether the right passage was found (r = 0.98), not just the right document (r = 0.67).", 15, 7),
    L("3.  ", "Extra model calls raised the cost but not the accuracy. The debate cost 3.0 cents per correct answer, and the hybrid cost 0.9 cents.", 15, 7),
    L("4.  ", "The AI judge was not reliable alone, but a simple key-match rule agreed with 98.3% of human labels.", 15, 7),
    L("5.  ", "The results held with a second model and on 58 new questions. One extra re-ranking call then raised accuracy to 85.5%.", 15, 7)])
text(s, 0.5, 5.4, 4.4, 0.7, [P("Limits: we tested 83 core questions, one main model and one human annotator.", 13, color=MUTE)])
text(s, 5.1, 5.4, 4.4, 0.7, [P("Next steps: larger question sets, better table reading and Hindi reports.", 13, color=MUTE)])
'''
s = s[:a] + new + s[b:]
r('callout(s, 0.8, 6.0, 8.4, 0.75', 'callout(s, 0.8, 6.1, 8.4, 0.7')
r('"TIME 1:15. Answer the five research questions in one line each. RQ1: no', '"TIME 1:15. Each numbered point answers one research question: point 1 is RQ1 through point 5 is RQ5. In detail: RQ1: no')
r('RQ5: yes, the findings held, and the remaining errors', 'RQ5: yes, the findings held. With gpt-oss-120b as generator the hybrid scored 67.5 and BM25 65.1 percent and again led. On the 58 held-out questions dense-based systems lost 20 to 31 points while BM25 lost only six, because that set leans towards exact identifiers. The remaining errors')

head = ''.join(open('build_deck3.py', encoding='utf8').readlines()[:183]).replace('Capstone_Presentation_v3.pptx', 'Capstone_Presentation_v4.pptx')
open('build_deck4.py', 'w', encoding='utf8').write(head + s)
print("ok")
