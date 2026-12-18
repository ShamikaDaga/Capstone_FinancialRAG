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
OUT = "Capstone_Presentation_v6.pptx"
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
        is_h = bool(header) and i == 0
        tbl.rows[i].height = Inches(0.45 if is_h else row_h)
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
s = new_slide("Problem Statement and Research Questions",
    "TIME 0:50. Indian listed companies file long, repetitive documents every year. An annual report gives about 460 passages of 512 words, and the "
    "same tables come back, slightly changed, in five consecutive years. Since 2022-23 SEBI also requires a BRSR sustainability report. Finding one "
    "figure means finding a needle among near-duplicates. Many RAG designs exist, but each paper tests its design against a plain baseline with its own "
    "retriever, prompt, model and grader, so the effect of the design itself is never isolated. We found no benchmark on Indian annual reports, BRSR and "
    "regulator reports, and no study that puts single-pass, structural, corrective, adaptive and agentic RAG side by side with cost. So we asked five "
    "research questions. Read them quickly; the conclusion answers each one.")
text(s, 0.5, 2.1, 9.0, 1.9, [
    L("Long documents.  ", "A company annual report contains about 460 passages (text pieces of 512 words), and the same tables repeat every year.", 16, 0),
    L("Inconsistent comparisons.  ", "Retrieval-augmented generation (RAG) [1] lets an AI answer questions from retrieved documents. Earlier studies changed the search method, prompt, model and grader together.", 16, 8),
    L("Research gap.  ", "The effect of the design itself therefore remains unknown, and no controlled comparison exists for Indian company and regulator reports [2], [3].", 16, 8)])
rq = [("RQ1", "Are complex RAG and agent-based designs more accurate than simple retrieval?"),
      ("RQ2", "How much of the accuracy is explained by retrieving the correct passage?"),
      ("RQ3", "What is the cost of each design per correct answer?"),
      ("RQ4", "Are the designs robust to noisy questions, and is automatic grading reliable?"),
      ("RQ5", "Do the results hold with another model and with new questions?")]
text(s, 0.5, 4.5, 9.0, 2.4, [L(a + "   ", b, 17, 8) for a, b in rq])

# ================================================================ 3 Data
s = new_slide("Corpus Description",
    "TIME 0:35. We built the corpus ourselves: 481 documents, cut into 141,606 passages of 512 words with 10 percent overlap. 253 annual reports and "
    "207 BRSR reports of the fifty NIFTY-50 companies for about five fiscal years each, 17 regulator reports from RBI, SEBI and CCI, and four review "
    "datasets from AmbitionBox and a start-up layoffs table. PDFs were parsed with PyMuPDF and spreadsheets with pandas. Tables were kept as flattened "
    "text because rebuilding them was about a hundred times slower and the text already contains every figure.")
table(s, 0.5, 2.15, [2.5, 1.2, 1.5, 3.8], [
    ["Annual reports", "253", "117,082", "NIFTY-50 (India's 50 largest listed companies), about 5 years each"],
    ["BRSR reports", "207", "20,215", "Business Responsibility and Sustainability Reports, required by SEBI"],
    ["Regulator reports", "17", "3,453", "Reports of RBI, SEBI and the Competition Commission (CCI)"],
    ["Review datasets", "4", "856", "Employee reviews of companies (AmbitionBox) and start-up layoffs"],
    ["Total", "481", "141,606", "512-word passages, 10% overlap"]],
    header=["Source", "Documents", "Passages", "Coverage"], size=15, row_h=0.62)
text(s, 0.5, 5.9, 9.0, 0.9, [
    L("Parsing.  ", "Each document was split into passages of 512 words. Tables were kept as plain text.", 15, 0)])

# ================================================================ 4 Questions
s = new_slide("Question Sets",
    "TIME 0:45. Three question sets. First, 103 gold questions that we wrote and verified against the source text before running any system. 83 of them are "
    "the core set: answerable and needing retrieval. Another 14 need no retrieval and 6 are unanswerable, to test refusal. The categories are numerical, "
    "factual, multi-hop, corporate review, regulatory and BRSR. An example: the RBI Financial Stability Report question on the banking system's capital "
    "ratios has the evidence 16.8 per cent and 13.7 per cent, and every evidence string was checked against its source. Second, 356 adversarial variants: "
    "to each of 89 questions we appended four sentences that leave the correct answer unchanged: a distractor, a conflicting remark, an irrelevant question "
    "and a misleading hint. Third, 58 held-out questions written after the main results and never used to design anything.")
text(s, 0.5, 2.1, 4.4, 4.7, [
    P("103 reference questions", 22, True, RED),
    P("We wrote 103 questions and verified every answer against the source document. Of these, 83 are core questions that can be answered from the documents. Fourteen need no document and six cannot be answered.", 16, before=8),
    P("The core questions cover numerical values (21), single facts (16), facts from several places (10), company reviews (21), regulator data (11) and BRSR data (4).", 16, before=12),
    P("Example: one question asks for the banking system's capital ratios in an RBI report. The answer needs both 16.8 per cent and 13.7 per cent.", 15, before=14, color=MUTE)])
text(s, 5.1, 2.1, 4.4, 4.7, [
    P("356 perturbed versions", 22, True, RED),
    P("To test robustness, we appended four different sentences to each of 89 questions without changing the correct answer. This produced 356 versions.", 16, before=8),
    P("The four sentences are a distractor, a conflicting remark, an unrelated question and a misleading hint.", 16, before=8, color=MUTE),
    P("58 held-out questions", 22, True, RED, before=24),
    P("We wrote these after the main results to test unseen questions. They were never used to design or tune any system.", 16, before=8)])

# ================================================================ 5 Methodology
s = new_slide("Methodology",
    "TIME 1:15. This is the study end to end. We parsed the documents once, cut them into passages, and built every index from the same passages: BM25, "
    "dense embeddings, RAPTOR trees and a GraphRAG graph. We verified the questions before running anything. Then every system answered every question "
    "through one shared control layer, and each run was logged: 12,317 scored runs, none failed. The shared layer is the important part: the same "
    "scoping by company and fiscal year, the same eight passages, the same generator Qwen 3.8 27B at temperature zero, the same grounding and abstention "
    "prompt, and a judge from a different model family. Only the architecture changes. Why we insist on this: in our first protocol each architecture "
    "had its own prompt. Adaptive-RAG appeared to beat dense retrieval, 57.5 against 42.5 percent, but only because its no-retrieval route escaped a strict "
    "refusal rule. Without a shared abstention policy, comparing architectures is comparing prompts.")
steps(s, 2.15, [("Parse and chunk", "481 documents were split into 141,606 passages."),
                ("Build indexes", "Search indexes were built from the same passages."),
                ("Questions", "103 reference, 356 perturbed and 58 held-out questions."),
                ("Run", "11 designs and 2 control systems answer every question."),
                ("Score", "An AI judge, a key-fact rule and a retrieval check."),
                ("Validate", "Scores were checked against human labels.")], desc_size=14, label_size=15, desc_h=1.5)
callout(s, 0.5, 4.65, 9.0, 1.05, [
    P("Identical for every system", 14, True, RED, align=PP_ALIGN.CENTER),
    P("same company and year filter  |  same 8 passages  |  same answer-generating model (Qwen 3.8 27B)  |  same prompt  |  same judge", 14, align=PP_ALIGN.CENTER, before=3)])
text(s, 0.5, 5.8, 9.0, 1.1, [
    L("Why this matters.  ", "In our first test, each design used its own prompt. Adaptive-RAG appeared better than dense retrieval (57.5% vs 42.5%) only because it could skip retrieval and therefore rarely refused to answer. Without shared rules, the comparison would be between prompts, not designs.", 15, 0)])

# ================================================================ 6 Baselines
s = new_slide("Retrieval Methods (1/3): Baselines",
    "TIME 1:00. Three baselines. BM25 is classic keyword search: it scores passages by how often the question's words appear, giving more weight to "
    "rare words. Dense retrieval turns the question and every passage into a 384-number vector with the bge-small model and ranks by cosine similarity. "
    "Hybrid takes the top 32 passages from each, merges the two rankings with reciprocal rank fusion, then a cross-encoder reads each question and passage "
    "pair together and keeps the best eight. All three first apply the company and fiscal-year filter. The two search styles are complementary: BM25 answered "
    "68.8 percent of factual questions, which contain names and identifiers, against 31.2 percent for dense; on numerical questions the order flipped, dense "
    "71.4 against 52.4 for BM25. The hybrid uses both.")
table(s, 0.5, 2.15, [2.4, 4.8, 1.8], [
    ["BM25 [4]", "Matches the words of the question with each passage. Rarer words receive more weight.", "top 8"],
    ["Dense [5], [6]", "Converts the question and each passage into a vector of numbers and ranks passages by similarity of meaning.", "bge-small"],
    ["Hybrid + Re-ranker [7], [8]", "Takes the top 32 results of each search and merges them. A cross-encoder model then reads the question with each passage and keeps the best 8.", "top 8"]],
    header=["Method", "How it finds passages", "Setting"], size=15, row_h=0.85)
text(s, 0.5, 5.3, 9.0, 1.6, [
    L("Exact words versus meaning.  ", "BM25 answered 68.8% of the factual questions, which contain names and codes. Dense retrieval answered only 31.2%.", 16, 0),
    L("", "On numerical questions the result was reversed: dense 71.4% and BM25 52.4%. The hybrid method combines both.", 16, 4),
    L("Shared first step.  ", "Every method first filters by the company and year in the question.", 16, 10)])

# ================================================================ 7 Structural
s = new_slide("Retrieval Methods (2/3): Structured Indexes",
    "TIME 1:00. Three methods that change what is indexed or what is searched with. HyDE asks the language model to write a hypothetical passage that would "
    "answer the question and searches with the embedding of that passage instead of the question. RAPTOR builds a tree for each of the 481 documents: it "
    "clusters passages with a Gaussian mixture, summarises each cluster with a language model, and repeats up to three levels, so search can use both "
    "detailed passages and broad summaries. GraphRAG extracts entity and relation triples with a language model, builds a graph of companies and entities, matches "
    "the entities in the question and returns three passages per evidence document plus up to two community summaries. Because extraction costs one call per "
    "passage, our graph covers the documents referenced by the gold set plus a 2,000-passage sample, so we mark it with a dagger and do not rank it against "
    "full-corpus systems.")
table(s, 0.5, 2.15, [1.7, 5.3, 2.0], [
    ["HyDE [9]", "A language model first writes a hypothetical answer passage. The search then uses that passage.", "dense search"],
    ["RAPTOR [10]", "Passages are grouped and summarised, and the summaries are grouped again (up to 3 levels). Search can use either detail or summary.", "tree per document"],
    ["GraphRAG [11]", "A language model builds a graph of the entities (companies, people, facts) in the text and their links. Search starts from the entities named in the question.", "8,813 entities, 12,760 relations"]],
    header=["Method", "How it finds passages", "Built from"], size=15, row_h=0.95)
text(s, 0.5, 5.55, 9.0, 1.3, [
    L("† Partial coverage.  ", "The GraphRAG graph covers only the documents that contain the answers plus 2,000 other passages, so it is not ranked against the other systems.", 15, 0),
    L("RAPTOR summaries ", "were written by a different model (gpt-oss-20b) while building the index.", 15, 8)])

# ================================================================ 8 Self-checking and agentic
s = new_slide("Retrieval Methods (3/3): Agents and Checks",
    "TIME 1:15. Five methods that add checking or reasoning on top of dense retrieval. CRAG scores each retrieved passage for relevance; if the average falls "
    "below 0.5 it rewrites the query and searches again, and drops weak passages. Self-RAG retrieves sixteen passages, keeps up to eight relevant ones, then checks "
    "that the answer is supported and useful; an unsupported answer becomes a refusal. Adaptive-RAG uses a router that picks one of three routes: answer "
    "directly, search once, or split the question into two to four sub-questions. The multi-agent debate has three roles: a drafter answers from eight passages, "
    "an auditor lists problems, and a presiding judge writes the final answer. Program-of-Thought extracts the figures as JSON, writes a short pandas script and "
    "runs it in a sandbox with a ten-second limit. Be honest: CRAG, Self-RAG and Adaptive-RAG are prompt-based re-implementations, not the original trained "
    "components. We also kept two controls: closed-book with no retrieval, and Adaptive-RAG with its no-retrieval route switched off.")
table(s, 0.5, 2.1, [2.6, 6.4], [
    ["CRAG [12]", "Scores how relevant each passage is. If the average is below 0.5, it rewrites the question and searches again."],
    ["Self-RAG [13]", "Retrieves 16 passages and keeps up to 8 relevant ones. It then checks that the answer is supported by them and useful; otherwise it refuses."],
    ["Adaptive-RAG [14]", "A first step selects one route: answer without searching, search once, or split the question into 2 to 4 sub-questions."],
    ["Multi-agent debate [15]", "A drafter answers from 8 passages. An auditor lists problems. A presiding judge writes the final answer."],
    ["Program-of-Thought [16]", "Extracts the numbers from the passages, writes a short Python program to calculate the answer and runs it in a safe environment."]],
    header=["Method", "How it checks or reasons"], size=14, row_h=0.72)
text(s, 0.5, 6.2, 9.0, 0.7, [
    L("All five start from dense retrieval. ", "Two control systems are used for reference: closed-book (no retrieval) and Adaptive-RAG without its no-retrieval route. CRAG, Self-RAG and Adaptive-RAG were re-implemented with prompts, not the original trained models.", 13, 0)])

# ================================================================ 9 Measurement
s = new_slide("Evaluation Metrics",
    "TIME 1:00. We did not rely on one number. Accuracy comes from an independent judge, gpt-oss-120b, from a different model family than the generator, which "
    "sees the full retrieved context. Key-match is a judge-free rule: every key fact of the gold answer, for example 16.8 and 13.7, must appear in the answer. "
    "Evidence recall asks whether the retrieved passages themselves contain the needed facts; this separates retrieval failure from reasoning failure. We also "
    "track refusals, faithfulness, tokens, list-price cost per correct answer and latency. Because variants of one question are not independent, intervals come "
    "from a cluster bootstrap over base questions with 5,000 resamples, and pairwise tests use Holm correction. Finally, the automatic scores were checked "
    "against human labels: a 150-run audit and a fresh blind sample of 60 runs. A prompt revision was written down and its acceptance rule fixed before any run.")
table(s, 0.5, 2.15, [2.4, 6.6], [
    ["LLM judge [17]", "Checks whether the answer is correct. We used gpt-oss-120b, a model from a different family than the answer generator."],
    ["Key-match", "A rule-based check: every key fact (for example 16.8 and 13.7) must appear in the answer. No AI model is used."],
    ["Evidence recall", "Checks whether the retrieved passages contain the required facts. It evaluates retrieval, not answer writing."],
    ["Cost and effort", "We also record tokens, cost per correct answer, time, refusal rate and faithfulness (whether claims are supported by the passages)."]],
    header=["Measure", "What it tells us"], size=15, row_h=0.62)
text(s, 0.5, 5.3, 9.0, 1.55, [
    L("Statistics.  ", "Bootstrap resampling (5,000 resamples) gave confidence intervals [18], and Holm-corrected tests controlled false positives [19].", 15, 0),
    L("Human check.  ", "A human annotator labelled 150 answers, then a new blind sample of 60 answers.", 15, 8),
    L("Pre-registered.  ", "The prompt revision and its acceptance criteria were recorded before it was run.", 15, 8)])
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
text(s, 0.5, 6.3, 9.0, 0.55, [P("No complex design outperformed the dense retriever it is built on. † GraphRAG covers only part of the corpus.", 14, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 11 Scatter
s = new_slide("Role of Passage-Level Retrieval",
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
big(s, 6.5, 2.1, 3.0, "r = 0.98", "correlation between accuracy and retrieving the correct passage", nsize=38, lsize=14)
big(s, 6.5, 3.55, 3.0, "r = 0.67", "correlation between accuracy and retrieving the correct document", nsize=38, lsize=14, color=MUTE)
text(s, 6.5, 5.0, 3.0, 1.8, [P("Annual reports were the most difficult source. The hybrid answered 58.1% of their questions, compared with 91.3% for review datasets and 92.3% for regulator reports.", 14)])

# ================================================================ 12 What went wrong
s = new_slide("Limiting Factors of Each Design",
    "TIME 1:10. Walk down the table. The hybrid wins because it finds the page with the number: evidence recall 0.80. BM25 is strong on exact names but its "
    "ranking is thrown by misleading words: its paired drop under adversarial variants was 11.5 points, the only significant one. Dense is weaker on identifiers. "
    "CRAG and Self-RAG were perfectly faithful, but their critics refused 36 and 29 percent of answerable questions, against 11 percent for BM25 and the hybrid: "
    "they acted as conservative filters, not as a source of extra correct answers. The debate used three times the tokens with the same evidence recall as dense. "
    "Program-of-Thought's code cannot fix a wrongly extracted figure. RAPTOR's summaries tend to drop the exact figure a disclosure question needs. GraphRAG "
    "stayed lowest even with oracle coverage.")
table(s, 0.5, 2.1, [2.1, 1.0, 5.9], [
    ["Hybrid + Re-ranker", "74.7%", "Retrieves the passage containing the number (80% of needed facts retrieved)."],
    ["BM25", "68.7%", "Strong on exact names, but misleading added sentences alter its ranking (accuracy fell 11.5 points)."],
    ["Dense", "65.1%", "Captures meaning well, but misses names and identifiers (31.2% on factual questions)."],
    ["CRAG, Self-RAG", "59.0%, 62.7%", "Their checking steps refused 36.1% and 28.9% of answerable questions, compared with 10.8% for the hybrid."],
    ["Multi-agent debate", "63.9%", "Retrieved the same evidence as dense retrieval but used three times the tokens."],
    ["Program-of-Thought", "54.2%", "Code cannot correct a figure that was extracted incorrectly."],
    ["RAPTOR", "47.0%", "Summaries omit the exact figure that a question requires."],
    ["GraphRAG †", "34.9%", "Lowest accuracy, even though its graph covers the answer documents."]],
    header=["Design", "Accuracy", "What limited it"], size=14, row_h=0.5)

# ================================================================ 13 Grader
s = new_slide("Reliability of Automatic Grading",
    "TIME 1:15. To test robustness we appended four kinds of sentence to the questions without changing the right answer. We then found the AI judge was unfair. It "
    "agreed with a human on 90 percent of ordinary runs, but on the irrelevant-question variant, where a correct answer also politely declines an unrelated side "
    "question, it agreed on only 45.8 percent: it marked correct answers wrong. So we added a judge-free key-match rule and checked it on a fresh blind sample of "
    "60 runs: it agreed with 98.3 percent. We then ran a prompt revision that we had pre-registered: off-topic text fell from 57.0 to 9.4 percent of runs and it "
    "helped ten systems, but it broke Self-RAG, whose support critic rejected the new side-question sentence in 88 of 89 runs, so its adjusted accuracy fell from 58.4 "
    "to 7.9 percent. Lesson: self-checking components must be tested on mixed requests. Under the corrected scoring only BM25 showed a significant drop.")
big(s, 6.4, 2.1, 3.1, "98.3%", "agreement of key-match with 60 blind human labels", nsize=48, lsize=14)
text(s, 0.5, 2.1, 5.8, 4.7, [
    L("Judge errors.  ", "The AI judge agreed with humans on 90% of all answers. When an unrelated side question was added, agreement fell to 45.8% because correct answers were marked wrong.", 15, 0),
    L("Correction.  ", "We added a rule-based key-match check without an AI judge. It agreed with 98.3% of 60 blind human labels.", 15, 10),
    L("Prompt revision.  ", "The prompt was revised so that side questions are answered separately, using a plan fixed in advance. Off-topic text fell from 57.0% to 9.4% of answers. The revision helped ten systems but reduced Self-RAG from 58.4% to 7.9%.", 15, 10),
    L("Robustness.  ", "Among the original systems, only BM25 lost accuracy significantly (11.5 points) when misleading hints were added.", 15, 10)])
callout(s, 6.4, 4.6, 3.1, 1.8, [P("An automatic grader should be validated against human labels, and self-checking components tested on mixed questions.", 16, True, RED, align=PP_ALIGN.CENTER)])

# ================================================================ 15 Best variant
s = new_slide("Reducing the Remaining Errors: 85.5%",
    "TIME 1:15. We then asked where the remaining errors came from. We traced every required fact of the 134 core questions through the 16-passage hybrid: 146 of 189 "
    "reached the generator. Of the 43 that did not, 24 were already in the 64-candidate pool but ranked below sixteen, 16 were in a retriever's top 200 but outside the "
    "pool, and only 3 were missing from both. Forty-two of the 43 were numeric facts and 23 were from annual reports. So the bottleneck was ordering candidates that "
    "were already found. The fix: one language-model re-ranking call over a pool of 64 passages, keeping the best eight. Evidence recall at eight passages rose from 0.807 "
    "to 0.964, and accuracy rose from 74.7 to 85.5 percent on the original questions and 83.6 percent on the combined 134. It beats the hybrid by 10.8 points, Holm p = 0.029. "
    "Be clear: this is a labelled variant, designed after seeing the failures, so we report it beside the original results; on the held-out set, which played no part in "
    "its design, evidence recall still rose from 0.598 to 0.794.")
text(s, 0.5, 2.1, 5.5, 4.7, [
    P("Source of the remaining errors", 18, True, RED),
    P("We traced 189 required facts. 146 reached the answer-generating model.", 15, before=6),
    P("The other 43 did not. 24 were retrieved but ranked 17th or lower. 16 were in the top 200 results but not among the 64 re-ranked candidates. Only 3 were never retrieved.", 15, before=6),
    P("42 of the 43 were numerical facts, and 23 came from annual reports. The problem was therefore ordering, not retrieval.", 15, before=6),
    P("Proposed solution [20]", 18, True, RED, before=14),
    P("One language-model call re-orders 64 candidate passages and passes the best 8 to the answer generator. The share of required facts in those 8 rose from 0.807 to 0.964.", 15, before=6)])
big(s, 6.2, 2.15, 3.3, "74.7%", "Hybrid + Re-ranker", nsize=44, lsize=14, color=MUTE)
text(s, 6.2, 3.45, 3.3, 0.7, [P("↓", 36, True, RED, align=PP_ALIGN.CENTER)], anchor=MSO_ANCHOR.MIDDLE)
big(s, 6.2, 4.15, 3.3, "85.5%", "with one LLM re-ranking call", nsize=48, lsize=14)
text(s, 6.2, 5.75, 3.3, 1.1, [P("+10.8 points (statistically significant, p = 0.029). This variant was designed after the error analysis and is therefore reported separately.", 13, True, MUTE, align=PP_ALIGN.CENTER)])

# ================================================================ 16 System
s = new_slide("Working System",
    "TIME 0:30. We also turned the research into a usable system. A FastAPI backend serves all 18 pipelines: the 11 architectures, 2 controls and 5 variants. The web chat "
    "lets a user ask a question, switch pipelines, or use Compare mode to run one question through several pipelines side by side, with sources shown. There is also a "
    "Streamlit dashboard for the results.")
s.shapes.add_picture(IMG, Inches(0.5), Inches(2.15), width=Inches(9.0))
text(s, 0.5, 5.2, 9.0, 1.5, [
    L("REST API.  ", "All 18 systems are available to other programs through one API.", 17, 0),
    L("Web chat.  ", "Users can ask a question, switch between pipelines, or compare several side by side with sources.", 17, 8),
    L("Dashboard.  ", "A Streamlit page presents all the results.", 17, 8)])

# ================================================================ 17 Conclusion
s = new_slide("Conclusion",
    "TIME 1:15. Each numbered point answers one research question: point 1 is RQ1 through point 5 is RQ5. In detail: RQ1: no, the hybrid beat every multi-call design. RQ2: passage-level recall explains almost all of the "
    "accuracy. RQ3: more calls cost more without being more accurate, 3.0 cents for the debate against 0.9 for the hybrid. RQ4: systems were mostly robust, but the judge "
    "alone was unreliable. RQ5: yes, the findings held. With gpt-oss-120b as generator the hybrid scored 67.5 and BM25 65.1 percent and again led. On the 58 held-out questions dense-based systems lost 20 to 31 points while BM25 lost only six, because that set leans towards exact identifiers. The remaining errors were ranking errors that one re-ranking call mostly fixed. Limitations to state "
    "honestly: only 83 core questions, one main generator, one human annotator, GraphRAG with oracle coverage, and prompt-based re-implementations. Future work: larger "
    "question sets with several annotators, better table parsing, finance-tuned re-rankers, more generators, Hindi reports, and security before confidential data. "
    "Close with: choose the right passages first, add reasoning later.")
text(s, 0.5, 2.05, 9.0, 3.3, [
    L("1.  ", "The architecture mattered less than the retrieval beneath it. Hybrid retrieval with a re-ranker answered 74.7% of questions correctly, and no complex design outperformed the dense retrieval it was built on.", 15, 0),
    L("2.  ", "Accuracy followed whether the correct passage was retrieved (correlation 0.98), rather than only the correct document (0.67).", 15, 7),
    L("3.  ", "Additional model calls increased the cost but not the accuracy. The debate cost 3.0 cents per correct answer, compared with 0.9 cents for the hybrid.", 15, 7),
    L("4.  ", "The AI judge was not reliable on its own, but a simple rule that checks key facts agreed with 98.3% of human labels.", 15, 7),
    L("5.  ", "The results held with a second answer-generating model and on 58 held-out questions. One additional re-ranking step then raised accuracy to 85.5%.", 15, 7)])
text(s, 0.5, 5.4, 4.4, 0.7, [P("Limitations: 83 core questions, one main answer-generating model and one human annotator.", 13, color=MUTE)])
text(s, 5.1, 5.4, 4.4, 0.7, [P("Future work: larger question sets, improved table parsing and Hindi-language reports.", 13, color=MUTE)])
callout(s, 0.8, 6.1, 8.4, 0.7, [P("Retrieve the right passages first; add reasoning afterwards.", 20, True, RED, align=PP_ALIGN.CENTER)])


# ================================================================ 18-19 References
def refs_slide(title, items, start):
    s = new_slide(title, "References are listed in order of first appearance in the talk. No need to read them aloud.", title_size=30)
    paras = []
    for i, t_ in enumerate(items):
        paras.append(dict(runs=[dict(text=f"[{start + i}]  ", bold=True, color=RED), dict(text=t_)], size=13, before=0 if i == 0 else 8))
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
