"""Builds the five programme documents from the section content in the existing builders.

    python build_all.py

build_readiness_plan.py and build_application_explained.py still hold the content; this script captures their
sections, regroups them (Solution Architecture: arc42; decision records; readiness plan; product overview), rewrites
every cross-reference to its new location, and builds the engineering guide with its plan references re-pointed.
"""
import re
import sys
from collections import Counter
from datetime import date

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table)

import harvest

plan_mod, plan_story = harvest.story_of("build_readiness_plan")
ex_mod, ex_story = harvest.story_of("build_application_explained")
PLAN, _ = harvest.sections(plan_story)
EXPL, _ = harvest.sections(ex_story)

from build_readiness_plan import INK2, NAVY, REGISTER, RESOLVED, S, P, bullets, figure, table, tag  # noqa: E402
import eng_tasks  # noqa: E402
from reportlab.lib import colors  # noqa: E402

ROOT = plan_mod.ROOT
W = A4[0] - 36 * mm
TODAY = date.today().strftime("%d %B %Y")
DOCS = {
    "A": dict(name="Architecture", title="Solution Architecture", version="1.5", file="Solution-Architecture.pdf"),
    "R": dict(name="Decision records", title="Architecture Decision Records", version="1.6", file="Architecture-Decision-Records.pdf"),
    "P": dict(name="Plan", title="Production Readiness and Go-Live Plan", version="4.6", file="Production-Readiness-Plan.pdf"),
    "O": dict(name="Overview", title="Product Overview", version="2.4", file="CreditHelpdeskApplication-Explained.pdf"),
    "G": dict(name="Engineering guide", title="Engineering Implementation Guide", file="Engineering-Implementation-Guide.pdf"),
}

# ---------------------------------------------------------------------------------------------------------------
# Structure. Each h1: (title, intro sources, [(h2 title, [sources])]). A source is (doc, key) for a whole section,
# (doc, key, "-", [subheadings]) for a section without some subchunks, or (doc, key, subheading) for one subchunk.
# "NEW:<name>" is content written in this script. Doc keys: P = old plan, E = old explainer.
# ---------------------------------------------------------------------------------------------------------------
ARCH = [
    ("Introduction and goals", [("P", "2")], [
        ("Purpose and scope", [("P", "2.1")]),
        ("Customers and delivery", [("P", "2.2")]),
        ("Positioning and commercial model", [("P", "2.3")]),
        ("Stakeholders and their concerns", ["NEW:stakeholders"])]),
    ("Constraints", [], [
        ("Regulatory alignment", [("P", "7.7")]),
        ("Regulatory controls in the architecture", [("P", "7.10")])]),
    ("Context and scope", [("P", "5"), "NEW:fig_01"], [
        ("Where the help desk sits", [("P", "5.1"), "NEW:fig_07"]),
        ("How it connects to the bank", [("P", "4.11", "How it connects to the bank")]),
        ("Downstream consumers", [("P", "6.1", "Downstream consumers")]),
        ("Integration interfaces: REST API and MCP", [("E", "6"), "NEW:fig_06"]),
        ("What the MCP server would offer", [("E", "6.1")]),
        ("Benefits of MCP", [("E", "6.2")]),
        ("Controls for the MCP interface", [("E", "6.3")])]),
    ("Solution strategy", [("P", "14")], [
        ("What each standard governs here", [("P", "14.1")]),
        ("TOGAF: method and principles", [("P", "14.2", "-", ["Transition architectures"])]),
        ("The agentic shift: what changes and why it pays here", [("P", "4.4")]),
        ("How rules are defined (D-35)", [("P", "14.9")])]),
    ("Building blocks", [("P", "4"), "NEW:fig_02"], [
        ("Agentic architecture: the component split", [("P", "4.5")]),
        ("Technology stack: what stays, what adapts, what is added", [("P", "4.6")]),
        ("Where rules are stored", [("P", "4.2"), "NEW:fig_09", "NEW:fig_10"]),
        ("Relationships between clauses: unit_link", [("P", "4.9")]),
        ("Intake: two modes, the bank decides per document type", [("P", "5.2")]),
        ("How a submission is identified, checked and routed", [("P", "5.3")]),
        ("Delivery and processing rules", [("P", "5.4")]),
        ("Deliberately excluded from intake", [("P", "5.6")]),
        ("Knowledge bases: portfolio", [("P", "6"), ("P", "6.1", "-", ["Downstream consumers"]), "NEW:fig_04"]),
        ("Data mesh principles, applied in stages", [("P", "6.2")]),
        ("Published contract: Bank Rulebook v1", [("P", "6.3"), "NEW:fig_08"]),
        ("Operating model: mesh for ownership, fabric for platform services", [("P", "6.4")])]),
    ("Runtime", [], [
        ("Change handling: process the delta, not the document", [("P", "5.5")]),
        ("Agentic AI Platform: multi-agent back office with human in the loop", [("P", "7.6")]),
        ("Conversation history, voice and spend summary", [("P", "4.12")]),
        ("How an answer is produced", ["NEW:fig_05", "NEW:fig_12"])]),
    ("Deployment", [], [
        ("Deployment profiles and sovereign hosting", [("P", "4.11", "-", ["How it connects to the bank"]), "NEW:fig_03"]),
        ("The agentic environment", [("P", "4.10")]),
        ("Capacity, scaling and regions", [("P", "4.3")]),
        ("Pre-production beside the pilot (D-36)", [("P", "9.3")])]),
    ("Cross-cutting concepts", [("P", "7")], [
        ("Privacy of data and models across the lifecycle", [("P", "7.5")]),
        ("Content policy, safe conduct and safety layers", [("P", "7.8")]),
        ("Models: roles, selection criteria and candidates", [("P", "4.7")]),
        ("Fair AI", [("P", "7.2")]),
        ("Explainable AI", [("P", "7.3")]),
        ("Accountable AI and human oversight", [("P", "7.4")]),
        ("BIAN: solution, governance, security and data", [("P", "14.3")]),
        ("DAMA-DMBOK: coverage of data management", [("P", "14.4")]),
        ("Reference and master data", [("P", "14.5")]),
        ("Metadata, classification and retention", [("P", "14.6")]),
        ("Data quality and data risk", [("P", "14.7")]),
        ("Security architecture", ["NEW:fig_11"])]),
    ("Architecture decisions", [], [
        ("Key architecture decisions (AD-1 to AD-16)", [("P", "4.1")]),
        ("Decision records", ["NEW:adr_pointer"])]),
    ("Quality requirements", [], [
        ("Evaluation gates on every change", [("P", "10.4")]),
        ("Testing standards: code and models (D-32)", [("P", "7.9")]),
        ("Model judges and human reviewers (D-33)", [("P", "7.11")])]),
    ("Risks and technical debt", [], [
        ("Design review against industry guidance", [("P", "4.8")]),
        ("Where the other risks are kept", ["NEW:risk_pointer"])]),
    ("Glossary", [("P", "B")], []),
]

PLAN_NEW = [
    ("Executive summary", [("P", "1")], []),
    ("Current state", [("P", "3")], []),
    ("Readiness register", [("P", "8")], [
        (None, [("P", "8.1")]), (None, [("P", "8.2")]), (None, [("P", "8.3")]),
        (None, [("P", "8.4")]),
        ("Additional requirements for the hosted multi-bank service", [("P", "8.5")])]),
    ("Releases and roadmap", [("P", "9")], [
        ("The first release: a staff-assist pilot (D-26)", [("P", "9.2")]),
        ("After the first bank", [("P", "9.1")]),
        ("Growth path", [("P", "2.4")])]),
    ("Acceptance criteria", [("P", "10"), "NEW:fig_13"], [
        ("Go-live criteria (first bank)", [("P", "10.1")]),
        ("Launch step gates", [("P", "10.2")]),
        ("Answer agent launch gates (after go-live)", [("P", "10.3")])]),
    ("Governance", ["NEW:governance_intro"], [
        ("Accountability: who owns what", [("P", "7.1")]),
        ("Transition states and architecture governance", [("P", "14.2", "Transition architectures")])]),
    ("Operating model after go-live", [("P", "11")], [
        ("Continuous assurance", [("P", "11.1")]),
        ("Change management", [("P", "11.2")]),
        ("Bank onboarding playbook", [("P", "11.3")])]),
    ("Risks and assumptions", [("P", "13")], [
        ("Assumptions to confirm with the first bank", [("P", "13.1")]),
        ("Risk register", [("P", "13.2")])]),
    ("Review history", [("P", "14.8")], []),
    ("Appendix A. Evidence summary", [("P", "A")], []),
]

OVERVIEW = [
    ("Purpose and scope", [("E", "2")], [
        ("Source documents", [("E", "2.1")]),
        ("Topic families: what customers can ask", [("E", "2.2")]),
        ("Not covered at launch", [("E", "2.3")])]),
    ("Business context", [("E", "1")], [
        ("The problem it solves", [("E", "1.1")]),
        ("Objectives and how success is measured", [("E", "1.2")]),
        ("Guiding principles", [("E", "1.3")])]),
    ("Stakeholders and users", [("E", "3")], [
        ("Who buys it", [("E", "3.1")]),
        ("Who uses it", [("E", "3.2")]),
        ("Key stakeholders", [("E", "4")]),
        ("Who uses what the help desk produces", [("E", "6.5")])]),
    ("How it is used", [("E", "5")], [
        ("The Agentic AI Platform: AI agents propose, people decide", [("E", "5.1")]),
        ("How the design maps to agentic AI", [("E", "5.2")]),
        ("Where it runs and how it connects to the bank", [("E", "6.4")])]),
    ("Requirements", [], [
        ("Functional requirements", [("E", "7")]),
        ("Non-functional requirements", [("E", "8")])]),
    ("Constraints, assumptions and dependencies", [("E", "11")], []),
    ("Benefits", [("E", "9")], [
        ("Less manual work", [("E", "9.1")]), ("Other benefits", [("E", "9.2")]),
        ("What the agentic design adds", [("E", "9.3")]), ("Illustration of the saving", [("E", "9.4")])]),
    ("Market, advantages and security", [("E", "10")], [
        ("What is already in the market", [("E", "10.1")]),
        ("Where this product aims to be better", [("E", "10.2")]),
        ("How it is secured", [("E", "10.3")]),
        ("Where others are stronger, and the response", [("E", "10.4")]),
        ("How a bank gets the most from it", [("E", "10.5")])]),
    ("Readiness and first release", [("E", "12")], [
        ("The first release: a pilot used by staff", [("E", "12.1")]),
        ("How safety and quality are assured", [("E", "12.3")])]),
]
STRUCTURES = {"A": ARCH, "P": PLAN_NEW, "O": OVERVIEW}

# ---------------------------------------------------------------------------------------------------------------
# Old location -> new location
# ---------------------------------------------------------------------------------------------------------------
MAP = {"P": {}, "E": {}}
for doc, struct in STRUCTURES.items():
    for i, (h1, intro, subs) in enumerate(struct, 1):
        num = str(i) if not h1.startswith("Appendix") else h1.split(".")[0]
        for s in intro:
            if isinstance(s, tuple) and len(s) == 2:
                MAP[s[0]].setdefault(s[1], (doc, num))
        for j, (_, srcs) in enumerate(subs, 1):
            for s in srcs:
                if isinstance(s, tuple) and (len(s) == 2 or s[2] == "-"):
                    MAP[s[0]].setdefault(s[1], (doc, f"{num}.{j}"))
# Chapters that dissolved, and content that was dropped
MAP["P"].update({"12": ("R", None), "4": ("A", "5"), "5": ("A", "3"), "6": ("A", "5.9"), "7": ("A", "8"), "14": ("A", "4"),
                 "2": ("A", "1"), "14.8": ("P", "9")})
MAP["E"].update({"6": ("A", "3.4"), "12.2": ("A", "4.1"), "7": ("O", "5.1"), "8": ("O", "5.2"), "4": ("O", "3.3")})

UNMAPPED = Counter()
NUM = r"\d+(?:\.\d+)?"
LIST = rf"{NUM}(?:(?:, | and | to ){NUM})*"


def _fmt(target, dest, section_word=False):
    doc, num = target
    if doc == "R":
        s = "the decision records" if dest != "R" else "these records"
    elif doc == dest:
        s = ("section " if section_word else "") + num
    else:
        s = f"{DOCS[doc]['name']} " + ("section " if section_word else "") + num
    return "\x00" + s + "\x01"  # shields the result from the later rules; removed at the end


def _map_list(text, srcmap, dest, section_word, srcname):
    parts = re.split(r"(, | and | to )", text)
    out = []
    for p in parts:
        if re.fullmatch(NUM, p):
            t = srcmap.get(p)
            if t is None:
                UNMAPPED[f"{srcname} {p}"] += 1
                out.append(p)
            else:
                out.append(_fmt(t, dest, section_word and not out))
        else:
            out.append(p)
    return "".join(out)


def rewrite(text, src, dest):
    """src: P (old plan text), E (old explainer text), G (engineering guide text)."""
    # 1. explicit references to the old plan, from any document
    def plan_ref(m):
        return _map_list(m.group(2), MAP["P"], dest, bool(m.group(1)), "plan")
    text = re.sub(rf"\b(?:readiness )?[Pp]lan,? (sections? )?({LIST})\b(?![\d%])", plan_ref, text)
    if src == "G":
        return _finish(text)
    own = MAP[src]

    # 2. "section 9.2", "sections 4.4 and 4.6"
    def sec_ref(m):
        word = m.group(1)
        body = _map_list(m.group(2), own, dest, False, src)
        lead = re.match(r"\x00(Architecture|Plan|Overview) ", body)
        if lead:
            return body.replace(lead.group(0), f"\x00{lead.group(1)} section ", 1)
        if body.startswith("\x00the decision records") or body.startswith("\x00these records"):
            return body
        return f"{word} {body}"
    text = _outside(text, lambda s: re.sub(rf"\b([Ss]ections?) ({LIST})\b(?![\d%])", sec_ref, s))

    # 3. parenthetical lists: (4.5, M-27, D-20)
    def paren(m):
        inner = m.group(1)
        items = re.split(r"(, |; )", inner)
        out = []
        for it in items:
            mm_ = re.fullmatch(rf"({NUM}(?:(?: and | to ){NUM})*)", it)
            if mm_ and "." in it and not it.startswith("0."):
                out.append(_map_list(it, own, dest, False, src))
            else:
                out.append(it)
        return "(" + "".join(out) + ")"
    text = re.sub(r"\(([^()]*)\)", paren, text)

    # 4. "in 2.1", "see 4.3"
    text = _outside(text, lambda s: re.sub(rf"\b(in|see) (\d+\.\d+)\b(?![\d%])",
                  lambda m: f"{m.group(1)} {_fmt(own[m.group(2)], dest)}" if m.group(2) in own else m.group(0), s))
    return _finish(text)


def _outside(text, fn):
    """Apply fn only to text outside already-rewritten (shielded) references."""
    parts = re.split(r"(\x00[^\x01]*\x01)", text)
    return "".join(x if x.startswith("\x00") else fn(x) for x in parts)


def _finish(text):
    # "Architecture 5.1 to Architecture 5.2" -> "Architecture 5.1 to 5.2"
    for name in ("Architecture", "Plan", "Overview"):
        text = re.sub(rf"(\x00{name} (?:section )?{NUM}\x01(?:, | and | to ))\x00{name} ", lambda m: m.group(1) + "\x00", text)
    return text.replace("\x00", "").replace("\x01", "")


def fix(f, src, dest):
    """Rebuild a captured flowable with its references rewritten."""
    if isinstance(f, Paragraph):
        return Paragraph(rewrite(f.text, src, dest), f.style, bulletText=f.bulletText)
    if isinstance(f, Table):
        f._cellvalues = [[_fix_cell(c, src, dest) for c in row] for row in f._cellvalues]
        return f
    if isinstance(f, KeepTogether):
        f._content = [fix(x, src, dest) for x in f._content]
        return f
    return f


def _fix_cell(c, src, dest):
    if isinstance(c, (list, tuple)):
        return [fix(x, src, dest) for x in c]
    return fix(c, src, dest)


def pull(source, dest):
    doc, key = source[0], source[1]
    secs = (PLAN if doc == "P" else EXPL)[key]
    if len(source) == 2:
        chunks = secs
    elif source[2] == "-":
        chunks = [c for c in secs if c[0] not in source[3]]
    else:
        chunks = [c for c in secs if c[0] == source[2]]
        assert chunks, source
        chunks = [(None, chunks[0][1][1:])]  # the subchunk's own heading becomes the new section heading
    out = []
    for _, fl in chunks:
        for f in fl:
            if isinstance(f, tuple) or isinstance(f, PageBreak):
                continue
            out.append(fix(f, "P" if doc == "P" else "E", dest))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Content written here
# ---------------------------------------------------------------------------------------------------------------
def new(name, dest):
    r = lambda t: rewrite(t, "P", dest)
    if name.startswith("fig_"):
        return figure(name)
    if name == "stakeholders":
        rows = [["Stakeholder", "Main concerns", "Where addressed"],
                ["Cardholders", "Correct, plain answers about their own card; privacy; a person when needed", r("(7.8, 7.5, 10.4)")],
                ["Contact-centre staff", "The source of each answer; speed; clean handover", r("(4.11, 7.3, 9.2)")],
                ["Bank card product team and knowledge base owner", "Control of what is said; approval; changes reaching answers", r("(5.2, 5.5, 6.1)")],
                ["Compliance and Legal", "Regulation, evidence, retention", r("(7.7, 7.10, 14.6)")],
                ["Model risk and Responsible AI", "Validation, fairness, testing, oversight", r("(4.7, 7.2, 7.4, 7.9)")],
                ["Security and privacy", "Identity, residency, masking, threats", r("(4.11, 7.5, 7.8)")],
                ["Operations", "Deployment, capacity, recovery", r("(4.3, 4.10, 4.11)")],
                ["Engineering", "What to build, in what order", "Engineering Implementation Guide"]]
        return [table(rows, [48 * mm, W - 48 * mm - 44 * mm, 44 * mm], bold_first_col=True)]
    if name == "adr_pointer":
        return [P("Every decision taken or still open (D-01 onwards) has a record in the <b>Architecture Decision Records</b>: "
                  "status, options considered, the decision, its rationale where one was recorded, when to revisit it, and the "
                  "engineering tasks that carry it out. The table above lists the standing architectural decisions; each also has a record.")]
    if name == "risk_pointer":
        return [P(r("Delivery, regulatory and product risks, with likelihood, impact and response, are kept in the readiness plan's "
                    "risk register (13.2); open issues by severity in its readiness register (8). Data risks are in 14.7."))]
    if name == "governance_intro":
        return [P("Who decides and how what is built stays true to what was decided. The architecture itself is in the Solution "
                  "Architecture; each decision has a record in the Architecture Decision Records.")]
    raise KeyError(name)


# ---------------------------------------------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------------------------------------------
def page_fn(doc):
    header = f"CREDIT CARD HELP DESK · {DOCS[doc]['title'].upper()} · v{DOCS[doc]['version']}"

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont("Arial", 7.4)
        canvas.setFillColor(colors.HexColor(INK2))
        if d.page > 1:
            canvas.drawString(18 * mm, A4[1] - 12 * mm, header)
            canvas.setStrokeColor(colors.HexColor("#c7d0db"))
            canvas.setLineWidth(0.5)
            canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}")
        canvas.drawString(18 * mm, 10 * mm, "Issued for review · confidential")
        canvas.restoreState()
    return on_page


COMPANIONS = ("Product Overview (CreditHelpdeskApplication-Explained.pdf) · Solution Architecture · Architecture Decision "
              "Records · Production Readiness and Go-Live Plan · Engineering Implementation Guide")


def front(doc, subtitle, purpose, change, standard, contents):
    d = DOCS[doc]
    return [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"), P(subtitle, "subtitle"), Spacer(1, 5 * mm), P(purpose),
            Spacer(1, 7 * mm),
            table([["Document control", ""],
                   ["Version", f"{d['version']}: {change}"],
                   ["Structure", standard],
                   ["Code basis", "Code as of commit e193a94 on branch feature/model-training-kpis (origin/main b1f2959 has the same code), checked 12 Dec 2026. Built = in the code and tested; Partial = in the code with a named gap; Designed = decided, not in the code; Planned = after go-live or later"],
                   ["Status", "Issued for review. Effort and timing are indicative"],
                   ["Date", TODAY],
                   ["Owner", "AI product owner (to be named, decision D-05)"],
                   ["Companions", COMPANIONS]],
                  [36 * mm, W - 36 * mm], bold_first_col=True),
            Spacer(1, 6 * mm), P("<b>Contents.</b> " + contents, "small"), PageBreak()]


def assemble(doc, struct):
    st = []
    for i, (h1, intro, subs) in enumerate(struct, 1):
        appendix = h1.startswith("Appendix")
        st += [CondPageBreak(70 * mm) if i > 1 else Spacer(1, 0), P(h1 if appendix else f"{i}. {h1}", "h1")]
        for s in intro:
            st += new(s[4:], doc) if isinstance(s, str) else pull(s, doc)
        for j, (h2, srcs) in enumerate(subs, 1):
            if h2 is None:  # keep the source's own title, without its old number
                s0 = srcs[0]
                h2 = re.sub(r"^\d+\.\d+ ", "", (PLAN if s0[0] == "P" else EXPL)[s0[1]][0][1][0][1])
            st.append(P(f"{i}.{j} {h2}", "h2"))
            for s in srcs:
                st += new(s[4:], doc) if isinstance(s, str) else pull(s, doc)
    return st


def contents(struct):
    return " · ".join(h if h.startswith("Appendix") else f"{i} {h}" for i, (h, _, _) in enumerate(struct, 1))


def write(doc, story):
    path = ROOT / "docs" / DOCS[doc]["file"]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                      title=f"Credit Card Help Desk: {DOCS[doc]['title']} v{DOCS[doc]['version']}",
                      author="Credit Card Help Desk programme").build(story, onFirstPage=page_fn(doc), onLaterPages=page_fn(doc))
    print("wrote", path)


# ---------------------------------------------------------------------------------------------------------------
# Decision records
# ---------------------------------------------------------------------------------------------------------------
def _cells(section, header0):
    for _, fl in PLAN[section]:
        for f in fl:
            if isinstance(f, Table) and harvest.plain(f._cellvalues[0][0]) == header0:
                return [[c.text if isinstance(c, Paragraph) else str(c) for c in row] for row in f._cellvalues[1:]]
    raise LookupError(section)


def _tasks_for(did):
    rx = re.compile(rf"\b{re.escape(did)}\b")
    return [t[0] for w in eng_tasks.WORK_PACKAGES for t in w["tasks"] if any(rx.search(x) for x in t[1:] if isinstance(x, str))]


RECORD_FIGURES = {"D-39": ["fig_08"], "D-40": ["fig_07"]}  # figures placed after these records


def decision_records():
    r = lambda t: rewrite(t, "P", "R")
    dec = _cells("12", "#")
    ad = _cells("4.1", "#")
    status_of = lambda s: "Decided" if "Decided" in s else "Proposed" if "Proposed" in s else "Open"
    st = front("R", "Architecture decision records",
               "One record per decision for the help desk and its platform: what was decided or is still open, the options, "
               "the reasoning where it was recorded, when to revisit it and the engineering tasks that carry it out.",
               "23 Dec 2026: adds D-47, the production model server (proposed). 15 Dec 2026: D-14 says the bank's own event bus is consumed through the events adapter and asks whether the bank has one. 12 Dec 2026: adds Figures 7 and 8 at D-40 and D-39; D-40 tier D marked not used (D-37); adds the code basis and status labels; D-37 to D-46 added from the KFS discussion; D-12 superseded by D-37; D-06 terminology updated (decision unchanged). First issue generated from the decision register and the architecture decisions in the readiness plan v3.22; "
               "the IDs are unchanged", "One record per decision: status, options, decision, rationale, revisit trigger, tasks",
               "1 How to read and change a record · 2 Index · 3 Programme decisions (D-) · 4 Architecture decisions (AD-)")
    st += [P("1. How to read and change a record", "h1")] + bullets([
        "<b>D- records</b> are programme decisions, many taken with or awaiting the bank. <b>AD- records</b> are standing architectural decisions.",
        "<b>Status</b> is Decided, Proposed or Open. A decided record is changed only by a new decision that says what it replaces.",
        "<b>Rationale</b> shows what the register recorded. Where it recorded none, the record says so rather than supplying one.",
        "<b>Tasks</b> are the engineering tasks that mention the decision (Engineering Implementation Guide).",
        "The architecture board (Plan 6.2) approves changes; the decision register here is the single source.",
    ])
    idx = [["ID", "Decision", "Status"]] + [[row[0], row[1], status_of(row[4])] for row in dec]
    counts = Counter(status_of(row[4]) for row in dec)
    st += [P("2. Index", "h1"),
           P(f"{len(dec)} programme decisions ({counts['Decided']} decided, {counts['Proposed']} proposed, {counts['Open']} open) "
             f"and {len(ad)} architecture decisions.", "small"),
           table(idx, [18 * mm, W - 18 * mm - 30 * mm, 30 * mm], bold_first_col=True)]
    st += [CondPageBreak(70 * mm), P("3. Programme decisions (D-)", "h1")]
    for row in dec:
        did, topic, options, decision, status = row
        tasks = _tasks_for(did)
        st.append(KeepTogether([P(f"{did} {re.sub(r'<[^>]+>', '', topic)}", "h2"),
                                table([["Field", "Record"],
                                       ["Status", r(status)],
                                       ["Options considered", r(options)],
                                       ["Decision", r(decision)],
                                       ["Rationale", "Not recorded in the decision register beyond the decision text and the sections it cites"],
                                       ["Tasks", ", ".join(tasks) if tasks else "None yet"]],
                                      [34 * mm, W - 34 * mm], bold_first_col=True)]))
        st += [f for key in RECORD_FIGURES.get(did, []) for f in figure(key)]
    st += [CondPageBreak(70 * mm), P("4. Architecture decisions (AD-)", "h1")]
    for row in ad:
        did, decision, rationale, revisit = row
        tasks = _tasks_for(did)
        short = re.split(r"[;:]", re.sub(r"<[^>]+>", "", decision))[0]
        short = short if len(short) <= 90 else short[:90].rsplit(" ", 1)[0] + " …"
        st.append(KeepTogether([P(f"{did} {short}", "h2"),
                                table([["Field", "Record"],
                                       ["Status", "Decided (standing architecture decision)"],
                                       ["Decision", r(decision)],
                                       ["Rationale", r(rationale)],
                                       ["Revisit when", r(revisit)],
                                       ["Tasks", ", ".join(tasks) if tasks else "None yet"]],
                                      [34 * mm, W - 34 * mm], bold_first_col=True)]))
    return st


# ---------------------------------------------------------------------------------------------------------------
def main():
    counts = Counter(r[1] for r in REGISTER)
    records = decision_records()  # first: it reads the decision tables before another document lays them out
    arch = front("A", "Solution architecture",
                 "How the help desk is built and why: its goals and constraints, its context and interfaces with the bank, the "
                 "strategy, the building blocks, how it runs and where it is deployed, the concepts that cut across it, the "
                 "decisions, the quality requirements and the risks. The help desk is the first domain pack on the programme's "
                 "Agentic AI Platform.",
                 "13 Dec 2026: corrects the platform release 1 wording (back-office agents, needed for go-live, after the staff-assist pilot). 12 Dec 2026: adds Figures 1 to 12 (diagrams) in place of four hand-drawn figures; adds the code basis and status labels; intake is contract data only (PDF path retired, D-37); knowledge pipeline and stage names aligned; statuses corrected. First issue moved here from the readiness plan v3.22 (sections 2.1 to 2.3, 4, 5, 6, 7.2 to 7.11, 9.3, 10.4, 14 and "
                 "the glossary) and the application explainer v1.19 (section 6.1 to 6.3); later edits are listed above",
                 "arc42 (twelve sections), with stakeholders and concerns as in ISO/IEC/IEEE 42010; TOGAF used for method and governance",
                 contents(ARCH)) + assemble("A", ARCH)
    plan = front("P", "Production readiness and go-live plan",
                 "What it takes to launch the help desk with a first bank: the readiness verdict, the current state, every open "
                 "issue by severity, the releases and roadmap, acceptance criteria, governance, the operating model and the risks.",
                 "restructured. The architecture moved to the Solution Architecture and the decisions to the Architecture Decision "
                 "Records. 15 Dec 2026: adds risks M-49 (outages) and M-50 (reaching a person) for design stages 1 and 2. 13 Dec 2026: corrects the release table, restoring platform release 1 as the back-office agents needed for go-live, after the staff-assist pilot (D-26), which runs without them. 12 Dec 2026: adds Figure 13 (go-live gates); adds the code basis and status labels; intake reworded as contract data only (D-37); real-data results shown beside generated results; status tags corrected. Earlier history: v3.22 in git",
                 "Go-live plan: verdict, register, roadmap, acceptance, governance, operations, risks",
                 contents(PLAN_NEW)) + assemble("P", PLAN_NEW)
    over = front("O", "Product overview: the application explained",
                 "What the help desk is for, what it covers, who it serves, how it is used, what it must do, what it brings and "
                 "how ready it is, for business readers.",
                 "restructured as stakeholder requirements. The MCP interface detail and the standards list moved to the Solution "
                 "Architecture. 12 Dec 2026: Figure 3 (deployment) replaces the hand-drawn figure; adds the code basis and status labels; FR-32 and FR-34 corrected to Partial; generated-case results marked; intake reworded as contract data only (D-37); FR-14 and FR-24 status corrected; NFR-05 shows the real-data result. Earlier history: v1.19 in git",
                 "Stakeholder requirements, after ISO/IEC/IEEE 29148: purpose, context, stakeholders, operating concept, "
                 "requirements, constraints, business case, readiness",
                 contents(OVERVIEW)) + assemble("O", OVERVIEW)
    write("A", arch)
    write("R", records)
    write("P", plan)
    write("O", over)

    # Engineering guide: its own builder, with references to the old plan re-pointed
    import build_engineering_guide as guide
    real = plan_mod.Paragraph

    def para(text, style, *a, **k):
        return real(rewrite(text, "G", "G"), style, *a, **k)
    plan_mod.Paragraph = para
    guide.build()
    plan_mod.Paragraph = real

    print("register:", dict(counts), "| resolved:", len(RESOLVED))
    if UNMAPPED:
        print("UNMAPPED references:", dict(UNMAPPED))


if __name__ == "__main__":
    sys.exit(main())
