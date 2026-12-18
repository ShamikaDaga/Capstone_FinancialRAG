"""v7: simple everyday words, proper (not casual) tone."""
s = open('build_deck6.py', encoding='utf8').read().replace('Capstone_Presentation_v6.pptx', 'Capstone_Presentation_v7.pptx')


def r(old, new):
    global s
    assert old in s, old[:90]
    s = s.replace(old, new)


def title(old, new):
    r('new_slide("%s",' % old, 'new_slide("%s",' % new)


# ---- titles
title("Problem Statement and Research Questions", "The Problem and Our Research Questions")
title("Corpus Description", "The Documents We Used")
title("Question Sets", "The Questions Used for Testing")
title("Methodology", "Our Method")
title("Retrieval Methods (1/3): Baselines", "Search Methods (1/3): Basic Methods")
title("Retrieval Methods (2/3): Structured Indexes", "Search Methods (2/3): Special Indexes")
title("Retrieval Methods (3/3): Agents and Checks", "Search Methods (3/3): Checks and Agents")
title("Evaluation Metrics", "How the Results Were Measured")
title("Role of Passage-Level Retrieval", "Why It Works: Finding the Right Passage")
title("Limiting Factors of Each Design", "What Held Each Design Back")
title("Reliability of Automatic Grading", "Can Automatic Grading Be Trusted?")
title("Working System", "The Working System")

# ---- slide 2
r('L("Long documents.  ", "A company annual report contains about 460 passages (text pieces of 512 words), and the same tables repeat every year.", 16, 0)',
  'L("Long documents.  ", "A company annual report has about 460 passages (pieces of text of 512 words), and the same tables appear again every year.", 16, 0)')
r('L("Inconsistent comparisons.  ", "Retrieval-augmented generation (RAG) [1] lets an AI answer questions from retrieved documents. Earlier studies changed the search method, prompt, model and grader together.", 16, 8)',
  'L("Unclear comparisons.  ", "Retrieval-augmented generation (RAG) [1] lets an AI answer questions using documents it finds. Earlier studies changed the search method, prompt, model and grader all at once.", 16, 8)')
r('L("Research gap.  ", "The effect of the design itself therefore remains unknown, and no controlled comparison exists for Indian company and regulator reports [2], [3].", 16, 8)',
  'L("What is missing.  ", "So the effect of the design alone is unknown, and no careful comparison exists for Indian company and regulator reports [2], [3].", 16, 8)')
r('"Are complex RAG and agent-based designs more accurate than simple retrieval?"', '"Are complex RAG and agent designs more accurate than a simple search?"')
r('"How much of the accuracy is explained by retrieving the correct passage?"', '"How much of the accuracy comes from finding the correct passage?"')
r('"What is the cost of each design per correct answer?"', '"How much does each design cost for each correct answer?"')
r('"Are the designs robust to noisy questions, and is automatic grading reliable?"', '"Do the designs still work with noisy questions, and can automatic grading be trusted?"')
r('"Do the results hold with another model and with new questions?"', '"Do the results stay the same with another model and with new questions?"')

# ---- slide 3
r('header=["Source", "Documents", "Passages", "Coverage"]', 'header=["Source", "Documents", "Passages", "Details"]')
r('L("Parsing.  "', 'L("Preparation.  "')

# ---- slide 4
r('"We wrote 103 questions and verified every answer against the source document. Of these, 83 are core questions that can be answered from the documents. Fourteen need no document and six cannot be answered."',
  '"We wrote 103 questions and checked every answer against the source document. Of these, 83 are core questions that can be answered from the documents. 14 need no document and 6 cannot be answered."')
r('"The core questions cover numerical values (21), single facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4)."',
  '"The core questions ask for numbers (21), single facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4)."')
r('P("356 perturbed versions", 22, True, RED)', 'P("356 changed versions", 22, True, RED)')
r('"To test robustness, we appended four different sentences to each of 89 questions without changing the correct answer. This produced 356 versions."',
  '"To test how well the systems cope with noise, we added four different sentences, one at a time, to each of 89 questions. The correct answer stayed the same. This gave 356 versions."')
r('"The four sentences are a distractor, a conflicting remark, an unrelated question and a misleading hint."',
  '"The four sentences are a distracting note, a conflicting remark, an unrelated question and a misleading hint."')
r('P("58 held-out questions", 22, True, RED, before=24)', 'P("58 new questions", 22, True, RED, before=24)')
r('"We wrote these after the main results to test unseen questions. They were never used to design or tune any system."',
  '"We wrote these after the main results. They were never used to build or adjust any system."')

# ---- slide 5
r('("Parse and chunk", "481 documents were split into 141,606 passages.")', '("Read and split", "481 documents were split into 141,606 passages.")')
r('("Questions", "103 reference, 356 perturbed and 58 held-out questions.")', '("Questions", "103 reference, 356 changed and 58 new questions.")')
r('("Score", "An AI judge, a key-fact rule and a retrieval check.")', '("Score", "An AI judge, a key-fact rule and a search check.")')
r('P("Identical for every system", 14, True, RED, align=PP_ALIGN.CENTER)', 'P("The same for every system", 14, True, RED, align=PP_ALIGN.CENTER)')
r('same answer-generating model (Qwen 3.8 27B)', 'same answer-writing model (Qwen 3.8 27B)')
r('"In our first test, each design used its own prompt. Adaptive-RAG appeared better than dense retrieval (57.5% vs 42.5%) only because it could skip retrieval and therefore rarely refused to answer. Without shared rules, the comparison would be between prompts, not designs."',
  '"In our first test, each design used its own prompt. Adaptive-RAG looked better than dense retrieval (57.5% vs 42.5%) only because it could skip the search and so rarely refused to answer. Without shared rules, we would be comparing prompts, not designs."')

# ---- slide 6
r('"Matches the words of the question with each passage. Rarer words receive more weight."', '"Matches the words of the question with each passage. Rarer words count more."')
r('"Converts the question and each passage into a vector of numbers and ranks passages by similarity of meaning."',
  '"Turns the question and each passage into a list of numbers, and ranks passages by how close their meaning is."')
r('"Takes the top 32 results of each search and merges them. A cross-encoder model then reads the question with each passage and keeps the best 8."',
  '"Takes the top 32 results of each search and merges them. A second model reads the question together with each passage and keeps the best 8."')
r('"On numerical questions the result was reversed: dense 71.4% and BM25 52.4%. The hybrid method combines both."',
  '"On questions about numbers the result was reversed: dense 71.4% and BM25 52.4%. The hybrid method combines both."')

# ---- slide 7
r('"A language model first writes a hypothetical answer passage. The search then uses that passage."', '"A language model first writes an example answer. The search then uses that example."')
r('"A language model builds a graph of the entities (companies, people, facts) in the text and their links. Search starts from the entities named in the question."',
  '"A language model builds a map of the companies, people and facts in the text and how they are linked. Search starts from the names in the question."')
r('"8,813 entities, 12,760 relations"', '"8,813 items, 12,760 links"')
r('"The GraphRAG graph covers only the documents that contain the answers plus 2,000 other passages, so it is not ranked against the other systems."',
  '"The GraphRAG map covers only the documents that contain the answers plus 2,000 other passages, so it is not ranked against the other systems."')

# ---- slide 8
r('"Retrieves 16 passages and keeps up to 8 relevant ones. It then checks that the answer is supported by them and useful; otherwise it refuses."',
  '"Finds 16 passages and keeps up to 8 relevant ones. It then checks that the answer is supported by them and useful; if not, it refuses."')
r('"A first step selects one route: answer without searching, search once, or split the question into 2 to 4 sub-questions."',
  '"A first step chooses one route: answer without searching, search once, or split the question into 2 to 4 smaller questions."')
r('"Extracts the numbers from the passages, writes a short Python program to calculate the answer and runs it in a safe environment."',
  '"Takes the numbers from the passages, writes a short Python program to calculate the answer and runs it in a safe setting."')
r('"All five start from dense retrieval. "', '"All five start from dense search. "')
r('"Two control systems are used for reference: closed-book (no retrieval) and Adaptive-RAG without its no-retrieval route. CRAG, Self-RAG and Adaptive-RAG were re-implemented with prompts, not the original trained models."',
  '"Two control systems are used for comparison: closed-book (no search) and Adaptive-RAG with its no-search route turned off. CRAG, Self-RAG and Adaptive-RAG were rebuilt using prompts, not the original trained models."')

# ---- slide 9
r('"Checks whether the answer is correct. We used gpt-oss-120b, a model from a different family than the answer generator."',
  '"Checks whether the answer is correct. We used gpt-oss-120b, a model from a different family than the one that writes the answers."')
r('"A rule-based check: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI model is used."',
  '"A simple rule: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI model is used."')
r('"Checks whether the retrieved passages contain the required facts. It evaluates retrieval, not answer writing."',
  '"Checks whether the passages found by the search contain the facts needed. It tests the search, not the writing."')
r('"We also record tokens, cost per correct answer, time, refusal rate and faithfulness (whether claims are supported by the passages)."',
  '"We also record tokens, cost per correct answer, time, how often the system refuses, and whether its claims are supported by the passages."')
r('"Bootstrap resampling (5,000 resamples) gave confidence intervals [18], and Holm-corrected tests controlled false positives [19]."',
  '"Repeated resampling (5,000 times, called bootstrap) gave confidence intervals [18]. Holm-corrected tests reduced false findings [19]."')
r('"A human annotator labelled 150 answers, then a new blind sample of 60 answers."', '"A person labelled 150 answers, then a new sample of 60 answers without seeing the scores."')
r('L("Pre-registered.  ", "The prompt revision and its acceptance criteria were recorded before it was run.", 15, 8)',
  'L("Planned in advance.  ", "The prompt change and the rule for accepting it were written down before it was run.", 15, 8)')

# ---- slide 10
r('"No complex design outperformed the dense retriever it is built on. † GraphRAG covers only part of the corpus."',
  '"No complex design did better than the dense search it is built on. † GraphRAG covers only part of the documents."')

# ---- slide 11
r('"correlation between accuracy and retrieving the correct passage"', '"correlation between accuracy and finding the correct passage"')
r('"correlation between accuracy and retrieving the correct document"', '"correlation between accuracy and finding the correct document"')
r('"Annual reports were the most difficult source.', '"Annual reports were the hardest source.')

# ---- slide 12
r('"Retrieves the passage containing the number (80% of needed facts retrieved)."', '"Finds the passage that contains the number (80% of needed facts found)."')
r('misleading added sentences alter its ranking', 'misleading added sentences change its ranking')
r('"Captures meaning well, but misses names and identifiers (31.2% on factual questions)."', '"Understands meaning well, but misses names and codes (31.2% on factual questions)."')
r('"Retrieved the same evidence as dense retrieval but used three times the tokens."', '"Found the same evidence as dense search but used three times the tokens."')
r('"Code cannot correct a figure that was extracted incorrectly."', '"Code cannot correct a number that was taken from the text wrongly."')
r('"Summaries omit the exact figure that a question requires."', '"Summaries leave out the exact figure that a question needs."')
r('"Lowest accuracy, even though its graph covers the answer documents."', '"Lowest accuracy, even though its map covers the answer documents."')

# ---- slide 13
r('L("Judge errors.  "', 'L("Judge mistakes.  "')
r('L("Correction.  ", "We added a rule-based key-match check without an AI judge. It agreed with 98.3% of 60 blind human labels.", 15, 10)',
  'L("Solution.  ", "We added a key-match rule that does not use an AI judge. It agreed with 98.3% of 60 blind human labels.", 15, 10)')
r('"The prompt was revised so that side questions are answered separately, using a plan fixed in advance. Off-topic text fell from 57.0% to 9.4% of answers. The revision helped ten systems but reduced Self-RAG from 58.4% to 7.9%."',
  '"We changed the prompt so that side questions are answered separately, using a plan made in advance. Off-topic text fell from 57.0% to 9.4% of answers. The change helped ten systems but lowered Self-RAG from 58.4% to 7.9%."')
r('"Among the original systems, only BM25 lost accuracy significantly (11.5 points) when misleading hints were added."',
  '"Among the original systems, only BM25 lost a significant amount of accuracy (11.5 points) when misleading hints were added."')
r('"An automatic grader should be validated against human labels, and self-checking components tested on mixed questions."',
  '"An automatic grader should be checked against human labels, and self-checking steps should be tested on mixed questions."')

# ---- slide 14
r('P("Source of the remaining errors", 18, True, RED)', 'P("Where the remaining errors came from", 18, True, RED)')
r('"We traced 189 required facts. 146 reached the answer-generating model."', '"We traced 189 needed facts. 146 reached the model that writes the answer."')
r('"The other 43 did not. 24 were retrieved but ranked 17th or lower. 16 were in the top 200 results but not among the 64 re-ranked candidates. Only 3 were never retrieved."',
  '"The other 43 did not. 24 were found but ranked 17th or lower. 16 were in the top 200 results but not among the 64 candidates we re-ordered. Only 3 were never found."')
r('"42 of the 43 were numerical facts, and 23 came from annual reports. The problem was therefore ordering, not retrieval."',
  '"42 of the 43 were numbers, and 23 came from annual reports. So the problem was the order of the results, not finding them."')
r('P("Proposed solution [20]", 18, True, RED, before=14)', 'P("The solution [20]", 18, True, RED, before=14)')
r('"One language-model call re-orders 64 candidate passages and passes the best 8 to the answer generator. The share of required facts in those 8 rose from 0.807 to 0.964."',
  '"One call to a language model re-orders 64 candidate passages and passes the best 8 to the model that writes the answer. The share of needed facts in those 8 rose from 0.807 to 0.964."')
r('"+10.8 points (statistically significant, p = 0.029). This variant was designed after the error analysis and is therefore reported separately."',
  '"+10.8 points (a significant difference, p = 0.029). We designed this version after studying the errors, so we report it separately."')

# ---- slide 15
r('"Users can ask a question, switch between pipelines, or compare several side by side with sources."',
  '"Users can ask a question, switch between systems, or compare several side by side, with sources shown."')
r('"A Streamlit page presents all the results."', '"A Streamlit page shows all the results."')

# ---- conclusion
r('"The architecture mattered less than the retrieval beneath it. Hybrid retrieval with a re-ranker answered 74.7% of questions correctly, and no complex design outperformed the dense retrieval it was built on."',
  '"The design mattered less than the search underneath it. Hybrid search with a re-ranker answered 74.7% of questions correctly, and no complex design did better than the dense search it was built on."')
r('"Accuracy followed whether the correct passage was retrieved (correlation 0.98), rather than only the correct document (0.67)."',
  '"Accuracy depended on whether the correct passage was found (correlation 0.98), not just the correct document (0.67)."')
r('"Additional model calls increased the cost but not the accuracy.', '"Extra model calls raised the cost but not the accuracy.')
r('"The results held with a second answer-generating model and on 58 held-out questions. One additional re-ranking step then raised accuracy to 85.5%."',
  '"The results stayed the same with a second answer-writing model and on 58 new questions. One extra re-ranking step then raised accuracy to 85.5%."')
r('"Limitations: 83 core questions, one main answer-generating model and one human annotator."', '"Limits: only 83 core questions, one main answer-writing model and one person labelling answers."')
r('"Future work: larger question sets, improved table parsing and Hindi-language reports."', '"Next steps: more questions, better reading of tables, and Hindi-language reports."')
r('"Retrieve the right passages first; add reasoning afterwards."', '"Find the right passages first, then add reasoning."')

open('build_deck7.py', 'w', encoding='utf8').write(s)
print('ok')
