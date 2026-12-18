"""Native, editable Word drawings (DrawingML shape groups) for the capstone report: the system block diagram, the research
methodology (Fig. 1 of the paper, re-scaled to the report's text width) and the soft-code flowcharts of Appendix A.
Every drawing replaces the paragraph that contains its marker @@DIAG:<name>@@ in the staged docx.

    python report/build/diagrams.py <in.docx> <out.docx>
"""
import importlib.util
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
CM = 360000
INK = "000000"
_id = [20000]


def nid():
    _id[0] += 1
    return _id[0]


def emu(v):
    return int(round(v * CM))


def para(text, bold=False, size=16, align="center", font="Arial"):
    return ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="200" w:lineRule="auto"/>'
            f'<w:jc w:val="{align}"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
            + ('<w:b/>' if bold else '') + f'<w:color w:val="{INK}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>')


def shape(x, y, w, h, lines, geom="rect", bold_first=True, size=16, dash=False, lw=9525, anchor="ctr", align="center",
          fill="FFFFFF", line=INK, ins=36000, name="Shape"):
    i = nid()
    paras = "".join(para(t, bold=(bold_first and k == 0), size=size, align=align) for k, t in enumerate(lines)) or para("")
    dashx = '<a:prstDash val="dash"/>' if dash else ""
    adj = '<a:avLst><a:gd name="adj" fmla="val 12000"/></a:avLst>' if geom == "roundRect" else "<a:avLst/>"
    fillx = '<a:noFill/>' if fill is None else f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
    linex = '<a:ln><a:noFill/></a:ln>' if line is None else \
        f'<a:ln w="{lw}"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill>{dashx}</a:ln>'
    return (f'<wps:wsp><wps:cNvPr id="{i}" name="{escape(name)} {i}"/><wps:cNvSpPr/>'
            f'<wps:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}">{adj}</a:prstGeom>{fillx}{linex}</wps:spPr>'
            f'<wps:txbx><w:txbxContent>{paras}</w:txbxContent></wps:txbx>'
            f'<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="{ins}" tIns="{ins // 2}" rIns="{ins}" bIns="{ins // 2}" '
            f'anchor="{anchor}" anchorCtr="0" upright="1"><a:noAutofit/></wps:bodyPr></wps:wsp>')


def seg(x1, y1, x2, y2, arrow=True, dash=False, lw=9525):
    i = nid()
    x, y, cx, cy = min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
    flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
    tail = '<a:tailEnd type="triangle" w="med" len="med"/>' if arrow else ""
    dashx = '<a:prstDash val="dash"/>' if dash else ""
    return (f'<wps:wsp><wps:cNvPr id="{i}" name="Connector {i}"/><wps:cNvCnPr/>'
            f'<wps:spPr><a:xfrm{flip}><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(cx)}" cy="{emu(cy)}"/></a:xfrm>'
            f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom><a:noFill/>'
            f'<a:ln w="{lw}"><a:solidFill><a:srgbClr val="{INK}"/></a:solidFill>{dashx}{tail}</a:ln></wps:spPr>'
            '<wps:bodyPr/></wps:wsp>')


def poly(points, arrow=True, dash=False):
    """Orthogonal polyline as straight segments; only the last segment carries the arrowhead."""
    out = []
    for k in range(len(points) - 1):
        (x1, y1), (x2, y2) = points[k], points[k + 1]
        out.append(seg(x1, y1, x2, y2, arrow=arrow and k == len(points) - 2, dash=dash))
    return out


def label(x, y, text, w=1.0, h=0.42, size=15):
    return shape(x, y, w, h, [text], fill=None, line=None, bold_first=False, size=size, ins=0, name="Label")


def group(items, W, H, name, descr):
    grp = (f'<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu(W)}" cy="{emu(H)}"/>'
           f'<a:chOff x="0" y="0"/><a:chExt cx="{emu(W)}" cy="{emu(H)}"/></a:xfrm></wpg:grpSpPr>{"".join(items)}</wpg:wgp>')
    return drawing(grp, W, H, name, descr)


def drawing(grp, W, H, name, descr):
    i = nid()
    return (f'<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{emu(W)}" cy="{emu(H)}"/>'
            '<wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{i}" name="{escape(name)}" descr="{escape(descr)}"/><wp:cNvGraphicFramePr/>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup">{grp}</a:graphicData>'
            '</a:graphic></wp:inline></w:drawing>')


# ------------------------------------------------------------------ system block diagram --------------------------------
def block():
    s = []
    LW, RX, RW = 10.4, 10.9, 3.5          # layer width; right column x and width
    layers = [
        ("Data layer", [["Annual reports and", "BRSR reports (PDF)"], ["RBI, SEBI and CCI", "reports (PDF)"], ["Review and layoff", "datasets (CSV, XLSX)"]]),
        ("Indexing layer (built once, cached)", [["Parser", "PyMuPDF / pandas"], ["Chunker", "512 words, 10% overlap"], ["Indexes", "BM25 · embeddings", "RAPTOR · GraphRAG†"]]),
        ("Retrieval and control layer (shared)", [["Entity and year", "scoping (aliases)"], ["BM25 and dense", "search (exact)"], ["Cross-encoder", "bge-reranker-base"]]),
        ("Pipeline layer (18 systems)", [["Baselines", "BM25 · Dense · Hybrid"], ["Structural · corrective", "adaptive · agentic"], ["Controls and", "labelled variants"]]),
        ("Evaluation layer", [["Benchmark runner", "spend cap, resumable"], ["Scoring", "judge · key-match · ER"], ["Analysis", "bootstrap · Holm · plots"]]),
        ("Presentation layer", [["FastAPI service", "query and results"], ["Web chat interface", "and Streamlit dashboard"], ["Report, paper and", "release archive"]]),
    ]
    y, LH, GAP = 0.0, 1.95, 0.45
    tops = []
    for k, (title, boxes) in enumerate(layers):
        s.append(shape(0, y, LW, LH, [title], anchor="t", align="left", size=16, lw=12700, name="Layer"))
        bw, bx0, bgap = 3.1, 0.25, 0.3
        for j, lines in enumerate(boxes):
            s.append(shape(bx0 + j * (bw + bgap), y + 0.55, bw, 1.2, lines, geom="roundRect", size=15, name="Block"))
        if j >= 1 and k in (1, 4):          # left-to-right flow inside the indexing and evaluation layers
            for j2 in range(2):
                x1 = bx0 + j2 * (bw + bgap) + bw
                s.append(seg(x1, y + 1.15, x1 + bgap, y + 1.15))
        tops.append(y)
        if k < len(layers) - 1:
            s.append(seg(LW / 2, y + LH, LW / 2, y + LH + GAP))
        y += LH + GAP
    H = y - GAP
    # right column: model wrapper and cloud API, beside the pipeline and evaluation layers
    wy = tops[3] + 0.2
    s.append(shape(RX, wy, RW, 1.55, ["LLM wrapper", "token and cost count,", "rate pacer, spend cap"], geom="roundRect", size=15, lw=12700))
    cy = tops[2] + 0.2
    s.append(shape(RX, cy, RW, 1.55, ["Groq API (cloud)", "generator · judge ·", "summariser · re-ranker"], size=15, dash=True, lw=12700))
    s.append(seg(LW, wy + 0.78, RX, wy + 0.78))                                  # pipelines -> wrapper
    s += poly([(LW, tops[4] + 1.15), (RX + RW / 2, tops[4] + 1.15), (RX + RW / 2, wy + 1.55)])   # evaluation (judge) -> wrapper
    s.append(seg(RX + RW / 2 - 0.4, wy, RX + RW / 2 - 0.4, cy + 1.55))         # wrapper -> API
    s.append(seg(RX + RW / 2 + 0.4, cy + 1.55, RX + RW / 2 + 0.4, wy))         # API -> wrapper
    return group(s, RX + RW, H, "System block diagram",
                 "Six layers: data, indexing, retrieval and control, pipelines, evaluation and presentation, with the LLM wrapper "
                 "and the Groq API beside the pipeline and evaluation layers.")


# ------------------------------------------------------------------ research methodology (paper Fig. 1, re-scaled) -----
def method(width_cm=14.6):
    spec = importlib.util.spec_from_file_location("fig1_shapes", ROOT / "paper" / "build" / "fig1_shapes.py")
    f1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f1)
    f1._id[0] = 30000
    xml = f1.build()
    W0, H0 = 16.5, 11.3
    W, H = width_cm, round(width_cm * H0 / W0, 3)
    xml = xml.replace(f'<wp:extent cx="{emu(W0)}" cy="{emu(H0)}"/>', f'<wp:extent cx="{emu(W)}" cy="{emu(H)}"/>', 1)
    xml = xml.replace(f'<a:off x="0" y="0"/><a:ext cx="{emu(W0)}" cy="{emu(H0)}"/><a:chOff',
                      f'<a:off x="0" y="0"/><a:ext cx="{emu(W)}" cy="{emu(H)}"/><a:chOff', 1)
    xml = xml.replace('<w:sz w:val="15"/><w:szCs w:val="15"/>', '<w:sz w:val="13"/><w:szCs w:val="13"/>')
    xml = xml.replace('wp:docPr id="9001"', 'wp:docPr id="39001"')
    m = re.search(r"<w:drawing>.*</w:drawing>", xml, re.S)
    return m.group(0)


# ------------------------------------------------------------------ flowcharts -----------------------------------------
GEOM = {"term": "flowChartTerminator", "io": "flowChartInputOutput", "proc": "rect", "dec": "flowChartDecision",
        "sub": "flowChartPredefinedProcess"}
MX, MW = 1.0, 6.6                 # main column x and width
SX, SW = 9.0, 5.0                 # side column x and width
W_FLOW = SX + SW


def height(node):                  # compact layout (7 pt text) so that most flowcharts fit two to a page
    n = len(node["text"])
    if node["kind"] == "dec":
        return 0.9 + 0.3 * n
    if node["kind"] == "io":
        return 0.38 + 0.34 * n
    return 0.16 + 0.32 * n


def flow(nodes, name):
    """nodes: list of dicts {kind, text: [lines], side: {kind, text, to: index|None, label}, down: label}.
    The main path runs down the left column; a decision's side branch goes right and, if `to` is set, rejoins the main
    column at the right edge of node `to` (below or above)."""
    s, ys, nbus = [], [], [0]
    y, GAP = 0.0, 0.3
    for nd in nodes:
        ys.append(y)
        y += height(nd) + GAP
    H = y - GAP
    cx = MX + MW / 2
    for k, nd in enumerate(nodes):
        h = height(nd)
        w = MW if nd["kind"] != "term" else MW * 0.62
        x = cx - w / 2
        s.append(shape(x, ys[k], w, h, nd["text"], geom=GEOM[nd["kind"]], bold_first=False,
                       size=13 if nd["kind"] == "dec" else 14, ins=12000 if nd["kind"] == "dec" else 24000, name=nd["kind"]))
        if k < len(nodes) - 1:
            s.append(seg(cx, ys[k] + h, cx, ys[k + 1]))
            if nd.get("down"):
                s.append(label(cx + 0.1, ys[k] + h - 0.06, nd["down"], w=0.9, h=0.34, size=13))
        side = nd.get("side")
        if side:
            sh = height(side)
            sy = ys[k] + h / 2 - sh / 2
            s.append(shape(SX, sy, SW, sh, side["text"], geom=GEOM[side["kind"]], bold_first=False, size=14, ins=24000, name="side"))
            ymid = ys[k] + h / 2
            s.append(seg(MX + MW, ymid, SX, ymid))
            s.append(label(MX + MW + 0.15, ymid - 0.38, side.get("label", "Yes"), w=0.9, h=0.34, size=13))
            t = side.get("to")
            if t is not None:
                bus = SX + SW + 0.15 + 0.14 * nbus[0]
                nbus[0] += 1
                yj = ys[t] - 0.15                      # merge into the arrow just above node t
                s += poly([(SX + SW, sy + sh / 2), (bus, sy + sh / 2), (bus, yj), (cx, yj)], arrow=False)
                s.append(seg(cx, yj, cx, ys[t]))
    return group(s, W_FLOW + 0.15 + 0.14 * nbus[0], H, name, name)


def N(kind, *text, side=None, down=None):
    d = {"kind": kind, "text": list(text)}
    if side:
        d["side"] = side
    if down:
        d["down"] = down
    return d


def S(kind, *text, to=None, label="Yes"):
    return {"kind": kind, "text": list(text), "to": to, "label": label}


FLOWS = {
    "flow_harness": [
        N("term", "Start"),
        N("io", "Read arguments: systems, question set,", "adversarial types, output file, --max-spend"),
        N("dec", "Spending cap or", "--dry-run given?", side=S("term", "Stop with an error", label="No"), down="Yes"),
        N("proc", "Load gold questions and build the", "adversarial variants (fixed rules)"),
        N("proc", "Read existing JSONL records; skip every", "(system, question) whose latest record has no error"),
        N("proc", "Take the next (system, question) job from", "the thread pool: pipeline.run(question)"),
        N("proc", "Score the answer (Fig. A.9); on an API error or", "spend cap, keep the error so it is retried later"),
        N("proc", "Append one record: answer, passages, trace,", "tokens, cost, latency, prompt version"),
        N("dec", "More jobs left?", side=S("proc", "Continue with", "the next job", to=5, label="Yes"), down="No"),
        N("io", "Print summary: runs, errors, spend"),
        N("term", "End"),
    ],
    "flow_scope": [
        N("term", "Start"),
        N("io", "Question q, number of passages k,", "ranking function (BM25 or dense)"),
        N("proc", "Detect entities named in q with the", "regular-expression alias table"),
        N("dec", "Any entity", "named?", side=S("proc", "Candidates: whole corpus,", "pool of 4k", to=6, label="No"), down="Yes"),
        N("dec", "More than one", "entity?", side=S("proc", "Equal quota per entity; rank", "each entity; interleave", "round-robin", to=6), down="No"),
        N("proc", "Rank only that entity's documents,", "pool of 4k"),
        N("dec", "Fiscal year", "named in q?", side=S("proc", "Move that year's passages", "first; score breaks ties", to=7), down="No"),
        N("io", "Return the top k passages"),
        N("term", "End"),
    ],
    "flow_hybrid": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Scoped BM25 search and scoped dense", "search, top P each (P = 32; variant: 64)"),
        N("proc", "Reciprocal rank fusion: score(d) = Σ 1 / (60 + rank);", "keep the P best fused passages"),
        N("proc", "Cross-encoder scores every (q, passage) pair;", "sort the pool by this score"),
        N("dec", "LLM re-ranking", "variant?", side=S("proc", "One gpt-oss-120b call returns", "a JSON ranking of the pool;", "fallback: cross-encoder order", to=7), down="No"),
        N("proc", "Keep the cross-encoder's top 8"),
        N("proc", "Generator answers from the 8 passages", "with the shared grounding prompt"),
        N("io", "Answer with [source] citations"),
        N("term", "End"),
    ],
    "flow_crag": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Scoped dense search, top 8 passages"),
        N("proc", "LLM scores the relevance of each", "passage (0.0 to 1.0)"),
        N("dec", "Mean relevance", "< 0.5?", side=S("proc", "Rewrite the query with the", "LLM; search the corpus again;", "score the new passages", to=5), down="No"),
        N("proc", "Drop weak passages"),
        N("dec", "Any passage", "left?", side=S("io", "Refusal sentence", label="No"), down="Yes"),
        N("proc", "Generate the answer with the", "shared grounding prompt"),
        N("term", "End"),
    ],
    "flow_selfrag": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Scoped dense search, top 16 passages"),
        N("proc", "Relevance critic (IsRel) on each passage;", "keep at most 8 relevant passages"),
        N("dec", "Any relevant", "passage?", side=S("io", "Refusal sentence", label="No"), down="Yes"),
        N("proc", "Generate the answer with the", "shared grounding prompt"),
        N("proc", "Support critic (IsSup) and", "usefulness critic (IsUse)"),
        N("dec", "Supported by", "the context?", side=S("io", "Replace answer with", "the refusal sentence", label="No"), down="Yes"),
        N("io", "Answer with citations"),
        N("term", "End"),
    ],
    "flow_adaptive": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Prompted router classifies q:", "direct, single-hop or multi-hop"),
        N("dec", "Route =", "direct?", side=S("proc", "Answer without retrieval", "(no-skip control: treat", "as single-hop instead)", to=7), down="No"),
        N("dec", "Route =", "multi-hop?", side=S("proc", "Split q into 2–4 sub-questions;", "scoped dense search for each;", "pool the passages", to=6), down="No"),
        N("proc", "Scoped dense search, top 8"),
        N("proc", "Generate the answer with the", "shared grounding prompt"),
        N("io", "Answer"),
        N("term", "End"),
    ],
    "flow_debate": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Scoped dense search, top 8 passages"),
        N("proc", "Agent A (drafter) writes an answer with", "citations, using the shared rules"),
        N("proc", "Agent B (auditor) checks arithmetic and", "citations; lists problems or 'No issues found.'"),
        N("proc", "Agent C (presiding judge) writes the final", "answer, removing unsupported claims"),
        N("dec", "Anything", "verifiable left?", side=S("io", "Refusal sentence", label="No"), down="Yes"),
        N("io", "Final answer"),
        N("term", "End"),
    ],
    "flow_pot": [
        N("term", "Start"),
        N("io", "Question q"),
        N("proc", "Scoped dense search, top 8 passages"),
        N("proc", "LLM extracts the relevant figures", "as JSON {label: number}"),
        N("dec", "Valid JSON with", "figures?", side=S("proc", "Fall back to a grounded", "answer from the passages", to=8, label="No"), down="Yes"),
        N("proc", "LLM writes a short pandas script that", "computes the answer from the figures"),
        N("proc", "Run the script in a sandboxed process", "(10 s limit, no file or network access)"),
        N("dec", "Script printed", "a RESULT?", side=S("proc", "Fallback answer", to=8, label="No"), down="Yes"),
        N("io", "Answer = printed result", "with its sources"),
        N("term", "End"),
    ],
    "flow_scoring": [
        N("term", "Start"),
        N("io", "Run record: question, gold answer,", "answer keys, evidence, passages, answer"),
        N("proc", "Normalise text: lower-case, remove", "commas, ₹, * and backticks, spaces"),
        N("proc", "Evidence recall and document recall", "from the retrieved passages"),
        N("dec", "Answer is a", "refusal?", side=S("proc", "Correct only if the question", "is unanswerable", to=7)),
        N("proc", "LLM judge (gpt-oss-120b): correct,", "faithfulness, hallucination (JSON)"),
        N("proc", "Key-match, key recall and numeric", "tolerance check (judge-free)"),
        N("dec", "Irrelevant-question", "variant?", side=S("proc", "Adjusted correct =", "key-match", to=9), down="No"),
        N("proc", "Adjusted correct = judge verdict"),
        N("io", "Scores written to the run record"),
        N("term", "End"),
    ],
}


def build_all():
    out = {"block": block(), "method": method()}
    for name, nodes in FLOWS.items():
        out[name] = flow(nodes, name)
    return out


def inject(src, dst):
    zin = zipfile.ZipFile(src)
    xml = zin.read("word/document.xml").decode("utf-8")
    drawings = build_all()
    for name, d in drawings.items():
        marker = f"@@DIAG:{name}@@"
        if marker not in xml:
            continue
        k = xml.index(marker)
        start = max(xml.rfind("<w:p>", 0, k), xml.rfind("<w:p ", 0, k))
        end = xml.index("</w:p>", k) + len("</w:p>")
        new = ('<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60" w:line="240" w:lineRule="auto"/>'
               f'<w:jc w:val="center"/></w:pPr><w:r>{d}</w:r></w:p>')
        xml = xml[:start] + new + xml[end:]
    left = re.findall(r"@@DIAG:\w+@@", xml)
    if left:
        raise SystemExit(f"unknown diagrams: {left}")
    if "xmlns:wpg=" not in xml[:3000] or "xmlns:wps=" not in xml[:3000]:
        raise SystemExit("document root lacks the wpg/wps namespaces")
    zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
    for item in zin.infolist():
        zout.writestr(item, xml.encode("utf-8") if item.filename == "word/document.xml" else zin.read(item.filename))
    zout.close()
    print("diagrams inserted:", ", ".join(drawings), "->", dst)


if __name__ == "__main__":
    inject(sys.argv[1], sys.argv[2])
