"""v6: formal register (simple words, formal tone) on top of v5."""
s = open('build_deck5.py', encoding='utf8').read().replace('Capstone_Presentation_v5.pptx', 'Capstone_Presentation_v6.pptx')


def r(old, new):
    global s
    assert old in s, old[:90]
    s = s.replace(old, new)


def title(old, new):
    r('new_slide("%s",' % old, 'new_slide("%s",' % new)


# ---- titles
title("The Problem and Our Questions", "Problem Statement and Research Questions")
title("The Data We Built", "Corpus Description")
title("The Questions We Tested", "Question Sets")
title("Our Methodology", "Methodology")
title("Retrieval Methods (2/3): Smarter Indexes", "Retrieval Methods (2/3): Structured Indexes")
title("Retrieval Methods (3/3): Checking and Agents", "Retrieval Methods (3/3): Agents and Checks")
title("How We Measured", "Evaluation Metrics")
title("Why: Finding the Right Passage", "Role of Passage-Level Retrieval")
title("What Limited Each Design", "Limiting Factors of Each Design")
title("Can We Trust the Grader?", "Reliability of Automatic Grading")
title("Fixing the Remaining Errors: 85.5%", "Reducing the Remaining Errors: 85.5%")
title("We Also Built a Working System", "Working System")

# ---- slide 2
r('L("Hard documents.  ", "Company annual reports are long. One report has about 460 passages (pieces of 512 words), and the same tables repeat every year.", 16, 0)',
  'L("Long documents.  ", "A company annual report contains about 460 passages (text pieces of 512 words), and the same tables repeat every year.", 16, 0)')
r('L("Unfair comparisons.  ", "RAG [1] lets an AI answer from documents. Earlier studies compared RAG designs while also changing the search, prompt, model and grader.", 16, 8)',
  'L("Inconsistent comparisons.  ", "Retrieval-augmented generation (RAG) [1] lets an AI answer questions from retrieved documents. Earlier studies changed the search method, prompt, model and grader together.", 16, 8)')
r('L("No Indian benchmark.  ", "So nobody knows if the design itself helps. No fair comparison exists for Indian company and regulator reports [2], [3].", 16, 8)',
  'L("Research gap.  ", "The effect of the design itself therefore remains unknown, and no controlled comparison exists for Indian company and regulator reports [2], [3].", 16, 8)')
r('"Are complex RAG and agent designs more accurate than a simple search?"', '"Are complex RAG and agent-based designs more accurate than simple retrieval?"')
r('"How much of the accuracy is explained by finding the right passage?"', '"How much of the accuracy is explained by retrieving the correct passage?"')
r('"How much does each design cost for every correct answer?"', '"What is the cost of each design per correct answer?"')
r('"Do the designs cope with noisy questions, and can we trust automatic grading?"', '"Are the designs robust to noisy questions, and is automatic grading reliable?"')
r('"Do the results stay true with another model and new questions?"', '"Do the results hold with another model and with new questions?"')

# ---- slide 3
r('"We split every document into passages of 512 words. Tables were kept as plain text."', '"Each document was split into passages of 512 words. Tables were kept as plain text."')

# ---- slide 4
r('"We wrote 103 questions and checked every answer against the source document. 83 are the core questions: they have an answer in the documents. 14 need no document and 6 have no answer."',
  '"We wrote 103 questions and verified every answer against the source document. Of these, 83 are core questions that can be answered from the documents. Fourteen need no document and six cannot be answered."')
r('"The 83 core questions ask for numbers (21), facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4)."',
  '"The core questions cover numerical values (21), single facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4)."')
r('P("356 tricky versions", 22, True, RED)', 'P("356 perturbed versions", 22, True, RED)')
r('"To test robustness, we added one extra sentence to 89 questions. The correct answer does not change. This gave 356 versions."',
  '"To test robustness, we appended four different sentences to each of 89 questions without changing the correct answer. This produced 356 versions."')
r('"The four sentences are a distracting note, a conflicting remark, an unrelated question and a misleading hint."',
  '"The four sentences are a distractor, a conflicting remark, an unrelated question and a misleading hint."')
r('P("58 extra questions", 22, True, RED, before=24)', 'P("58 held-out questions", 22, True, RED, before=24)')
r('"We wrote these after the main results, to test new questions. We never used them to design or tune anything."',
  '"We wrote these after the main results to test unseen questions. They were never used to design or tune any system."')

# ---- slide 5
r('("Parse and chunk", "481 documents became 141,606 passages.")', '("Parse and chunk", "481 documents were split into 141,606 passages.")')
r('("Build indexes", "We built the search structures from the same passages.")', '("Build indexes", "Search indexes were built from the same passages.")')
r('("Questions", "103 reference, 356 tricky and 58 extra questions.")', '("Questions", "103 reference, 356 perturbed and 58 held-out questions.")')
r('("Run", "11 designs and 2 comparison systems answer every question.")', '("Run", "11 designs and 2 control systems answer every question.")')
r('("Score", "An AI judge, a key-fact check and a search check.")', '("Score", "An AI judge, a key-fact rule and a retrieval check.")')
r('("Validate", "We checked the scores against human labels.")', '("Validate", "Scores were checked against human labels.")')
r('P("Every system gets the same", 14, True, RED, align=PP_ALIGN.CENTER)', 'P("Identical for every system", 14, True, RED, align=PP_ALIGN.CENTER)')
r('"same company and year filter  |  same 8 passages  |  same answer-writing AI (Qwen 3.8 27B)  |  same prompt  |  same judge"',
  '"same company and year filter  |  same 8 passages  |  same answer-generating model (Qwen 3.8 27B)  |  same prompt  |  same judge"')
r('"In our first test, each design had its own prompt. Adaptive-RAG looked better than dense retrieval (57.5% vs 42.5%) only because it could skip the search and so rarely said \\"I do not know\\". Without shared rules, we would be comparing prompts, not designs."',
  '"In our first test, each design used its own prompt. Adaptive-RAG appeared better than dense retrieval (57.5% vs 42.5%) only because it could skip retrieval and therefore rarely refused to answer. Without shared rules, the comparison would be between prompts, not designs."')

# ---- slide 6
r('"Matches the words in the question. Rarer words count more."', '"Matches the words of the question with each passage. Rarer words receive more weight."')
r('"Turns the question and each passage into a list of numbers. It ranks passages whose numbers are closest in meaning."',
  '"Converts the question and each passage into a vector of numbers and ranks passages by similarity of meaning."')
r('"Takes the top 32 from each search and merges them. A second model reads the question with each passage and keeps the best 8."',
  '"Takes the top 32 results of each search and merges them. A cross-encoder model then reads the question with each passage and keeps the best 8."')
r('"BM25 answered 68.8% of the factual questions, which contain names and codes. Dense answered only 31.2%."',
  '"BM25 answered 68.8% of the factual questions, which contain names and codes. Dense retrieval answered only 31.2%."')
r('"On numerical questions it was the other way round: dense 71.4% and BM25 52.4%. The hybrid uses both."',
  '"On numerical questions the result was reversed: dense 71.4% and BM25 52.4%. The hybrid method combines both."')

# ---- slide 7
r('"The AI first writes an imaginary answer passage. We then search with that passage."', '"A language model first writes a hypothetical answer passage. The search then uses that passage."')
r('"Passages are grouped and summarised, then the summaries are grouped again (up to 3 levels). Search can use detail or summary."',
  '"Passages are grouped and summarised, and the summaries are grouped again (up to 3 levels). Search can use either detail or summary."')
r('"The AI builds a map of the companies, people and facts in the text and how they link. Search starts from the names in the question."',
  '"A language model builds a graph of the entities (companies, people, facts) in the text and their links. Search starts from the entities named in the question."')
r('"GraphRAG\'s map covers only the documents that hold the answers plus 2,000 other passages, so we do not rank it against the other systems."',
  '"The GraphRAG graph covers only the documents that contain the answers plus 2,000 other passages, so it is not ranked against the other systems."')

# ---- slide 8
r('"Fetches 16 passages and keeps up to 8 relevant ones. It then checks the answer is backed by them and useful, or refuses."',
  '"Retrieves 16 passages and keeps up to 8 relevant ones. It then checks that the answer is supported by them and useful; otherwise it refuses."')
r('"A first step picks one route: answer without searching, search once, or split the question into 2 to 4 parts."',
  '"A first step selects one route: answer without searching, search once, or split the question into 2 to 4 sub-questions."')
r('"Pulls the numbers out of the passages, writes a short Python program to calculate the answer, and runs it safely."',
  '"Extracts the numbers from the passages, writes a short Python program to calculate the answer and runs it in a safe environment."')
r('"All five start from dense search. "', '"All five start from dense retrieval. "')
r('"Two comparison systems: closed-book (answers with no search) and Adaptive-RAG with its no-search route turned off. We rebuilt CRAG, Self-RAG and Adaptive-RAG using prompts, not the original trained models."',
  '"Two control systems are used for reference: closed-book (no retrieval) and Adaptive-RAG without its no-retrieval route. CRAG, Self-RAG and Adaptive-RAG were re-implemented with prompts, not the original trained models."')

# ---- slide 9
r('"Checks if the answer is correct. We used gpt-oss-120b, an AI from a different family than the answer writer."',
  '"Checks whether the answer is correct. We used gpt-oss-120b, a model from a different family than the answer generator."')
r('"A simple rule: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI is involved."',
  '"A rule-based check: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI model is used."')
r('"Checks whether the passages found by the search contain the facts needed. This tests the search, not the writing."',
  '"Checks whether the retrieved passages contain the required facts. It evaluates retrieval, not answer writing."')
r('"We also record tokens, cost per correct answer, time, how often it refuses, and whether claims match the passages."',
  '"We also record tokens, cost per correct answer, time, refusal rate and faithfulness (whether claims are supported by the passages)."')
r('"We used bootstrap resampling (5,000 times) for confidence intervals [18] and Holm-corrected tests to avoid false positives [19]."',
  '"Bootstrap resampling (5,000 resamples) gave confidence intervals [18], and Holm-corrected tests controlled false positives [19]."')
r('"A person checked 150 runs, then a new blind sample of 60 runs."', '"A human annotator labelled 150 answers, then a new blind sample of 60 answers."')
r('"We wrote down our prompt change, and when we would accept it, before running it."', '"The prompt revision and its acceptance criteria were recorded before it was run."')

# ---- slide 10
r('"No complex design beat the dense retriever it is built on. GraphRAG covers only some documents (\\u2020)."'.replace('\\u2020', '†'),
  '"No complex design outperformed the dense retriever it is built on. † GraphRAG covers only part of the corpus."')

# ---- slide 11
r('"correlation of accuracy with finding the right passage"', '"correlation between accuracy and retrieving the correct passage"')
r('"correlation of accuracy with finding the right document"', '"correlation between accuracy and retrieving the correct document"')
r('"Annual reports were the hardest. The hybrid answered 58.1% of them, but 91.3% of review-dataset questions and 92.3% of regulator questions."',
  '"Annual reports were the most difficult source. The hybrid answered 58.1% of their questions, compared with 91.3% for review datasets and 92.3% for regulator reports."')

# ---- slide 12
r('"It finds the page with the number (80% of needed facts retrieved)."', '"Retrieves the passage containing the number (80% of needed facts retrieved)."')
r('"Strong on exact names, but misleading added sentences change its ranking (accuracy fell 11.5 points)."',
  '"Strong on exact names, but misleading added sentences alter its ranking (accuracy fell 11.5 points)."')
r('"Matches meaning well, but misses names and identifiers (31.2% on factual questions)."', '"Captures meaning well, but misses names and identifiers (31.2% on factual questions)."')
r('"Their checking steps refused to answer 36.1% and 28.9% of answerable questions. The hybrid refused 10.8%."',
  '"Their checking steps refused 36.1% and 28.9% of answerable questions, compared with 10.8% for the hybrid."')
r('"It found the same evidence as dense but used three times the tokens."', '"Retrieved the same evidence as dense retrieval but used three times the tokens."')
r('"Code cannot fix a figure that was extracted wrongly."', '"Code cannot correct a figure that was extracted incorrectly."')
r('"Its summaries lose the exact figure a question needs."', '"Summaries omit the exact figure that a question requires."')
r('"It scored lowest even with extra document coverage."', '"Lowest accuracy, even though its graph covers the answer documents."')

# ---- slide 13
r('L("The judge made mistakes.  ", "It agreed with humans on 90% of all answers. But when we added an unrelated side question, it agreed only 45.8% of the time and marked correct answers as wrong.", 15, 0)',
  'L("Judge errors.  ", "The AI judge agreed with humans on 90% of all answers. When an unrelated side question was added, agreement fell to 45.8% because correct answers were marked wrong.", 15, 0)')
r('L("Our fix.  ", "We added a key-match rule with no AI judge. It matched 98.3% of 60 blind human labels.", 15, 10)',
  'L("Correction.  ", "We added a rule-based key-match check without an AI judge. It agreed with 98.3% of 60 blind human labels.", 15, 10)')
r('"We changed the prompt so side questions are answered separately, with the plan fixed in advance. Off-topic text fell from 57.0% to 9.4% of answers. It helped ten systems but broke Self-RAG (58.4% to 7.9%)."',
  '"The prompt was revised so that side questions are answered separately, using a plan fixed in advance. Off-topic text fell from 57.0% to 9.4% of answers. The revision helped ten systems but reduced Self-RAG from 58.4% to 7.9%."')
r('"Among the original systems, only BM25 lost accuracy significantly (11.5 points), when we added misleading hints."',
  '"Among the original systems, only BM25 lost accuracy significantly (11.5 points) when misleading hints were added."')
r('"Always check an automatic grader against human labels. Test self-checking parts on mixed questions."',
  '"An automatic grader should be validated against human labels, and self-checking components tested on mixed questions."')

# ---- slide 14
r('P("Where the misses were", 18, True, RED)', 'P("Source of the remaining errors", 18, True, RED)')
r('"We traced 189 needed facts. 146 reached the answer-writing AI."', '"We traced 189 required facts. 146 reached the answer-generating model."')
r('"43 did not. 24 were found but ranked 17th or lower. 16 were in the top 200 but not in the 64 we re-ranked. Only 3 were never found."',
  '"The other 43 did not. 24 were retrieved but ranked 17th or lower. 16 were in the top 200 results but not among the 64 re-ranked candidates. Only 3 were never retrieved."')
r('"42 of the 43 were numbers, and 23 came from annual reports. So the problem was ordering, not finding."',
  '"42 of the 43 were numerical facts, and 23 came from annual reports. The problem was therefore ordering, not retrieval."')
r('P("The fix [20]", 18, True, RED, before=14)', 'P("Proposed solution [20]", 18, True, RED, before=14)')
r('"We added one AI call that re-orders 64 candidate passages and sends the best 8 to the answer writer. The share of needed facts in those 8 rose from 0.807 to 0.964."',
  '"One language-model call re-orders 64 candidate passages and passes the best 8 to the answer generator. The share of required facts in those 8 rose from 0.807 to 0.964."')
r('"+10.8 points (statistically significant, p = 0.029). We built it after seeing the errors, so we report it separately."',
  '"+10.8 points (statistically significant, p = 0.029). This variant was designed after the error analysis and is therefore reported separately."')

# ---- slide 15
r('L("API.  ", "Other programs can use all 18 systems through one API.", 17, 0)', 'L("REST API.  ", "All 18 systems are available to other programs through one API.", 17, 0)')
r('"Ask a question, switch pipelines, or compare several side by side with sources."', '"Users can ask a question, switch between pipelines, or compare several side by side with sources."')
r('"A Streamlit page shows all the results."', '"A Streamlit page presents all the results."')

# ---- conclusion
r('"The design mattered less than the search underneath it. Hybrid search with a re-ranker answered 74.7% of questions, and no complex design beat the simple dense search it was built on."',
  '"The architecture mattered less than the retrieval beneath it. Hybrid retrieval with a re-ranker answered 74.7% of questions correctly, and no complex design outperformed the dense retrieval it was built on."')
r('"Accuracy followed whether the right passage was found (correlation 0.98), not just the right document (0.67)."',
  '"Accuracy followed whether the correct passage was retrieved (correlation 0.98), rather than only the correct document (0.67)."')
r('"Extra model calls raised the cost but not the accuracy. The debate cost 3.0 cents per correct answer, and the hybrid cost 0.9 cents."',
  '"Additional model calls increased the cost but not the accuracy. The debate cost 3.0 cents per correct answer, compared with 0.9 cents for the hybrid."')
r('"The AI judge was not reliable alone, but a simple rule that checks key facts agreed with 98.3% of human labels."',
  '"The AI judge was not reliable on its own, but a simple rule that checks key facts agreed with 98.3% of human labels."')
r('"The results held with a second answer-writing AI and on 58 new questions. One extra re-ranking step then raised accuracy to 85.5%."',
  '"The results held with a second answer-generating model and on 58 held-out questions. One additional re-ranking step then raised accuracy to 85.5%."')
r('"Limits: only 83 core questions, one main answer-writing AI and one human labeller."', '"Limitations: 83 core questions, one main answer-generating model and one human annotator."')
r('"Next steps: larger question sets, better table reading and Hindi reports."', '"Future work: larger question sets, improved table parsing and Hindi-language reports."')
r('"Choose the right passages first. Add reasoning later."', '"Retrieve the right passages first; add reasoning afterwards."')

r('text(s, 0.5, 4.2, 9.0, 2.6, [L(a + "   ", b, 17, 9) for a, b in rq])', 'text(s, 0.5, 4.5, 9.0, 2.4, [L(a + "   ", b, 17, 8) for a, b in rq])')
open('build_deck6.py', 'w', encoding='utf8').write(s)
print('ok')
