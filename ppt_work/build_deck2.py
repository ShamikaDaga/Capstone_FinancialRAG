"""Capstone presentation v2: methodology-heavy, few boxes, native charts and tables, on the NMIMS template."""
import copy
from lxml import etree
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_MARKER_STYLE
from pptx.oxml.ns import qn

SRC = "tmplA.pptx"
OUT = "Capstone_Presentation_v2.pptx"
IMG = "../report/build/assets/webui_screens.png"

RED = RGBColor(0xBC, 0x31, 0x2E)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0xF2, 0xF2, 0xF2)
TINT = RGBColor(0xFB, 0xE9, 0xE8)
MUTE = RGBColor(0x59, 0x59, 0x59)
MID = RGBColor(0xA6, 0xA6, 0xA6)
RULE = "BFBFBF"
FONT = "Calibri"
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

prs = Presentation(SRC)
layout = prs.slides[4].slide_layout
footer_xml = [copy.deepcopy(sh._element) for sh in prs.slides[4].shapes
              if sh.is_placeholder and sh.placeholder_format.type != 1]
sld_ids = prs.slides._sldIdLst
for sid in list(sld_ids):
    prs.part.drop_rel(sid.rId); sld_ids.remove(sid)
NUM = [0]


def style_run(r, size, bold=False, color=INK, italic=False):
    r.font.size = Pt(size); r.font.bold = bold; r.font.italic = italic
    r.font.name = FONT; r.font.color.rgb = color


def fill_tf(tf, paras, anchor=MSO_ANCHOR.TOP, margins=(0.05, 0.03, 0.05, 0.03)):
    tf.word_wrap = True
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = p.get("align", PP_ALIGN.LEFT)
        if p.get("before"): para.space_before = Pt(p["before"])
        runs = p.get("runs") or [dict(text=p["text"])]
        for rr in runs:
            r = para.add_run(); r.text = rr["text"]
            style_run(r, rr.get("size", p.get("size", 16)), rr.get("bold", p.get("bold", False)),
                      rr.get("color", p.get("color", INK)), rr.get("italic", p.get("italic", False)))


def P(text_, size=16, bold=False, color=INK, before=0, align=PP_ALIGN.LEFT, italic=False):
    return dict(text=text_, size=size, bold=bold, color=color, before=before, align=align, italic=italic)


def L(lead, rest, size=16, before=8, lead_color=RED):
    """paragraph with a bold red lead-in followed by plain text"""
    return dict(runs=[dict(text=lead, bold=True, color=lead_color), dict(text=rest)], size=size, before=before)


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, name=None):
    t = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name: t.name = name
    fill_tf(t.text_frame, paras, anchor)
    return t


def callout(slide, x, y, w, h, paras):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.12
    s.fill.solid(); s.fill.fore_color.rgb = TINT; s.line.color.rgb = RED; s.line.width = Pt(1.25)
    s.shadow.inherit = False
    fill_tf(s.text_frame, paras, MSO_ANCHOR.MIDDLE, (0.15, 0.06, 0.15, 0.06))
    return s


def big(slide, x, y, w, num, label, nsize=40, lsize=14, color=RED):
    text(slide, x, y, w, 1.3, [P(num, nsize, True, color, align=PP_ALIGN.CENTER),
                                P(label, lsize, False, INK, align=PP_ALIGN.CENTER)])


def steps(slide, y, items, x0=0.5, width=9.0, label_size=15, desc_size=14, desc_h=1.7):
    n = len(items); pitch = width / n
    cy = y + 0.3
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x0 + pitch / 2), Inches(cy),
                                    Inches(x0 + pitch * (n - 0.5)), Inches(cy))
    ln.line.color.rgb = MID; ln.line.width = Pt(1.5)
    for i, (lab, desc) in enumerate(items):
        cx = x0 + pitch * (i + 0.5)
        c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - 0.3), Inches(y), Inches(0.6), Inches(0.6))
        c.fill.solid(); c.fill.fore_color.rgb = RED; c.line.color.rgb = WHITE; c.line.width = Pt(2.5)
        c.shadow.inherit = False
        fill_tf(c.text_frame, [P(str(i + 1), 20, True, WHITE, align=PP_ALIGN.CENTER)], MSO_ANCHOR.MIDDLE, (0, 0, 0, 0))
        text(slide, cx - pitch / 2 + 0.04, y + 0.7, pitch - 0.08, desc_h,
             [P(lab, label_size, True, INK, align=PP_ALIGN.CENTER),
              P(desc, desc_size, False, MUTE, before=3, align=PP_ALIGN.CENTER)])


def cell_border(cell, bottom=RULE, top=None):
    tcPr = cell._tc.get_or_add_tcPr()
    for ch in list(tcPr): tcPr.remove(ch)

    def ln(tag, color):
        el = etree.SubElement(tcPr, qn(tag))
        if color:
            el.set("w", "9525")
            sf = etree.SubElement(el, qn("a:solidFill")); c = etree.SubElement(sf, qn("a:srgbClr")); c.set("val", color)
        else:
            el.set("w", "0"); etree.SubElement(el, qn("a:noFill"))
    ln("a:lnL", None); ln("a:lnR", None); ln("a:lnT", top); ln("a:lnB", bottom)
    etree.SubElement(tcPr, qn("a:noFill"))


def table(slide, x, y, colw, rows, header=None, size=15, row_h=0.5, head_size=14, bold_first=True, align_last_center=False):
    nrows = len(rows) + (1 if header else 0)
    gf = slide.shapes.add_table(nrows, len(colw), Inches(x), Inches(y), Inches(sum(colw)), Inches(row_h * nrows))
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    for a in ("bandRow", "firstRow"): tblPr.set(a, "0")
    for j, w in enumerate(colw): tbl.columns[j].width = Inches(w)
    allrows = ([header] if header else []) + rows
    for i, row in enumerate(allrows):
        tbl.rows[i].height = Inches(row_h)
        is_h = bool(header) and i == 0
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.08); c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell_border(c, bottom=("BC312E" if is_h else RULE))
            tf = c.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]
            if align_last_center and j == len(row) - 1: p.alignment = PP_ALIGN.CENTER
            r = p.add_run(); r.text = val
            if is_h: style_run(r, head_size, True, RED)
            elif j == 0 and bold_first: style_run(r, size, True, INK)
            else: style_run(r, size, False, INK)
    return gf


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


def bar_chart(slide, x, y, w, h, data, highlight, fmt, vmax, title=None):
    cd = CategoryChartData()
    cd.categories = [d[0] for d in reversed(data)]
    cd.add_series("v", [d[1] for d in reversed(data)])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart; ch.has_legend = False; ch.has_title = False
    ch.font.size = Pt(12); ch.font.name = FONT; ch.font.color.rgb = INK
    pl = ch.plots[0]; pl.gap_width = 40; pl.has_data_labels = True
    dl = pl.data_labels; dl.number_format = fmt; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END; dl.font.size = Pt(12); dl.font.bold = True
    ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False
    ch.value_axis.maximum_scale = vmax; ch.value_axis.minimum_scale = 0
    ch.category_axis.format.line.fill.background(); ch.category_axis.tick_labels.font.size = Pt(12)
    ser = pl.series[0]
    for idx, (nm, _) in enumerate(reversed(data)):
        pt = ser.points[idx]; pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = RED if nm in highlight else MID
    return gf


# ================================================================ 1 Title
s = new_slide("Does the Architecture Matter?",
    "TIME 0:20. Greet the panel and Dr. Siba Panda. Say: our project asks one question. When AI reads long Indian financial reports, does the "
    "fancy design of the system matter, or is something simpler more important? We compared eleven designs under identical conditions.",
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
    "TIME 1:00. Indian companies and regulators publish long reports every year. AI can answer questions from them using retrieval-augmented "
    "generation, and many designs now exist: simple search, self-checking pipelines, multi-agent systems. But earlier papers changed the retriever, "
    "the prompt, the model and the grader all at once, so nobody knows whether the design itself helps. We hold everything fixed and change only the "
    "architecture. Read the five research questions quickly, they structure the rest of the talk: RQ1 accuracy, RQ2 why, RQ3 cost, RQ4 robustness "
    "and grading, RQ5 generalisation.")
text(s, 0.5, 2.2, 9.0, 1.1, [
    P("Many RAG designs exist, but past comparisons changed the retriever, prompt, model and grader together, so the effect of the design itself was never isolated.", 20)])
rq = [("RQ1", "Are elaborate RAG and agent designs more accurate than a single search?"),
      ("RQ2", "How much of the accuracy does finding the right passage explain?"),
      ("RQ3", "What does each design cost in calls, tokens and time per correct answer?"),
      ("RQ4", "How robust are they, and can automatic grading be trusted?"),
      ("RQ5", "Do the findings hold with another model and on unseen questions?")]
text(s, 0.5, 3.5, 9.0, 3.3, [L(a + "   ", b, 19, 14) for a, b in rq])

# ================================================================ 3 RAG explained
s = new_slide("What Is RAG, and What Is an Architecture?",
    "TIME 1:00. Explain in plain words. A normal AI answers from memory and can invent facts. RAG first searches the documents, then the AI answers "
    "using only the passages found and shows its sources. If the passages lack the answer it must say 'Insufficient documentation'. Then explain the "
    "key word: an architecture is the recipe for steps 2 and 3. Some recipes search once and answer. Others check the evidence, rewrite the query, "
    "retry, or have several AI agents debate. That recipe is what we compare.")
steps(s, 2.45, [("Ask", "A user asks a question about a company or regulator."),
               ("Search", "The system finds the best passages in the reports."),
               ("Read", "The AI writes the answer using only those passages."),
               ("Cite", "It shows its sources, or says it does not know.")], desc_size=17, label_size=19)
callout(s, 0.8, 5.35, 8.4, 1.3, [
    P("An architecture is the recipe for steps 2 and 3.", 18, True, RED, align=PP_ALIGN.CENTER),
    P("Some search once. Others check, rewrite, retry or debate. We test which recipe works best.", 16, align=PP_ALIGN.CENTER, before=4)])

# ================================================================ 4 Corpus
s = new_slide("The Data We Built",
    "TIME 0:45. We built the corpus ourselves: 481 documents, cut into 141,606 passages of 512 words with 10 percent overlap. It has 253 annual reports "
    "and 207 sustainability (BRSR) reports of NIFTY-50 companies, publications of RBI, SEBI and the Competition Commission of India, and three company "
    "review datasets. PDFs were parsed page by page, spreadsheets were turned into text tables, and every system searched this same collection.")
for i, (n_, l_) in enumerate([("481", "documents"), ("141,606", "passages"), ("253", "annual reports"), ("207", "BRSR reports")]):
    big(s, 0.5 + i * 2.25, 2.2, 2.25, n_, l_, nsize=40)
text(s, 0.5, 3.9, 9.0, 2.9, [
    L("Company reports.  ", "Annual and sustainability (BRSR) reports of the NIFTY-50 companies.", 17, 0),
    L("Regulator reports.  ", "Publications of the Reserve Bank of India, SEBI and the Competition Commission of India.", 17, 12),
    L("Review datasets.  ", "Three company-review datasets, so questions can mix filings with employee reviews.", 17, 12),
    L("Processing.  ", "PDFs parsed page by page, spreadsheets turned into text tables, then cut into passages of 512 words with 10% overlap.", 17, 12)])

# ================================================================ 5 Study design
s = new_slide("How the Study Was Run",
    "TIME 1:15. This is our methodology end to end. One: we parsed all documents once. Two: we cut them into passages and built the shared indexes, "
    "BM25, dense embeddings, RAPTOR trees and a GraphRAG entity graph, all from the same passages. Three: we wrote and verified 103 gold questions before "
    "any system ran. Four: every system answered every question through one shared control layer, and every run was logged with its passages, "
    "tokens and cost, 12,317 scored runs in total. Five: scoring combined an AI judge with judge-free metrics. Six: we checked the automatic scores "
    "against human labels. Two steps came after the main results and are labelled that way: a pre-registered prompt revision, and extra variants "
    "admitted by a development-then-test rule. Hardware: a CPU-only laptop, with language models called through a cloud API.")
steps(s, 2.3, [("Parse", "All documents parsed once."),
                ("Index", "Shared BM25, dense, RAPTOR and graph indexes."),
                ("Questions", "103 gold questions verified first."),
                ("Run", "11 designs and 2 controls answer every question."),
                ("Score", "AI judge, key-match and evidence recall."),
                ("Validate", "Checked against human labels.")], desc_size=14, label_size=16)
text(s, 0.5, 4.95, 9.0, 1.8, [
    L("12,317 scored runs, ", "none failed. Each run records its passages, tokens and cost.", 17, 0),
    L("Added later and labelled: ", "a pre-registered prompt revision, and variants admitted by a development-then-test rule.", 17, 10),
    L("Setup: ", "CPU-only laptop; language models called through a cloud API behind one wrapper with a spending cap.", 17, 10)])

# ================================================================ 6 Fair test
s = new_slide("The Controlled Setup",
    "TIME 1:15. This slide is why our comparison is fair. Everything in the table is identical for every architecture: the same documents and passages, "
    "the same embedding model bge-small, the same answer-writing model Qwen 27B at temperature zero with a fixed seed, the same prompt with the same "
    "'Insufficient documentation' rule, the same eight passages, and the same company and fiscal-year filter. The grader is a different model family, "
    "gpt-oss-120b, so it does not favour the generator. The only thing that varies is the architecture. The test set: 103 verified questions of which "
    "83 truly need retrieval, 356 trick variants whose answer does not change, and 58 held-out questions used only at the end.")
table(s, 0.5, 2.15, [2.3, 6.7], [
    ["Documents", "Same 481 documents, same 141,606 passages"],
    ["Embedding model", "bge-small-en-v1.5 for every system"],
    ["Answer-writing AI", "Qwen 3.8 27B, temperature 0, fixed seed"],
    ["Prompt and rule", "One prompt, one \"Insufficient documentation\" rule"],
    ["Evidence given", "Top 8 passages, same company and fiscal-year filter"],
    ["Judge", "A different model family (gpt-oss-120b)"],
    ["What varies", "Only the architecture"]],
    header=["Held fixed", "Setting"], size=15, row_h=0.4)
for i, (n_, l_) in enumerate([("103", "verified questions\n(83 need retrieval)"), ("356", "trick variants,\nsame answer"), ("58", "held-out questions")]):
    big(s, 0.5 + i * 3.0, 5.6, 3.0, n_, l_, nsize=32, lsize=14)

# ================================================================ 7 Architectures I
s = new_slide("The 11 Architectures (1 of 2): Search Designs",
    "TIME 1:30. Six of the eleven change how passages are found. BM25 matches the exact words. Dense search matches meaning using embeddings. Hybrid "
    "runs both, merges the two ranked lists with reciprocal rank fusion, then a cross-encoder re-ranker sorts them and the best eight go to the "
    "answering model. HyDE first asks the AI to write a draft answer and searches with that draft, which costs two calls. RAPTOR builds trees of "
    "summaries for each document so the search can look at broad or detailed levels. GraphRAG builds a map of companies and entities and searches along "
    "its links. Note that all of them call the answering model once, except HyDE.")
table(s, 0.5, 2.15, [1.9, 6.0, 1.1], [
    ["BM25", "Matches the exact words in the question (keyword search)", "1"],
    ["Dense", "Matches meaning with embeddings, so different wording still works", "1"],
    ["Hybrid + Re-ranker", "Runs both searches, merges the rankings, a cross-encoder sorts them, and the best 8 are kept", "1"],
    ["HyDE", "The AI first writes a draft answer, then the search uses that draft", "2"],
    ["RAPTOR", "Builds trees of summaries over each document, so search can use broad or detailed levels", "1"],
    ["GraphRAG", "Builds a map of companies and entities and searches along its links", "1"]],
    header=["Architecture", "How it works", "LLM calls"], size=15, row_h=0.66, align_last_center=True)

# ================================================================ 8 Architectures II
s = new_slide("The 11 Architectures (2 of 2): Smart Pipelines",
    "TIME 1:30. The other five add reasoning around the retrieval. CRAG grades the retrieved passages and, if they look weak, rewrites the query and "
    "retries, about sixteen calls per question. Self-RAG decides whether to search and then critiques relevance, support and usefulness, about eighteen "
    "calls. Adaptive-RAG uses a router to pick no search, one search, or several steps. The multi-agent debate has a drafter, an auditor and a presiding "
    "judge, three calls. Program-of-Thought pulls the numbers out as JSON, writes a short pandas script and runs it for the calculation. Say honestly: "
    "CRAG, Self-RAG and Adaptive-RAG are re-implemented with prompts, not the original trained components. We also keep two controls: closed-book "
    "with no search at all, and Adaptive-RAG with its no-search route removed. Later we add five labelled variants of the weak points.")
table(s, 0.5, 2.15, [2.3, 5.6, 1.1], [
    ["CRAG", "Grades the retrieved passages; if they look weak, rewrites the query and retries", "~16"],
    ["Self-RAG", "Decides whether to search, then critiques relevance, support and usefulness", "~18"],
    ["Adaptive-RAG", "A router picks: no search, one search, or several steps", "~2"],
    ["Multi-agent debate", "A drafter answers, an auditor lists problems, a presiding judge writes the final answer", "3"],
    ["Program-of-Thought", "Pulls the numbers out as JSON, writes a short pandas script and runs it", "~2"]],
    header=["Architecture", "How it works", "LLM calls"], size=15, row_h=0.62, align_last_center=True)
text(s, 0.5, 5.95, 9.0, 0.9, [
    L("Controls: ", "Closed-book (no search) and Adaptive-RAG without its no-search route.", 15, 0),
    L("Note: ", "CRAG, Self-RAG and Adaptive-RAG are re-implemented with prompts, not the original trained components.", 15, 4, MUTE)])

# ================================================================ 9 Scoring
s = new_slide("How We Scored Every Answer",
    "TIME 1:15. We did not rely on one number. Accuracy comes from an AI judge from a different model family. Key-match is a judge-free rule that "
    "checks whether the key facts are in the answer. Evidence recall asks whether the retrieved passages actually contained the needed facts, which "
    "tells us whether a failure is retrieval or reasoning. We also track refusals, faithfulness, calls, tokens, cost and latency. Statistics: 95 percent "
    "cluster-bootstrap confidence intervals and Holm-corrected tests, so we do not over-claim. Finally, the automatic scores were checked against human "
    "labels, a 150-run audit and a 60-row blind sample.")
table(s, 0.5, 2.15, [2.5, 6.5], [
    ["LLM-judge accuracy", "Is the answer correct? Judged by a different model family"],
    ["Key-match", "A judge-free rule: are the key facts in the answer?"],
    ["Evidence recall", "Did the retrieved passages contain the needed facts?"],
    ["Refusal and faithfulness", "Does it say \"I do not know\" too often? Is every claim supported?"],
    ["Cost and effort", "Calls, tokens, time and US cents per correct answer"]],
    header=["Measure", "What it tells us"], size=16, row_h=0.55)
text(s, 0.5, 5.75, 9.0, 1.1, [
    L("Statistics: ", "95% cluster-bootstrap confidence intervals and Holm-corrected tests.", 16, 0),
    L("Human check: ", "a 150-run audit and a 60-row blind sample labelled by a person.", 16, 8)])

# ================================================================ 10 Results 1 and 3
s = new_slide("Results: Accuracy and Cost",
    "TIME 1:30. Left chart: accuracy on the 83 core questions. Hybrid with the re-ranker answered 74.7 percent correctly. BM25 got 68.7, Adaptive-RAG "
    "66.3, Dense 65.1, the debate 63.9, Self-RAG 62.7. The self-checking and agent designs landed between 59 and 66 percent, none beat the retriever "
    "they are built on. Right chart: cost per correct answer in US cents at list prices. Hybrid costs 0.9 cents, BM25 0.8. The debate costs 3.0 cents "
    "because it uses about 23,000 tokens per question, three times a single call, and CRAG and Self-RAG make about 16 and 18 calls and cost 1.5 and "
    "1.9 cents. Be honest about two things: with 83 questions, gaps under about ten points between neighbours are not certain, and the hybrid pays in "
    "time, a median of 13.7 seconds, because the re-ranker ran on a laptop CPU.")
acc = [("Hybrid + Re-ranker", 74.7), ("BM25", 68.7), ("Adaptive-RAG", 66.3), ("Dense", 65.1), ("Multi-agent debate", 63.9),
       ("Self-RAG", 62.7), ("HyDE", 61.4), ("CRAG", 59.0), ("Program-of-Thought", 54.2), ("RAPTOR", 47.0), ("GraphRAG", 34.9)]
cost = {"Hybrid + Re-ranker": 0.9, "BM25": 0.8, "Adaptive-RAG": 1.0, "Dense": 1.0, "Multi-agent debate": 3.0, "Self-RAG": 1.9,
        "HyDE": 1.1, "CRAG": 1.5, "Program-of-Thought": 1.3, "RAPTOR": 1.1, "GraphRAG": 1.6}
text(s, 0.5, 2.1, 4.6, 0.4, [P("Accuracy on 83 core questions (%)", 15, True, MUTE, align=PP_ALIGN.CENTER)])
text(s, 5.2, 2.1, 4.3, 0.4, [P("Cost per correct answer (US cents)", 15, True, MUTE, align=PP_ALIGN.CENTER)])
bar_chart(s, 0.4, 2.45, 4.7, 3.85, acc, {"Hybrid + Re-ranker"}, '0.0', 92)
bar_chart(s, 5.1, 2.45, 4.5, 3.85, [(k, cost[k]) for k, _ in acc], {"Hybrid + Re-ranker", "Multi-agent debate"}, '0.0', 3.9)
text(s, 0.5, 6.32, 9.0, 0.5, [P("The simplest strong design is the most accurate and among the cheapest.", 16, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 11 Scatter
s = new_slide("Why: Finding the Right Passage",
    "TIME 1:15. This chart explains the result. Each dot is one architecture. The horizontal axis is evidence recall: how much of the needed facts were "
    "in the retrieved passages. The vertical axis is accuracy. The dots lie almost on a straight line, a correlation of 0.98. When we use document-level "
    "recall instead, the correlation drops to 0.67, because almost every system, above 90 percent, found the right report, but far fewer found the "
    "exact page with the number. The hybrid retrieved 80 percent of needed facts, GraphRAG only 39 percent. So choosing the right passage matters "
    "more than adding reasoning steps after retrieval.")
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
big(s, 6.5, 2.2, 3.0, "r = 0.98", "accuracy vs. finding the right passage", nsize=40, lsize=14)
big(s, 6.5, 3.75, 3.0, "r = 0.67", "accuracy vs. finding the right document", nsize=40, lsize=14, color=MUTE)
text(s, 6.5, 5.3, 3.0, 1.5, [P("Almost every system found the right report (over 90%), but far fewer found the page with the number.", 14, color=INK)])

# ================================================================ 12 Grader & robustness
s = new_slide("Can We Trust the Grader?",
    "TIME 1:30. To test robustness we made 356 trick versions of the questions where the correct answer does not change, for example by adding an "
    "irrelevant side question. We found the AI judge was unfair: when an answer was correct but politely declined the unrelated side question, the "
    "judge marked it wrong. Under the first prompt it agreed with humans on only 45.8 percent of those. So we built a judge-free key-match rule and "
    "checked it against 60 blind human labels: it agreed on 98.3 percent. We then ran a pre-registered prompt revision, fixed before seeing results: "
    "off-topic text fell from 57.0 to 9.4 percent of runs, it helped ten systems and broke one, Self-RAG, whose support critic rejected the new "
    "behaviour. Result: the systems were mostly robust, and robustness again followed retrieval quality. Only BM25 showed a significant drop.")
big(s, 6.4, 2.2, 3.1, "98.3%", "agreement of key-match with 60 blind human labels", nsize=48, lsize=14)
text(s, 0.5, 2.15, 5.7, 4.6, [
    L("Trick variants.  ", "356 versions of the questions where the correct answer does not change, such as an unrelated side question added.", 16, 0),
    L("The AI judge failed.  ", "It marked correct answers wrong when they also declined the side question.", 16, 12),
    L("Our fix.  ", "A judge-free key-match rule, checked against human labels.", 16, 12),
    L("Prompt revision.  ", "Fixed in advance: off-topic text fell from 57.0% to 9.4% of runs.", 16, 12),
    L("Result.  ", "Systems were mostly robust. Among the original designs only BM25 dropped significantly.", 16, 12)])
callout(s, 6.4, 4.7, 3.1, 1.7, [P("Always check an automatic grader against human labels.", 17, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 13 Best variant
s = new_slide("The Best Variant: 85.5%",
    "TIME 1:15. After studying the failures we saw that the remaining errors were not about finding passages but about ordering numeric evidence that "
    "was already retrieved. So we added one language-model call to re-rank a pool of 64 passages and keep the best eight. Accuracy rose from 74.7 to 85.5 "
    "percent on the original questions and 83.6 percent on all 134 questions, about 11 points above the hybrid and statistically significant. Be clear: "
    "this is a labelled variant, designed after seeing the failures, chosen with a development-then-test rule, so we report it beside the original results "
    "and never replace them.")
steps(s, 2.25, [("64 passages", "Hybrid search gathers a large pool."),
                ("1 LLM call", "A language model re-ranks the pool."),
                ("Top 8", "The best 8 go to the answering AI.")], desc_size=15, label_size=17)
big(s, 0.8, 4.55, 3.4, "74.7%", "Hybrid + Re-ranker", nsize=48, lsize=15, color=MUTE)
text(s, 4.2, 4.65, 1.6, 0.8, [P("→", 48, True, RED, align=PP_ALIGN.CENTER)], anchor=MSO_ANCHOR.MIDDLE)
big(s, 5.8, 4.55, 3.4, "85.5%", "with one LLM re-ranking call", nsize=48, lsize=15)
text(s, 0.5, 6.15, 9.0, 0.6, [P("+10.8 points, statistically significant. Reported as a labelled variant, never replacing the original results.", 14, True, MUTE, align=PP_ALIGN.CENTER)])

# ================================================================ 14 System
s = new_slide("We Also Built a Working System",
    "TIME 0:40. We also turned the research into something usable. A FastAPI backend serves all 18 pipelines, which are the 11 architectures, 2 controls and "
    "5 variants. The web chat lets a user ask a question, switch pipelines, or use Compare mode to run one question through several pipelines side by side, "
    "with sources shown. There is also a Streamlit dashboard for the results. Compare mode is capped at four pipelines because each one multiplies the "
    "model calls.")
s.shapes.add_picture(IMG, Inches(0.5), Inches(2.15), width=Inches(9.0))
text(s, 0.5, 5.2, 9.0, 1.5, [
    L("REST API  ", "serves all 18 pipelines.", 17, 0),
    L("Web chat  ", "ask a question, switch pipelines, or compare several side by side with sources shown.", 17, 8),
    L("Dashboard  ", "Streamlit view of all the results.", 17, 8)])

# ================================================================ 15 Conclusion
s = new_slide("Conclusion and Future Scope",
    "TIME 1:30. Three take-aways. One: ranking matters most, so invest in choosing the right passages. Two: extra agents and calls cost more without more "
    "accuracy. Three: fix the abstention rule first and validate automatic graders against humans. Practical advice for a financial AI product: start with "
    "hybrid retrieval, a strong re-ranker and entity scoping. Be honest about limits: only 83 core questions, one main generator model, and one human "
    "annotator. Future work: larger question sets with several annotators, better table reading, finance-tuned re-rankers, more models and Hindi reports, "
    "and security before using confidential data.")
text(s, 0.5, 2.15, 9.0, 2.2, [
    L("1  Ranking matters most.  ", "Choosing the right passages beats adding reasoning steps.", 18, 0),
    L("2  Agents are costly.  ", "More calls raised cost and delay, not accuracy.", 18, 12),
    L("3  Fix the basics first.  ", "Set the refusal rule and check graders against humans.", 18, 12)])
text(s, 0.5, 4.2, 4.4, 1.7, [P("Limitations", 17, True, RED),
    P("Only 83 core questions.", 15, before=4), P("One main answer-writing model.", 15, before=3), P("One human annotator.", 15, before=3)])
text(s, 5.1, 4.2, 4.4, 1.7, [P("Next steps", 17, True, RED),
    P("Bigger question sets, several annotators.", 15, before=4), P("Better table reading and re-rankers.", 15, before=3), P("More models and Hindi reports.", 15, before=3)])
callout(s, 0.8, 5.95, 8.4, 0.8, [P("Choose the right passages first. Add reasoning later.", 20, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 16 Thank you
s = new_slide("Thank You",
    "TIME 0:15 then questions. Thank the panel and Dr. Siba Panda. See the plan document for likely questions.", title_size=38)
text(s, 1.0, 3.0, 8.0, 1.2, [P("Questions?", 44, True, RED, align=PP_ALIGN.CENTER)], anchor=MSO_ANCHOR.MIDDLE)
text(s, 1.0, 4.6, 8.0, 1.5, [
    P("Ojas Sharma (E004)    Shamika Daga (E024)    Tanusha Daga (E025)", 17, True, INK, align=PP_ALIGN.CENTER),
    P("Project Mentor: Dr. Siba Panda, Head of Department, Data Science", 16, False, INK, align=PP_ALIGN.CENTER, before=8)])

prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
