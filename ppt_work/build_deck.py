"""Build the capstone presentation on the NMIMS template (header/footer chrome comes from the template's layout)."""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION

SRC = "tmplA.pptx"
OUT = "Capstone_Presentation_Does_Architecture_Matter.pptx"
IMG = "../report/build/assets/webui_screens.png"

RED = RGBColor(0xBC, 0x31, 0x2E)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0xF2, 0xF2, 0xF2)
TINT = RGBColor(0xFB, 0xE9, 0xE8)
MUTE = RGBColor(0x59, 0x59, 0x59)
MID = RGBColor(0xA6, 0xA6, 0xA6)
FONT = "Calibri"

prs = Presentation(SRC)
layout = prs.slides[4].slide_layout
footer_xml = [copy.deepcopy(sh._element) for sh in prs.slides[4].shapes
              if sh.is_placeholder and sh.placeholder_format.type != 1]

# drop every slide of the reference deck, keep only master/layout chrome
sld_ids = prs.slides._sldIdLst
for sid in list(sld_ids):
    prs.part.drop_rel(sid.rId)
    sld_ids.remove(sid)

NUM = [0]


def style_run(r, size, bold=False, color=INK, italic=False):
    r.font.size = Pt(size); r.font.bold = bold; r.font.italic = italic
    r.font.name = FONT; r.font.color.rgb = color


def fill_tf(tf, paras, anchor=MSO_ANCHOR.TOP, margins=(0.12, 0.08, 0.12, 0.06)):
    tf.word_wrap = True
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = p.get("align", PP_ALIGN.LEFT)
        if "before" in p: para.space_before = Pt(p["before"])
        if "after" in p: para.space_after = Pt(p["after"])
        runs = p.get("runs") or [dict(text=p["text"])]
        for rr in runs:
            r = para.add_run(); r.text = rr["text"]
            style_run(r, rr.get("size", p.get("size", 14)), rr.get("bold", p.get("bold", False)),
                      rr.get("color", p.get("color", INK)), rr.get("italic", p.get("italic", False)))


def box(slide, x, y, w, h, paras, fill=GREY, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
        anchor=MSO_ANCHOR.TOP, margins=(0.12, 0.08, 0.12, 0.06), name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: s.adjustments[0] = 0.08
    if fill is None: s.fill.background()
    else: s.fill.solid(); s.fill.fore_color.rgb = fill
    if line: s.line.color.rgb = line; s.line.width = Pt(1.25)
    else: s.line.fill.background()
    s.shadow.inherit = False
    if name: s.name = name
    fill_tf(s.text_frame, paras, anchor, margins)
    return s


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, name=None):
    t = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name: t.name = name
    fill_tf(t.text_frame, paras, anchor, (0.05, 0.03, 0.05, 0.03))
    return t


def new_slide(title, notes, title_size=32):
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders):
        if ph.placeholder_format.type != 1 and ph.placeholder_format.idx != 0:
            ph._element.getparent().remove(ph._element)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.5), Inches(1.32), Inches(9.0), Inches(0.75)
    tf = t.text_frame; tf.clear()
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = title; style_run(r, title_size, True)
    NUM[0] += 1
    for el in footer_xml:
        c = copy.deepcopy(el); s.shapes._spTree.append(c)
        for node in c.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t"):
            if node.getparent().tag.endswith("}fld"): node.text = str(NUM[0])
    s.notes_slide.notes_text_frame.text = notes
    return s


def P(text_, size=14, bold=False, color=INK, before=0, after=0, align=PP_ALIGN.LEFT, italic=False):
    return dict(text=text_, size=size, bold=bold, color=color, before=before, after=after, align=align, italic=italic)


def card(slide, x, y, w, h, head, body, fill=GREY, line=None, hsize=18, bsize=16, hcolor=RED):
    paras = [P(head, hsize, True, hcolor)]
    for b in (body if isinstance(body, list) else [body]):
        paras.append(P(b, bsize, before=4))
    return box(slide, x, y, w, h, paras, fill=fill, line=line)


def stat(slide, x, y, w, h, num, label, fill=GREY, line=None, nsize=44, lsize=14):
    return box(slide, x, y, w, h,
               [P(num, nsize, True, RED, align=PP_ALIGN.CENTER),
                P(label, lsize, color=INK, align=PP_ALIGN.CENTER, before=0)],
               fill=fill, line=line, anchor=MSO_ANCHOR.MIDDLE)


# ---------------------------------------------------------------- 1 Title
s = new_slide("Does the Architecture Matter?",
    "TIME 0:30. Greet the panel. Say: Our project asks one simple question: when you read long Indian financial reports with AI, does "
    "the fancy design of the AI system matter, or is something simpler more important? We compared eleven designs under identical "
    "conditions on Indian annual reports, sustainability reports and regulator reports. Introduce the three team members and Dr. Siba Panda as mentor.",
    title_size=36)
text(s, 0.5, 1.95, 9.0, 0.5, [P("B.Tech (Integrated) in Data Science  |  Capstone Project  |  Academic Year 2026-27", 16, True, MUTE, align=PP_ALIGN.CENTER)])
box(s, 0.9, 2.55, 8.2, 1.35, [
    P("A Controlled Comparison of Retrieval-Augmented and Agentic Question Answering over Indian Financial Disclosures", 18, True, INK, align=PP_ALIGN.CENTER)],
    fill=TINT, line=RED, anchor=MSO_ANCHOR.MIDDLE)
box(s, 0.9, 4.15, 8.2, 2.3, [
    P("Presented by", 14, True, RED, align=PP_ALIGN.CENTER),
    P("Ojas Sharma (E004)   |   Shamika Daga (E024)   |   Tanusha Daga (E025)", 16, True, INK, align=PP_ALIGN.CENTER, before=6),
    P("Project Mentor: Dr. Siba Panda, Head of Department, Data Science", 15, False, INK, align=PP_ALIGN.CENTER, before=10),
    P("SVKM's NMIMS, Mukesh Patel School of Technology Management & Engineering, Mumbai", 13, False, MUTE, align=PP_ALIGN.CENTER, before=6)],
    anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 2 Problem
s = new_slide("The Problem",
    "TIME 1:00. Three points, left to right. One: Indian companies and regulators publish huge reports every year, hundreds of pages each. "
    "Two: AI can answer questions from them using retrieval-augmented generation, and many designs exist. Three: but earlier studies changed "
    "the search method, the prompt, the model and the grader all at once, so nobody can say whether the design itself helped. "
    "Then read the red box: our question is, if everything else is kept the same, does the architecture matter?")
card(s, 0.5, 2.2, 2.9, 2.75, "Too much to read",
     "Companies and regulators publish long reports every year. Examples are annual reports, sustainability (BRSR) reports, and RBI, SEBI and CCI reports.")
card(s, 3.55, 2.2, 2.9, 2.75, "Many AI designs",
     "Retrieval-augmented generation (RAG) lets an AI answer from these documents. Many RAG designs now exist, from simple to very complex.")
card(s, 6.6, 2.2, 2.9, 2.75, "Unfair comparisons",
     "Past studies changed the search, the prompt, the model and the grader together. So we cannot tell if the design itself helped.")
box(s, 0.5, 5.2, 9.0, 1.45, [
    P("OUR QUESTION", 13, True, RED, align=PP_ALIGN.CENTER),
    P("If everything else is kept the same, does the architecture really matter?", 22, True, INK, align=PP_ALIGN.CENTER, before=4)],
    fill=TINT, line=RED, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 3 What is RAG
s = new_slide("What Is RAG?",
    "TIME 1:00. Explain RAG in plain words. A normal AI answers from memory and can make things up. RAG first searches the documents, "
    "finds the best passages, then the AI writes the answer using only those passages and shows its sources. If the passages do not "
    "contain the answer, it must say 'Insufficient documentation'. Then explain: an architecture is simply the recipe for how the search "
    "and the reading are done. Some recipes are one quick search. Others check, rewrite and retry many times. That is what we compare.")
steps = [("1  Ask", "A user asks a question about a company or a regulator."),
         ("2  Search", "The system finds the best passages in the reports."),
         ("3  Read", "The AI writes the answer using only those passages."),
         ("4  Cite", "The answer shows its sources, or says it does not know.")]
for i, (h_, b_) in enumerate(steps):
    x = 0.5 + i * 2.35
    card(s, x, 2.2, 1.95, 1.95, h_, b_, hsize=18, bsize=15, fill=TINT if i == 1 else GREY, line=RED if i == 1 else None)
    if i < 3:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.07), Inches(2.95), Inches(0.26), Inches(0.35))
        a.fill.solid(); a.fill.fore_color.rgb = RED; a.line.fill.background()
card(s, 0.5, 4.4, 4.4, 2.25, "Why use RAG?",
     ["The AI does not guess from memory.", "Every answer can be checked against its source page.",
      "It must say \"Insufficient documentation\" when unsure."])
card(s, 5.1, 4.4, 4.4, 2.25, "What is an \"architecture\"?",
     ["It is the recipe for step 2 and step 3.", "Some recipes search once. Others check, rewrite and retry many times.",
      "We test which recipe works best."])

# ---------------------------------------------------------------- 4 Corpus
s = new_slide("The Data We Used",
    "TIME 1:00. Point at the four big numbers. We built a corpus of 481 documents that we cut into 141,606 passages of about 512 words. "
    "It includes 253 annual reports and 207 sustainability reports (BRSR) of NIFTY-50 companies, publications of RBI, SEBI and the Competition "
    "Commission of India, and three company-review datasets such as AmbitionBox. Every system searched this same collection.")
for i, (n_, l_) in enumerate([("481", "documents"), ("141,606", "passages"), ("253", "annual reports"), ("207", "BRSR reports")]):
    stat(s, 0.5 + i * 2.28, 2.2, 2.1, 1.55, n_, l_, nsize=36 if i == 1 else 40)
card(s, 0.5, 4.0, 2.9, 2.6, "Company reports", "Annual reports and sustainability (BRSR) reports of the NIFTY-50 companies.")
card(s, 3.55, 4.0, 2.9, 2.6, "Regulator reports", "Publications of the Reserve Bank of India, SEBI and the Competition Commission of India.")
card(s, 6.6, 4.0, 2.9, 2.6, "Review datasets", "Three company-review datasets, so questions can mix filings with employee reviews.")

# ---------------------------------------------------------------- 5 Fair test
s = new_slide("How We Made the Test Fair",
    "TIME 1:30. This is the heart of the method, so slow down. In earlier studies every system had its own prompt, model and settings. "
    "We froze everything: same documents and passages, same embedding model, same language model at temperature zero, same prompt with the same "
    "refusal rule, the same eight passages given to the model, and the same company and year filter. Only the architecture changes. "
    "Then the test: 103 verified questions of which 83 truly need retrieval, 356 trick versions of those questions whose correct answer stays "
    "the same, and 58 held-out questions we used only at the end.")
box(s, 0.5, 2.2, 5.5, 2.95, [
    P("Kept the same for every system", 18, True, RED),
    P("Same documents and passages", 16, before=5), P("Same embedding model", 16, before=2),
    P("Same answer-writing AI (Qwen 27B, temperature 0)", 16, before=2),
    P("Same prompt and same \"I do not know\" rule", 16, before=2),
    P("Same 8 passages given to the AI", 16, before=2),
    P("Same company and year filter", 16, before=2)])
box(s, 6.2, 2.2, 3.3, 2.95, [
    P("Only one thing changes", 16, True, RED, align=PP_ALIGN.CENTER),
    P("The architecture", 28, True, INK, align=PP_ALIGN.CENTER, before=14),
    P("So any difference in the results comes from the design itself.", 14, align=PP_ALIGN.CENTER, before=10)],
    fill=TINT, line=RED, anchor=MSO_ANCHOR.MIDDLE)
for i, (n_, l_) in enumerate([("103", "verified questions (83 need retrieval)"), ("356", "trick versions with the same answer"), ("58", "held-out questions for final checks")]):
    stat(s, 0.5 + i * 3.05, 5.35, 2.9, 1.3, n_, l_, nsize=34, lsize=13)

# ---------------------------------------------------------------- 6 Architectures
s = new_slide("The 11 Architectures We Tested",
    "TIME 1:30. Four families, simplest first. Baselines: BM25 is keyword search, Dense is search by meaning, and Hybrid does both and then "
    "sorts the results with a re-ranker. Structural: HyDE writes a draft answer first and searches with it, RAPTOR builds trees of summaries, "
    "GraphRAG builds a map of companies and entities. Corrective: CRAG, Self-RAG and Adaptive-RAG check their own evidence and retry or skip "
    "retrieval. Agentic: Multi-agent debate uses a drafter, an auditor and a judge, and Program-of-Thought writes small code to calculate. "
    "We also kept two controls: a closed-book AI with no search, and Adaptive-RAG without its skip route.")
fam = [("Baselines  (simple search)", ["BM25: finds matching keywords", "Dense: finds matching meaning", "Hybrid + Re-ranker: both, then sorts"]),
       ("Structural  (smarter indexes)", ["HyDE: searches using a draft answer", "RAPTOR: trees of summaries", "GraphRAG: a map of entities"]),
       ("Self-checking  (check and retry)", ["CRAG: grades the evidence, then retries", "Self-RAG: critiques its own answer", "Adaptive-RAG: picks how much to search"]),
       ("Agentic  (several steps)", ["Multi-agent debate: drafter, auditor, judge", "Program-of-Thought: writes code to calculate"])]
for i, (h_, items) in enumerate(fam):
    x = 0.5 + (i % 2) * 4.6; y = 2.2 + (i // 2) * 2.1
    box(s, x, y, 4.4, 1.95, [P(h_, 17, True, RED)] + [P(t_, 15, before=5) for t_ in items])
box(s, 0.5, 6.4, 9.0, 0.45, [P("Plus 2 controls: Closed-book (no search) and Adaptive-RAG without its skip route", 13, True, MUTE, align=PP_ALIGN.CENTER)],
    fill=None, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 7 Result 1
s = new_slide("Result 1: Simple Search Wins",
    "TIME 1:30. Read the chart from the top. On the 83 core questions, Hybrid retrieval with a cross-encoder re-ranker answered 74.7 percent "
    "correctly. BM25 got 68.7, Adaptive-RAG 66.3, Dense 65.1, the debate 63.9 and Self-RAG 62.7. The complex corrective, self-reflective, "
    "adaptive and debate designs landed between 59 and 66 percent. Say honestly: with only 83 questions, gaps below about ten points between "
    "neighbours are not certain, but the pattern is clear, and none of the complex designs beat the simple retriever they are built on.")
cd = CategoryChartData()
data = [("Hybrid + Re-ranker", 74.7), ("BM25", 68.7), ("Adaptive-RAG", 66.3), ("Dense", 65.1), ("Multi-agent debate", 63.9),
        ("Self-RAG", 62.7), ("HyDE", 61.4), ("CRAG", 59.0), ("Program-of-Thought", 54.2), ("RAPTOR", 47.0), ("GraphRAG", 34.9)]
cd.categories = [d[0] for d in reversed(data)]
cd.add_series("Accuracy (%)", [d[1] for d in reversed(data)])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.4), Inches(2.15), Inches(6.2), Inches(4.6), cd)
gf.name = "Accuracy chart"
ch = gf.chart; ch.has_legend = False; ch.has_title = False
ch.font.size = Pt(12); ch.font.name = FONT; ch.font.color.rgb = INK
pl = ch.plots[0]; pl.gap_width = 45; pl.has_data_labels = True
dl = pl.data_labels; dl.number_format = '0.0"%"'; dl.number_format_is_linked = False
dl.position = XL_LABEL_POSITION.OUTSIDE_END; dl.font.size = Pt(12); dl.font.bold = True
ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False
ch.value_axis.maximum_scale = 90; ch.value_axis.minimum_scale = 0
ch.category_axis.format.line.fill.background(); ch.category_axis.tick_labels.font.size = Pt(12)
ser = pl.series[0]
for idx, (nm, _) in enumerate(reversed(data)):
    pt = ser.points[idx]; pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = RED if nm == "Hybrid + Re-ranker" else MID
stat(s, 6.8, 2.2, 2.7, 1.75, "74.7%", "Hybrid + Re-ranker, the best original design", fill=TINT, line=RED, nsize=44, lsize=13)
card(s, 6.8, 4.15, 2.7, 2.5, "The surprise",
     ["Self-checking and agent designs scored only 59% to 66%.", "None beat the simple retriever."], hsize=17, bsize=15)

# ---------------------------------------------------------------- 8 Result 2
s = new_slide("Result 2: Finding the Right Page",
    "TIME 1:15. Here is why the simple design wins. We measured two things: did the system find the right document, and did it find the "
    "right passage, meaning the exact page holding the number. Accuracy followed passage-level evidence recall almost perfectly, a correlation "
    "of 0.98, but followed document-level recall only loosely, 0.67. Almost every system found the right report, above 90 percent, yet the share "
    "of needed facts they actually retrieved ranged from 39 percent for GraphRAG to 80 percent for the hybrid. Returning the right report is "
    "not the same as returning the page that holds the number.")
stat(s, 0.5, 2.2, 4.4, 1.85, "r = 0.98", "Accuracy vs. finding the right passage", fill=TINT, line=RED, nsize=46)
stat(s, 5.1, 2.2, 4.4, 1.85, "r = 0.67", "Accuracy vs. finding the right document", nsize=46)
box(s, 0.5, 4.3, 9.0, 2.35, [
    P("What this means", 18, True, RED),
    P("Almost every system found the right report (over 90%).", 17, before=5),
    P("But the page with the number was found far less often.", 17, before=3),
    P("The hybrid retrieved 80% of the needed facts. GraphRAG retrieved only 39%.", 17, before=3),
    P("Choosing the right passage matters more than adding more reasoning steps.", 17, True, before=6)])

# ---------------------------------------------------------------- 9 Cost
s = new_slide("Result 3: Cost and Effort",
    "TIME 1:15. Compare the two columns. The hybrid makes one model call per question, uses about 7,600 tokens and costs 0.9 US cents per "
    "correct answer. The multi-agent debate makes three calls, uses about 23,000 tokens, and costs 3.0 cents per correct answer, yet it is "
    "less accurate. CRAG makes about 16 calls and Self-RAG about 18 calls per question and cost 1.5 and 1.9 cents without gaining accuracy. "
    "Be honest about the trade-off: the hybrid pays in time, a median of 13.7 seconds, because the re-ranker ran on a laptop CPU.")


def column(x, head, rows, fill, line):
    box(s, x, 2.2, 4.4, 3.3, [P(head, 17, True, RED, align=PP_ALIGN.CENTER)], fill=fill, line=line)
    for j, (lab, val) in enumerate(rows):
        y = 2.85 + j * 0.65
        text(s, x + 0.15, y, 2.4, 0.55, [P(lab, 14)], anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 2.3, y, 1.95, 0.55, [P(val, 22, True, INK, align=PP_ALIGN.RIGHT)], anchor=MSO_ANCHOR.MIDDLE)


column(0.5, "Hybrid + Re-ranker", [("Calls per question", "1"), ("Cost per correct", "0.9 cents"), ("Tokens per question", "7,634"), ("Accuracy", "74.7%")], TINT, RED)
column(5.1, "Multi-agent debate", [("Calls per question", "3"), ("Cost per correct", "3.0 cents"), ("Tokens per question", "23,346"), ("Accuracy", "63.9%")], GREY, None)
box(s, 0.5, 5.7, 9.0, 0.95, [
    P("CRAG makes about 16 calls and Self-RAG about 18 calls per question. More calls did not mean more correct answers.", 14, True, INK, align=PP_ALIGN.CENTER),
    P("The hybrid pays only in time: median 13.7 seconds, as re-ranking ran on a laptop CPU.", 13, color=MUTE, align=PP_ALIGN.CENTER, before=3)],
    fill=None, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 10 Grading
s = new_slide("Can We Trust the Grader?",
    "TIME 1:30. Grading hundreds of answers by hand is impossible, so we used an AI judge. We tested the systems on 356 trick versions of "
    "the questions: the correct answer does not change, but we add noise, such as an irrelevant side question. We found the AI judge was unfair: "
    "when an answer was correct but also politely declined the unrelated side question, the judge marked it wrong. So we built a simple judge-free "
    "key-match rule that checks whether the key facts are in the answer. We checked it against 60 blind human labels, and it agreed on 98.3 percent. "
    "Result: the systems were robust, and robustness again followed retrieval quality.")
card(s, 0.5, 2.2, 2.85, 2.9, "1. Trick questions",
     "We made 356 versions of the questions where the correct answer does not change, for example with an irrelevant side question added.", hsize=17, bsize=15)
card(s, 3.55, 2.2, 2.85, 2.9, "2. The AI judge failed",
     "It marked correct answers as wrong when they also declined the unrelated side question.", hsize=17, bsize=15)
stat(s, 6.6, 2.2, 2.9, 2.9, "98.3%", "of 60 blind human labels matched our key-match rule", fill=TINT, line=RED, nsize=44, lsize=13)
box(s, 0.5, 5.35, 9.0, 1.3, [
    P("What we learned", 17, True, RED),
    P("Always check an automatic grader against human labels. Robustness also came from good retrieval: among the original systems, only BM25 dropped significantly.", 15, before=4)],
    anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 11 Best variant
s = new_slide("The Best Variant: 85.5%",
    "TIME 1:15. After studying the failures we saw the remaining errors were not about finding passages but about ordering numeric evidence "
    "that was already retrieved. So we added one language-model call to re-rank a pool of 64 passages and keep the best 8. This lifted "
    "accuracy from 74.7 to 85.5 percent on the original questions and 83.6 percent on all 134 questions, about 11 points better than the hybrid "
    "with statistical significance. Be clear: it is a labelled variant designed after seeing the failures, so we report it beside the original "
    "results and do not replace them.")
steps = [("64 passages", "Hybrid search collects a large pool."), ("1 LLM call", "A language model re-ranks the pool."), ("Top 8", "The best 8 go to the answering AI.")]
for i, (h_, b_) in enumerate(steps):
    x = 0.5 + i * 3.2
    card(s, x, 2.2, 2.6, 1.55, h_, b_, hsize=20, bsize=15, fill=TINT if i == 1 else GREY, line=RED if i == 1 else None)
    if i < 2:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.65), Inches(2.8), Inches(0.5), Inches(0.35))
        a.fill.solid(); a.fill.fore_color.rgb = RED; a.line.fill.background()
stat(s, 0.5, 4.0, 2.9, 1.75, "74.7%", "Hybrid + Re-ranker", nsize=40)
a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(3.55), Inches(4.65), Inches(0.5), Inches(0.45))
a.fill.solid(); a.fill.fore_color.rgb = RED; a.line.fill.background()
stat(s, 4.2, 4.0, 2.9, 1.75, "85.5%", "with one LLM re-ranking call", fill=TINT, line=RED, nsize=44)
card(s, 7.25, 4.0, 2.25, 1.75, "Also", ["+10.8 points", "(significant)"], hsize=14, bsize=14)
box(s, 0.5, 5.95, 9.0, 0.7, [P("Reported as a labelled variant beside the original results, never replacing them.", 14, True, MUTE, align=PP_ALIGN.CENTER)],
    fill=None, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 12 System
s = new_slide("The Working System",
    "TIME 0:45. We also turned the research into a usable system. A FastAPI backend serves all 18 pipelines, which are the 11 architectures, "
    "2 controls and 5 variants. A web chat interface lets a user ask a question, switch between pipelines, or use Compare mode to run one "
    "question through several pipelines side by side, with sources shown. There is also a Streamlit dashboard for the results. "
    "Mention that comparing several pipelines multiplies the model calls, so Compare mode is capped at four.")
s.shapes.add_picture(IMG, Inches(0.5), Inches(2.2), width=Inches(9.0))
for i, (h_, b_) in enumerate([("REST API", "One API serves all 18 pipelines."),
                              ("Web chat", "Ask, switch pipelines, or compare side by side."),
                              ("Dashboard", "Streamlit view of all the results.")]):
    card(s, 0.5 + i * 3.05, 5.2, 2.9, 1.45, h_, b_, hsize=18, bsize=15)

# ---------------------------------------------------------------- 13 Conclusion
s = new_slide("Conclusion and Future Scope",
    "TIME 1:30. Three take-aways. One: ranking matters most, so invest in picking the right passages. Two: extra agents and extra calls cost "
    "more without more accuracy. Three: fix the abstention rule first and validate automatic graders against humans. Our practical advice: start "
    "with hybrid retrieval, a strong re-ranker and company scoping. Limitations to state honestly: only 83 core questions, one main generator, "
    "and one human annotator. Future work: larger question sets with several annotators, better table reading, finance-tuned re-rankers, "
    "more models, and Hindi-language reports.")
for i, (h_, b_) in enumerate([("Ranking matters most", "Picking the right passages beats adding reasoning steps."),
                              ("Agents are costly", "More calls raised cost and delay, not accuracy."),
                              ("Fix the basics first", "Set the refusal rule and check graders against humans.")]):
    card(s, 0.5 + i * 3.05, 2.2, 2.9, 2.0, h_, b_, hsize=18, bsize=16, fill=TINT, line=RED)
card(s, 0.5, 4.4, 4.4, 2.25, "Limitations",
     ["Only 83 core questions.", "One main answer-writing AI.", "One human annotator."], hsize=18, bsize=16)
card(s, 5.1, 4.4, 4.4, 2.25, "Next steps",
     ["Bigger question sets, several annotators.", "Better table reading and re-rankers.", "More models and Hindi reports."], hsize=18, bsize=16)

# ---------------------------------------------------------------- 14 Thank you
s = new_slide("Thank You",
    "TIME 0:15 then questions. Thank the panel and Dr. Siba Panda. Invite questions. Likely questions are listed in the plan document.",
    title_size=36)
box(s, 1.5, 2.7, 7.0, 1.4, [P("Questions?", 40, True, RED, align=PP_ALIGN.CENTER)], fill=TINT, line=RED, anchor=MSO_ANCHOR.MIDDLE)
text(s, 1.0, 4.4, 8.0, 1.8, [
    P("Ojas Sharma (E004)  |  Shamika Daga (E024)  |  Tanusha Daga (E025)", 16, True, INK, align=PP_ALIGN.CENTER),
    P("Project Mentor: Dr. Siba Panda, Head of Department, Data Science", 15, False, INK, align=PP_ALIGN.CENTER, before=8)])

prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
