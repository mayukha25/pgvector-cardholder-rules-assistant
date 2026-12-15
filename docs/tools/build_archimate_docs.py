"""Builds the two ArchiMate documents from docs/archimate/model.yaml and the frozen views.

    python build_archimate_docs.py

Writes docs/Business-and-Information-Architecture.pdf (Document A) and docs/Application-and-Technology-Architecture.pdf (Document B).
Every table is generated from the model and every picture is a view generated from the same model (docs/archimate/views/),
so the documents, the pictures and the Archi export cannot disagree. The prose around them is written here.
Run docs/archimate/check_model.py and build_views.py first if the model has changed.
"""
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import yaml
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_readiness_plan import ACCENT, INK2, NAVY, ROOT, S, P, bullets, table, tag  # noqa: E402

ARCH = ROOT / "docs" / "archimate"
MODEL = yaml.safe_load((ARCH / "model.yaml").read_text(encoding="utf-8"))
VIEWS = {v["id"]: v for v in yaml.safe_load((ARCH / "views.yaml").read_text(encoding="utf-8"))["views"]}
E = {e["id"]: e for e in MODEL["elements"]}
R = MODEL["relationships"]
TODAY = date.today().strftime("%d %B %Y")
MODEL_VERSION = MODEL["model"]["version"]
WP_, WL_ = A4[0] - 36 * mm, landscape(A4)[0] - 36 * mm  # frame widths, portrait and landscape

STATUS_COLOUR = {"Built": "#0b7a24", "Partial": "#a15c00", "Designed": "#257de0", "Planned": "#5f6b7a"}
LAYERS = [("Motivation", "Why: who cares, what drives us, what we want", "#CCCCFF"),
          ("Strategy", "What the bank gets: capabilities and value", "#F5DEAA"),
          ("Business", "People, processes, services and information", "#FFFFB5"),
          ("Application", "Software components, services and data", "#B5FFFF"),
          ("Technology", "Servers, software platforms and artefacts", "#C9E7B7"),
          ("Implementation and migration", "How we get there: stages, work and deliverables", "#FFE0E0")]


# ---------------------------------------------------------------------------------------------------------------
# Model helpers
# ---------------------------------------------------------------------------------------------------------------
def nm(i):
    return E[i]["name"]


def st(i):
    s = E[i].get("status")
    return tag(s, STATUS_COLOUR[s]) if s else ("bank-owned" if E[i].get("ext") else "")


def out(rel, src, types=None):
    """Targets of relationships of type rel starting at src."""
    return [r[2] for r in R if r[0] == rel and r[1] == src and (types is None or E[r[2]]["type"] in types)]


def into(rel, dst, types=None):
    return [r[1] for r in R if r[0] == rel and r[2] == dst and (types is None or E[r[1]]["type"] in types)]


def kind(i):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", E[i]["type"]).capitalize()


def names(ids, sep="; "):
    return sep.join(nm(i) for i in ids) if ids else "-"


def by_prefix(prefix):
    return [i for i in E if i.startswith(prefix)]


def status_mix(ids):
    c = Counter(E[i]["status"] for i in ids if E[i].get("status"))
    return " · ".join(f"{c[s]} {s}" for s in ("Built", "Partial", "Designed", "Planned") if c[s]) or "-"


def confirm_mark(i):
    return " <font color='#a15c00'>(to confirm with the bank)</font>" if E[i].get("confirm") else ""


LAYER_OF = {}
for _layer, _types in {
    "Motivation": "Stakeholder Driver Assessment Goal Outcome Principle Requirement Constraint Value",
    "Strategy": "Resource Capability ValueStream CourseOfAction",
    "Business": "BusinessActor BusinessRole BusinessCollaboration BusinessProcess BusinessEvent BusinessService BusinessObject Contract Representation Product",
    "Application": "ApplicationComponent ApplicationInterface ApplicationService DataObject",
    "Technology": "Node SystemSoftware CommunicationNetwork Artifact TechnologyService",
    "Implementation and migration": "WorkPackage Deliverable Plateau Gap",
}.items():
    for _t in _types.split():
        LAYER_OF[_t] = _layer


def impact(start):
    """Everything that depends on an element: follow Realization, Serving and Assignment edges upwards (towards the business and goals)."""
    seen, frontier = {start}, [start]
    while frontier:
        nxt = []
        for x in frontier:
            for r in R:
                if r[1] == x and r[0] in ("Realization", "Serving", "Assignment") and r[2] not in seen and not r[2].startswith(("r-fr", "r-nfr", "i-")):
                    seen.add(r[2])
                    nxt.append(r[2])
        frontier = nxt
    seen.discard(start)
    return seen


# ---------------------------------------------------------------------------------------------------------------
# Page furniture and figures
# ---------------------------------------------------------------------------------------------------------------
class Doc(BaseDocTemplate):
    def __init__(self, path, title, version):
        super().__init__(str(path), pagesize=A4, title=f"Credit Card Help Desk: {title} v{version}", author="Credit Card Help Desk programme")
        self.doc_title, self.version = title, version
        pw, ph = A4
        lw, lh = landscape(A4)
        self.addPageTemplates([
            PageTemplate(id="P", frames=[Frame(18 * mm, 17 * mm, pw - 36 * mm, ph - 37 * mm, id="fp", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
                         onPage=self.furniture, pagesize=A4),
            PageTemplate(id="L", frames=[Frame(18 * mm, 15 * mm, lw - 36 * mm, lh - 33 * mm, id="fl", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
                         onPage=self.furniture, pagesize=landscape(A4))])

    def furniture(self, canvas, d):
        w, h = canvas._pagesize
        canvas.saveState()
        canvas.setFont("Arial", 7.4)
        canvas.setFillColor(colors.HexColor(INK2))
        if d.page > 1:
            canvas.drawString(18 * mm, h - 12 * mm, f"CREDIT CARD HELP DESK · {self.doc_title.upper()} · v{self.version}")
            canvas.setStrokeColor(colors.HexColor("#c7d0db"))
            canvas.setLineWidth(0.5)
            canvas.line(18 * mm, h - 13.8 * mm, w - 18 * mm, h - 13.8 * mm)
        canvas.drawRightString(w - 18 * mm, 9 * mm, f"Page {d.page}")
        canvas.drawString(18 * mm, 9 * mm, "Issued for review · confidential")
        canvas.restoreState()


def figure(view_id, orient=None, lead=None):
    """A view as a full page, landscape when it is wide. Caption states what it is for and who it is for."""
    v = VIEWS[view_id]
    path = ARCH / "views" / f"{view_id}.png"
    iw, ih = ImageReader(str(path)).getSize()
    land = (iw / ih > 1.15) if orient is None else orient == "L"
    fw, fh = (WL_, 150 * mm) if land else (WP_, 222 * mm)
    scale = min(fw / iw, fh / ih)
    img = Image(str(path), width=iw * scale, height=ih * scale)
    img.hAlign = "CENTER"
    audience = {"executive": "executives", "business": "business leads", "engineering": "engineering"}[v["audience"]]
    cap = P(f"<b>View {view_id.split('-')[0].upper()}.</b> {v['title']}. For {audience}. Generated from the model; legend in section 1.", "small")
    body = [img, Spacer(1, 2 * mm), cap]
    if land:
        return [NextPageTemplate("L"), PageBreak()] + (lead or []) + body + [NextPageTemplate("P"), PageBreak()]
    return [CondPageBreak(235 * mm)] + (lead or []) + [KeepTogether(body), Spacer(1, 3 * mm)]


def tbl(rows, widths, wide=False, **kw):
    total = WL_ if wide else WP_
    return table(rows, [w * total for w in widths], **kw)


def h1(t):
    return P(t, "h1")


def h2(t):
    return P(t, "h2")


def note(t):
    return P(t, "callout")


def front(subtitle, purpose, rows, contents):
    d = [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"), P(subtitle, "subtitle"), Spacer(1, 5 * mm), P(purpose), Spacer(1, 7 * mm),
         table([["Document control", ""]] + rows, [36 * mm, WP_ - 36 * mm], bold_first_col=True),
         Spacer(1, 6 * mm), P("<b>Contents.</b> " + contents, "small"), PageBreak()]
    return d


def control_rows(version, change, companions):
    return [["Version", f"{version}: {change}"],
            ["Source", f"Generated from the ArchiMate 3.2 model docs/archimate/model.yaml (version {MODEL_VERSION}): "
                       f"{len(E)} elements and {len(R)} relationships, checked against the ArchiMate 3.2 relationship table. "
                       "The same model produces the Archi file help-desk-model.xml, so tools and documents agree"],
            ["Code basis", "Code as of commit e193a94 (12 Dec 2026), which is part of main. "
                           "Status: Built = in the code and tested; Partial = in the code with a named gap; Designed = decided, not in the code; "
                           "Planned = after go-live or later"],
            ["Status", "Issued for review. Items marked 'to confirm with the bank' were drafted by us from the documents. Effort and timing are indicative"],
            ["Date", TODAY],
            ["Owner", "AI product owner (to be named, decision D-05)"],
            ["Companions", companions]]


def legend_block():
    """Page 4: how to read the pictures."""
    rows = [["Layer", "What it holds", "Colour"]] + [[l, d, ""] for l, d, _ in LAYERS]
    t = table(rows, [48 * mm, WP_ - 48 * mm - 24 * mm, 24 * mm], bold_first_col=True)
    from reportlab.platypus import TableStyle
    t.setStyle(TableStyle([("BACKGROUND", (2, i + 1), (2, i + 1), colors.HexColor(c)) for i, (_, _, c) in enumerate(LAYERS)]))
    img_path = ARCH / "views" / "legend.png"
    iw, ih = ImageReader(str(img_path)).getSize()
    img = Image(str(img_path), width=WP_, height=WP_ * ih / iw)
    img.hAlign = "CENTER"
    return [t, Spacer(1, 4 * mm), img, Spacer(1, 2 * mm),
            P("Where a picture shows boxes inside a box, the inner boxes realise or belong to the outer one. The element type is printed on every box, "
              "so no symbol has to be recognised.", "small")]


SYS = [i for i in E if i.startswith(("a-c-", "a-i-", "a-d-", "a-s-", "t-"))]


def plain(text):
    """A short 'in plain words' box that opens a section for readers who do not work with software."""
    return P("<b>In plain words.</b> " + text, "callout")


def progress_sentence():
    c = Counter(E[i]["status"] for i in SYS)
    return (f"Of the {len(SYS)} software and technology parts in the model, <b>{c['Built']}</b> are built and tested, <b>{c['Partial']}</b> are partly built, "
            f"<b>{c['Designed']}</b> are designed but not yet in the code, and <b>{c['Planned']}</b> are planned for after go-live.")


def blockers():
    return "; ".join(nm(c).replace("Go-live blocker: ", "") for c in by_prefix("m-c-"))


def glance_a():
    outs = [nm(o) for o in by_prefix("m-o-")]
    return [h1("At a glance"),
            P("The help desk is a service that answers a credit-card customer's question about their own card, in plain language, using only the bank's approved documents. "
              "When it is not sure, it passes the customer to a person. This page is the whole story in brief; the rest of the document gives the detail."),
            h2("How one answer is produced"),
            *bullets(["A customer asks a question, or a contact-centre agent asks it for them (the first release is for staff, then customers).",
                      "The help desk looks for the approved rule that matches the question.",
                      "If no rule matches well enough, it stops and hands over to a person, with the reason and the context.",
                      "Otherwise it writes a short answer, and separate checks confirm every figure, currency and card type against the rule.",
                      "The answer shows the clause it came from, and the request is recorded so it can be audited."]),
            h2("How we will know it works"),
            *bullets(outs),
            h2("How far it has got"),
            P(progress_sentence() + " The core of answering (finding the rule, the match test, checking the figures) is built. Still to build: protection of customers' personal data, the "
              "safety checks, the pipeline that keeps the rules in step with the bank's approved terms, and the platform for back-office helpers."),
            h2("What we need from the bank"),
            P(f"Four items block the customer launch: {blockers()}. In addition, {sum(1 for e in E.values() if e.get('confirm'))} items in this model were drafted by us and need the bank's confirmation (section 8)."),
            P("<b>Reading tip.</b> Each section opens with an 'In plain words' box. Terms are explained in the glossary at the end (Appendix B).", "small"),
            PageBreak()]


def glance_b():
    parts = [("a-c-api", "The front door: receives the question from the bank's app or desktop."),
             ("a-c-mask", "Hides personal details in a question before it is stored."),
             ("a-c-gate", "Stops the answer if no approved rule matches well enough."),
             ("a-c-retrieve", "Finds the closest approved rules by meaning, not just by matching words."),
             ("a-c-gen", "The AI model that words the answer from those rules."),
             ("a-c-contract", "Ordinary code that checks the figure, currency and card type before the customer sees the answer."),
             ("a-c-audit", "Records every request so it can be audited."),
             ("a-c-pipeline", "Takes the bank's updated card terms through checks and a person's approval into the rulebook."),
             ("a-c-agentrt", "A shared base on which AI helpers prepare back-office work for people to approve.")]
    rows = [["Part", "What it does, in plain words", "Status"]] + [[nm(i), t, st(i)] for i, t in parts]
    return [h1("At a glance"),
            P("The help desk works like a careful reference librarian. It does not answer from memory. It finds the relevant page of the bank's approved rulebook, writes a short answer "
              "from that page, has a checker confirm every number, and keeps a log. If it cannot find a good page, it calls a person."),
            h2("The main parts"),
            tbl(rows, [0.30, 0.53, 0.17], bold_first_col=True),
            h2("How far it has got"),
            P(progress_sentence() + " The status words are explained under the legend in section 1."),
            h2("The biggest gaps today"),
            *bullets(["The chat service has no sign-in check yet (finding B-01).", "Customers' questions are stored without hiding personal details (B-04).",
                      "The pipeline that keeps rules current and approved is designed but not built (B-05).",
                      "The production setup (a production model server (vLLM), Kubernetes, a locked vault for passwords) is designed but not built."]),
            P("<b>Reading tip.</b> Each section opens with an 'In plain words' box. Technical terms are explained in the glossary at the end (Appendix B); "
              "the tables keep the exact names and code references engineers need.", "small"),
            PageBreak()]


LADDER = [["L0 Normal", "Nothing is wrong", "AI wording with checked figures", "-"],
          ["L1 Model host lost", "Model health check fails", "The same answers from a standby host, or the exact approved clause with a banner (clause mode). In the pilot: clause mode only", "Automatic"],
          ["L2 Search or database lost", "Search or database check fails", "The top questions (fees, limits, lost-card steps) from the signed pocket rulebook; everything else goes to a person", "Automatic"],
          ["L3 Help desk unreachable", "No response from the help desk", "A safe card in the bank's own app or site: phone number and callback request", "The bank's channel, on timeout"],
          ["L4 Bank channel or sign-in down", "Outside our control", "Nothing from us; contact-centre staff keep working without the help desk", "Not ours to switch"]]
NOT_IN_PLAN = ("<b>In the plan.</b> These items are carried by tasks T11.13 to T11.20 (resilience, risk M-49) and T10.5 to T10.9 "
               "(struggle signals and handover, risk M-50) in the Engineering Implementation Guide v1.17. With them the plan has 165 tasks, 63 in the pilot.")


def stage_table(tag):
    rows = [["Item", "Kind", "Status", "First in"]]
    for i, e in E.items():
        if e.get("phase") and tag in e.get("src", ""):
            rows.append([nm(i) + confirm_mark(i), kind(i), st(i), e["phase"]])
    return tbl(rows, [0.50, 0.19, 0.13, 0.18], bold_first_col=True)


def ladder_table():
    return tbl([["Level", "Trigger", "What the customer sees", "Switched by"]] + LADDER, [0.19, 0.2, 0.41, 0.2], bold_first_col=True)


# ===============================================================================================================
# Document A: Business and Information Architecture
# ===============================================================================================================
def doc_a():
    st_ = []
    caps = by_prefix("s-cap-")
    goals = by_prefix("m-g-")
    st_ += front("Business and information architecture",
                 "What the help desk is for, what the bank gets, how the work flows between people and software, what information it holds, "
                 "and how it rolls out. Written so that executives and business leads can follow the whole picture and see where each of their "
                 "concerns is met; the Application and Technology Architecture takes the same model down to components and servers. Every picture "
                 "is one view of a single ArchiMate model, an industry standard for drawing how a business and its technology fit together.",
                 control_rows("1.3", "design stages 1 and 2 linked to the revised plan (tasks and risks M-49, M-50); content otherwise as 1.2", "Application and Technology Architecture (same model, engineering view) · Product Overview · Solution Architecture · "
                              "Architecture Decision Records · Production Readiness and Go-Live Plan · Engineering Implementation Guide"),
                 "At a glance · 1 How to read this document · 2 Why we are building it · 3 What the bank gets · 4 How the work flows · 5 The information the help desk holds · "
                 "6 Rollout · 7 From goal to server: what a change touches · 8 What the bank needs to confirm · Appendix A Requirements and what realises them · Appendix B Glossary")

    st_ += glance_a()

    # ------------------------------------------------------------------ 1
    st_ += [h1("1. How to read this document"),
            P("<b>One model, several drawings.</b> Think of the plans for a building: one set of facts, but the electrician, the owner and the planning "
              "office each need a different drawing. This document does the same for the help desk. There is a single model of the help desk "
              f"({len(E)} elements and {len(R)} relationships between them) and each picture shows one slice of it for one kind of reader. "
              "Because every picture comes from the same model, a change in one place shows up everywhere."),
            h2("1.1 Who should read what"),
            tbl([["Reader", "Start with", "What you will find"],
                 ["Executives", "Sections 2, 3, 6 and 7", "Why the help desk exists, the capabilities the bank gets, the rollout with its blockers, and how a goal connects to the software that delivers it"],
                 ["Business leads (card products, contact centre, compliance, risk)", "Sections 4, 5 and 8", "Who does what in each process, where people stay in charge, the information involved, and what we need the bank to confirm"],
                 ["Engineering and architecture", "Section 7, then the companion document", "The cross-layer view and impact walk-throughs; the Application and Technology Architecture holds the component and server views"]],
                [0.26, 0.2, 0.54], bold_first_col=True),
            h2("1.2 The six layers"),
            P("ArchiMate sorts everything into layers, from the reasons for the project down to the servers. Each picture uses the layer colours below."),
            ]
    st_ += legend_block()
    st_ += [h2("1.3 What 'to confirm with the bank' means"),
            P("We drafted some of this model ourselves from the design documents: the capabilities, the two value streams, the regulatory and trust drivers, the safety goal, "
              "and which requirement is realised by which component. They are marked <font color='#a15c00'>(to confirm with the bank)</font> where they appear and listed together in section 8. "
              "Everything else comes from the product overview, the plan, the decision records and the code.")]

    # ------------------------------------------------------------------ 2
    st_ += [CondPageBreak(60 * mm), h1("2. Why we are building it")]
    st_ += [plain("Customers find card documents long, so they ask the contact centre the same things again and again. The help desk answers from the bank's approved documents only, shows where each answer came from, and hands over to a person when unsure. This section says who is affected, what pushes the project, and how success is measured.")]
    st_ += [P("Card documents are long and hard to read, so the same questions reach the contact centre again and again, at a cost per contact. Answers "
              "given by hand or by a general-purpose chatbot can be inconsistent or wrong, which is a complaint and conduct risk. Keeping the "
              "bank's knowledge current is manual. The help desk answers a cardholder's question about their own card in plain language, "
              "only from the bank's approved content, with the clause it came from, and hands over to a person when it cannot.")]
    st_ += figure("v1-motivation")
    st_ += [h2("2.1 Who cares, and about what")]
    rows = [["Stakeholder", "Cares about"]]
    for s in by_prefix("m-sh-"):
        rows.append([nm(s), names(out("Association", s))])
    st_ += [tbl(rows, [0.32, 0.68], bold_first_col=True),
            h2("2.2 What drives us")]
    rows = [["Driver", "Matters most to", "Pushes towards the goal"]]
    for d in by_prefix("m-drv-"):
        rows.append([nm(d) + confirm_mark(d), names(into("Association", d, {"Stakeholder"}), ", "), names(out("Influence", d))])
    st_ += [tbl(rows, [0.42, 0.24, 0.34], bold_first_col=True),
            h2("2.3 What we want, and how we will know")]
    st_ += [P("Each goal is tied to measurable outcomes. These are the targets the pilot and go-live are judged against.")]
    rows = [["Goal", "How we will know (outcomes)", "Principle that protects it"]]
    for g in goals:
        rows.append([nm(g) + confirm_mark(g), names(into("Realization", g, {"Outcome"})), names(into("Influence", g, {"Principle"}))])
    st_ += [tbl(rows, [0.26, 0.44, 0.30], bold_first_col=True),
            h2("2.4 Principles: how the help desk behaves")]
    st_ += bullets([nm(p) for p in by_prefix("m-p-")])
    st_ += [h2("2.5 The two strategic choices")]
    rows = [["Choice", "What it means", "Source"]]
    meaning = {"s-coa-pilot": "The first release is a staff-assist pilot: contact-centre staff use the help desk before customers do. Customer channels follow.",
               "s-coa-contract": "The help desk receives the bank's card-product terms as contract data from the bank's own key-facts process, as contract data (a structured data file in an agreed format). It builds no customer PDFs of its own and does not read PDFs as its input."}
    for c in by_prefix("s-coa-"):
        rows.append([nm(c), meaning[c], E[c]["src"]])
    st_ += [tbl(rows, [0.28, 0.58, 0.14], bold_first_col=True),
            P(f"The value both choices serve: <b>{nm('s-val-trust')}</b>.{confirm_mark('s-val-trust')}", "small")]

    # ------------------------------------------------------------------ 3
    st_ += [CondPageBreak(60 * mm), h1("3. What the bank gets: capabilities")]
    st_ += [plain("A capability is a job the bank becomes able to do, whatever software does it. The picture has six boxes, one per capability, each holding the work and the software that make it real. The table shows how much of each exists today.")]
    st_ += [P("A capability is something the bank can do once the help desk is in place, whatever the technology. There are six. "
              "Each box in the picture holds the business processes and services that make the capability real, and the software and "
              "technology services underneath. The line under each capability name states the goals it serves.")]
    st_ += figure("v2-capability-map")
    rows = [["Capability", "Serves goals", "Realised by (business, software, technology)", "Build status of the system parts"]]
    for c in caps:
        real = into("Realization", c)
        rows.append([nm(c) + confirm_mark(c), names(out("Realization", c, {"Goal"})), names(real), status_mix(real)])
    st_ += [tbl(rows, [0.18, 0.20, 0.40, 0.22], bold_first_col=True)]
    st_ += [h2("3.1 Two value streams")]
    st_ += [P("A value stream is the end-to-end path by which the bank gets value. The help desk has two, and each is served by one capability:")]
    rows = [["Value stream", "Served by", "In plain words"],
            [nm("s-vs-resolve") + confirm_mark("s-vs-resolve"), names(into("Serving", "s-vs-resolve")),
             "A cardholder asks; the help desk finds the approved rule, checks every figure, answers with its source, or hands over to a person with the reason."],
            [nm("s-vs-current") + confirm_mark("s-vs-current"), names(into("Serving", "s-vs-current")),
             "The bank changes a term; the change is checked, approved by a person, published, and reaches answers within an agreed time."]]
    st_ += [tbl(rows, [0.22, 0.28, 0.50], bold_first_col=True)]
    st_ += [note("<b>Reading the build status.</b> The capabilities describe the target. How much of each exists today is in the status column: "
                 "Built means in the code and tested. For example, finding the approved rules and checking figures are built; masking personal data, the guard models, "
                 "the knowledge pipeline and the approver console are designed but not yet in the code.")]

    # ------------------------------------------------------------------ 4
    st_ += [CondPageBreak(60 * mm), h1("4. How the work flows: processes, people and services")]
    st_ += [plain("A process is a sequence of steps. Two matter most: answering a customer, and keeping the answers in step with the bank's latest approved terms. In both, people stay in charge: a person approves every change, and a person decides each launch step.")]
    st_ += [P("Two processes matter most. One answers a cardholder; the other keeps what the help desk knows in step with what the bank has approved. "
              "People stay in charge of the second: a person approves every change, and a person decides each launch step.")]
    st_ += [h2("4.1 Answering a question")]
    st_ += [P("A cardholder asks (an event). The help desk answers from the approved rulebook. If it is not sure, or the question needs a person, it hands over to "
              "a contact-centre agent together with the reason and the context, so the customer does not have to repeat themselves.")]
    st_ += figure("v3a-process-answer")

    def process_rows(ids):
        rows = [["Process", "Starts from", "Done by", "Supported by (software services)", "Information used"]]
        for p in ids:
            by = [r[1] for r in R if r[0] == "Assignment" and r[2] == p]
            rows.append([nm(p) + (" <i>(bank)</i>" if E[p].get("ext") else ""), names(into("Triggering", p)), names(by, ", "),
                         names(into("Serving", p, {"ApplicationService"})), names(out("Access", p))])
        return rows

    st_ += [tbl(process_rows(["b-pr-answer", "b-pr-handover"]), [0.2, 0.17, 0.18, 0.22, 0.23], bold_first_col=True)]
    st_ += [h2("4.2 Keeping card terms current")]
    st_ += [P("The bank changes a card term. Its key-facts process delivers the new card-product terms as contract data. The help desk checks and merges them, "
              "reports problems back to the bank, and sets defective content aside (quarantine) with a reason instead of using it. A content approver approves the change "
              "from a short change summary, and only then is it published. Separately, every release is assured (exams, probes, independent review) "
              "and a go-live board approves go-live and each launch step.")]
    st_ += figure("v3b-process-knowledge")
    st_ += [tbl(process_rows(["b-pr-submit", "b-pr-check", "b-pr-approve", "b-pr-publish", "b-pr-quarantine", "b-pr-evidence", "b-pr-report", "b-pr-assure", "b-pr-golive"]),
                [0.2, 0.17, 0.18, 0.22, 0.23], bold_first_col=True),
            h2("4.3 Where people stay in charge")]
    st_ += bullets([f"<b>Content approver</b> (bank): approves the content from a change summary before anything goes live. Principle: {nm('m-p-bank').lower()}.",
                    f"<b>Independent model validator</b> (bank): reviews each release. Principle: {nm('m-p-agents').lower()}.",
                    f"<b>Go-live board</b>: {names([r[2] for r in R if r[0] == 'Aggregation' and r[1] == 'b-col-board'], ', ')} decide go-live and each launch step.",
                    f"<b>Contact-centre agents</b> receive every handover with its reason; principle: {nm('m-p-people').lower()}."])
    st_ += [h2("4.4 Business services the help desk offers")]
    rows = [["Business service", "Offered to", "Realised by process"]]
    for s in by_prefix("b-sv-"):
        rows.append([nm(s), names(out("Serving", s)), names(into("Realization", s, {"BusinessProcess"}))])
    st_ += [tbl(rows, [0.35, 0.30, 0.35], bold_first_col=True)]

    st_ += [h2("4.5 When something breaks: staying useful during an outage")]
    st_ += [plain("If the technology the help desk runs on fails, customers still get something useful, one step down at a time, and the contact centre never depends on us. "
                  "Outages such as the one on 14 December 2026, which hit an airline's check-in systems, show the risk of depending on one provider.")]
    st_ += bullets([nm("m-p-critical"), nm("m-p-degrade"), nm("m-p-domains")])
    st_ += [P("The ladder below is what happens, one step at a time, when a part fails. The pilot builds the clause mode (L1), the safe card (L3) and the people-only switch; "
              "the pocket rulebook (L2) and the standby come before customer go-live."), ladder_table(),
            P("<b>The second copy.</b> By default a <i>cold standby</i> in an independent place: everything ready to start, machines switched off until needed. Another region of the same cloud "
              "does not count as independent. A <i>warm standby</i> (a small copy always running) is used only if the bank sets a tighter limit on downtime. Running both sites fully live is not planned.", "body"),
            P("<b>What the bank decides:</b> where the standby sits (decision D-01, and whether the bank already has a disaster-recovery site to reuse); how long the help desk may be down; "
              "and whether the bank's app or website can show the safe card.", "body"),
            stage_table("Design stage 1"), note(NOT_IN_PLAN)]
    st_ += [h2("4.6 When a customer is struggling: reaching a person")]
    st_ += [plain("No customer should have to fight the chatbot to reach a person, and nobody should have to explain their problem twice once they do. "
                  "The help desk notices struggle by simple counting, not by guessing feelings.")]
    st_ += figure("v11-handover")
    st_ += bullets(["<b>Understand faster.</b> The help desk already knows which card you hold. It offers tap-to-ask questions, repeats the question back in one line, asks at most one follow-up and never asks the same thing twice.",
                    "<b>Notice struggle.</b> Any one of these triggers an offer of a person: two misses in a row, the customer rewording the same question, words such as 'agent' or 'complaint', or a long chat with no answer.",
                    "<b>An easy exit.</b> 'Talk to a person' is visible from the first message. Lost or stolen card, fraud, disputes, complaints and any request to do something (for example, raise a limit) go straight to a person.",
                    "<b>A warm handover.</b> The agent receives a short note: what was asked, what was tried, which rule was quoted and why we handed over. If nobody is free, we say how long the wait is or book a callback. We never loop the customer.",
                    "<b>Learn from every handover.</b> Each reason feeds a weekly list of content gaps. We report 'turns to reach a person when one is needed' next to the 70% deflection target, so the help desk is not rewarded for keeping people in the chat.",
                    "<b>Pilot.</b> In the staff-assist pilot the signals are only recorded, so the thresholds can be tuned before customers see any of this."])
    st_ += [P("<b>What the bank decides:</b> who is available out of hours or whether callbacks are booked; what the contact-centre system can receive in the handover note; "
              "and how quickly a customer must be able to reach a person (compliance to confirm).", "body"),
            stage_table("Design stage 2"), note(NOT_IN_PLAN)]

    # ------------------------------------------------------------------ 5
    st_ += [CondPageBreak(60 * mm), h1("5. The information the help desk holds")]
    st_ += [plain("'Information' means the things the business talks about: a clause, a rule, an answer, an audit record. The table says where the help desk's software keeps each one. A dash means the model does not record a software store for it (the bank may hold it).")]
    st_ += [P("This is the business view of the information, not a database design (the database tables appear in the Application and Technology Architecture). "
              "The story of one rule: the bank submits card-product terms (Key Fact Statement, MITC, cardmember agreement and usage guide content). "
              "The help desk checks and splits them into <b>rule units</b>, each a clause with its figures. Approved rule units form the <b>Bank Rulebook</b>, "
              "the rules in force. An <b>answer</b> always points back to its source clause, and every request leaves an <b>audit record</b>. "
              "The bank's own <b>terms master</b> and <b>issued record</b> say what is in force and what each customer was given, and a fingerprint (a short code that changes if even one character of the document changes) ties the issued record to the exact document.")]
    st_ += figure("v9-information")
    rows = [["Business information", "Held in (software data)", "Source"]]
    for o in by_prefix("b-ob-"):
        real = into("Realization", o, {"DataObject"})
        rows.append([nm(o) + (" <i>(bank)</i>" if E[o].get("ext") else ""), (names(real) + " " + " ".join(st(r) for r in real)) if real else "-", E[o]["src"]])
    st_ += [tbl(rows, [0.40, 0.42, 0.18], bold_first_col=True),
            note("<b>Contracts.</b> Two agreements define how information crosses the boundary: the inbound contract <b>card-product-terms/v1</b> from the bank's key-facts process, "
                 "and the <b>knowledge contract</b> of a published knowledge base. Because the help desk consumes contract data and builds no PDFs, the bank's document remains the "
                 "document of record.")]

    # ------------------------------------------------------------------ 6
    st_ += [CondPageBreak(60 * mm), h1("6. Rollout: from the prototype to go-live and beyond")]
    st_ += [plain("The rollout is a staircase. Each step ends in something usable. First, contact-centre staff try the help desk in a pilot, before any customer does. Customer go-live comes next, then later extensions. Four items from the bank must be settled before customers can use it.")]
    st_ += [P("Rollout is described in plateaus: stable states the programme moves through. Each stage lists the work packages whose deliverables first appear in it. "
              "Four decisions or inputs from the bank block customer go-live. They are shown on the go-live stage.")]
    st_ += figure("v8-migration")
    st_ += [note("<b>Two release sequences, kept apart.</b> The <i>product</i> releases are: staff-assist pilot, customer go-live, answer agent. The <i>platform</i> releases are: release 1 "
                 "back-office agents, release 2 answer agent and memory, release 3 customer-facing actions, release 4 other banking domains. The pilot runs <b>without</b> the platform core "
                 "(work package 5) and the back-office agents (work package 7); both are needed for customer go-live.")]
    rows = [["Stage", "What it is", "Work packages that first appear"]]
    wp_first = {}
    order = ["i-pl-base", "i-pl-pilot", "i-pl-golive", "i-pl-agent", "i-pl-actions", "i-pl-domains"]
    for d in by_prefix("i-d-"):
        pls = out("Realization", d, {"Plateau"})
        if pls:
            wp = into("Realization", d, {"WorkPackage"})[0]
            wp_first.setdefault(min(pls, key=order.index), []).append(wp)
    for p in order:
        rows.append([nm(p), E[p]["src"], ", ".join(w[2:].upper() for w in sorted(wp_first.get(p, []), key=lambda w: int(w[4:]))) or "-"])
    st_ += [tbl(rows, [0.38, 0.40, 0.22], bold_first_col=True),
            h2("6.1 Work packages and the pilot")]
    rows = [["Work package", "Pilot scope", "Deliverable", "Stage first reached"]]
    for wp in sorted(by_prefix("i-wp"), key=lambda w: int(w[4:])):
        d = out("Realization", wp, {"Deliverable"})[0]
        pls = out("Realization", d, {"Plateau"})
        note_ = next((r[3] for r in R if r[0] == "Realization" and r[1] == d and r[2] == "i-pl-pilot" and len(r) > 3), "not in the pilot")
        rows.append([nm(wp), note_.replace("pilot scope: ", ""), nm(d), nm(min(pls, key=order.index)).split(" (")[0]])
    st_ += [tbl(rows, [0.32, 0.14, 0.34, 0.20], bold_first_col=True),
            h2("6.2 What blocks customer go-live")]
    rows = [["Blocker", "Holds back", "Source"]]
    for c in by_prefix("m-c-"):
        rows.append([nm(c).replace("Go-live blocker: ", ""), names(out("Association", c)).split(" (")[0], E[c]["src"]])
    st_ += [tbl(rows, [0.50, 0.28, 0.22], bold_first_col=True),
            h2("6.3 Findings the programme must close first")]
    st_ += [P("The assessment of the prototype found twelve blockers (B-01 to B-12) between the prototype and a production service. Each is tied to the work package that closes it.")]
    rows = [["Finding", "Closed by"]]
    for a in by_prefix("m-a-b"):
        rows.append([nm(a), names(into("Association", a, {"Deliverable"}), ", ").replace(", ", "; ")])
    st_ += [tbl(rows, [0.62, 0.38], bold_first_col=True)]

    # ------------------------------------------------------------------ 7
    st_ += [CondPageBreak(60 * mm), h1("7. From goal to server: what a change touches")]
    st_ += [plain("This section answers the question 'if we change this program or server, which business job and which goal is affected?'. The picture stacks goals, business, software and servers so you can follow a line from the bottom to the top.")]
    st_ += [P("This view stacks the layers, with goals at the top and servers at the bottom, for the answering path and the publishing step. Follow a line up to see what an element "
              "supports; follow it down to see what it depends on. It is the one view that shows why a technical choice matters to a business goal.")]
    st_ += figure("v6-layered-impact")
    st_ += [h2("7.1 Worked examples: what depends on this?")]
    st_ += [P("The model can answer 'if this changes, what is affected?' for any element. Four examples, produced by following the model's realises, serves and assigned-to links upward:")]
    rows = [["If this changes", "Business processes and services affected", "Capabilities and goals reached"]]
    for x in ["a-c-gate", "a-c-retrieve", "t-ss-pg", "a-c-publish"]:
        dep = impact(x)
        proc = [i for i in dep if E[i]["type"] in ("BusinessProcess", "BusinessService")]
        cap = [i for i in dep if E[i]["type"] in ("Capability", "Goal")]
        rows.append([f"{nm(x)} {st(x)}", names(sorted(proc)), names(sorted(cap))])
    st_ += [tbl(rows, [0.26, 0.40, 0.34], bold_first_col=True),
            P("Built, Partial and Designed show how far each element has got. An empty cell means the model records no link to that layer.", "small")]

    # ------------------------------------------------------------------ 8
    st_ += [CondPageBreak(60 * mm), h1("8. What the bank needs to confirm")]
    st_ += [plain("Some of this model is our draft, not the bank's own wording. For each row below, please answer: agree, change, or drop.")]
    st_ += [P("These elements were drafted by us from the design documents. Please confirm, correct or reject each one before the model is treated as agreed.")]
    rows = [["Element", "Type", "Why it is drafted"]]
    why = {"Driver": "Our wording, drafted from the design documents", "Goal": "Our wording, drafted from the design documents",
           "Capability": "A grouping we propose; the bank may group differently", "ValueStream": "A grouping we propose",
           "Value": "Our summary statement of the value", "Node": "Where the standby sits is the bank's decision (D-01)",
           "ApplicationComponent": "It must be shown by the bank's own channel; the bank must confirm it can host it", "Outcome": "Our proposed targets; the bank sets them"}
    for c in [i for i in E if E[i].get("confirm")]:
        rows.append([nm(c), kind(c), why.get(E[c]["type"], "")])
    st_ += [tbl(rows, [0.5, 0.15, 0.35], bold_first_col=True),
            h2("8.1 Mapping of requirements to components and goals"),
            P("The assignment of each of the 60 requirements to the service, component, interface or node that realises it, and to the goal or outcome it serves, is also our draft. "
              "Appendix A lists it in full."),
            h2("8.2 Left out on purpose"),
            ]
    st_ += bullets(["The twelve topic families of the content (they are classes of content, not architecture).",
                    "Individual decision records (D-01 onwards): they appear only as source references; the Architecture Decision Records hold them.",
                    "A Physical layer (buildings, devices): the three deployment profiles are described as technology nodes.",
                    "The retired PDF-reading intake code, because the help desk now consumes contract data only (D-37)."])

    # ------------------------------------------------------------------ appendices
    st_ += [PageBreak(), h1("Appendix A. Requirements and what realises them")]
    st_ += [P("Sixty requirements (41 functional, 19 non-functional) from the product overview, each with the element that realises it and the goal or outcome it serves. "
              "Priority and plan references come from the registers.")]
    rows = [["Requirement", "Group", "Priority", "Status", "Realised by", "Serves"]]
    for r_ in [i for i in E if i.startswith(("r-fr", "r-nfr"))]:
        e = E[r_]
        rows.append([nm(r_), e.get("group", ""), e.get("priority", ""), st(r_), names(into("Realization", r_), "; "), names(out("Realization", r_))])
    st_ += [tbl(rows, [0.27, 0.15, 0.07, 0.10, 0.25, 0.16], bold_first_col=False)]

    st_ += [CondPageBreak(60 * mm), h1("Appendix B. Glossary")]
    st_ += [tbl([["Term", "Meaning"],
                 ["ArchiMate", "An open standard (The Open Group) for drawing how a business and its technology fit together. This document follows version 3.2."],
                 ["Element and relationship", "Everything in the model is an element (a goal, a process, a component) or a relationship between two elements (realises, serves, triggers)."],
                 ["Realises", "Makes real. A process realises a service; a component realises an application service; a deliverable realises a stage of the rollout."],
                 ["Capability", "Something the bank is able to do. Described independently of the technology."],
                 ["Value stream", "The end-to-end path by which the bank gets value."],
                 ["Plateau", "A stable stage of the rollout, such as the staff-assist pilot or customer go-live."],
                 ["Work package", "A body of work that produces a deliverable. The programme has fifteen (WP0 to WP14)."],
                 ["Rule unit", "One clause of the bank's terms together with its figures; the unit the help desk searches and quotes."],
                 ["Bank Rulebook", "The set of approved rule units in force."],
                 ["Key Fact Statement, MITC", "Bank documents that state a card's key terms and the most important terms and conditions."],
                 ["Gatekeeper", "The check that stops the help desk answering when its match to an approved rule is below the threshold (0.70)."],
                 ["Built, Partial, Designed, Planned", "How far a software or technology element has got: in the code and tested; in the code with a named gap; decided but not in the code; after go-live or later."],
                 ["Contract data", "The card terms as a structured data file in an agreed format (card-product-terms/v1), sent by the bank's key-facts process. It is not a PDF."],
                 ["Quarantine", "Setting defective content aside, with a reason, instead of using it or throwing it away."],
                 ["Audit record", "The log entry kept for every request, so that anyone can later see what was asked, what was answered and from which clause."],
                 ["Handover", "Passing a customer to a contact-centre agent, together with the reason and the question, so the customer does not repeat themselves."],
                 ["Pilot", "The first release: contact-centre staff use the help desk before customers do."],
                 ["Canary launch", "Opening to a small share of customers first (5%), then more (25%, then all), so a problem is caught early."],
                 ["Requirement: FR and NFR", "FR means a functional requirement (what it does). NFR means a non-functional requirement (how well: speed, safety, privacy)."],
                 ["Blocker (B-01 to B-12)", "A finding from the assessment of the prototype that must be closed before it can be a production service."],
                 ["Driver, goal, outcome, principle", "ArchiMate words for the 'why': what pushes the project, what we want, how we will measure it, and the rules of behaviour we hold to."],
                 ["RBI, DPDP Act, DPO", "The Reserve Bank of India (regulator); India's Digital Personal Data Protection Act; the data protection officer."],
                 ["Failure domain", "A set of things that can fail together, such as one cloud provider. Two domains are independent only if one failing does not take down the other."],
                 ["Cold and warm standby", "A second copy kept ready in another place. Cold: switched off until needed. Warm: a small copy always running."],
                 ["Degradation ladder", "The fixed order of fallbacks, from normal service down to people-only service."],
                 ["Clause mode, pocket rulebook", "Fallbacks that show the exact approved text: clause mode when the AI part is down, the pocket rulebook (a small signed snapshot of the top questions) when search is down."],
                 ["Safe card", "A fixed card shown by the bank's own app or site with a phone number and a callback request, when the help desk is unreachable."],
                 ["Game day", "A rehearsal in which we rebuild the service in the second place and time it."]],
                [0.28, 0.72], bold_first_col=True)]

    path = ROOT / "docs" / "Business-and-Information-Architecture.pdf"
    Doc(path, "Business and Information Architecture", "1.3").build(st_)
    print("wrote", path)


# ===============================================================================================================
# Document B: Application and Technology Architecture
# ===============================================================================================================
def doc_b():
    s_ = []
    s_ += front("Application and technology architecture",
                "The software components, data and AI, integration points, and servers of the help desk, and how far each has got. This is the engineering view of the same ArchiMate model "
                "that the Business and Information Architecture draws on. It states plainly what is built, what is partly built, what is only designed, and what is planned, so that "
                "nobody mistakes a design for working software.",
                control_rows("1.3", "design stages 1 and 2 linked to the revised plan (tasks and risks M-49, M-50); content otherwise as 1.2", "Business and Information Architecture (same model, business view) · Solution Architecture · Architecture Decision Records · "
                             "Engineering Implementation Guide · Production Readiness and Go-Live Plan"),
                "At a glance · 1 How to read this document · 2 Where the software stands · 3 Answering a question · 4 Keeping knowledge current · 5 The agent platform and what comes later · "
                "6 Data and AI · 7 Integration landscape · 8 Technology and deployment · 9 Layered view · 10 Requirements for engineering · Appendix A Status of every system element · Appendix B Glossary of technical terms")
    comps = [i for i in E if i.startswith("a-c-")]
    allsys = [i for i in E if i.startswith(("a-c-", "a-i-", "a-d-", "a-s-", "t-"))]

    s_ += glance_b()
    s_ += [h1("1. How to read this document"),
           P("The pictures follow the ArchiMate 3.2 standard, with the layer colours and border styles explained on this page. The element type is printed on every box. "
             "The <b>border</b> is the important part for engineers: thick = Built, thin = Partial, dashed = Designed, dotted = Planned, double = owned by the bank. "
             "For the reasons behind the design, read the Business and Information Architecture and the Architecture Decision Records.")]
    s_ += legend_block()
    s_ += [h1("2. Where the software stands")]
    s_ += [plain("Every part of the system is given one of four labels: Built (working and tested), Partial (working with a known gap), Designed (decided but not yet written) and Planned (for after launch). The table counts them so nobody mistakes a design for working software.")]
    s_ += [P("Counted from the model, so it matches every picture:")]
    rows = [["Element kind", "Built", "Partial", "Designed", "Planned", "Total"]]
    for label, pref in [("Software components", "a-c-"), ("Interfaces", "a-i-"), ("Application services", "a-s-"), ("Data objects", "a-d-"),
                        ("Nodes, system software, artefacts, network and technology services", "t-")]:
        ids = [i for i in E if i.startswith(pref)]
        c = Counter(E[i]["status"] for i in ids)
        rows.append([label, c["Built"], c["Partial"], c["Designed"], c["Planned"], len(ids)])
    c = Counter(E[i]["status"] for i in allsys)
    rows.append(["All system elements", c["Built"], c["Partial"], c["Designed"], c["Planned"], len(allsys)])
    s_ += [tbl([[str(x) for x in r] for r in rows], [0.40, 0.12, 0.12, 0.14, 0.12, 0.10], bold_first_col=True),
           note("<b>What works today.</b> The core of the answering path is built and tested: finding rules by meaning (pgvector), the gatekeeper with a 0.70 match threshold, the answer "
                "contract that checks the figure, currency and tier, the embedding worker, the model training and coverage exam, and the daily KPI view. "
                "<b>What is not in the code.</b> Authentication on the chat API (blocker B-01), masking of personal data (B-04), guard models, the meaning check, "
                "the whole knowledge pipeline with its approver console, the agent platform, a production model server (vLLM), Kubernetes and a secrets store."),
           P("The code defaults worth knowing: match threshold <b>0.70</b>; retrieval depth <b>2</b> rules (a depth of 4 is proposed, decision D-44).", "small")]

    s_ += [CondPageBreak(60 * mm), h1("3. Answering a question")]
    s_ += [plain("The question goes in the front door (the Chat API). The help desk looks up approved rules by meaning rather than exact words (that is what pgvector does). If no rule matches well enough (a match score below 0.70 out of 1), it stops and hands over to a person. Otherwise the AI model words an answer, and separate code checks every number before it is shown. Each request is logged.")]
    s_ += [P("The serving path from the bank's channels to an answer and an audit record. Read top to bottom: the bank's apps and desktop reach the Chat API through the bank's API gateway "
             "and identity provider. The Chat API passes the question through masking (designed), the gatekeeper and retrieval, then the model produces an answer which the answer contract "
             "checks before it is returned and logged.")]
    s_ += figure("v4a-app-answering")
    rows = [["Component", "Status", "Where it is (code file or decision number)"]]
    for i in ["a-c-api", "a-c-mask", "a-c-gate", "a-c-retrieve", "a-c-gen", "a-c-contract", "a-c-meaning", "a-c-guard", "a-c-audit", "a-c-kpi", "a-c-embed"]:
        rows.append([nm(i), st(i), E[i]["src"]])
    s_ += [tbl(rows, [0.30, 0.13, 0.57], bold_first_col=True),
           note("<b>Open gaps on this path.</b> The chat API has no authentication and takes the bank and card from the request body (B-01, B-02). Questions are stored unmasked with no "
                "retention policy (B-04). Two of the safety layers, the guard models and the meaning check, are designed only.")]

    s_ += [h2("3.1 Struggle signals and the handover note")]
    s_ += [plain("The help desk counts simple behaviour to notice that a customer is struggling, then offers a person at once and passes on a short note so nothing has to be repeated.")]
    s_ += bullets(["<b>Signals (any one trips the offer of a person):</b> two misses in a row, the same question reworded, the words 'agent' or 'complaint', a long chat with no answer. The counter only records in the pilot.",
                   "<b>Instant handover topics:</b> lost or stolen card, fraud, disputes, complaints, and any request to do something.",
                   "<b>Handover note:</b> what was asked, what was tried, the rule quoted and the reason for the handover; it goes to the contact-centre system. If no agent is free, the customer sees the wait or books a callback."])
    s_ += [stage_table("Design stage 2"), note(NOT_IN_PLAN)]

    s_ += [CondPageBreak(60 * mm), h1("4. Keeping knowledge current")]
    s_ += [plain("Think of a conveyor belt that takes the bank's updated card terms, checks them, shows a person a short summary of what changed, and only after approval puts them into the live rulebook. None of this is built yet. Today, extracted rules go straight into the live rulebook, which is why it is a go-live blocker.")]
    s_ += [P("The governed pipeline that takes the bank's contract data to approved rules: intake, change sensing, a set-level step that merges duplicates and reports disagreements, "
             "an approver console, and publishing. Everything inside the framed box is part of the knowledge pipeline. All of it is designed and none of it is in the code yet "
             "(blocker B-05). Today extracted rules go straight to the live rulebook.")]
    s_ += figure("v4b-app-knowledge")
    rows = [["Component or interface", "Status", "Source"]]
    for i in ["a-c-pipeline", "a-c-intake", "a-i-intake", "a-c-sensor", "a-c-setlevel", "a-c-approver", "a-i-approver", "a-c-publish", "a-c-catalogue", "a-c-governread", "a-i-govread"]:
        rows.append([nm(i), st(i), E[i]["src"]])
    s_ += [tbl(rows, [0.36, 0.13, 0.51], bold_first_col=True)]

    s_ += [CondPageBreak(60 * mm), h1("5. The agent platform and what comes later")]
    s_ += [plain("An agent is an AI program that completes a task by using tools, such as checking a figure. The platform is the shared base they run on. First come back-office agents that prepare work for people to approve. After go-live come an answer agent and the later extras. All of this is designed or planned, not built.")]
    s_ += [P("The programme is building an agent platform: a runtime and harness (platform core) on which back-office agents run the intake, verification, change-summary and assurance work, "
             "with people approving. After go-live, an answer agent with read-only tools, a router between the fast path and the agent, a triage agent, an MCP server so the bank's own "
             "AI assistants can use the help desk's tools, and later enhancements (evidence view, calculator, personalisation, conversation memory, voice, spend summary) are planned.")]
    s_ += figure("v4c-app-agents")
    rows = [["Component", "Status", "Source"]]
    for i in ["a-c-agentrt", "a-c-boagents", "a-c-answeragent", "a-c-router", "a-c-triage", "a-c-mcp", "a-c-evidence", "a-c-calc", "a-c-persona", "a-c-memory", "a-c-voice", "a-c-spend"]:
        rows.append([nm(i), st(i), E[i]["src"]])
    s_ += [tbl(rows, [0.36, 0.13, 0.51], bold_first_col=True)]

    s_ += [CondPageBreak(60 * mm), h1("6. Data and AI")]
    s_ += [plain("Facts live in the bank's approved content, never inside the AI model. The model only phrases the answer; ordinary code checks the figures. An 'embedding' is a set of numbers that captures the meaning of a text so that similar meanings can be found. 'LoRA' is a light-weight way of tuning a model on the bank's own documents.")]
    s_ += [P("Facts live in the bank's approved content, never in the model. The model's job is to phrase an answer from retrieved rules; code checks the figures. "
             "The picture shows the data the serving path reads and writes, the AI and checking components, how the model is built and tested, and what it runs on.")]
    s_ += figure("v5-data-ai")
    s_ += [h2("6.1 Data objects")]
    rows = [["Data", "Status", "Realises business information", "Source"]]
    for i in by_prefix("a-d-"):
        rows.append([nm(i), st(i), names(out("Realization", i, {"BusinessObject"})), E[i]["src"]])
    s_ += [tbl(rows, [0.28, 0.13, 0.28, 0.31], bold_first_col=True),
           h2("6.2 Models and the checks around them")]
    rows = [["Item", "Status", "What it is", "Source"]]
    ai = [("s-res-model", "The answer model: a small Llama model tuned (LoRA) on the bank's rulebooks"), ("t-art-model", "The model files served locally"),
          ("t-art-embed", "The embedding model that turns questions and rules into searchable vectors"), ("a-c-gate", "Refuses to answer below the match threshold"),
          ("a-c-contract", "Treats the question as data and verifies figure, currency and tier before showing"), ("a-c-guard", "Prompt Guard and Llama Guard screen questions and answers"),
          ("a-c-meaning", "Checks the answer means what the rule says"), ("a-c-train", "Trains the answer model"), ("a-c-exam", "Coverage exam and evaluation harness")]
    for i, what in ai:
        rows.append([nm(i), st(i), what, E[i]["src"]])
    s_ += [tbl(rows, [0.27, 0.13, 0.33, 0.27], bold_first_col=True)]

    s_ += [CondPageBreak(60 * mm), h1("7. Integration landscape")]
    s_ += [plain("Integration means the places where the help desk plugs into the bank's own systems: the apps customers use, the contact-centre desktop, the sign-in service, and the source of the card terms. Boxes with a double border belong to the bank.")]
    s_ += [P("Every point where the help desk touches the bank. Bank-owned systems have a double border. The help desk offers a REST chat interface today and plans a contract intake endpoint, "
             "a governance catalogue read interface, an approver interface, an evidence interface and an MCP interface.")]
    s_ += figure("v7-integration")
    rows = [["Interface", "Status", "Offered by", "Used by (bank system)"]]
    for i in by_prefix("a-i-"):
        owner = into("Composition", i, {"ApplicationComponent"})
        users = [r[1] for r in R if r[0] == "Flow" and r[2] == i] + [r[2] for r in R if r[0] == "Flow" and r[1] in owner and E[r[2]].get("ext")]
        rows.append([nm(i), st(i), names(owner), names(sorted(set(users)))])
    s_ += [tbl(rows, [0.32, 0.13, 0.27, 0.28], bold_first_col=True),
           h2("7.1 Bank systems the help desk depends on")]
    rows = [["Bank system", "Why it matters", "Source"]]
    why = {"a-x-keyfacts": "Source of the card-product terms (contract data)", "a-x-apps": "Customer channel", "a-x-desktop": "Staff channel",
           "a-x-gw": "Front door and authentication of calls", "a-x-idp": "Identity of customers and staff", "a-x-cardacct": "Which card a customer holds (not taken from the request)",
           "a-x-ccs": "Receives handovers", "a-x-catalogue": "Governance catalogue read by the help desk (go-live blocker)", "a-x-monitor": "Receives security and audit events",
           "a-x-bankai": "The bank's own assistants may call the help desk through MCP (planned)"}
    for i in by_prefix("a-x-"):
        rows.append([nm(i), why[i], E[i]["src"]])
    s_ += [tbl(rows, [0.32, 0.46, 0.22], bold_first_col=True)]

    s_ += [CondPageBreak(60 * mm), h1("8. Technology and deployment")]
    s_ += [plain("This is the machinery underneath. Today it runs as containers (packaged programs) on servers. The production design adds a production model server (vLLM), Kubernetes (software that keeps services running and restarts them), a secrets store (a locked vault for passwords and keys) and a private network with no public entry points. Where it runs is one of three profiles, and the choice is still open.")]
    s_ += [P("Today the help desk runs as containers: an application host, a database server with PostgreSQL and pgvector, and a model server running Ollama. "
             "The production design adds vLLM, Kubernetes, a secrets store and a private network with no public ports, and offers three deployment profiles. "
             "The choice of profile is an open decision (D-01) and a go-live blocker.")]
    rows = [["Technology element", "Kind", "Status", "Source"]]
    for i in [i for i in E if i.startswith("t-") and not i.startswith("t-n-prof")]:
        rows.append([nm(i), kind(i), st(i), E[i]["src"]])
    s_ += [tbl(rows, [0.34, 0.20, 0.13, 0.33], bold_first_col=True),
           h2("8.1 Three deployment profiles")]
    rows = [["Profile", "Contains", "Status"]]
    for i in ["t-n-profA", "t-n-profB", "t-n-profC"]:
        rows.append([nm(i), names(out("Aggregation", i)), st(i)])
    s_ += [tbl(rows, [0.40, 0.45, 0.15], bold_first_col=True),
           P("All three profiles use the same versioned package (infrastructure as code and runbook), so the choice changes where the help desk runs, not what it is.", "small")]

    s_ += [h2("8.2 Resilience: failure domains and the degradation ladder")]
    s_ += [plain("When something breaks, the help desk drops one step down a ladder instead of stopping, and a second copy in an independent place can take over. "
                 "Another region of the same cloud is not independent: the outage of 14 December 2026 was reported as affecting several regions.")]
    s_ += figure("v10-resilience")
    s_ += [ladder_table(),
           h2("8.3 What each dependency needs"),
           tbl([["Dependency", "If it fails", "Rule"],
                ["DNS and certificates", "Nobody can reach us", "Secondary DNS provider; renewal alarms well before expiry"],
                ["Bank sign-in and API gateway", "Customers cannot get in", "Outside our control; the contact centre must work without us (L4)"],
                ["Model host (GPU)", "No AI wording", "Standby host with the same model files, swapped through one standard interface"],
                ["Database with pgvector", "No search", "Replica in the standby domain, plus the pocket snapshot on every node"],
                ["Container images and model files", "Cannot restart", "Copies in both domains; no start-up download from the internet"],
                ["Secrets and keys", "Cannot start", "Cached with an expiry in each domain; no single vault"],
                ["Monitoring and alerts", "We do not know we are down", "Hosted outside the primary domain"],
                ["Bank's card-terms source and catalogue", "Rules go stale", "Keep serving the last approved bundle with its 'as of' date; never block"],
                ["Our team's chat, email and tickets", "Cannot coordinate", "Phone and SMS tree"]], [0.28, 0.24, 0.48], bold_first_col=True),
           P("<b>Targets.</b> The bank sets them. We propose: drop a level automatically in under 2 minutes, bring the standby up in under 1 hour, lose under 5 minutes of audit records, and rehearse recovery every quarter (game day).", "body"),
           stage_table("Design stage 1"), note(NOT_IN_PLAN)]

    s_ += [CondPageBreak(60 * mm), h1("9. Layered view")]
    s_ += [plain("This picture links the machinery at the bottom to the business goal at the top, so you can see why a technical choice matters to the business.")]
    s_ += [P("The layered view ties the technology back to the business goal. For example, a change to PostgreSQL with pgvector reaches 'Find the approved rules' and the "
             "answering process; the Business and Information Architecture lists the impact for four elements.")]
    s_ += figure("v6-layered-impact")

    s_ += [CondPageBreak(60 * mm), h1("10. Requirements for engineering")]
    s_ += [plain("These are the 'how well' requirements: speed, safety, privacy, availability and the like, as opposed to 'what it does'. Each row names the part that delivers it.")]
    s_ += [P("The 19 non-functional requirements and what realises each. Functional requirements and their traceability are in Appendix A of the Business and Information Architecture.")]
    rows = [["Requirement", "Group", "Realised by"]]
    for r_ in [i for i in E if i.startswith("r-nfr")]:
        e = E[r_]
        rows.append([nm(r_), e.get("group", ""), names(into("Realization", r_))])
    s_ += [tbl(rows, [0.46, 0.16, 0.38], bold_first_col=False)]

    s_ += [PageBreak(), h1("Appendix A. Status of every system element")]
    s_ += [P("All application and technology elements with their status and where to find them. Elements marked Designed or Planned are not in the code.")]
    rows = [["Element", "Kind", "Status", "Source"]]
    for i in allsys:
        rows.append([nm(i), kind(i), st(i), E[i]["src"]])
    s_ += [tbl(rows, [0.34, 0.20, 0.13, 0.33], bold_first_col=False)]

    s_ += [CondPageBreak(60 * mm), h1("Appendix B. Glossary of technical terms")]
    s_ += [P("Plain-language meanings for the terms used in this document. The tables elsewhere keep the exact technical names.")]
    s_ += [tbl([["Term", "Plain meaning"],
                ["API, Chat API", "A defined way for one program to talk to another. The Chat API is the help desk's front door that receives questions."],
                ["REST", "A common style of API that works over ordinary web requests."],
                ["API gateway", "The bank's checkpoint in front of services: it receives calls and checks who is calling."],
                ["Identity provider", "The bank's sign-in service that says who a customer or staff member is."],
                ["Container, Docker", "A packaged program with everything it needs, so it runs the same on any server. Docker is the tool that runs them."],
                ["PostgreSQL, pgvector", "PostgreSQL is the database. pgvector is an add-on that lets it find text by meaning."],
                ["Embedding", "A list of numbers that captures the meaning of a text, so texts with similar meaning can be found."],
                ["Retrieval depth (K)", "How many of the closest rules are fetched for each question. Today 2; 4 is proposed (D-44)."],
                ["Match threshold (0.70)", "The minimum match score between a question and an approved rule. Below it the help desk does not answer."],
                ["LoRA", "A light-weight way of tuning an AI model on your own documents without retraining all of it."],
                ["Ollama, vLLM", "Programs that run the AI model on a server. Ollama is used today; vLLM is the production choice (designed)."],
                ["GPU", "A graphics processor; the kind of chip that runs AI models quickly."],
                ["Guard models (Prompt Guard, Llama Guard)", "Safety models that screen what customers ask and what the help desk answers."],
                ["Masking", "Hiding personal details (such as a name or number) before something is stored."],
                ["Kubernetes", "Software that runs many containers and restarts them if they fail."],
                ["Secrets store", "A locked vault for passwords and keys, so they are not kept in code or settings."],
                ["Infrastructure as code", "Describing servers and settings in files, so the same setup can be rebuilt in any environment."],
                ["MCP", "Model Context Protocol: a standard way for AI assistants to call a service's tools. The bank's own assistants could use the help desk this way (planned)."],
                ["Agent", "An AI program that completes a task by calling tools, with people approving the results."],
                ["Audit log", "The permanent record of each request, kept so it can be reviewed."],
               ["Failure domain", "A set of things that can fail together, such as one cloud provider or region."],
               ["Cold and warm standby", "A second copy kept ready in an independent place. Cold: switched off until needed. Warm: a small copy always running."],
               ["Degradation ladder (L0 to L4)", "The fixed order of fallbacks, from normal service to people-only service."],
               ["Clause mode, pocket rulebook", "Fallbacks that show verbatim approved text: clause mode without the AI model, the pocket rulebook (a signed, expiring snapshot) without search."],
               ["Safe card", "A fixed card in the bank's own channel with a phone number and callback request, shown when the help desk does not respond."],
               ["Game day", "A scheduled rehearsal of recovery in the second domain, timed."]],
               [0.30, 0.70], bold_first_col=True)]

    path = ROOT / "docs" / "Application-and-Technology-Architecture.pdf"
    Doc(path, "Application and Technology Architecture", "1.3").build(s_)
    print("wrote", path)


if __name__ == "__main__":
    doc_a()
    doc_b()
