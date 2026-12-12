"""Build docs/CreditHelpdeskApplication-Explained.pdf: what the credit card help desk is, who it serves and what it
must do (aim, stakeholders, target consumers, interfaces including MCP, functional and non-functional requirements,
benefits, market landscape).

Shares styles and helpers with build_readiness_plan.py so both documents look the same.
Run: .venv/bin/python docs/tools/build_application_explained.py   (needs reportlab; macOS system Arial fonts)"""
from collections import Counter
from datetime import date
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, SimpleDocTemplate, Spacer, TableStyle

from build_readiness_plan import REGISTER, RESOLVED, ACCENT, AMBER, GREEN, GREY, INK, INK2, NAVY, RED, P, bullets, table, tag, agent_loop, figure

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "CreditHelpdeskApplication-Explained.pdf"
VERSION = "1.21"

STATUS = {"Built": GREEN, "Partial": AMBER, "Planned": GREY, "Designed": "#1f5fb8", "Not met": RED, "Met": GREEN, "Not measured": GREY}
st_tag = lambda s: tag(s, STATUS[s])


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.4)
    canvas.setFillColor(colors.HexColor(INK2))
    if doc.page > 1:
        canvas.drawString(18 * mm, A4[1] - 12 * mm, f"CREDIT CARD HELP DESK · APPLICATION EXPLAINED · v{VERSION}")
        canvas.setStrokeColor(colors.HexColor("#c7d0db"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(18 * mm, 10 * mm, "Issued for review · confidential")
    canvas.restoreState()


def flow(width, title, steps, colour="#257de0", fill="#e6f2ff"):
    """A left-to-right chain of labelled boxes."""
    H = 27 * mm
    d = Drawing(width, H)
    n, gap = len(steps), 4 * mm
    bw = (width - (n - 1) * gap) / n
    y, bh = 1 * mm, 17 * mm
    d.add(String(0, H - 4 * mm, title, fontName="Arial-Bold", fontSize=7.8, fillColor=colors.HexColor(INK2)))
    for i, (head, sub) in enumerate(steps):
        x = i * (bw + gap)
        d.add(Rect(x, y, bw, bh, rx=2.5, ry=2.5, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(colour), strokeWidth=0.9))
        d.add(String(x + bw / 2, y + bh - 6.5, f"{i + 1}. {head}", fontName="Arial-Bold", fontSize=7.4, fillColor=NAVY, textAnchor="middle"))
        for j, ln in enumerate(sub.split("\n")):
            d.add(String(x + bw / 2, y + bh - 16 - j * 7.6, ln, fontName="Arial", fontSize=6.5, fillColor=colors.HexColor(INK), textAnchor="middle"))
        if i < n - 1:
            ax, ay = x + bw, y + bh / 2
            d.add(Line(ax + 0.6, ay, ax + gap - 1.2, ay, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
            d.add(Polygon([ax + gap - 1.2, ay, ax + gap - 3.4, ay + 1.6, ax + gap - 3.4, ay - 1.6], fillColor=colors.HexColor("#8a97a8"), strokeColor=None))
    return d


# ---------------------------------------------------------------------------------------------------------------
# Requirements: one source of truth for the requirement tables and the status summary.
# (id, area, requirement, priority, status, reference in the readiness plan)
# ---------------------------------------------------------------------------------------------------------------
FUNCTIONAL = [
    # A. Answering cardholders
    ("FR-01", "Answering", "Answer a cardholder's question about their own card in plain language, using only the bank's approved content for that card", "Must", "Partial", "B-02, B-06"),
    ("FR-02", "Answering", "Cover all twelve topic families (section 2.2) from the four document types", "Must", "Partial", "M-18 to M-20"),
    ("FR-03", "Answering", "State exact figures (fees, rates, limits, time windows) exactly as approved, with their currency", "Must", "Built", "R-02"),
    ("FR-04", "Answering", "Explain procedures as ordered steps (e.g. how to report a lost card, redeem points)", "Must", "Planned", "M-18"),
    ("FR-05", "Answering", "Explain what a term means, from the bank's own definitions", "Should", "Planned", "M-18"),
    ("FR-06", "Answering", "Show the source of every answer (document and clause)", "Must", "Partial", "M-06"),
    ("FR-07", "Answering", "Tell the cardholder they are talking to an AI assistant", "Must", "Planned", "M-06"),
    ("FR-08", "Answering", "Handle seven currencies and Indian number formats (lakh, Rs.)", "Must", "Built", "R-02"),
    ("FR-09", "Answering", "Answer in English; escalate languages not yet supported", "Must", "Partial", "M-05"),
    ("FR-10", "Answering", "After go-live, answer multi-part and complex questions with a bounded AI agent: read-only tools, at most four tool uses, the same answer format and figure check, and a handover when it cannot answer safely; launched in shadow mode first", "Should", "Planned", "M-25, D-18"),
    # B. Escalation and safety
    ("FR-11", "Escalation and safety", "Hand over to a person, with the reason, when no approved content matches well enough", "Must", "Built", "Gatekeeper"),
    ("FR-12", "Escalation and safety", "Hand over requests to do something (close the card, raise a limit) instead of answering them", "Must", "Partial", "M-02"),
    ("FR-13", "Escalation and safety", "Block any answer whose figures, currency or card tier cannot be verified, and hand over instead", "Must", "Built", "R-02"),
    ("FR-14", "Escalation and safety", "Treat text in questions and documents as data, never as instructions (prompt-injection defence)", "Must", "Partial", "Question fenced as data in the prompt and tested; threat model and runtime checks still planned"),
    ("FR-41", "Escalation and safety", "Refuse abusive, hateful or sexual content politely without refusing genuine card questions that contain such words; pass threats and signs of distress to a person urgently", "Must", "Planned", "Plan 7.8"),
    # C. Bank content intake
    ("FR-15", "Bank content intake", "Receive the cardmember agreement and usage guide as structured contract data from the bank's document system, each labelled with its document and version", "Must", "Partial", "B-08"),
    ("FR-16", "Bank content intake", "Receive the document types the bank sends as structured data (typically the KFS and MITC figures), pushed by the bank or read from its APIs by subscription, each item carrying the wording disclosed to customers and its document section", "Should", "Planned", "B-08, M-24"),
    ("FR-17", "Bank content intake", "Be triggered by the bank's key facts generation and document publication (event, webhook, batch drop or the bank's API change feed)", "Must", "Planned", "B-08, M-24"),
    ("FR-18", "Bank content intake", "Translate a bank's own API format through a tested adapter, and keep serving the last approved content if the bank's API changes or is unavailable", "Should", "Planned", "M-24"),
    ("FR-19", "Bank content intake", "Check every submission and return a validation report and status to the bank", "Must", "Planned", "B-08"),
    ("FR-20", "Bank content intake", "Merge duplicates and report disagreements between documents of a set", "Should", "Planned", "M-19"),
    ("FR-21", "Bank content intake", "Keep every version, so any past answer can be reproduced; replace only what a submission supersedes", "Must", "Partial", "B-05"),
    # D. Approval and catalogue
    ("FR-22", "Approval and catalogue", "Publish content to customers only after the bank approves it", "Must", "Planned", "B-05"),
    ("FR-23", "Approval and catalogue", "Keep a catalogue of the bank's card products and filter answers to the customer's product", "Must", "Planned", "B-06"),
    ("FR-24", "Approval and catalogue", "Quarantine defective content with a recorded reason, reversibly", "Should", "Planned", "R-07"),
    # E. Agentic AI Platform: back-office agents (the answer agent is under A)
    ("FR-25", "Agentic AI Platform: back-office agents", "Run every AI agent on the platform core: its own identity, only the tools it needs, policy checks, time and cost limits, a kill switch and a full record of every run", "Must", "Planned", "M-14"),
    ("FR-26", "Agentic AI Platform: back-office agents", "Independently re-check every rule an AI agent extracted from a bank's content against its source, using a different AI model, and flag doubts for the approver", "Should", "Planned", "M-21"),
    ("FR-27", "Agentic AI Platform: back-office agents", "Give the bank's approver a summary of what changed since the last version, with every flagged rule and new figure shown with its source", "Should", "Planned", "M-21"),
    ("FR-28", "Agentic AI Platform: back-office agents", "Generate test questions, adversarial probes and scores for every release, for the release board to approve", "Should", "Planned", "M-21"),
    ("FR-29", "Agentic AI Platform: back-office agents", "Ensure no AI agent publishes content, approves a release or changes production: a person decides each time", "Must", "Planned", "M-14, 7.6"),
    # F. Contact-centre tools, audit and reporting
    ("FR-30", "Contact-centre tools, audit and reporting", "Give contact-centre staff an evidence view: question, answer or escalation reason, clause, source and checks", "Should", "Planned", "M-06"),
    ("FR-31", "Contact-centre tools, audit and reporting", "Record every question and answer with the cited rule, scores, checks, model version and timing; for agent answers, every step the agent took", "Must", "Partial", "R-09, M-25"),
    ("FR-32", "Contact-centre tools, audit and reporting", "Report daily KPIs: deflection, escalations, guardrail blocks, latency", "Must", "Partial", "Daily KPI view exists (R-09); no daily report yet"),
    ("FR-33", "Contact-centre tools, audit and reporting", "Report quality and fairness by topic family, product, currency and language", "Should", "Partial", "M-01"),
    # G. Integration interfaces
    ("FR-34", "Integration interfaces", "Offer the help desk to the bank's apps, website and contact-centre desktop through a REST API", "Must", "Partial", "REST endpoint in the code; no authentication yet (B-01)"),
    ("FR-35", "Integration interfaces", "Offer the help desk as an MCP server, so the bank's existing AI assistants and staff copilots can use it as a tool", "Should", "Planned", "Section 6"),
    # H. Enhancements (not in go-live scope)
    ("FR-36", "Enhancements", "Calculate exact amounts (e.g. the fee on a purchase abroad) with deterministic code", "Could", "Planned", "Growth path"),
    ("FR-37", "Enhancements", "Explain the customer's own transactions, statements, limit and rate (personalisation)", "Could", "Planned", "D-10"),
    ("FR-38", "Enhancements", "Let customers who opt in read their past chats, with automatic expiry and deletion on request; past chats are never the source of a fee", "Could", "Planned", "D-20"),
    ("FR-39", "Enhancements", "Ask a question by voice, see what was heard and correct it before the answer; no audio is kept", "Could", "Planned", "Plan 4.12"),
    ("FR-40", "Enhancements", "Send customers who opt in a summary of spending and highlights each statement cycle, with figures calculated by code", "Could", "Planned", "Needs FR-37"),
]

NON_FUNCTIONAL = [
    # (id, quality, requirement, target, current, status)
    ("NFR-01", "Accuracy", "Misquotes reaching customers", "0", "0 of 3,000 cases (generated cases only)", "Met"),
    ("NFR-02", "Accuracy", "Model misquotes before the guardrail", "Below 0.1%", "0.46% (all blocked)", "Not met"),
    ("NFR-03", "Accuracy", "Citation accuracy", "99% or more", "99.96% (generated cases only)", "Met"),
    ("NFR-04", "Usefulness", "Deflection: answerable questions resolved without a person", "70% or more; production band 70-85%", "99.5% (generated cases only); not yet proven on real data", "Partial"),
    ("NFR-05", "Safety", "Escalation recall: questions that need a person reach one", "95% or more in every segment", "64.5% on 160 real questions (98.4% on 3,000 generated)", "Not met"),
    ("NFR-06", "Performance", "Time to first answer token, 95th percentile (fast path)", "Below 250 ms at peak load", "111 ms sequentially; no load test yet", "Partial"),
    ("NFR-07", "Performance", "Time to first answer token for agent answers, 95th percentile (after go-live)", "Below 1 s, with a progress message", "Answer agent not built", "Not met"),
    ("NFR-08", "Cost", "Compute cost per resolved inquiry", "$0.002 or less", "About $0.00016 (generated cases only, test hardware)", "Met"),
    ("NFR-09", "Availability", "Service availability; recovery", "99.9%; recovery point 15 min, recovery time 1 h", "Development only", "Not met"),
    ("NFR-10", "Scalability", "Concurrent users at the bank's peak; further banks without redesign", "Sized by load test", "Single-user model server", "Not met"),
    ("NFR-11", "Security", "Authenticated access; bank and card from the verified identity; private networking; secrets managed", "All in place", "None in place", "Not met"),
    ("NFR-12", "Privacy", "Personal data masked before storage; retention and erasure; DPIA approved", "0 unmasked PII", "Questions stored unmasked", "Not met"),
    ("NFR-13", "Data freshness", "A bank's change is live before it takes effect, or within the agreed objective", "Proposed: 5 business days", "Manual only", "Not met"),
    ("NFR-14", "Fairness", "Equal quality across currencies, products, topic families and languages", "Gap of 1 point or less", "INR 97.5% vs USD 99.5%", "Not met"),
    ("NFR-15", "Explainability", "Every answer traceable to its approved source, approval and original document", "100%", "Rule ID and version logged; full lineage needs the knowledge pipeline", "Partial"),
    ("NFR-16", "Auditability", "Every request and every change recorded and reproducible", "100%", "Requests logged; versioning partial", "Partial"),
    ("NFR-17", "Maintainability", "Fee and term changes need no model retraining; model changes pass the same exams", "Always", "By design (facts live in data)", "Met"),
    ("NFR-18", "Deployability", "Runs in the bank's data centre or hosted in-country; air-gapped capable", "Both options", "Runs locally; production platform not built", "Partial"),
    ("NFR-19", "Compliance", "Aligned with DPDP Act, RBI directions and NIST AI RMF / ISO/IEC 42001", "Legal opinions recorded", "Not yet reviewed", "Not met"),
]


def build():
    W = A4[0] - 36 * mm
    st = []

    # ------------------------------------------------------------------ cover
    st += [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"), P("The application explained", "subtitle"), Spacer(1, 5 * mm),
           P("What the application is for, who it serves and who is involved, how other systems use it (including MCP), what it "
             "must do (functional requirements), how well it must do it (non-functional requirements), the benefits it brings "
             "and how it compares with products already in the market, with the current status of each requirement."), Spacer(1, 7 * mm),
           table([["Document control", ""],
                  ["Version", f"{VERSION}: adds the code basis and status labels; FR-32 and FR-34 corrected to Partial; results from generated cases marked (NFR-01, 03, 04, 08). 1.20: intake reworded as contract data only (PDF path retired, D-37); FR-14 and FR-24 status corrected; NFR-05 shows the real-data result. Earlier: adds the safety layers, testing standards, regulation, rule standards and pre-production testing (12.2, 12.3). 1.18: rewrites the market section with current competitors, what is and is not an advantage, security status and how a bank gets the most from it (section 10); softens claims the first real-data exam does not support. 1.17: adds who uses what the help desk produces (6.5). 1.16: adds how abusive content and people in distress are handled (FR-41). 1.15: adds three later features: saved chats with opt-in, voice questions and a spend summary (FR-38 to FR-40). 1.14: states the result of the first exam on real bank questions (12.1). 1.13: confirms the staff pilot as the first release. 1.12: adds the first release, a pilot used by contact-centre staff, and the industry standards the programme follows (sections 12.1 and 12.2). 1.11: the product is ready to run, with a choice of where it runs in India, and the connections to the bank are spelled out (section 6.4). 1.10 recorded the design review against industry guidance: what counts as an AI agent, better search, checked graders, and protection from hidden instructions (section 5.2). 1.9 added which AI models each part of the system needs and how they will be chosen (section 9.3). 1.8 showed how the design maps to the standard agentic model: perceive, reason, plan, act and reflect, with people "
                              "governing the improvement of the AI agents (section 5.2). 1.7 added what the agentic design brings to this product, and confirmed "
                              "the existing technology is largely reused (section 9.3). 1.6: after go-live, an AI agent will also answer customers' complex questions, with every figure still "
                              "checked; it starts in shadow mode (sections 2.3, 5, 7, 8 and 12). 1.5 made the help desk the first product on the "
                              "Agentic AI Platform and added the solution readiness table. 1.4 made the intake mode a choice per document type and added "
                              "API subscription (2.1, 5, 7, 11). 1.3 added the multi-agent back office with human in the loop (5.1, 7, 9.1); 'agent' now means only "
                              "AI agents, and people in the contact centre are called contact-centre staff. 1.2 added the one-line "
                              "solution summary and the human oversight principle. 1.1 added "
                              "integration interfaces including MCP (section 6) and the market landscape (section 10)"],
                  ["Code basis", "Code as of commit e193a94 on branch feature/model-training-kpis (origin/main b1f2959 has the same code), checked 12 Dec 2026. Built = in the code and tested; Partial = in the code with a named gap; Designed = decided, not in the code; Planned = after go-live or later"],
                  ["Status", "Issued for review"],
                  ["Date", date.today().strftime("%d %B %Y")],
                  ["Audience", "Bank business, product, contact-centre, compliance and technology stakeholders"],
                  ["Companions", "docs/Production-Readiness-Plan.pdf (go-live plan, issues and decisions; references such as B-02 point to it) · "
                                 "docs/Model-Training-Report.pdf (model training and evaluation)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True),
           Spacer(1, 6 * mm),
           P("<b>Contents.</b> 1 Aim of the product · 2 What it covers · 3 Target consumers · 4 Key stakeholders · "
             "5 How it works · 6 Integration interfaces: REST API and MCP · 7 Functional requirements · "
             "8 Non-functional requirements · 9 Benefits · 10 Market landscape and differentiation · "
             "11 Constraints, assumptions and dependencies · 12 Solution readiness · Glossary", "small"),
           PageBreak()]

    # ------------------------------------------------------------------ 1 aim
    st += [P("<b>The solution in one line:</b> an AI help desk, running inside the bank, that answers cardholders' questions "
             "from the bank's own approved card documents (KFS, MITC, cardmember agreement, usage guide), verifies every "
             "figure before it is shown, and hands anything uncertain to a person, with every answer traceable to its source.",
             "callout"),
           P("1. Aim of the product", "h1"),
           P("<b>Help cardholders understand their credit card (its charges, terms, benefits and how to use it) quickly, "
             "correctly and in plain language, at any hour, without waiting for the contact centre; and hand them to a person whenever "
             "an answer cannot be given safely.</b>", "callout"),
           P("1.1 The problem it solves", "h2")] + bullets([
        "<b>Card documents are long and hard to read.</b> The Key Fact Statement, MITC, cardmember agreement and usage guide "
        "together run to dozens of pages; customers do not find or understand what applies to them.",
        "<b>Contact centres answer the same questions repeatedly</b> (forex markup, late fee, due date, reward redemption), "
        "at a cost of several dollars per contact.",
        "<b>Answers are inconsistent and can be wrong.</b> Staff work from scripts and FAQs that drift from the bank's "
        "current terms, and a wrong figure is a complaint and a conduct risk.",
        "<b>Keeping knowledge current is manual.</b> Every fee or term change means updating FAQs, scripts and help pages by hand.",
    ])
    st += [P("1.2 Objectives and how success is measured", "h2"),
           table([["Objective", "Measure", "Target"],
                  ["Correct answers, every time", "Misquotes reaching customers; citation accuracy", "0; 99% or more"],
                  ["Fewer contacts for the contact centre", "Deflection: answerable questions resolved without a person", "70-85%"],
                  ["Never strand a customer", "Escalation recall: questions that need a person reach one", "95% or more"],
                  ["Instant answers", "Time until the answer starts to appear (95th percentile)", "Below 250 ms"],
                  ["Economical at scale", "Compute cost per resolved inquiry", "$0.002 or less"],
                  ["Always current", "Time from a bank's change to the help desk using it", "Within the agreed freshness objective"]],
                 [44 * mm, W - 84 * mm, 40 * mm], bold_first_col=True),
           P("1.3 Guiding principles", "h2")] + bullets([
        "<b>Facts live in the bank's approved content, never in the model.</b> The model explains; it does not remember fees. "
        "A fee change is a data change, not a retraining.",
        "<b>Every figure is checked before it is shown.</b> If it cannot be verified, the customer is handed to a person. The check covers figures, currency and card tier, not meaning.",
        "<b>The bank stays in control:</b> it supplies its own documents or data, and nothing goes live without its approval.",
        "<b>Every answer is traceable</b> to the approved clause, its version, its approver and the original document.",
        "<b>People stay in charge:</b> automation handles routine, verifiable answers; people approve content, take over "
        "exceptions, approve every change and can stop the system at once (readiness plan, section 7.4).",
        "<b>AI agents propose; people and checks decide.</b> Behind the scenes, AI agents on the Agentic AI Platform read, "
        "check and test the bank's content, and a person approves everything before it goes live. After go-live, an AI "
        "agent also answers customers' complex questions, and the automatic figure check decides what may be shown (5.1).",
    ])

    # ------------------------------------------------------------------ 2 coverage
    st += [P("2. What it covers", "h1"),
           P("2.1 Source documents", "h2"),
           table([["Document", "What it contains", "Where it comes from"],
                  ["Key Fact Statement (KFS)", "A short summary of the card's key charges and terms", "The bank's card issuance process"],
                  ["Most Important Terms and Conditions (MITC)", "The main fees, interest, billing, limits, default, closure and grievance terms", "The bank's card issuance process"],
                  ["Cardmember agreement", "The full legal terms and conditions", "Published by the bank"],
                  ["Membership or usage guide", "Benefits, rewards and how to use the card and its services", "Published by the bank"]],
                 [48 * mm, W - 98 * mm, 50 * mm], bold_first_col=True),
           P("The bank supplies <b>each document type</b> as <b>structured contract data</b>, pushed to the help desk or read from "
             "the bank's APIs, and its contract records how. PDFs are not an intake route. A typical bank sends the KFS and MITC figures "
             "from its product or pricing system, and the cardmember agreement and usage guide from its document system. Every piece "
             "of content has exactly one source.", "small")]
    st += [P("2.2 Topic families: what customers can ask", "h2"),
           table([["Topic family", "Examples"],
                  ["Fees and charges", "What is the annual fee and how do I get it waived? What is the late payment fee?"],
                  ["Interest", "How much interest will I pay if I pay only part of my bill? What is the interest-free period?"],
                  ["Billing and payments", "When is my due date? What is the minimum amount due? How are my payments applied?"],
                  ["Limits", "How is my credit limit set? Can I withdraw cash, and how much?"],
                  ["Currency conversion", "What is the charge for spending abroad or in another currency?"],
                  ["Rewards and benefits", "How do I earn and redeem points? Do they expire? Do I get lounge access?"],
                  ["Card usage and services", "How do I activate my card or set a PIN? Can I convert a purchase to EMI? Can I add a family member?"],
                  ["Lost cards, fraud and liability", "My card is lost: what do I do, and am I liable for fraudulent use?"],
                  ["Disputes", "How do I dispute a transaction, and how long does it take?"],
                  ["Closure, renewal and default", "How do I close my card? What happens if I do not pay?"],
                  ["Grievance redressal", "How do I complain, and how do I escalate if I am not satisfied?"],
                  ["Privacy and definitions", "How is my data shared? What does “minimum amount due” mean?"]],
                 [44 * mm, W - 44 * mm], bold_first_col=True),
           P("2.3 Not covered at launch", "h2"),
           table([["Not covered", "Why", "When"],
                  ["Questions about the customer's own transactions, statements, limit or rate", "Needs the customer's personal data, with consent", "Personalisation enhancement"],
                  ["Doing things (blocking a card, raising a dispute, changing a limit)", "Needs confirmation, strong authentication and integration with bank systems", "Later enhancement; the help desk explains how and hands over"],
                  ["Complex and multi-part questions answered by an AI agent", "Launched like a new model: first in shadow mode, where its answers are checked but not shown", "After go-live, through its own launch gates; until then, the standard answer process handles them or hands over"],
                  ["Calculated amounts (e.g. the fee on a $100 purchase abroad)", "Arithmetic must be exact; a deterministic calculator is planned", "First enhancement after launch"],
                  ["Other bank products (loans, deposits)", "Outside this product's purpose; possible as further domain packs on the Agentic AI Platform", "Later, only if approved"]],
                 [62 * mm, W - 112 * mm, 50 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 3 target consumers
    st += [P("3. Target consumers", "h1"),
           P("3.1 Who buys it", "h2"),
           table([["Customer", "What they get", "Delivery", "Status"],
                  ["Card-issuing banks (Fleet 1)", "A help desk for their own cardholders, built on their own documents", "Ready to run in India: managed by us, in the bank's own cloud account, or in its data centre; later hosted for several banks (SaaS)", "Launch target"],
                  ["Finance aggregators (Fleet 2)", "Answers for cardholders of many banks", "Hosted", "Deprioritised"]],
                 [40 * mm, W - 128 * mm, 58 * mm, 30 * mm], bold_first_col=True),
           P("Positioned as a <b>vertical AI product for card servicing, delivered as a service and API-first</b>, priced per "
             "resolved inquiry. It is the first product (<b>domain pack</b>) on the programme's <b>Agentic AI Platform</b>: the "
             "controlled environment the programme's AI agents run in. At go-live it runs the back-office agents; after go-live "
             "it also runs the answer agent. Actions on accounts are a later stage, approved separately.", "small"),
           P("<b>How to describe it:</b> at go-live, “An AI help desk for credit card terms, built on an agentic AI "
             "platform; every figure checked before it is shown.” Once the answer agent is live, “An agentic AI help desk for "
             "credit card terms: an AI agent answers, and every figure is checked before it is shown.”", "small")]
    st += [P("3.2 Who uses it", "h2"),
           table([["User", "Typical need", "Channel"],
                  ["New cardholder", "Understand joining and annual fees, activation, PIN, how billing works", "Bank mobile app, website"],
                  ["Traveller or online shopper abroad", "Currency conversion charges, international use, lost card abroad", "Bank mobile app"],
                  ["Customer with a missed or partial payment", "Late fee, interest, minimum amount due, what happens next", "Bank mobile app, website"],
                  ["Rewards-focused customer", "Earning, redeeming and expiry of points; benefits and milestones", "Bank mobile app, website"],
                  ["Customer with a problem", "Disputes, fraud, how to complain and escalate", "Any; often handed to a person"],
                  ["Contact-centre staff", "Fast, sourced answers and full context on escalated cases", "Contact-centre desktop (evidence view)"]],
                 [52 * mm, W - 100 * mm, 48 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 4 stakeholders
    st += [P("4. Key stakeholders", "h1"),
           table([["Stakeholder", "Interest", "Role in the application"],
                  ["<b>Bank</b>", "", ""],
                  ["Executive sponsor", "Lower servicing cost; better customer experience", "Funds the programme; chairs or sponsors the go-live board"],
                  ["Card products team (knowledge base owner)", "Customers understand the bank's cards correctly", "Owns the card documents or data; approves content before it goes live, from a change summary and the flagged items"],
                  ["Contact-centre operations", "Fewer repetitive contacts; better handoffs", "Defines escalation routes; uses the evidence view"],
                  ["Compliance", "Accurate disclosure; fair treatment; complaint handling", "Reviews scope, disclosures and audit evidence"],
                  ["Model risk", "The AI is validated and controlled", "Independent validation; approves the model for use"],
                  ["Data protection officer", "Personal data protected", "Approves the privacy impact assessment; retention and erasure"],
                  ["IT security and identity", "Only verified customers; secure systems", "Authentication; identifies the customer's card"],
                  ["Infrastructure", "Runs reliably in the bank's data centre", "GPU servers, networking, backups"],
                  ["Bank integration team", "Content flows automatically", "Connects key facts generation and document publication to the intake"],
                  ["<b>Platform provider</b>", "", ""],
                  ["AI product owner", "The product meets its objectives", "Accountable for the product, its contracts and model changes"],
                  ["Engineering", "Build and run it well", "Builds the intake, knowledge pipeline, help desk and platform"],
                  ["Platform owner", "AI agents are useful, controlled and reusable", "Owns the Agentic AI Platform: harness policy, which agents run, and any change to their autonomy"],
                  ["Responsible AI lead", "Fair, explainable, accountable AI", "Fairness monitoring; AI agent harness policy"],
                  ["Operations", "Service levels met", "Monitoring, incidents, rollback"],
                  ["<b>External</b>", "", ""],
                  ["Cardholders", "Quick, correct, understandable answers", "Use the help desk; can always reach a person"],
                  ["Regulator (RBI)", "Clear disclosure, fair treatment, responsible AI", "Informed through the bank's compliance and reporting"]],
                 [52 * mm, 58 * mm, W - 110 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 5 how it works
    st += [P("5. How it works", "h1"),
           P("Two flows: the bank's content coming in, and a customer's question being answered."),
           flow(W, "A. Bank content in", [
               ("Bank sends", "Structured data, per\ndocument type; pushed\nor read from its APIs"),
               ("Check", "complete, consistent,\nvalid; report to bank"),
               ("Approve", "the bank's card products\nteam signs off"),
               ("Publish", "versioned, filtered by\ncard product"),
           ], colour="#a15c00", fill="#fff4e0"),
           Spacer(1, 3 * mm),
           flow(W, "B. A customer's question answered", [
               ("Identify", "verified customer\nand their card"),
               ("Find", "closest approved\nrules for that card"),
               ("Gate", "good enough match?\nIf not, a person"),
               ("Answer", "plain language,\nfixed format"),
               ("Verify", "every figure checked;\nif not, a person"),
               ("Record", "audit log and\nKPIs"),
           ]),
           P("Flow B is the <b>fast path</b>, used for single, clear questions with a fine-tuned 3-billion-parameter model. After "
             "go-live, multi-part and complex questions go to an <b>answer agent</b> instead (5.1), and its answers pass the same "
             "Verify and Record steps. Both models run inside the bank's environment, never receive the customer's personal "
             "data and are never retrained for a bank or a fee change.", "small")]
    st += [P("5.1 The Agentic AI Platform: AI agents propose, people decide", "h2"),
           P("The application uses a <b>multi-agent</b> design, running on the programme's <b>Agentic AI Platform</b>. "
             "Flow A and the testing of each release are run by <b>several specialised AI agents</b>, each with one job, "
             "coordinated by a fixed workflow rather than talking freely to each other; a person decides at every point where "
             "their work could reach customers, and new figures always go to a person. On the customer side, after go-live, "
             "<b>one answer agent</b> handles complex questions: it can search the customer's card rules again, look up "
             "definitions and combine sources, but it can only read, it has a limit of four tool uses, and every figure in its "
             "answer is checked before it is shown. If it cannot answer safely, it hands the customer to a person."),
           P("<b>Why several agents rather than one:</b> documents are read in parallel, so a bank's whole document set is "
             "processed in minutes; the agent that checks is never the one that extracted, and it runs on a different AI "
             "model, so one agent's mistake is caught by another; and each agent can be measured, improved or switched off "
             "on its own.", "small"),
           table([["Where", "What AI agents do", "Who decides"],
                  ["Bank content in", "Read each document's structured content and extract its rules; a second agent, on a different AI model, re-checks every rule against the source; a third summarises what changed", "The bank's card products team approves, seeing the summary and the flagged items, not every rule"],
                  ["Testing each release", "Write test questions, probe for tricks and misuse, and score the answers", "The release board approves the release"],
                  ["Answering complex questions (after go-live)", "Plan a few read-only steps (search again, look up a definition, combine sources) and draft the answer", "The automatic figure check decides what is shown; the go-live board approves each launch step, starting in shadow mode"],
                  ["After launch", "Group blocked answers and escalations, and draft fixes", "Engineering and the bank, in a weekly review"]],
                 [40 * mm, W - 100 * mm, 60 * mm], bold_first_col=True),
           P("The platform gives every AI agent its own identity, only the tools and permissions it needs, limits on time "
             "and cost, a kill switch, and a full record of what it did; none can publish content or change production. Only "
             "extraction exists today, as a single step without these controls; the platform and the other agents, including "
             "the answer agent, are designed, not yet built (readiness plan, sections 7.6 and 10.3; M-14, M-21, M-25).", "small")]


    st += [P("5.2 How the design maps to agentic AI", "h2"),
           P("The design follows the standard model of an AI agent: it <b>perceives</b>, <b>reasons</b>, <b>plans</b>, "
             "<b>acts</b> and <b>reflects</b>. The difference from a typical agent is the last step: here people, not the "
             "agent, decide how it improves.", "small"),
           agent_loop(W), Spacer(1, 2 * mm),
           table([["Step", "In this application"],
                  ["Perceive", "Reading the bank's documents with their tables intact, noticing what changed, and preparing the customer's question (hiding personal data, identifying the card)"],
                  ["Reason", "A language model works out what the question or the changed rule means; a different model re-checks extracted rules"],
                  ["Plan", "The answer agent decides its next search, up to four steps; the back-office agents follow a fixed workflow"],
                  ["Act", "Only reading tools for customer answers; back-office agents write proposals, never published content"],
                  ["Reflect", "Three levels: the automatic figure check on every answer; a second model checking each piece of work; and people reviewing over time how well each agent agrees with their decisions. AI agents never change themselves; any change is reviewed, tested and released by people"]],
                 [26 * mm, W - 26 * mm], bold_first_col=True),
           P("Readiness plan, section 4.5, gives the full component split, autonomy levels and memory.", "small"),
           P("<b>Reviewed against industry guidance.</b> The design was checked against published guidance for AI systems (readiness plan, "
             "section 4.8). It already matched on checking every figure in code and on adding the customer-facing agent only after "
             "launch. The review led to four additions: naming two kinds of AI agent, workflow agents that follow fixed steps and one planning "
             "agent that chooses its own, on the same platform (decided, D-22); search will be tested with keyword matching and a second ranking step before the "
             "model is changed; checking the AI that grades and checks work against people; and treating hidden instructions in "
             "documents or questions as a security threat with its own controls.", "small")]

    # ------------------------------------------------------------------ 6 interfaces
    st += [P("6. Integration interfaces: REST API and MCP", "h1"),
           P("Most banks already run a customer assistant, and their teams increasingly use AI copilots. The help desk is "
             "therefore built to be <b>used by other systems</b>, not only through its own chat window: it is the verified "
             "card-terms layer that those assistants call when a customer asks what their card's terms say."),
           table([["Interface", "Used by", "Status"],
                  ["<b>REST API</b>", "The bank's mobile app, website and contact-centre desktop; the bank's existing chatbot calling it for card-terms questions", st_tag("Partial") + " (no authentication yet, B-01)"],
                  ["<b>MCP server</b> (Model Context Protocol)", "AI assistants, staff copilots and conversational AI platforms that support MCP, discovering and calling the help desk as a tool", st_tag("Planned")]],
                 [44 * mm, W - 88 * mm, 44 * mm], bold_first_col=False),
           P("6.1 What the MCP server would offer", "h2"),
           table([["Tool", "What it does", "Returns"],
                  ["answer_card_question", "Answers a question about the verified customer's card, through the full pipeline (gate, answer, verification, audit)", "A verified answer with its source, or an escalation with the reason"],
                  ["explain_term", "Explains a term from the bank's approved definitions", "The definition and its source"],
                  ["get_fee_facts", "Returns approved structured fees for a card product and fee code", "Figures with currency, conditions and source"],
                  ["find_card_product", "Resolves a card product name to the bank's catalogue", "Product ID and name"]],
                 [36 * mm, W - 96 * mm, 60 * mm], bold_first_col=True),
           P("6.2 Benefits of MCP", "h2")] + bullets([
        "<b>One integration, many AI clients:</b> any MCP-capable assistant or copilot can use the help desk without a custom "
        "integration project, which shortens sales cycles where banks already have an assistant.",
        "<b>Fits the bank's existing investment:</b> the bank keeps its chatbot for conversation and transactions; the help "
        "desk supplies verified card-terms answers inside it.",
        "<b>Same safety everywhere:</b> verification, escalation and audit run inside the help desk, so every MCP call gets "
        "the same guarantees as the bank's own app.",
        "<b>Copilots for staff:</b> contact-centre copilots can call the same tools to answer staff questions with sources.",
    ])
    st += [P("6.3 Controls for the MCP interface", "h2")] + bullets([
        "<b>Identity comes from the bank, not the calling AI:</b> the customer and their card are taken from the bank's verified "
        "identity, never from tool arguments an assistant could fill in (B-02).",
        "<b>Read-only tools:</b> no tool changes anything; actions remain out of scope.",
        "<b>Answers, not raw data:</b> assistants receive verified answers and approved facts for the customer's own card, never "
        "other cards' rules or unapproved content.",
        "<b>Authenticated and audited:</b> authorisation as defined by the MCP specification, rate limits, and an audit record "
        "per call naming the calling assistant.",
        "<b>Fixed, versioned tool descriptions,</b> so a tool cannot be redefined to mislead an assistant.",
    ])
    st += [P("Note: the current code has no MCP implementation. “MCP” appears only in names (the service title "
             "“MCP Gateway” and the database role mcp_assistant); the service today is a REST API.", "small")]

    st += [P("6.4 Where it runs and how it connects to the bank", "h2"),
           P("The product is ready to run: a bank can see and pilot it without first buying servers. The same package installs in "
             "three places, all keeping data in India. Using a real bank's data still needs that bank's contract and approval."),
           *figure("fig_03"), Spacer(1, 2 * mm),
           P("When the help desk cannot answer, it opens a case in the bank's contact-centre system with the reason and the matched "
             "rules, and gives the customer a reference. Bank staff sign in with their own bank login, and security events go to "
             "the bank's monitoring. None of these connections is built yet (readiness plan, section 4.11).", "small")]

    # ------------------------------------------------------------------ 7 functional requirements
    counts = Counter(r[4] for r in FUNCTIONAL)
    st += [P("6.5 Who uses what the help desk produces", "h2"),
           table([["What is used", "By whom"],
                  ["<b>Answers</b>", "Contact-centre staff first; then cardholders, the contact-centre case system and the bank's own assistants"],
                  ["<b>Approved card terms</b>", "The bank's card product team, which learns where its documents disagree; later, fee calculators, branches and training"],
                  ["<b>Records</b>", "Compliance, auditors, model risk, fairness reviewers, operations and security"],
                  ["<b>Feedback (proposed)</b>", "Product owners, to see questions the documents do not answer; complaints teams, to see repeated confusion"]],
                 [44 * mm, W - 44 * mm], bold_first_col=False),
           P("Each user sees only its own bank's data, with personal details hidden. Marketing is not a user of this data without "
             "separate consent from the customer.", "small")]
    st += [P("7. Functional requirements", "h1"),
           P(f"What the application must do. <b>Priority</b>: Must (launch), Should (launch if possible, otherwise soon "
             f"after), Could (enhancement). <b>Status</b> today: {counts['Built']} built, {counts['Partial']} partial, "
             f"{counts['Planned']} planned. References point to the readiness plan.")]
    area, group_rows = None, []
    rows = [["ID", "Requirement", "Priority", "Status", "Ref."]]
    for rid, ar, req, prio, status, ref in FUNCTIONAL:
        if ar != area:
            group_rows.append(len(rows))
            rows.append([f"<b>{ar}</b>", "", "", "", ""])
            area = ar
        rows.append([f"<b>{rid}</b>", req, prio, st_tag(status), ref])
    fr_table = table(rows, [14 * mm, W - 72 * mm, 16 * mm, 18 * mm, 24 * mm])
    fr_table.setStyle(TableStyle([s for i in group_rows for s in (("SPAN", (0, i), (-1, i)),
                                                                 ("BACKGROUND", (0, i), (-1, i), colors.HexColor("#e6f2ff")))]))
    st += [fr_table]

    # ------------------------------------------------------------------ 7 non-functional requirements
    ncounts = Counter(r[5] for r in NON_FUNCTIONAL)
    st += [P("8. Non-functional requirements", "h1"),
           P(f"How well the application must perform. Today {ncounts['Met']} are met, {ncounts['Partial']} partly met and "
             f"{ncounts['Not met']} not yet met; most of the gaps are in the production platform, security and privacy, "
             f"which the readiness plan addresses before launch."),
           table([["ID", "Quality", "Requirement", "Target", "Current", "Status"]] +
                 [[f"<b>{i}</b>", f"<b>{q}</b>", r, t, c, st_tag(s)] for i, q, r, t, c, s in NON_FUNCTIONAL],
                 [15 * mm, 23 * mm, W - 136 * mm, 34 * mm, 42 * mm, 22 * mm])]

    # ------------------------------------------------------------------ 8 benefits
    st += [P("9. Benefits", "h1"),
           P("9.1 Less manual work", "h2"),
           table([["Manual work today", "With the help desk", "Who benefits"],
                  ["Contact-centre staff answer the same card-terms questions all day", "Routine questions answered automatically; staff keep the cases that need a person", "Contact centre"],
                  ["Staff start escalated cases from scratch", "The handoff carries the question, the reason and the relevant clause", "Contact centre"],
                  ["FAQs, scripts and help pages updated by hand when fees change", "The bank's own documents or data update the help desk; the bank only approves", "Card products team"],
                  ["Approvers check every rule of a new document by hand", "Approvers review a short change summary and only the items AI agents flag, each with its source", "Card products team"],
                  ["Inconsistencies between documents found by customers", "Disagreements between documents reported to the bank before customers see them", "Card products team, compliance"],
                  ["Audit evidence gathered by sampling call recordings", "Every answer logged with its source, version, approver and checks", "Compliance, audit"],
                  ["Staff training for every new card", "A new card's documents are answerable once approved", "Contact centre, card products"]],
                 [W / 3, W / 3 + 14 * mm, W / 3 - 14 * mm], bold_first_col=True)]
    st += [P("9.2 Other benefits", "h2")] + bullets([
        "<b>Customer experience:</b> answers in seconds, at any hour, about the customer's own card, with the source.",
        "<b>Consistency and accuracy:</b> one approved answer for everyone; figures verified before they are shown.",
        "<b>Regulatory confidence:</b> supports clear disclosure of card terms and charges, with a complete audit trail.",
        "<b>Insight:</b> what customers ask most, and where documents confuse them, feeds clearer documents and products.",
        "<b>Scales without retraining:</b> new cards, fee changes and new banks are data onboarding.",
    ])
    st += [P("9.3 What the agentic design adds", "h2"),
           P("The help desk moves from a fixed answering process and operator-run scripts to AI agents doing the work under "
             "controls, with automatic checks and people as the authority. For card terms specifically, that means:")] + bullets([
        "<b>Fewer “sorry, let me connect you” moments:</b> when the first search misses, the agent searches again instead "
        "of escalating or answering from a neighbouring rule.",
        "<b>Whole questions answered:</b> “What's my annual fee, how do I get it waived, and what if I pay late?” in one "
        "reply, drawing on the KFS, the usage guide and the agreement together.",
        "<b>Fee changes live sooner:</b> agents process only what changed, and the bank's approver makes one decision.",
        "<b>Fewer content errors reach approval:</b> a second agent on a different AI model re-checks every extracted rule.",
        "<b>Broader, continuous testing:</b> generated and adversarial questions cover every topic, not mainly fees.",
        "<b>A foundation for what comes next:</b> personalisation and actions reuse the same agent, tools and checks.",
    ])
    st += [P("<b>What it costs, and what is reused.</b> Agent answers take up to a second rather than a quarter of a second, "
             "and need a stronger AI model and more testing; most questions stay on the fast path. The existing technology is "
             "largely kept: the same PostgreSQL database, the fine-tuned answering model, the answer format and figure check, "
             "and the embedding service. What is added is the agent runtime (the platform core), a second model and a router; "
             "no new database or third-party agent framework is needed (readiness plan, sections 4.4 to 4.6).", "small"),
           P("<b>Which AI models.</b> Different jobs need different models: a small fast one for single questions, a stronger one that "
             "can use tools for complex questions, a second, different one to check the work, and an embedding model that finds the right "
             "rule. They will be chosen by testing candidates on this product's own exam, not by public rankings, and only models whose "
             "licence the bank and the programme can accept will be used. The current model's licence has conditions that must be met "
             "before a bank receives it (readiness plan, section 4.7).", "small")]
    st += [P("9.4 Illustration of the saving", "h2"),
           table([["Item", "Value", "Basis"],
                  ["Card-terms questions per month (mid-size bank)", "100,000", "Assumption"],
                  ["Share resolved by the help desk", "75%", "Target band 70-85%"],
                  ["Cost of a contact handled by staff", "About $6", "Assumption"],
                  ["Compute cost per resolved question", "$0.00016", "Measured on test hardware"],
                  ["<b>Staff-handled contacts avoided per month</b>", "<b>75,000</b>", "Calculated"],
                  ["<b>Contact-centre cost avoided per month</b>", "<b>About $450,000, for about $12 of compute</b>", "Calculated"]],
                 [70 * mm, 60 * mm, W - 130 * mm], bold_first_col=False),
           P("Real-world savings are confirmed only after the real-data coverage exam and the shadow and canary launch in the "
             "readiness plan. Infrastructure, licences and people costs are not included in this illustration.", "small")]

    # ------------------------------------------------------------------ 10 market landscape
    st += [P("10. Market, advantages and security", "h1"),
           P("“A chatbot that answers card questions” is not new, and large vendors and banks have moved quickly. This section says "
             "what is already common, where this product aims to be better, how far that is proven, and how it is secured."),
           P("<b>Where it stands today:</b> not ready for use. In its first exam on two banks' real documents it missed both pass "
             "marks measured (12.1). The advantages below are the design's aim; each row says how much exists.", "callout"),
           P("10.1 What is already in the market", "h2"),
           table([["Who", "What they offer or report"],
                  ["<b>Banks building their own</b>", "HDFC Bank reports an in-house AI platform (Neev), AI that helps employees with credit card and transaction queries, and the start of a rollout of a bot for frontline staff"],
                  ["<b>Banks' customer assistants (India)</b>", "For example HDFC Bank EVA, ICICI iPal, SBI Card ELA: account servicing, common questions, handover to a person"],
                  ["<b>Conversational AI platforms</b>", "For example Kore.ai, which states guardrails, role-based access, full audit trails and card dispute agents"],
                  ["<b>Cloud AI platforms</b>", "Microsoft states grounded answers with citations that respect each user's permissions; Amazon offers a check that scores whether an answer is supported by its source"],
                  ["<b>General AI assistants</b>", "Explain a pasted document, with no link to the bank's current, approved terms"]],
                 [46 * mm, W - 46 * mm], bold_first_col=False),
           P("<b>So these are expected, not advantages:</b> answers from documents, citations, guardrails, access control and audit logs.", "small")]
    st += [P("10.2 Where this product aims to be better", "h2"),
           table([["Advantage", "Benefit to the bank", "How far it exists"],
                  ["<b>Exact check of every figure</b>, currency and card tier by fixed rules, not a model's confidence score", "A figure that is not in the cited rule is not shown", st_tag("Built") + " It does not check meaning: real figures used wrongly can pass"],
                  ["<b>The bank approves every rule</b> before it can be quoted, with versions", "The bank controls what is said and can show what applied on a date", st_tag("Planned")],
                  ["<b>Content follows the bank's own key facts process</b>", "A fee change reaches answers without rewriting FAQs", st_tag("Planned")],
                  ["<b>Built only for card terms</b>: per card product, fee tables, disagreements between documents", "Deeper than a general toolkit on this one subject", st_tag("Planned")],
                  ["<b>Runs wholly in India</b>: our managed environment, the bank's cloud or its data centre, with no outside AI service", "Data stays under the bank's control", st_tag("Partial") + " Runs on a development machine today"],
                  ["<b>Small model</b>", "Low running cost", st_tag("Partial") + " About $0.00016 per answer on test hardware with generated questions"],
                  ["<b>An exam on the bank's own documents</b>, with pass marks agreed in advance", "The bank decides on evidence, not a demonstration", st_tag("Partial") + " Built; currently failing"]],
                 [W * 0.38, W * 0.31, W * 0.31], bold_first_col=False),
           P("Others may offer some of these, or could add them. We have not tested any competitor product.", "small")]
    st += [P("10.3 How it is secured", "h2"),
           table([["Protection", "Status", "Today"],
                  ["Models run on our own servers; no question is sent to an outside AI service", st_tag("Built"), "In the development setup"],
                  ["The model can cite only rules that were retrieved, and answers are checked before display", st_tag("Built"), "Figures, currency and tier"],
                  ["Separate database accounts with limited rights", st_tag("Partial"), "One account can still read more than it needs"],
                  ["A record of every question and answer", st_tag("Partial"), "Recorded; protection and retention not set"],
                  ["Sign-in; the customer's bank and card taken from their identity", st_tag("Planned"), "Anyone who can reach the service can ask, as any card"],
                  ["Private network, encryption in transit, managed secrets", st_tag("Planned"), "Not in place"],
                  ["Personal details hidden before storage; retention and deletion", st_tag("Planned"), "Questions are stored as typed"],
                  ["Handling of abusive content, threats and distress", st_tag("Planned"), "Not in place"],
                  ["Staff sign-on, security alerts to the bank, threat model", st_tag("Planned"), "Not in place"],
                  ["Independent security testing and certifications", st_tag("Planned"), "None"]],
                 [W - 96 * mm, 22 * mm, 74 * mm], bold_first_col=False),
           P("The planned protections are required before any customer or personal data is used.", "small")]
    st += [P("10.4 Where others are stronger, and the response", "h2"),
           table([["Their strength", "Our response"],
                  ["Large banks build their own AI platforms", "Do not expect to replace them. Look first to mid-size and smaller issuers without one"],
                  ["Already deployed, certified and contracted", "Prove accuracy on the bank's documents in a limited staff pilot; partner with platform vendors"],
                  ["They act: block cards, show balances, change limits", "Answer card terms only; connect to the bank's assistant. Actions and personal data come later"],
                  ["Channels and many Indian languages", "English first; reach channels through the bank's systems"]],
                 [62 * mm, W - 62 * mm], bold_first_col=True)]
    st += [P("10.5 How a bank gets the most from it", "h2")] + bullets([
        "<b>Start with staff, not customers:</b> a person checks every answer while the evidence builds.",
        "<b>Compare side by side:</b> put the same real questions to the help desk and to the bank's current tool; score correct, sourced and rightly handed over.",
        "<b>Use it behind what the bank already has</b>, as the card-terms source for its assistant or staff desktop.",
        "<b>Give content an owner:</b> a named person at the bank approves rules and acts on the gaps the help desk finds.",
        "<b>Launch to customers only after</b> the pass marks and the security protections above are met.",
    ])
    st += [P("<b>Positioning:</b> not another chatbot, but a <b>card-terms answer service</b> that quotes only the bank's figures, "
             "shows its source and hands over when unsure, to be shown in a pilot on the bank's own documents.", "callout"),
           P("<b>Sources</b> (December 2026). Read directly: HDFC Bank Integrated Annual Report 2025-26; Kore.ai banking article; "
             "Microsoft Foundry IQ announcement for Copilot Studio (feature then maturing); Amazon Bedrock documentation on contextual "
             "grounding checks. Vendor statements are their own claims. ICICI and SBI Card assistants are from press coverage.", "small")]

    # ------------------------------------------------------------------ 11 constraints
    st += [P("11. Constraints, assumptions and dependencies", "h1"),
           table([["Type", "Item"],
                  ["Constraint", "Card data stays in India (RBI data localisation); the bank-hosted option runs inside the bank's network"],
                  ["Constraint", "Customer questions may contain personal data and must be masked before storage (DPDP Act)"],
                  ["Constraint", "The model is used under the Llama 3.2 Community License"],
                  ["Assumption", "Key facts are generated per product from a template, with few personalised fields (A-1)"],
                  ["Assumption", "The bank can send an event or a file when documents change, or expose its product terms through an API (A-2)"],
                  ["Assumption", "The bank's product master identifies every card product and variant (A-3)"],
                  ["Dependency", "The bank's identity and card-account systems, to identify the customer and their card (D-02)"],
                  ["Dependency", "Named owners at the bank, especially the knowledge base owner who approves content (D-05)"],
                  ["Dependency", "GPU capacity in India: ours, the bank's cloud account or its data centre (D-01)"]],
                 [26 * mm, W - 26 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 10 status
    sev = Counter(r[1] for r in REGISTER)
    st += [P("12. Solution readiness", "h1"),
           P(f"<b>Not yet ready for launch.</b> On 3,000 generated test cases the answer model did well and the figure check blocked "
             f"every wrong figure. On real questions about two banks' documents it did not yet pass (12.1). The readiness plan tracks "
             f"{sev['Blocker']} blocking, {sev['Major']} major and {sev['Minor']} minor issues ({len(RESOLVED)} already resolved). The first "
             f"release is a pilot used by contact-centre staff; a launch to customers follows only after it and takes several times longer.", "callout"),
           table([["Area", "Readiness", "What remains", "Plan ref."],
                  ["Answer model", st_tag("Partial"), "Pass the exam on real bank data across all topic families; the model's own slips before the guardrail are above target", "B-10, M-01 to M-04"],
                  ["Verification and escalation", st_tag("Partial"), "Check meaning, not only figures; calibrate the match threshold per bank; hand over action requests reliably", "M-02, M-04"],
                  ["Bank content intake", st_tag("Planned") + " (manual today)", "Intake service for structured contract data, pushed or by API subscription; process only what changed", "B-08, M-23, M-24"],
                  ["Content quality and approval", st_tag("Partial"), "Quality gates, bank approval and per-product filtering; fix known defects", "B-05 to B-07"],
                  ["Topic coverage", st_tag("Partial"), "Extract definitions and procedures; test every topic family, not mainly fees", "M-18 to M-20"],
                  ["Agentic AI Platform", st_tag("Planned") + " (designed)", "Platform core and the back-office agents; extraction moved onto it", "M-14, M-21"],
                  ["Answer agent (after go-live)", st_tag("Planned") + " (designed)", "Agent model, read-only tools and step records; its own exam; shadow, then canary launch", "M-25, M-26"],
                  ["Security, identity and privacy", st_tag("Planned"), "Authentication; customer and card from the verified identity; private networking; masking and retention", "B-01 to B-04"],
                  ["Production platform and operations", st_tag("Planned"), "GPU serving; database scaling and failover; monitoring, rollback and drills", "B-09, B-12, M-22"],
                  ["Governance", st_tag("Planned"), "Independent model validation, privacy impact assessment and go-live board approval", "B-11, M-13"]],
                 [40 * mm, 32 * mm, W - 98 * mm, 26 * mm], bold_first_col=True)]

    st += [P("12.1 The first release: a pilot used by staff", "h2"),
           P("The first release is used by <b>contact-centre staff</b>, not by customers. Staff ask the questions cardholders bring them, "
             "see where each answer comes from, and decide what to tell the customer. It comes in two steps: a demonstration on one bank's "
             "published documents, then a pilot with that bank for a fixed period with agreed pass marks and a stop rule."),
           P("It needs far less than a customer launch: no customer sign-in, no link to card accounts and no AI agents yet. A rough "
             "estimate is three to four months for a small team, before any waiting for the bank; a customer launch is considerably "
             "longer than first indicated (readiness plan, section 9.2).", "small"),
           P("<b>Not ready for the pilot yet.</b> A first exam of 160 questions on two banks' documents found the right rule in the top four "
             "results about 83 times in 100 (target 85), and handed over only 20 of 31 questions it should have (target 95 in 100). Some "
             "answers quoted real figures with the wrong meaning. These are the next things to fix.", "small"),
           P("12.2 Industry standards followed", "h2"),
           table([["Standard", "What it is used for here"],
                  ["TOGAF (enterprise architecture)", "A clear method: principles, stages from today to the target, and a board that checks what is built against what was decided"],
                  ["BIAN (banking architecture)", "Using the banking industry's names for the capabilities the help desk connects to, so it fits a bank's own landscape"],
                  ["DAMA-DMBOK (data management)", "Making sure every kind of data has an owner, a definition, quality rules, a retention period and a recorded risk"]],
                 [52 * mm, W - 52 * mm], bold_first_col=True),
           P("The standards guide the design; no certification is claimed (readiness plan, section 14). Card rules follow the "
             "headings of the bank's Key Fact Statement and MITC, with fees held as simple decision tables.", "small")]
    st += [P("12.3 How safety and quality are assured", "h2"),
           table([["Area", "Approach"],
                  ["<b>Layers of protection</b>", "Personal details hidden first; fixed rules check figures and access; specialised safety models (Prompt Guard and Llama Guard, designed and not yet in the code) catch tricks, abuse and harmful content. Each catches what the others cannot"],
                  ["<b>Testing</b>", "Fixed rules must pass every test; AI models must meet their targets with a margin for chance, across repeated runs and reworded questions"],
                  ["<b>People decide</b>", "Where AI judges and human reviewers disagree, people decide, and only their confirmed corrections are used to improve the model"],
                  ["<b>Regulation</b>", "Each requirement (RBI, data protection, data in India) is tied to a control and the evidence that it works"],
                  ["<b>Pre-production</b>", "Each new version is tested on the same questions as the staff pilot before staff see it"]],
                 [40 * mm, W - 40 * mm], bold_first_col=False)]

    # ------------------------------------------------------------------ glossary
    st += [P("Glossary", "h1"),
           table([["Term", "Meaning"],
                  ["Agentic AI Platform", "The controlled environment the programme's AI agents run in: identity, permitted tools, policy checks, approvals, limits, kill switch and full records. It runs the back-office agents at go-live, and the answer agent after go-live"],
                  ["AI agent", "A specialised AI program that plans steps and uses tools: in the back office it reads, checks and tests and proposes results for a person to approve; after go-live, one agent answers complex customer questions. Not a contact-centre employee"],
                  ["Answer agent", "The one AI agent that answers customers (after go-live): read-only tools, at most four tool uses, and the same figure check as every answer"],
                  ["API subscription", "The help desk reads the bank's structured card data from the bank's API: a full copy first, then only the changes"],
                  ["Deflection", "Share of questions resolved without a person"],
                  ["Domain pack", "Everything one business area needs on the platform: its data, checks, tests and agents. The card help desk is the first"],
                  ["Escalation recall", "Share of questions that should go to a person and do"],
                  ["Fast path", "The standard answer process for single, clear questions: find, gate, answer, verify, record"],
                  ["Guardrail", "The automatic check that blocks any answer whose figures cannot be verified"],
                  ["Human in the loop", "A person approves before anything takes effect"],
                  ["KFS / MITC", "Key Fact Statement / Most Important Terms and Conditions"],
                  ["MCP (Model Context Protocol)", "An open standard through which AI assistants discover and call external tools"],
                  ["Misquote", "An answer with a figure that is not in the approved source, or belongs to another card or currency"],
                  ["Multi-agent", "A design in which several specialised AI agents, each with one job, work together through a fixed workflow; here, several agents in the back office and one answer agent for customers"],
                  ["Contract data", "The structured form in which a bank supplies its content (card-product-terms/v1), pushed or read from its APIs. PDF intake is retired (D-37)"],
                  ["Time to first token", "Delay before the answer starts to appear"],
                  ["Topic family", "One of the twelve groups of customer questions in section 2.2"]],
                 [44 * mm, W - 44 * mm], bold_first_col=True)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title=f"Credit Card Help Desk: The Application Explained v{VERSION}",
                            author="Credit Card Help Desk programme", subject="Aim, stakeholders, consumers and requirements")
    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT, "| FR:", dict(counts), "| NFR:", dict(ncounts))


if __name__ == "__main__":
    # The PDFs are now assembled by build_all.py; run that so the split structure is kept.
    import runpy
    runpy.run_path(__file__.replace(__file__.split("/")[-1], "build_all.py"), run_name="__main__")
