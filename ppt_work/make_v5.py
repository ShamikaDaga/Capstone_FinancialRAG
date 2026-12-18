"""v5: make every sentence understandable to someone with no context (define terms, say what we did)."""
s = open('build_deck4.py', encoding='utf8').read().replace('Capstone_Presentation_v4.pptx', 'Capstone_Presentation_v5.pptx')


def r(old, new):
    global s
    assert old in s, old[:90]
    s = s.replace(old, new)


# ---- slide 2
r('"Annual reports are long. One report has about 460 passages, and the same tables repeat for five years."',
  '"Company annual reports are long. One report has about 460 passages (pieces of 512 words), and the same tables repeat every year."')
r('"Earlier studies tested each RAG design [1] with a different retriever, prompt, model and grader."',
  '"RAG [1] lets an AI answer from documents. Earlier studies compared RAG designs while also changing the search, prompt, model and grader."')
r('"No fair comparison exists for Indian annual, BRSR and regulator reports, and cost is rarely reported [2], [3]."',
  '"So nobody knows if the design itself helps. No fair comparison exists for Indian company and regulator reports [2], [3]."')
r('"Are the designs robust, and can we trust automatic grading?"', '"Do the designs cope with noisy questions, and can we trust automatic grading?"')

# ---- slide 3
r('["Annual reports", "253", "117,082", "NIFTY-50 companies, about five years each"]',
  '["Annual reports", "253", "117,082", "NIFTY-50 (India\'s 50 largest listed companies), about 5 years each"]')
r('["BRSR reports", "207", "20,215", "Sustainability reports of the same companies"]',
  '["BRSR reports", "207", "20,215", "Business Responsibility and Sustainability Reports, required by SEBI"]')
r('["Regulator reports", "17", "3,453", "RBI annual and Financial Stability Reports, SEBI, CCI"]',
  '["Regulator reports", "17", "3,453", "Reports of RBI, SEBI and the Competition Commission (CCI)"]')
r('["Review datasets", "4", "856", "AmbitionBox reviews, Top Indian Companies, start-up layoffs"]',
  '["Review datasets", "4", "856", "Employee reviews of companies (AmbitionBox) and start-up layoffs"]')
r('"We read PDFs with PyMuPDF and spreadsheets with pandas. Tables were kept as plain text."',
  '"We split every document into passages of 512 words. Tables were kept as plain text."')

# ---- slide 4
r('P("103 gold questions", 22, True, RED)', 'P("103 reference questions", 22, True, RED)')
r('"We wrote 103 questions and checked every answer against the source. 83 are core questions: they can be answered and need retrieval. 14 need no retrieval and 6 cannot be answered."',
  '"We wrote 103 questions and checked every answer against the source document. 83 are the core questions: they have an answer in the documents. 14 need no document and 6 have no answer."')
r('"The types are numerical (21), factual (16), multi-hop (10), corporate review (21), regulatory (11) and BRSR (4)."',
  '"The 83 core questions ask for numbers (21), facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4)."')
r('P("356 adversarial variants", 22, True, RED)', 'P("356 tricky versions", 22, True, RED)')
r('"We added one extra sentence to 89 questions. The correct answer stays the same. That gives 356 variants."',
  '"To test robustness, we added one extra sentence to 89 questions. The correct answer does not change. This gave 356 versions."')
r('"The four kinds are a distractor, a conflicting remark, an irrelevant question and a misleading hint."',
  '"The four sentences are a distracting note, a conflicting remark, an unrelated question and a misleading hint."')
r('P("58 held-out questions", 22, True, RED, before=24)', 'P("58 extra questions", 22, True, RED, before=24)')
r('"We wrote 58 more questions after the main results. We never used them to design anything."',
  '"We wrote these after the main results, to test new questions. We never used them to design or tune anything."')

# ---- slide 5
r('("Shared indexes", "Every index uses the same passages.")', '("Build indexes", "We built the search structures from the same passages.")')
r('("Questions", "103 gold, 356 adversarial, 58 held-out.")', '("Questions", "103 reference, 356 tricky and 58 extra questions.")')
r('("Run", "11 designs and 2 controls answered every question.")', '("Run", "11 designs and 2 comparison systems answered every question.")')
r('("Score", "We used a judge, key-match, evidence recall and cost.")', '("Score", "An AI judge, a key-fact check and a search check.")')
r('"company and year filter  |  8 passages  |  Qwen 3.8 27B, temperature 0  |  one prompt and refusal rule  |  independent judge"',
  '"same company and year filter  |  same 8 passages  |  same answer-writing AI (Qwen 3.8 27B)  |  same prompt  |  same judge"')
r('"In our first test, each design had its own prompt. Adaptive-RAG looked better than dense retrieval (57.5% vs 42.5%) only because it skipped retrieval and avoided a strict refusal rule. Without shared rules, we would be comparing prompts, not designs."',
  '"In our first test, each design had its own prompt. Adaptive-RAG looked better than dense retrieval (57.5% vs 42.5%) only because it could skip the search and so rarely said \\"I do not know\\". Without shared rules, we would be comparing prompts, not designs."')

# ---- slide 6
r('"Turns the question and passages into number vectors. It ranks by similar meaning."',
  '"Turns the question and each passage into a list of numbers. It ranks passages whose numbers are closest in meaning."')
r('"Takes the top 32 from each search and merges them. A cross-encoder then re-reads each pair and keeps the best 8."',
  '"Takes the top 32 from each search and merges them. A second model reads the question with each passage and keeps the best 8."')
r('"BM25 answered 68.8% of factual questions, which use names and identifiers. Dense answered only 31.2%."',
  '"BM25 answered 68.8% of the factual questions, which contain names and codes. Dense answered only 31.2%."')

# ---- slide 7
r('"Passages are grouped and summarised in up to 3 levels. Search can use detail or summaries."',
  '"Passages are grouped and summarised, then the summaries are grouped again (up to 3 levels). Search can use detail or summary."')
r('"The AI builds a map of entities and their links. We match the entities named in the question."',
  '"The AI builds a map of the companies, people and facts in the text and how they link. Search starts from the names in the question."')
r('L("Extra coverage (†).  ", "GraphRAG covers only the gold documents plus a 2,000-passage sample, so we do not rank it against the other systems.", 15, 0)',
  'L("† Partial coverage.  ", "GraphRAG\'s map covers only the documents that hold the answers plus 2,000 other passages, so we do not rank it against the other systems.", 15, 0)')

# ---- slide 8
r('"Scores every passage. If the average score is below 0.5, it rewrites the query and searches again."',
  '"Scores how relevant each passage is. If the average is below 0.5, it rewrites the question and searches again."')
r('"Fetches 16 passages and keeps up to 8. It then checks the answer is supported and useful, or refuses."',
  '"Fetches 16 passages and keeps up to 8 relevant ones. It then checks the answer is backed by them and useful, or refuses."')
r('"A router picks one route: answer directly, search once, or split the question into 2 to 4 parts."',
  '"A first step picks one route: answer without searching, search once, or split the question into 2 to 4 parts."')
r('"Pulls out the numbers as JSON, then writes and runs a short pandas script in a sandbox."',
  '"Pulls the numbers out of the passages, writes a short Python program to calculate the answer, and runs it safely."')
r('"All five start from dense retrieval. "', '"All five start from dense search. "')
r('"Controls: closed-book (no retrieval) and Adaptive-RAG without its no-retrieval route. CRAG, Self-RAG and Adaptive-RAG are prompt-based re-implementations."',
  '"Two comparison systems: closed-book (answers with no search) and Adaptive-RAG with its no-search route turned off. We rebuilt CRAG, Self-RAG and Adaptive-RAG using prompts, not the original trained models."')

# ---- slide 9
r('"Checks if the answer is correct. We used gpt-oss-120b, from a different model family."',
  '"Checks if the answer is correct. We used gpt-oss-120b, an AI from a different family than the answer writer."')
r('"Checks that every key fact (for example 16.8 and 13.7) appears in the answer. No AI judge is used."',
  '"A simple rule: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI is involved."')
r('"Checks whether the retrieved passages contain the needed facts."',
  '"Checks whether the passages found by the search contain the facts needed. This tests the search, not the writing."')
r('["Evidence recall", ', '["Evidence recall", ')
r('"We also record tokens, cost per correct answer, time, refusals and faithfulness."',
  '"We also record tokens, cost per correct answer, time, how often it refuses, and whether claims match the passages."')
r('"We used a cluster bootstrap with 5,000 resamples [18] and Holm-corrected tests [19]."',
  '"We used bootstrap resampling (5,000 times) for confidence intervals [18] and Holm-corrected tests to avoid false positives [19]."')
r('"We wrote the prompt revision and its acceptance rule before running it."',
  '"We wrote down our prompt change, and when we would accept it, before running it."')

# ---- slide 11
r('"accuracy vs. finding the right passage"', '"correlation of accuracy with finding the right passage"')
r('"accuracy vs. finding the right document"', '"correlation of accuracy with finding the right document"')

# ---- slide 12
r('"It finds the page with the number (evidence recall 0.80)."', '"It finds the page with the number (80% of needed facts retrieved)."')
r('"Strong on exact names, but misleading words change its ranking (11.5-point drop)."',
  '"Strong on exact names, but misleading added sentences change its ranking (accuracy fell 11.5 points)."')
r('"Their critics refused 36.1% and 28.9% of answerable questions. The hybrid refused 10.8%."',
  '"Their checking steps refused to answer 36.1% and 28.9% of answerable questions. The hybrid refused 10.8%."')

# ---- slide 13
r('"It agreed with humans on 90% of all runs. But on the irrelevant-question variant it agreed only 45.8%, and it marked correct answers as wrong."',
  '"It agreed with humans on 90% of all answers. But when we added an unrelated side question, it agreed only 45.8% of the time and marked correct answers as wrong."')
r('"We fixed it in advance. Off-topic text fell from 57.0% to 9.4% of runs. It helped ten systems but broke Self-RAG (58.4% to 7.9%)."',
  '"We changed the prompt so side questions are answered separately, with the plan fixed in advance. Off-topic text fell from 57.0% to 9.4% of answers. It helped ten systems but broke Self-RAG (58.4% to 7.9%)."')
r('"Among the original systems, only BM25 dropped significantly (11.5 points), on misleading hints."',
  '"Among the original systems, only BM25 lost accuracy significantly (11.5 points), when we added misleading hints."')

# ---- slide 14
r('P("146 of 189 needed facts reached the generator.", 15, before=6)', 'P("We traced 189 needed facts. 146 reached the answer-writing AI.", 15, before=6)')
r('"43 did not. 24 were found but ranked below 16. 16 were in the top 200 but outside the pool. Only 3 were never found."',
  '"43 did not. 24 were found but ranked 17th or lower. 16 were in the top 200 but not in the 64 we re-ranked. Only 3 were never found."')
r('"We added one LLM re-ranking call over 64 candidates and sent the top 8 to the generator. Evidence recall at 8 rose from 0.807 to 0.964."',
  '"We added one AI call that re-orders 64 candidate passages and sends the best 8 to the answer writer. The share of needed facts in those 8 rose from 0.807 to 0.964."')
r('"+10.8 points (Holm p = 0.029). It is a labelled variant and never replaces the original results."',
  '"+10.8 points (statistically significant, p = 0.029). We built it after seeing the errors, so we report it separately."')

# ---- slide 15
r('L("REST API.  ", "One API serves all 18 pipelines.", 17, 0)', 'L("API.  ", "Other programs can use all 18 systems through one API.", 17, 0)')

# ---- conclusion
r('"The design mattered less than the retrieval under it. A hybrid retriever with a re-ranker answered 74.7% of questions, and no complex design beat the dense retriever it was built on."',
  '"The design mattered less than the search underneath it. Hybrid search with a re-ranker answered 74.7% of questions, and no complex design beat the simple dense search it was built on."')
r('"Accuracy followed whether the right passage was found (r = 0.98), not just the right document (r = 0.67)."',
  '"Accuracy followed whether the right passage was found (correlation 0.98), not just the right document (0.67)."')
r('"The AI judge was not reliable alone, but a simple key-match rule agreed with 98.3% of human labels."',
  '"The AI judge was not reliable alone, but a simple rule that checks key facts agreed with 98.3% of human labels."')
r('"The results held with a second model and on 58 new questions. One extra re-ranking call then raised accuracy to 85.5%."',
  '"The results held with a second answer-writing AI and on 58 new questions. One extra re-ranking step then raised accuracy to 85.5%."')
r('"Limits: we tested 83 core questions, one main model and one human annotator."', '"Limits: only 83 core questions, one main answer-writing AI and one human labeller."')

# slide 5 layout: give the step descriptions more room
r('callout(s, 0.5, 4.3, 9.0, 1.15, [', 'callout(s, 0.5, 4.65, 9.0, 1.05, [')
r('text(s, 0.5, 5.65, 9.0, 1.2, [\n    L("Why this matters.  "', 'text(s, 0.5, 5.8, 9.0, 1.1, [\n    L("Why this matters.  "')
r('("Parse and chunk", "We cut 481 documents into 141,606 passages.")', '("Parse and chunk", "481 documents became 141,606 passages.")')
r('("Run", "11 designs and 2 comparison systems answered every question.")', '("Run", "11 designs and 2 comparison systems answer every question.")')
open('build_deck5.py', 'w', encoding='utf8').write(s)
print('ok')
