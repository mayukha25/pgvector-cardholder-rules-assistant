"""Build docs/Production-Readiness-Plan.pdf, version 2.1: a consolidated production readiness and go-live plan.

Run: python -m venv .venv && .venv/bin/pip install reportlab && .venv/bin/python docs/tools/build_readiness_plan.py
(macOS: uses the system Arial fonts.)"""
from collections import Counter
from datetime import date
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parents[2]  # repo root
OUT = ROOT / "docs" / "Production-Readiness-Plan.pdf"

FD = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("Arial", FD + "Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", FD + "Arial Bold.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", FD + "Arial Italic.ttf"))
registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic", boldItalic="Arial-Bold")

INK, INK2 = "#191919", "#5f6b7a"
NAVY, ACCENT, PANEL = colors.HexColor("#102a43"), colors.HexColor("#257de0"), colors.HexColor("#f1f4f8")
RED, AMBER, GREEN, GREY = "#c62828", "#a15c00", "#0b7a24", "#5f6b7a"
SEV_COLOR = {"Blocker": RED, "Major": AMBER, "Minor": GREY, "Resolved": GREEN}

base = dict(fontName="Arial", textColor=colors.HexColor(INK), leading=13.2, fontSize=9.5)
S = {
    "title": ParagraphStyle("t", **{**base, "fontName": "Arial-Bold", "fontSize": 23, "leading": 28, "textColor": NAVY}),
    "subtitle": ParagraphStyle("st", **{**base, "fontSize": 12, "leading": 16, "textColor": ACCENT}),
    "h1": ParagraphStyle("h1", **{**base, "fontName": "Arial-Bold", "fontSize": 15, "leading": 19, "textColor": NAVY,
                                  "spaceBefore": 6, "spaceAfter": 6, "keepWithNext": 1}),
    "h2": ParagraphStyle("h2", **{**base, "fontName": "Arial-Bold", "fontSize": 11, "leading": 14, "textColor": NAVY,
                                  "spaceBefore": 9, "spaceAfter": 3, "keepWithNext": 1}),
    "body": ParagraphStyle("b", **{**base, "spaceAfter": 5}),
    "small": ParagraphStyle("s", **{**base, "fontSize": 8.1, "leading": 10.4, "textColor": colors.HexColor(INK2), "spaceAfter": 4}),
    "cell": ParagraphStyle("c", **{**base, "fontSize": 8.1, "leading": 10.2}),
    "cellb": ParagraphStyle("cb", **{**base, "fontName": "Arial-Bold", "fontSize": 8.1, "leading": 10.2}),
    "head": ParagraphStyle("hd", **{**base, "fontName": "Arial-Bold", "fontSize": 8.1, "leading": 10.2, "textColor": colors.white}),
    "bullet": ParagraphStyle("bl", **{**base, "leftIndent": 12, "bulletIndent": 2, "spaceAfter": 2.5}),
    "callout": ParagraphStyle("co", **{**base, "backColor": PANEL, "borderPadding": (7, 9, 7, 9), "spaceBefore": 5, "spaceAfter": 11}),
    "verdict": ParagraphStyle("v", **{**base, "fontSize": 10.5, "leading": 14.5, "backColor": colors.HexColor("#fdecea"),
                                      "borderPadding": (8, 10, 8, 10), "spaceBefore": 4, "spaceAfter": 12}),
}
P = lambda t, st="body": Paragraph(t, S[st])
tag = lambda text, c: f"<font color='{c}'><b>{text}</b></font>"
sev = lambda s: tag(s, SEV_COLOR[s])


def bullets(items):
    return [Paragraph(i, S["bullet"], bulletText="•") for i in items]


def table(rows, widths, bold_first_col=False, header_bg=NAVY):
    data = [[c if not isinstance(c, str) else Paragraph(c, S["head" if i == 0 else ("cellb" if bold_first_col and j == 0 else "cell")])
             for j, c in enumerate(r)] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
          ("LEFTPADDING", (0, 0), (-1, -1), 4.2), ("RIGHTPADDING", (0, 0), (-1, -1), 4.2),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5dbe3")), ("BACKGROUND", (0, 0), (-1, 0), header_bg)]
    st += [("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f9fb")) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    return t


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.4)
    canvas.setFillColor(colors.HexColor(INK2))
    if doc.page > 1:
        canvas.drawString(18 * mm, A4[1] - 12 * mm, "CARDHOLDER RULEBOOK ASSISTANT · PRODUCTION READINESS AND GO-LIVE PLAN · v2.1")
        canvas.setStrokeColor(colors.HexColor("#c7d0db"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(18 * mm, 10 * mm, "Issued for review · confidential")
    canvas.restoreState()


# ---------------------------------------------------------------------------------------------------------------
# Readiness register: one source of truth for every count in the document.
# Phases: P0 Mobilise · P1 Secure foundation · P2 Trusted data · P3 Model assurance · P4 Operational readiness
#         P5 Governance approval · P6 Controlled launch
# ---------------------------------------------------------------------------------------------------------------
REGISTER = [
    # ---- blockers
    ("B-01", "Blocker", "Security", "No authentication on the chat API",
     "orchestrator/app.py: POST /api/v1/chat accepts any caller", "Authenticate through the bank's API gateway (mTLS or OAuth 2.0); rate limits", "P1", "Engineering, Security"),
    ("B-02", "Blocker", "Security", "The customer's bank and card tier come from the request body",
     "ChatRequest.customer_tier and vendor_id, defaulting to standard_credit / CHASE", "Resolve bank, product and tier from the authenticated identity or card-account system, never from the client", "P1", "Engineering, IAM"),
    ("B-03", "Blocker", "Security", "Database (5432) and model server (11434) published on the host network",
     "docker-compose.yml; the model server has no authentication", "Private network only; service-to-service authentication; secrets manager; TLS everywhere", "P1", "Engineering, Infrastructure"),
    ("B-04", "Blocker", "Privacy", "Customer questions stored unmasked, with no retention policy or privacy impact assessment",
     "api.chat_audit_log.user_query and api.query_embedding_cache.raw_query hold raw text; customers type card numbers and names", "Mask PII before any write; retention and deletion jobs; DPIA under the DPDP Act", "P1, P5", "Engineering, DPO"),
    ("B-05", "Blocker", "Data", "No governed data plane: extracted rules go straight to the live rulebook",
     "PDF → model extraction → core.bank_rulebook; no raw copy, quality gates or approval", "Medallion data plane in PostgreSQL: Bronze (originals), Silver (validated, quality-gated), approval, Gold (served); Gold published as the Bank Rulebook data product under a contract (section 5.3)", "P2", "Engineering, Data product owners"),
    ("B-06", "Blocker", "Data", "Card products are not separated within a bank",
     "One tier label per bank; Axis clauses name 5+ products; search returns every product's rules", "Card Product Catalogue data product (ontology slice 1); rules tagged with the products they apply to; search filtered by the customer's product", "P2", "Engineering, Data product owners"),
    ("B-07", "Blocker", "Data", "Known content defects in the live rulebooks",
     "Axis fee tables flattened into context-free numbers (26 rules quarantined); 17 HDFC rules carry titles that do not match their text", "Table-aware re-extraction for Axis; regenerate and verify HDFC titles; data-owner approval of the result", "P2", "Engineering, Data product owners"),
    ("B-08", "Blocker", "Platform & operations", "No production serving platform",
     "GPU inference only through the native macOS app; Docker on a Mac is CPU-only; Ollama is a single-user server", "Linux NVIDIA GPU servers; vLLM (or equivalent) with batching; model re-quantised and re-examined on that hardware", "P1, P3", "Engineering, Infrastructure"),
    ("B-09", "Blocker", "Model & quality", "No end-to-end exam on real bank data has been passed",
     "Smoke test: right rule in the top 2 for 60% of HDFC questions (78% in the top 4)", "Real-data exam per bank (retrieval and model together), with RETRIEVAL_K=4 and gate calibration", "P3", "Engineering, Data product owners"),
    ("B-10", "Blocker", "Governance & legal", "No model risk approval",
     "No model card, independent validation, model inventory entry or go-live board decision", "Model risk tiering, independent validation, model card, approval by the go-live board", "P5", "Model risk, AI product owner"),
    ("B-11", "Blocker", "Platform & operations", "No monitoring, incident response or tested rollback",
     "No alerting; kill switch and rollback (CHAT_MODEL, route-to-agent) never exercised", "Dashboards and alerts; incident runbooks and on-call; kill-switch and rollback drills", "P4", "Engineering, Operations"),
    # ---- major
    ("M-01", "Major", "Responsible AI", "Unequal service across markets (fairness)",
     "3,000-case exam: INR cases handled correctly 97.5% vs USD 99.5%; model slips 1.6% INR vs 0.1% USD (all blocked, so INR customers escalate more)", "Targeted practice data for the affected clause shapes; fairness parity gate in every exam", "P3", "Engineering, Responsible AI lead"),
    ("M-02", "Major", "Model & quality", "Some action requests receive policy text instead of a handoff",
     "Smoke test: “close my card account” and “increase my limit” answered (2 of 8 HDFC)", "More action-request practice data (model v4); action-intent check before generation", "P3", "Engineering"),
    ("M-03", "Major", "Model & quality", "Wrong-topic answers when the right rule is not retrieved",
     "Of 23 HDFC answers from a neighbouring rule, about 8 were unhelpful or misleading (e.g. rent and wallet reward points)", "RETRIEVAL_K=4; title fixes (B-07); answer-relevance check; near-miss training examples", "P3", "Engineering"),
    ("M-04", "Major", "Model & quality", "Retrieval gate not calibrated per bank",
     "Fixed 0.70 threshold; “dinner in Tokyo, any extra charge?” scored 0.49 against the correct rule", "Calibrate per bank and language from real question samples", "P3", "Engineering"),
    ("M-05", "Major", "Responsible AI", "Language coverage excludes many customers",
     "English-only embedding model; the 3B model supports Hindi but not Tamil, Telugu, Bengali and others", "Explicit escalation for unsupported languages now; multilingual embedding and model evaluation before those segments", "P3", "AI product owner"),
    ("M-06", "Major", "Responsible AI", "Explanations and AI disclosure not yet delivered to people",
     "Citations exist only in the JSON response; no customer-facing source line, agent evidence view or AI disclosure", "Customer: AI disclosure and source line. Agents and compliance: evidence view (clause, source page, scores, checks, model version)", "P4", "Engineering, AI product owner"),
    ("M-07", "Major", "Platform & operations", "Releases are not reproducible or recoverable",
     "Unpinned images (ollama:latest); migrations only run on an empty database; backups manual and restore never tested", "Pinned image and model digests; migration tool; automated backups with a tested restore", "P1", "Engineering, Infrastructure"),
    ("M-08", "Major", "Platform & operations", "No CI/CD release gate",
     "Tests and the KPI exam run by hand", "Pipeline: unit tests, image build, KPI and fairness exam on a GPU runner, staging, production", "P4", "Engineering"),
    ("M-09", "Major", "Platform & operations", "Capacity unknown",
     "No load test; sequential latency only (111 ms to first token, about 1.3 s per answer)", "Load test at expected peak; SLOs; GPU sizing", "P4", "Engineering"),
    ("M-10", "Major", "Governance & legal", "Model artifacts held on one workstation",
     "Adapter and fused model exist only in a local folder and the local Ollama store", "Model registry with signed, hash-verified artifacts and access control", "P0", "Engineering"),
    ("M-11", "Major", "Model & quality", "Guardrail tier names are hard-coded",
     "TIER_NAMES lists three synthetic tiers; real banks name products, so cross-product leaks are not caught", "Guardrail reads product names from the catalogue (B-06)", "P2", "Engineering"),
    ("M-12", "Major", "Data", "A live HDFC clause contradicts itself",
     "“minimum of Rs. 550/- (Rupees Five Hundred only)”", "Data product owner checks the source document; contradiction check in Silver", "P2", "HDFC data product owner"),
    ("M-13", "Major", "Governance & legal", "Licence and regulatory reviews outstanding",
     "Llama 3.2 Community License; DPDP Act; RBI outsourcing, data-localisation and AI expectations not yet reviewed", "Legal review and recorded opinions before the go-live board", "P5", "Legal, Compliance"),
    ("M-14", "Major", "Agentic AI", "No harness policy for AI agents used in building and running the system",
     "AI agents already write code, extract rules and generate exams without a written policy", "Agent harness policy (section 6.6): identity, tool allowlists, sandboxing, approvals, trace logs", "P0", "Responsible AI lead, Engineering"),
    ("M-15", "Major", "Privacy", "No PII scanning or deletion process",
     "No automated detection of personal data in logs; no process for erasure requests", "PII scanner on logs and caches; erasure workflow; access logging", "P1", "Engineering, DPO"),
    ("M-16", "Major", "Data", "Data is managed as tables, not as products",
     "Rules are rows in core.bank_rulebook; the assistant, exams and reports read tables directly, with no contract, registry entry, owner record or version", "Product registry in PostgreSQL; a contract for each data product (5.3); contract checks in CI and in the Silver gates; consumers read only contract views", "P2", "Engineering, AI product owner"),
    ("M-17", "Major", "Data", "No freshness or quality targets for data",
     "Nothing records when a bank changed a document versus when Gold was updated; quality checks are run by hand", "Freshness and quality objectives per data product, measured on the dashboard, with breach alerts to the product owner", "P2, P4", "Engineering, Data product owners"),
    # ---- minor
    ("m-01", "Minor", "Model & quality", "Guardrail reads only some number words",
     "“two” to “twelve”, “thirty”, “sixty”, “ninety”", "Extend the number-word parser (e.g. “five hundred”)", "P3", "Engineering"),
    ("m-02", "Minor", "Data", "Some Citi paragraphs split into one-sentence rules",
     "e.g. “We do this for each day in the Billing Period.”", "Silver gate: merge sentences that lack a subject", "P2", "Engineering"),
    ("m-03", "Minor", "Data", "One remaining junk fragment",
     "HDFC-BCDE940E381B: “amounts due on Credit Card”", "Quarantine", "P2", "Engineering"),
    ("m-04", "Minor", "Security", "Request model defaults to a bank and tier",
     "vendor_id = CHASE, customer_tier = standard_credit", "Remove defaults (closed by B-02)", "P1", "Engineering"),
    ("m-05", "Minor", "Governance & legal", "Report tooling and some evidence live outside the repository",
     "Plan generator now in docs/tools; the training-report generator was lost; release-exam reports sit in ignored folders", "Recreate the training-report generator; archive exam evidence with each release", "P0", "Engineering"),
    ("m-06", "Minor", "Platform & operations", "Repository hygiene",
     ".gitignore lists about 5,700 individual virtual-environment files (440 KB)", "Replace with directory patterns", "P0", "Engineering"),
]

RESOLVED = [
    ("R-01", "Answer contract: fixed JSON schema; the model can only cite rules that were retrieved, for the authenticated tier"),
    ("R-02", "Guardrail: every figure, currency (INR, Rs., lakh grouping, European formats) and tier attribution checked before an answer is shown"),
    ("R-03", "Fine-tuned model v3: 6 of 7 KPI gates on 3,000 held-out cases; 0 misquotes reached a customer"),
    ("R-04", "KPI harness and frozen exam; per-kind and per-currency reporting"),
    ("R-05", "“SBI Card” rules found to be a Citi (US) agreement; re-labelled CITI"),
    ("R-06", "CHASE synthetic demo rules retired"),
    ("R-07", "29 fragment, worked-example and metadata rules quarantined (reversible, reasons recorded)"),
    ("R-08", "RETRIEVAL_K setting added (4 measured better on real data; default 2 until re-examined)"),
    ("R-09", "Audit trail extended: cited rule, guardrail violations, model, contract version, time to first token; daily KPI view"),
]

FLEET_ITEMS = [
    ("F-01", "Tenant isolation", "Row-level security per tenant; per-tenant encryption keys; tenant-scoped caches, logs, model context and backups"),
    ("F-02", "Tenant configuration", "Products, tiers, thresholds, languages, branding and escalation channels per tenant"),
    ("F-03", "Tenant onboarding gate", "Per-tenant data approval, real-data exam and shadow period before go-live (playbook in section 10.3)"),
    ("F-04", "Aggregator neutrality", "No ranking or steering towards partner banks; comparisons only from each bank's own approved rules; commercial relationships disclosed; fairness monitored across banks"),
    ("F-05", "Consent for personal data", "Consent artefacts with purpose limitation for any customer data (transactions, KYC), in the style of India's Account Aggregator consent model"),
    ("F-06", "Contractual accountability", "Bank owns content accuracy; platform owns processing; data processing agreements and SLAs per tenant"),
    ("F-07", "Data residency", "Tenant data held in its jurisdiction (India for Indian card data); separate deployments where required"),
    ("F-08", "Federated data governance", "A data governance council with bank representatives agrees the shared card vocabulary, the cross-bank data contract and its versions; required before cross-bank answers (section 5.5)"),
]

PHASES = [  # id, name, start week, duration, colour
    ("P0", "Mobilise and decide", 0, 1, "#102a43"),
    ("P1", "Secure foundation", 0, 3, "#ec4647"),
    ("P2", "Trusted data products", 0, 4, "#ec4647"),
    ("P3", "Model assurance", 2, 3, "#257de0"),
    ("P4", "Operational readiness", 3, 3, "#257de0"),
    ("P5", "Governance approval", 4, 2, "#6a4ce2"),
    ("P6", "Controlled launch: shadow, canary, full", 6, 6, "#00b894"),
]


def gantt(width):
    weeks, label_w, row_h, top = 12, 58 * mm, 6.6 * mm, 9 * mm
    H = top + row_h * len(PHASES) + 3 * mm
    d = Drawing(width, H)
    wk = (width - label_w) / weeks
    for w in range(weeks + 1):
        x = label_w + w * wk
        d.add(Line(x, 1 * mm, x, H - top + 2 * mm, strokeColor=colors.HexColor("#e3e3e3"), strokeWidth=0.5))
        if w < weeks:
            d.add(String(x + wk / 2, H - 6 * mm, f"W{w + 1}", fontName="Arial", fontSize=7, fillColor=colors.HexColor(INK2), textAnchor="middle"))
    for i, (pid, name, start, dur, col) in enumerate(PHASES):
        y = H - top - (i + 1) * row_h + 1.3 * mm
        d.add(String(0, y + 1.4 * mm, f"{pid}  {name}", fontName="Arial", fontSize=7.6, fillColor=colors.HexColor(INK)))
        d.add(Rect(label_w + start * wk + 0.6, y, dur * wk - 1.2, row_h - 2.6 * mm, rx=2, ry=2, fillColor=colors.HexColor(col), strokeColor=None))
    return d


def architecture(width):
    H = 112 * mm
    d = Drawing(width, H)
    side = 30 * mm
    mid_w = width - 2 * side - 6 * mm
    x0 = side + 3 * mm
    bands = [  # label, contents, fill, stroke
        ("Channels", "Bank app and web · agent desktop · aggregator app (fleet 3)", "#eef2f7", "#c7d0db"),
        ("Edge and identity", "API gateway · authentication · tenant, customer and product resolution · rate limits · AI disclosure", "#eef2f7", "#c7d0db"),
        ("Orchestration", "Intent router → rulebook pipeline: retrieve → generate (fixed schema) → verify → audit · phase 3: read-only tool layer with per-customer entitlements", "#e6f2ff", "#257de0"),
        ("Model serving", "vLLM on Linux GPUs · fine-tuned 3B rulebook model · phase 3: 8B tool-use model · signed artifacts from the model registry", "#e6f2ff", "#257de0"),
        ("Data plane", "Data products in PostgreSQL: Rulebook, Product Catalogue, Fee Facts per bank (Bronze → Silver → approval → Gold) · registry and contracts · Audit and KPI", "#e8f7f1", "#00b894"),
        ("Sources", "Bank documents (per tenant) · phase 3: systems of record through service APIs (transactions, KYC summaries)", "#eef2f7", "#c7d0db"),
    ]
    bh, gap = 14.5 * mm, 3.4 * mm
    for i, (label, body, fill, stroke) in enumerate(bands):
        y = H - (i + 1) * (bh + gap) + gap
        d.add(Rect(x0, y, mid_w, bh, rx=3, ry=3, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke), strokeWidth=0.9))
        d.add(String(x0 + 4, y + bh - 9, label, fontName="Arial-Bold", fontSize=8.2, fillColor=NAVY))
        # wrap body into two lines
        words, lines, cur = body.split(" "), [], ""
        for w in words:
            if len(cur) + len(w) + 1 > 92:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        for j, ln in enumerate(lines[:2]):
            d.add(String(x0 + 4, y + bh - 18 - j * 8.6, ln, fontName="Arial", fontSize=6.9, fillColor=colors.HexColor(INK)))
        if i < len(bands) - 1:
            ax = x0 + mid_w / 2
            d.add(Line(ax, y, ax, y - gap + 0.8, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
    for k, (label, items, col) in enumerate([
        ("Governance plane", ["Model inventory", "Model registry", "Data products", "Data contracts", "Exams and gates", "Fairness monitors", "Model cards", "Approvals"], "#6a4ce2"),
        ("Security and privacy", ["Identity and keys", "Secrets manager", "PII masking", "Tenant isolation", "Retention jobs", "Access logs", "Audit trail"], "#ec4647"),
    ]):
        x = 0 if k == 0 else width - side
        d.add(Rect(x, 0, side, H, rx=3, ry=3, fillColor=colors.white, strokeColor=colors.HexColor(col), strokeWidth=1.1))
        d.add(String(x + side / 2, H - 9, label, fontName="Arial-Bold", fontSize=7.6, fillColor=colors.HexColor(col), textAnchor="middle"))
        for j, it in enumerate(items):
            d.add(String(x + side / 2, H - 24 - j * 11.6 * mm, it, fontName="Arial", fontSize=6.9,
                         fillColor=colors.HexColor(INK), textAnchor="middle"))
    return d


def build():
    W = A4[0] - 36 * mm
    counts = Counter(r[1] for r in REGISTER)
    st = []

    # ------------------------------------------------------------------ cover
    st += [Spacer(1, 26 * mm), P("Cardholder Rulebook Assistant", "title"),
           P("Production readiness and go-live plan", "subtitle"), Spacer(1, 5 * mm),
           P("What it takes to launch the assistant safely with a first bank, and then scale it to more banks and to "
             "aggregators: the readiness verdict, the data products it is built on and sells, every open issue by severity, "
             "a chronological plan with exit gates, and the responsible-AI governance (fairness, explainability, accountability and privacy) that runs through "
             "design, development and production."), Spacer(1, 8 * mm),
           table([["Document control", ""],
                  ["Version", "2.1: adds data products and data mesh (section 5). 2.0 consolidated the incremental v1 drafts"],
                  ["Status", "Issued for review. Becomes Approved when decisions D-01 to D-05 are taken, owners are named and the go-live board signs off. Effort and timing are indicative"],
                  ["Date", date.today().strftime("%d %B %Y")],
                  ["Owner", "AI product owner (to be named, decision D-05)"],
                  ["Model candidate", "rulebook-clerk-v3: Llama 3.2 3B with a LoRA adapter; answer contract rulebook-answer-v1"],
                  ["Code baseline", "Branch feature/model-training-kpis, commit 50fef2e"],
                  ["Evidence base", "3,000-case release exam (28 Nov 2026); real-data smoke test on Axis and HDFC (28-29 Nov 2026); code and database review"],
                  ["Companion", "docs/Model-Training-Report.pdf (training and evaluation detail)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True),
           Spacer(1, 6 * mm),
           P("<b>Contents.</b> 1 Executive summary · 2 Product vision and fleets · 3 Current state · 4 Target architecture · "
             "5 Data products and data mesh · 6 Responsible AI and governance · 7 Readiness register · 8 Go-live roadmap · "
             "9 Acceptance criteria · 10 Operating model · 11 Decisions · 12 Risks · Appendices", "small"),
           PageBreak()]

    # ------------------------------------------------------------------ 1 executive summary
    st += [P("1. Executive summary", "h1"),
           P(f"<b>Verdict: not ready for go-live.</b> {counts['Blocker']} blocking issues, {counts['Major']} major and "
             f"{counts['Minor']} minor issues are open; {len(RESOLVED)} have been resolved. None of the blockers is in the "
             f"answer model itself. They are in security and identity, the data that feeds the model, the production "
             f"platform, operations, and governance approval. With the decisions in section 11 taken in the first week, "
             f"the first bank can reach full rollout in about <b>12 weeks</b>: six weeks of readiness work, then six weeks "
             f"of shadow and canary launch.", "verdict")]
    st += [P("What is proven", "h2")] + bullets([
        "<b>The answer model is ready as a release candidate.</b> On 3,000 held-out cases it resolved 99.5% of answerable "
        "questions, cited the right rule 99.96% of the time, escalated 98.4% of the questions it should, started answering "
        "in 111 ms at the 95th percentile, and cost about $0.00016 per resolved answer. No misquote reached a customer: "
        "the guardrail blocked all 11 slips the model made.",
        "<b>The safety design works on real bank data.</b> In a smoke test on Axis and HDFC rules, the model never "
        "misquoted the rule it cited.",
    ])
    st += [P("What blocks go-live", "h2")] + bullets([
        "<b>Security and identity:</b> no authentication; the customer's bank and tier are taken from the request; the "
        "database and model server are reachable on the network (B-01 to B-03).",
        "<b>Privacy:</b> customer questions are stored unmasked, with no retention policy or impact assessment (B-04).",
        "<b>Data:</b> rules flow from PDF to production without quality gates or approval; card products are mixed; "
        "Axis's fee tables and HDFC's titles are damaged (B-05 to B-07). This is the largest real-world risk found. The fix "
        "is to publish each bank's rules as data products under contracts, with quality and freshness objectives (section 5).",
        "<b>Platform, quality and operations:</b> no production GPU serving, no passed real-data exam, no monitoring or "
        "rollback drill (B-08, B-09, B-11).",
        "<b>Governance:</b> no model risk approval (B-10).",
    ])
    st += [P("How the product scales", "h2"),
           P("The product launches with one bank, then becomes a managed multi-bank service, and later serves aggregators "
             "that work across banks (section 2). The architecture is built for this from the first release: facts live in "
             "governed data, never in the model, so a new bank is a data onboarding, not a retraining project. Each step "
             "adds tenant isolation, neutrality and consent requirements, listed separately (F-01 to F-08). "
             "Each bank's rulebook, product catalogue and fee facts are <b>data products the bank owns</b> (section 5). "
             "Aggregators consume several banks' products through one shared contract and vocabulary, which is what makes "
             "cross-bank answers possible without blurring who is accountable for each bank's terms.")]
    st += [P("Decisions needed this week", "h2"),
           P("Where production runs; where the customer's bank and product come from; the first bank (recommended: HDFC); "
             "a named data product owner per bank and an accountable AI product owner; how the misquote KPI is defined; the "
             "governance standard to align with; the data operating model (recommended: banks own their data products on a "
             "platform-run registry). Details and recommendations are in section 11.")]
    st += [PageBreak()]

    # ------------------------------------------------------------------ 2 product vision and fleets
    st += [P("2. Product vision and fleets", "h1"),
           P("The assistant answers cardholders' questions about their card's terms, accurately and with a citation, and "
             "hands over to a person when it cannot. It is sold and deployed to three kinds of customer, called fleets "
             "in this plan. They are rolled out in sequence because each adds obligations the previous one does not have."),
           table([["", "Fleet 1: single bank", "Fleet 2: managed multi-bank service", "Fleet 3: aggregator"],
                  ["Customer", "One issuer, for its own cardholders", "Several issuers (often smaller banks) on a shared, managed platform", "A marketplace or app that serves cardholders of many banks"],
                  ["Content", "That bank's products and terms", "Each bank's own products, strictly separated", "Many banks' terms, side by side"],
                  ["Hosting", "In the bank's data centre", "Managed by us, in-country", "Managed by us or the aggregator"],
                  ["Tenancy", "Single tenant", "Multi-tenant", "Multi-tenant, cross-bank answers"],
                  ["New obligations", "Bank security, privacy and model risk approval", "Tenant isolation, per-tenant onboarding and SLAs (F-01 to F-03, F-06)", "Neutrality across banks, consent for personal data, disclosure of commercial relationships (F-04, F-05)"],
                  ["Data product sold", "Cardholder Answers API", "Cardholder Answers API, per tenant", "Card Terms Comparison (section 5.2)"],
                  ["Sequence", "First: this plan", "After the first bank's full rollout", "After fleet 2 is stable"]],
                 [24 * mm, (W - 24 * mm) / 3, (W - 24 * mm) / 3, (W - 24 * mm) / 3], bold_first_col=True),
           P("Capability grows in phases alongside the fleets: <b>rulebook answers</b> (this plan), then <b>read-only "
             "personalisation</b> (explaining a customer's own transactions and statements), then <b>actions</b> (blocking a "
             "card, raising a dispute) with confirmation and step-up authentication.", "body"),
           P("<b>Business case anchor.</b> Measured compute cost is about $0.00016 per resolved inquiry against the "
             "playbook's $0.002 target and roughly $6 for an agent-handled contact; at the targeted 70-85% deflection the "
             "saving is driven by contact volume, not model cost.", "small")]

    # ------------------------------------------------------------------ 3 current state
    st += [P("3. Current state", "h1"),
           P("The playbook's five-step design is implemented. The table records what exists and the evidence for it.")]
    st += [table([["Component", "State", "Evidence"],
                  ["1 Gatekeeper", tag("Built", GREEN), "Rejects questions whose best rule match is below 0.70 similarity; not yet calibrated per bank (M-04)"],
                  ["2 Knowledge (retrieval)", tag("Built, needs work", AMBER), "PostgreSQL 18 + pgvector; right rule in the top 2 for 60% of real HDFC questions, 78% in the top 4"],
                  ["3 Translation (model)", tag("Release candidate", GREEN), "rulebook-clerk-v3; 3,000-case exam: 6 of 7 gates passed; trained only on synthetic data with randomised values"],
                  ["4 Verification (guardrail)", tag("Built", GREEN), "Figures, currencies and tier attribution checked; 110 automated tests"],
                  ["5 Provenance (audit)", tag("Built, needs privacy work", AMBER), "Every answer logged with rule ID, scores, violations, model and timing; questions stored unmasked (B-04)"],
                  ["Rulebook data", tag("Defects found", RED), "Active rules: Axis 80, HDFC 694, CITI 266; 29 quarantined; Axis tables and HDFC titles damaged (B-07)"],
                  ["Security", tag("Not production-ready", RED), "No authentication; client-supplied tier; open ports (B-01 to B-03)"],
                  ["Data products", tag("Not started", RED), "Rules are table rows read directly; no contracts, registry, owner records or freshness objectives (M-16, M-17)"],
                  ["Platform and operations", tag("Development only", RED), "macOS GPU path; manual migrations and backups; no CI, monitoring or alerting"],
                  ["Governance", tag("Not started", RED), "Training report exists; no model card, validation, DPIA or approvals"]],
                 [36 * mm, 30 * mm, W - 66 * mm], bold_first_col=True)]
    st += [P("Release exam results (rulebook-clerk-v3, 3,000 held-out cases, seven currencies)", "h2"),
           table([["Measure", "Result", "Target", "Status"],
                  ["Deflection (answerable cases resolved)", "99.5%", "70% or more", tag("Pass", GREEN)],
                  ["Escalation recall", "98.4%", "95% or more", tag("Pass", GREEN)],
                  ["Citation accuracy", "99.96%", "99% or more", tag("Pass", GREEN)],
                  ["Schema validity", "100%", "100%", tag("Pass", GREEN)],
                  ["Time to first token, 95th percentile", "111 ms", "below 250 ms", tag("Pass", GREEN)],
                  ["Compute cost per resolved answer", "$0.00016", "$0.002 or less", tag("Pass", GREEN)],
                  ["Model misquotes before the guardrail", "0.46% (11 of 2,381)", "below 0.1%", tag("Fail", RED)],
                  ["Misquotes reaching a customer", "0", "0", tag("Pass", GREEN)]],
                 [70 * mm, 32 * mm, 32 * mm, W - 134 * mm], bold_first_col=True),
           P("All 11 model slips were the same error on one held-out rule: quoting another card tier's fee from a clause "
             "that groups tiers. Whether the misquote KPI is measured before or after the guardrail is decision D-04.", "small")]

    # ------------------------------------------------------------------ 4 target architecture
    st += [P("4. Target architecture", "h1"),
           P("A layered architecture with two planes running across every layer: governance, and security and privacy. "
             "The customer path stays a single deterministic pipeline; the model never holds facts; every answer traces "
             "back to an approved rule and its source page."),
           architecture(W), Spacer(1, 3 * mm)]
    st += [P("4.1 Architecture decisions", "h2"),
           table([["#", "Decision", "Rationale", "Revisit when"],
                  ["AD-1", "Facts live in governed data; the model learns only behaviour", "Prevents “number bleed”; rule changes need no retraining; a new bank is data onboarding", "Never: core principle"],
                  ["AD-2", "Single pipeline on the customer path, not multi-agent", "One model call keeps latency, determinism and auditability; agents are used offline under the harness (6.6)", "A use case needs multi-step planning that a router plus tools cannot meet"],
                  ["AD-3", "PostgreSQL is the single database server (serving, data plane, audit, analytics at current scale)", "Roles, high availability, crash-safe vector index, LISTEN/NOTIFY; one system to secure and operate", "Analytics outgrows a read replica: add DuckLake (DuckDB over Parquet with a PostgreSQL catalog)"],
                  ["AD-4", "DuckDB is not used for serving", "DuckDB 2.0 docs: vss “experimental”, crash can corrupt the index, not recommended for production; no roles or replication", "vss production-ready with crash recovery; Quack gains roles and replication"],
                  ["AD-5", "No LangChain on the core path", "Safety controls (schema, guardrail, audit) are custom; a framework adds churn and audit surface", "Phase 3: evaluate an explicit workflow engine (e.g. LangGraph) for tool flows"],
                  ["AD-6", "Two models behind a router: 3B for rulebook answers, 8B-class for tool use (phase 3)", "Keep the fast, proven model; add capability only where needed", "Each model change passes the same exams"],
                  ["AD-7", "vLLM on Linux GPUs; Kubernetes from general availability", "Batching for concurrency; Kubernetes on the bank's platform when HA and multiple GPU nodes are needed", "Pilot and canary run on single servers with a standby"],
                  ["AD-8", "Data is managed as data products under contracts: banks own them, the platform runs the registry and policies (hybrid mesh)", "Clear accountability per bank; cross-bank products need shared contracts; no central-team bottleneck as banks are added", "Products or consumers outgrow a PostgreSQL registry: adopt an open catalogue"]],
                 [11 * mm, 46 * mm, W - 103 * mm, 46 * mm])]
    st += [P("4.2 Where rules are stored", "h2"),
           table([["Layer", "Stored in", "What a rule is at this point"],
                  ["Bronze", "Object storage + bronze schema", "Not yet a rule: the original document (checksummed), its page text and tables with structure, issuer and source"],
                  ["Silver", "silver schema", "A candidate rule: verbatim clause, title, bank, products, ontology concept, fee rows, quality-check results, status and lineage to its page or table cell"],
                  ["Approval", "silver review records", "Who approved the rule, when and why"],
                  ["Gold", "gold schema", "The served rule with its embedding; versions kept so every past answer resolves to the exact text shown"],
                  ["Audit", "api.chat_audit_log", "The Gold rule ID and version each answer cited"]],
                 [20 * mm, 42 * mm, W - 62 * mm], bold_first_col=True),
           P("DuckDB stores nothing in this design. If analytics outgrows PostgreSQL, data moves to Parquet files with the "
             "DuckLake catalog in the same PostgreSQL, and DuckDB runs only as a stateless query engine. Gold is the publication "
             "layer of the data products in section 5: consumers read Gold through contract views, never Silver or Bronze.", "small")]

    # ------------------------------------------------------------------ 5 data products and data mesh
    st += [P("5. Data products and data mesh", "h1"),
           P("The assistant is only as good as the data behind it, so that data is managed as <b>data products</b>: "
             "datasets with an accountable owner, a published contract, a stable address, versions, quality and freshness "
             "objectives, and known consumers. This is the operating model that lets the product grow from one bank to "
             "many banks and to aggregators: each bank owns and publishes its own products, and every consumer, including "
             "the assistant itself, uses them only through their contracts."),
           P("The four data mesh principles are adopted <b>in stages</b>. With one bank there is one domain, and federated "
             "machinery would be overhead with nothing to federate. What pays off immediately is product thinking. "
             "Federated governance becomes essential at fleet 3, when an aggregator needs several banks' products to "
             "share one vocabulary and one contract."),
           P("Two related terms are kept apart. <b>Data as a product</b> is the discipline: every dataset is owned, "
             "documented, contracted and quality-checked. <b>Data products</b> are the deliverables that solve a specific "
             "business problem and may package data together with models. The assistant is itself such a product, built "
             "on top of governed data products rather than raw data (AD-1).", "body")]
    st += [P("5.1 The four principles, applied", "h2"),
           table([["Principle", "What it means for this product", "Fleet 1 (go-live)", "Fleets 2 and 3"],
                  ["Domain ownership", "Each bank is a domain that owns its rulebook, product catalogue and fee facts. The platform is a domain that owns audit, KPI and evaluation data.",
                   "One bank domain and the platform domain; named data product owners (D-05)", "Each new bank adds a domain. Aggregators consume bank products; they never own or edit them"],
                  ["Data as a product", "Every product has an owner, a contract (5.3), a stable address (rule ID and version), versioned releases, quality and freshness objectives, and a registry entry.",
                   "Bank Rulebook and Card Product Catalogue published under contracts (B-05, B-06, M-16, M-17)", "All products in 5.2; consumer feedback reviewed with each product owner"],
                  ["Self-serve data platform", "The medallion pipeline is an onboarding kit: upload documents, automatic extraction and quality gates, steward review, approval, publication.",
                   "Platform team runs the pipeline on the bank's behalf", "Bank data stewards use a review interface themselves; onboarding measured in weeks"],
                  ["Federated governance", "A small set of global policies, written as code and checked automatically on every product: shared card vocabulary, answer contract, PII masking, residency, retention and quality thresholds.",
                   "Policies set by the platform; enforced in the Silver gates, contract checks and database grants", "A governance council with bank representatives agrees the vocabulary and the cross-bank contract (F-08)"]],
                 [28 * mm, W - 124 * mm, 48 * mm, 48 * mm], bold_first_col=True)]
    st += [P("5.2 Data product portfolio", "h2"),
           P("<b>Consumer-facing data products</b> are what each fleet buys. Each packages source-aligned products with the "
             "model, guardrail and audit, and is offered under its own contract: the answer contract, the KPIs as service "
             "levels, and an SLA."),
           table([["Data product", "What it packages", "Owner", "Consumers", "When"],
                  ["Cardholder Answers API", "Bank Rulebook, Card Product Catalogue and Fee Facts + fine-tuned model + guardrail + audit; answers within the answer contract, with citations", "AI product owner", "Bank apps and web, agent desktop (fleets 1 and 2)", "Go-live"],
                  ["Card Terms Comparison", "Several banks' Rulebooks, Catalogues and Fee Facts through the cross-bank contract and shared vocabulary; each bank's terms cited separately and verbatim", "AI product owner, with each bank's data product owner", "Aggregators (fleet 3), under neutrality rules (F-04)", "Fleet 3"]],
                 [30 * mm, W - 136 * mm, 34 * mm, 40 * mm, 32 * mm], bold_first_col=True),
           Spacer(1, 3 * mm),
           P("<b>Source-aligned data products</b> (data as a product) are owned by the domains and consumed through contracts."),
           table([["Data product", "Contents and address", "Owner", "Consumers", "When"],
                  ["Bank Rulebook", "Approved clauses, verbatim, with embeddings and lineage to the source page; addressed by rule ID and version", "Data product owner (bank)", "Assistant, agent evidence view, auditors, aggregators", "Go-live"],
                  ["Card Product Catalogue", "The bank's card products and tiers, mapped to the shared concept vocabulary (the ontology)", "Bank product team; platform owns the shared vocabulary", "Search filter, guardrail (M-11), aggregator comparisons", "Go-live"],
                  ["Fee Facts", "Structured fees and limits per product and currency, each linked to the clause it came from", "Data product owner (bank)", "Guardrail, comparisons, personalisation later", "Go-live (draft), GA"],
                  ["Answer Audit and KPI", "Masked questions, cited rules, guardrail results, model versions, timings; daily KPIs", "AI product owner", "Compliance, model risk, fairness reviews, operations", "Go-live"],
                  ["Evaluation Sets", "Frozen and real-data exams with expected outcomes and segment labels", "Responsible AI lead", "Release gates, independent validation", "Go-live"],
                  ["Customer Context", "A customer's transactions and KYC summary, fetched live; consent-gated; never leaves the bank's domain or enters training", "The bank", "Personalisation (F-05)", "Phase 3"]],
                 [30 * mm, W - 136 * mm, 34 * mm, 40 * mm, 32 * mm], bold_first_col=True)]
    st += [P("5.3 Data contract: Bank Rulebook v1", "h2"),
           P("Every data product publishes a contract. The Bank Rulebook's contract is the template for the rest and is part "
             "of the exit gate for B-05."),
           table([["Clause", "Bank Rulebook v1"],
                  ["Identity", "Product name, domain (bank), owner, contract version, status; listed in the product registry"],
                  ["Schema", "Rule ID and version, bank, product IDs, concept, verbatim clause, title, fee rows, source document checksum and page, approver and approval time, embedding model ID"],
                  ["Meaning", "Clause text and figures exactly as in the bank's document; concepts and products from the shared vocabulary; a rule is in force from its approval until superseded"],
                  ["Quality", "Every published rule passes the Silver gates (issuer check, fragment, contradiction and title-to-text checks); zero open contradictions; quarantines recorded with reasons"],
                  ["Freshness", "A changed bank document is reflected in Gold within an agreed number of business days (proposed: 5)"],
                  ["Access", "Read-only roles per consumer, scoped to the tenant (row-level security from fleet 2); consumers read contract views, never base tables. "
                   "For products holding personal data (Answer Audit, Customer Context), access is requested through an approval workflow, granted for a limited time, and audited"],
                  ["Lineage", "Every rule traces to its Silver record and approval, its Bronze page, and the original document's checksum"],
                  ["Versioning", "Content changes create a new rule version and keep the old one, so past answers stay reproducible. Breaking schema changes create a new contract major version, served in parallel with the old one for an agreed period"],
                  ["Support", "Named owner and steward; registered consumers are notified of every release and incident"]],
                 [26 * mm, W - 26 * mm], bold_first_col=True)]
    st += [P("5.4 Mesh, fabric, or both", "h2"),
           P("A <b>hybrid</b>. Ownership follows the <b>mesh</b>: the banks own their content and approve every release of "
             "it. The platform services follow a <b>fabric</b>: one product registry, one catalogue of metadata and lineage, "
             "and one point of policy enforcement, all run by the platform team. Three reasons favour this split: a regulated "
             "setting needs central, automatic enforcement; banks will not staff data engineers for a vendor product; and "
             "there are few domains in the early fleets."),
           P("<b>No new data platform.</b> The registry and the contracts live in PostgreSQL alongside the data (AD-3), and "
             "contract checks run in CI and in the Silver gates. An open-source catalogue such as OpenMetadata or DataHub is "
             "evaluated at fleet 2, when there are enough products and consumers to justify it.", "small")]
    st += [P("5.5 Adoption stages", "h2"),
           table([["Stage", "When", "What is in place"],
                  ["1. Product thinking", "Fleet 1, phase P2", "Bank Rulebook, Card Product Catalogue and Fee Facts published under contracts with registry entries and freshness and quality objectives; Answer Audit and KPI and Evaluation Sets registered"],
                  ["2. Self-serve onboarding", "Second bank onwards", "Steward review interface; automated contract checks; the onboarding playbook (10.3) run largely by the bank"],
                  ["3. Federated governance", "Fleets 2 and 3", "Governance council with bank representatives; shared vocabulary and cross-bank contract (F-08); aggregators consume bank products only through contracts; Customer Context product, consent-gated (F-05)"]],
                 [36 * mm, 32 * mm, W - 68 * mm], bold_first_col=True),
           P("<b>Sources.</b> Google Cloud, “What are data products?” (cloud.google.com/discover/what-are-data-products); "
             "Databricks, “What is a data mesh?” (databricks.com/blog/what-is-data-mesh) and “Data mesh vs data fabric” "
             "(databricks.com/blog/data-mesh-vs-data-fabric). Both are vendor publications and their product "
             "recommendations are not adopted here; only the concepts are.", "small")]

    # ------------------------------------------------------------------ 6 responsible AI and governance
    st += [P("6. Responsible AI and governance", "h1"),
           P("Responsible AI is treated as an engineering requirement with measures and gates, not a policy appendix. "
             "The framework follows the structure of the NIST AI Risk Management Framework (govern, map, measure, "
             "manage), is designed to be compatible with ISO/IEC 42001, and is mapped to Indian regulation in section 6.7. "
             "It applies across the whole lifecycle: design, development, and production.")]
    st += [P("6.1 Accountability: who owns what", "h2"),
           table([["Activity", "Accountable", "Responsible", "Consulted", "Informed"],
                  ["Accuracy of a bank's rule content", "Data product owner (bank)", "Data product owner (bank)", "Engineering", "Compliance"],
                  ["Approving rules into Gold (publishing a data product version)", "Data product owner (bank)", "Data stewards", "Engineering", "AI product owner"],
                  ["Data contracts, product registry and global data policies", "AI product owner", "Platform data team", "Data product owners", "Consumers of each product"],
                  ["Model and contract changes", "AI product owner", "Engineering", "Model risk, Responsible AI lead", "Go-live board"],
                  ["Independent model validation", "Model risk", "Validation team", "Engineering", "Go-live board"],
                  ["Fairness monitoring and remediation", "Responsible AI lead", "Engineering", "Model risk, Compliance", "AI product owner"],
                  ["Privacy compliance (DPIA, retention, erasure)", "Data protection officer", "Engineering", "Legal", "Go-live board"],
                  ["Go-live and rollback decisions", "Go-live board", "AI product owner", "All owners above", "Executive sponsor"],
                  ["Incident response", "AI product owner", "Operations", "Security, DPO", "Bank, regulator if required"]],
                 [52 * mm, 30 * mm, 30 * mm, W - 142 * mm, 30 * mm], bold_first_col=True),
           P("In fleets 2 and 3 the bank remains accountable for the accuracy of its own terms; the platform is "
             "accountable for processing them faithfully. This split is written into each tenant contract (F-06).", "small")]
    st += [P("6.2 Fair AI", "h2"),
           P("The model never receives demographic data, so fairness is defined as <b>equal quality of service</b> across "
             "the segments the product serves, and as <b>neutrality</b> between banks where several are served together."),
           table([["Fairness dimension", "Measure", "Current evidence", "Gate"],
                  ["Market and currency", "Correct handling and model slips per currency", "INR 97.5% correct vs USD 99.5%; slips INR 1.6%, JPY 1.2%, USD 0.1% (M-01)", "Gap of 1 point or less in correct handling; no segment above the misquote target"],
                  ["Bank, product and tier", "Deflection, escalation recall and misquotes per bank and product", "Measured for Axis and HDFC in the smoke test only", "Per-bank real-data exam (B-09); same gates per bank"],
                  ["Language", "Coverage and quality per language", "English only for retrieval; Hindi partly supported (M-05)", "Unsupported languages always escalate, never get a degraded answer"],
                  ["Access to a human", "Escalation recall per segment", "98.4% overall", "95% or more in every segment"],
                  ["Neutrality across banks (fleet 3)", "No steering in Card Terms Comparison; disclosure", "Not applicable until fleet 3", "Neutrality review and monitoring (F-04); every bank's products held to the same contract (F-08)"]],
                 [33 * mm, 40 * mm, W - 121 * mm, 48 * mm], bold_first_col=True),
           P("Training data is synthetic and balanced by design (markets, tiers and example kinds are sampled to fixed "
             "proportions). The INR gap shows that balance in training does not guarantee parity in results, which is why "
             "parity is measured at every exam and in production.", "small")]
    st += [P("6.3 Explainable AI", "h2"),
           P("Explanations are <b>evidence-based</b>: each answer is tied to the approved clause it came from and to that "
             "clause's source. The internal computation of the neural network is not claimed to be explainable; it is "
             "validated through behavioural exams and probability probes at decision points (companion report, section 10)."),
           table([["Audience", "What they see", "Status"],
                  ["Customer", "Disclosure that an AI assistant is answering; a plain-language answer; the source (“Your card agreement, clause …”); a route to a person", tag("To build (M-06)", AMBER)],
                  ["Bank agent", "The answer, the verbatim clause, its source page, retrieval scores, guardrail results and the reason for any escalation", tag("To build (M-06)", AMBER)],
                  ["Compliance and auditors", "Full lineage: answer → Bank Rulebook version and Gold rule version → Silver record and approval → Bronze page → original document checksum; data contracts; model card; exam evidence", tag("Partly built", AMBER)],
                  ["Model risk", "Model card, training data description, exam reports, fairness results, known limitations", tag("To build (B-10)", RED)]],
                 [30 * mm, W - 60 * mm, 30 * mm], bold_first_col=True)]
    st += [P("6.4 Accountable AI", "h2")] + bullets([
        "<b>Human in the loop where it matters:</b> data product owners approve every rule before customers can see it; customers "
        "can always reach a person; the guardrail turns any unverified answer into a handoff.",
        "<b>Every decision is recorded:</b> the audit trail holds the question (masked), the rules retrieved and their "
        "scores, the cited rule and version, guardrail results, model and contract versions, and timing.",
        "<b>Every change is versioned and gated:</b> model, answer-contract, guardrail and data product changes pass the same exams and "
        "are approved before release; any of them can be rolled back.",
        "<b>Incidents are owned:</b> a named owner, a kill switch that routes all traffic to agents, and a regulator "
        "notification path where the law requires one.",
    ])
    st += [P("6.5 Privacy of data and models across the lifecycle", "h2"),
           table([["Stage", "Controls"],
                  ["Design", "Data protection impact assessment; purpose specification; data minimisation (the model receives only what an answer needs); privacy-by-design review of every new data source"],
                  ["Develop", "Models trained only on synthetic data with randomised values, so no customer data can be memorised; no production data in development or test; real-data testing only on approved, masked samples; secrets never in code"],
                  ["Deploy and run", "PII masked before anything is logged or cached; encryption in transit and at rest; per-tenant keys (fleet 2+); retention and erasure jobs; access logging and periodic access review; time-limited, approved and audited access to data products holding personal data (5.3)"],
                  ["Model privacy and integrity", "Adapters and fused models in an access-controlled registry, signed and hash-verified at load; base-model checksums verified; prompt-injection defences (questions are data, not instructions); output checks for personal data"],
                  ["Personalisation (phase 3+)", "Customer data fetched live for the authenticated customer only, with consent and purpose recorded; never stored in the rulebook or used for training"]],
                 [32 * mm, W - 32 * mm], bold_first_col=True)]
    st += [P("6.6 Agentic AI under a harness", "h2"),
           P("AI agents are used throughout the lifecycle: to write code, extract and check rules, and generate and grade "
             "exams. Each runs inside a <b>harness</b>, a controlled runtime that fixes what it may do, records everything "
             "it does, and puts a person at every point where its work could reach customers."),
           table([["Agent", "Stage", "May", "May not", "Human checkpoint"],
                  ["AI engineering assistant", "Design, develop", "Read code; change it on a branch; run tests", "Merge to main; deploy; touch production data or secrets", "Pull-request review"],
                  ["Extraction agent", "Data plane", "Read Bronze documents; write Silver candidates", "Write Gold; approve rules", "Data product owner approval"],
                  ["Verification agent (independent model)", "Data plane", "Score candidates; flag defects", "Change rule text", "Reviewer resolves flags"],
                  ["Evaluation agents", "Assurance", "Write exam questions; grade with a fixed rubric", "Change thresholds or models", "Release board reviews results"],
                  ["Rulebook assistant", "Production", "Read the tenant's Gold rules; answer within the contract", "Use tools; write anything", "Guardrail; handoff to a person"],
                  ["Tool-using assistant (phase 3)", "Production", "Read-only tools for the authenticated customer", "Act on accounts; access other customers", "Confirmation and step-up authentication for actions (phase 4)"]],
                 [33 * mm, 22 * mm, (W - 103 * mm) / 2, (W - 103 * mm) / 2, 48 * mm], bold_first_col=True),
           P("<b>Harness controls for every agent:</b> its own identity; a least-privilege tool allowlist; sandboxed "
             "execution; approval before any write outside its sandbox; time and cost budgets; a kill switch; a full trace "
             "of prompts, tool calls and outputs; evaluation before promotion; pinned model versions.", "small")]
    st += [P("Context engineering: what may enter the model's context", "h2"),
           table([["Allowed", "Never allowed"],
                  ["Versioned system instructions; the customer's question with PII masked; the top rules from the tenant's own Bank Rulebook data product (Gold), filtered to the customer's product, each tagged with rule ID and version; (phase 3) the minimum customer fields a read-only tool returns for this question, tagged with the tool call",
                   "Other tenants' or other customers' data; unapproved Silver rules; raw identifiers (card numbers, PAN, Aadhaar, account numbers); credentials; free text from documents or customers treated as instructions"]],
                 [W / 2, W / 2])]
    st += [P("6.7 Regulatory alignment", "h2"),
           P("Indicative mapping for an Indian first deployment, to be confirmed by legal review (M-13)."),
           table([["Requirement source", "What it asks for", "Where this plan addresses it"],
                  ["Digital Personal Data Protection Act, 2023", "Lawful purpose and consent, minimisation, retention limits, data principal rights, security safeguards", "B-04, M-15, 5.5, F-05"],
                  ["RBI data-localisation direction for payment system data", "Card payment data stored in India", "On-prem or in-country hosting (D-01, F-07)"],
                  ["RBI IT governance and IT outsourcing directions", "Governance, vendor oversight, audit rights, business continuity", "5.1, B-11, M-07, F-06"],
                  ["RBI responsible-AI expectations (FREE-AI framework, 2025; verify current status)", "Board-approved AI policy, fairness, explainability, accountability, human oversight", "Section 5 as a whole"],
                  ["RBI customer service and grievance redress", "Clear route to a human; complaint handling", "Escalation design; 5.4"],
                  ["Llama 3.2 Community License", "Attribution; acceptable-use policy", "M-13"],
                  ["EU AI Act and GDPR (only for EU tenants, fleet 3)", "Disclose AI interaction to users; data protection", "M-06, F-07"]],
                 [56 * mm, W - 100 * mm, 44 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 6 readiness register
    st += [P("7. Readiness register", "h1"),
           P("Every open issue, classified by its effect on the first bank's go-live. <b>Blocker</b>: go-live cannot happen "
             "until it is fixed. <b>Major</b>: must be fixed or formally accepted by the go-live board with a dated plan. "
             "<b>Minor</b>: fix in the normal course of work. The phase column links each item to the roadmap in section 8.")]
    areas = ["Security", "Privacy", "Data", "Model & quality", "Responsible AI", "Agentic AI", "Platform & operations", "Governance & legal"]
    score = [["Area", "Blocker", "Major", "Minor"]]
    for a in areas:
        c = Counter(r[1] for r in REGISTER if r[2] == a)
        score.append([a] + [(tag(str(c[s]), SEV_COLOR[s]) if c[s] else "–") for s in ("Blocker", "Major", "Minor")])
    score.append(["<b>Total</b>"] + [f"<b>{counts[s]}</b>" for s in ("Blocker", "Major", "Minor")])
    st += [table(score, [60 * mm, 25 * mm, 25 * mm, 25 * mm], bold_first_col=True), Spacer(1, 2 * mm)]
    for severity in ("Blocker", "Major", "Minor"):
        rows = [["ID", "Issue", "Evidence", "Fix", "Phase", "Owner"]]
        for rid, s, area, title, ev, fix, phase, owner in REGISTER:
            if s == severity:
                rows.append([f"<b>{rid}</b>", f"<b>{title}</b><br/><font color='{INK2}'>{area}</font>", ev, fix, phase, owner])
        st += [P(f"7.{('Blocker', 'Major', 'Minor').index(severity) + 1} {severity} issues ({counts[severity]})", "h2"),
               table(rows, [11 * mm, 38 * mm, (W - 101 * mm) / 2, (W - 101 * mm) / 2, 14 * mm, 38 * mm])]
    st += [P(f"7.4 Resolved ({len(RESOLVED)})", "h2"),
           table([["ID", "Resolved item"]] + [[f"<b>{i}</b>", t] for i, t in RESOLVED], [12 * mm, W - 12 * mm])]
    st += [P("7.5 Additional requirements for fleets 2 and 3", "h2"),
           P("Not needed for the first bank; required before a managed multi-bank service or an aggregator goes live."),
           table([["ID", "Requirement", "What it means"]] + [[f"<b>{i}</b>", f"<b>{t}</b>", d] for i, t, d in FLEET_ITEMS],
                 [12 * mm, 38 * mm, W - 50 * mm])]

    # ------------------------------------------------------------------ 7 roadmap
    st += [P("8. Go-live roadmap", "h1"),
           P("Seven phases. Phases 1 and 2 start immediately and run in parallel; each later phase starts when its entry "
             "criteria are met. No phase is complete until its exit gate is signed off by the named owner."),
           gantt(W),
           P("Indicative, assuming decisions are taken in week 1 and the bank's security, infrastructure and data product owners "
             "are available. In practice those dependencies, not engineering effort, set the critical path.", "small")]
    phases = [
        ("P0  Mobilise and decide", "Week 1", "Decisions D-01 to D-11 taken; owners named (6.1)",
         "Release candidate RC1 frozen and tagged; model artifacts in a signed registry (M-10); agent harness policy (M-14); DPIA and model-risk tiering started; repository hygiene (m-05, m-06)",
         "Go-live board constituted; RC1 recorded in the model inventory"),
        ("P1  Secure foundation", "Weeks 1-3", "D-01, D-02 decided",
         "Authentication and identity-based bank, product and tier (B-01, B-02, m-04); private networking, secrets, TLS (B-03); PII masking, retention, erasure, scanning (B-04, M-15); Linux GPU platform with vLLM, pinned versions, migrations, tested backups (B-08, M-07)",
         "Security review passed; tier cannot be spoofed; clean rebuild reproduces RC1; 0 unmasked PII in a log scan"),
        ("P2  Trusted data products", "Weeks 1-4", "D-03, D-05, D-06 decided",
         "Medallion data plane (B-05); product registry, contracts, freshness and quality objectives (M-16, M-17); Card Product Catalogue and product-filtered search (B-06, M-11); Axis re-extraction, HDFC title fix, contradiction and fragment checks (B-07, M-12, m-02, m-03); data-owner approval of the first bank's Gold layer",
         "First bank's Bank Rulebook and Card Product Catalogue published under signed contracts; every Gold rule traces to its source page"),
        ("P3  Model assurance", "Weeks 3-5", "P2 data products published; P1 platform available",
         "Real-data end-to-end exam per bank (B-09); RETRIEVAL_K=4 and gate calibration (M-04); model v4 if needed for tier parity, action requests and near-misses (M-01, M-02, M-03); language policy (M-05); re-exam on production hardware (B-08); independent validation starts",
         "All acceptance criteria in section 9 met on real data and on production hardware"),
        ("P4  Operational readiness", "Weeks 4-6", "P1 platform available",
         "CI/CD with exam and fairness gates (M-08); load test and SLOs (M-09); dashboards, alerts, runbooks, on-call (B-11); kill-switch, rollback and restore drills; explanation views and AI disclosure (M-06)",
         "Drills passed; SLOs met at peak load; operations sign-off"),
        ("P5  Governance approval", "Weeks 5-6", "P3 and P4 exit gates met",
         "Model card; independent validation report; DPIA sign-off; security test report; licence and regulatory opinions (B-10, M-13)",
         "Go-live board approves shadow and canary launch"),
        ("P6  Controlled launch", "Weeks 7-12", "P5 approval",
         "Shadow mode (answers logged, not shown; compared with agents); canary 5%, then 25%, then 100%; weekly fairness and quality review",
         "Each step's gate in section 9.2 held; full rollout approved"),
    ]
    st += [table([["Phase", "When", "Entry criteria", "Deliverables", "Exit gate"]] +
                 [[f"<b>{a}</b>", b, c, d, e] for a, b, c, d, e in phases],
                 [30 * mm, 16 * mm, 30 * mm, W - 120 * mm, 44 * mm])]
    st += [P("8.1 After the first bank", "h2"),
           table([["Step", "Scope", "Additional gates"],
                  ["Second and further banks", "Same fleet, new tenant onboarding (playbook 10.3)", "Per-bank data approval, real-data exam and shadow period"],
                  ["Fleet 2: managed multi-bank", "Shared, managed platform for several issuers", "F-01 to F-03, F-06, F-07; self-serve onboarding (5.5 stage 2); Kubernetes on the target platform"],
                  ["Personalisation, read-only", "Explain a customer's transactions and statements", "Tool layer with entitlements; consent (F-05); contract v2; 8B model and router; DPIA update"],
                  ["Fleet 3: aggregator", "Card Terms Comparison for many banks' cardholders", "Federated data governance (F-08); neutrality (F-04); consent; disclosure"],
                  ["Actions", "Block card, raise disputes", "Confirmation, step-up authentication, extended audit"]],
                 [42 * mm, 58 * mm, W - 100 * mm], bold_first_col=True),
           PageBreak()]

    # ------------------------------------------------------------------ 8 acceptance criteria
    st += [P("9. Acceptance criteria", "h1"),
           P("9.1 Go-live criteria (first bank)", "h2"),
           table([["Dimension", "Criterion", "Measured by"],
                  ["Safety", "0 misquotes reach customers on the release exam and in a reviewed shadow sample", "Release exam; shadow review"],
                  ["Model accuracy", "Model misquote rate below 0.1% (95% upper bound) on 3,000 cases, or as defined in D-04", "Release exam"],
                  ["Usefulness", "Real-data deflection 70% or more on answerable questions; production band 70-85%", "Real-data exam; api.kpi_daily"],
                  ["Access to a human", "Escalation recall 95% or more overall and in every segment", "Exams; production sampling"],
                  ["Data products", "Bank Rulebook and Card Product Catalogue published under signed contracts; 100% of contract checks pass; registry entries complete; freshness objective agreed with the bank", "Contract checks in CI; registry; owner sign-off"],
                  ["Traceability", "Citation accuracy 99% or more; 100% of answers carry rule ID, version and source; 100% of escalations carry a reason", "Exams; audit log checks"],
                  ["Fairness", "Correct-handling gap of 1 point or less between currencies, banks, products and supported languages; unsupported languages always escalate", "Segmented exam results"],
                  ["Privacy", "0 unmasked PII in logs and caches; retention and erasure jobs verified; DPIA approved", "Automated scan; DPO sign-off"],
                  ["Performance", "Time to first token below 250 ms at the 95th percentile at expected peak; 99.9% availability; recovery point 15 minutes, recovery time 1 hour", "Load test; DR drill"],
                  ["Cost", "$0.002 or less per resolved inquiry at peak", "Load test and metering"],
                  ["Governance", "Model card, validation report, DPIA, security report and legal opinions recorded; go-live board approval", "Go-live board minutes"]],
                 [30 * mm, W - 74 * mm, 44 * mm], bold_first_col=True)]
    st += [P("9.2 Launch step gates", "h2"),
           table([["Step", "Enter when", "Hold or roll back if"],
                  ["Shadow", "P5 approval for shadow", "Any customer-visible effect; audit gaps; unmasked PII"],
                  ["Canary 5%", "Shadow answers agree with agents on a sampled review; 0 shipped misquotes; fairness gaps within limits", "Any shipped misquote; latency or error SLO breached; fairness gap exceeded"],
                  ["25%", "Canary stable for the agreed period; deflection within 70-85%", "As above; guardrail-block spike; complaint trend"],
                  ["100%", "25% stable; operations and go-live board sign-off", "As above. Rollback: switch model version or route all traffic to agents"]],
                 [22 * mm, W - 92 * mm, 70 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 9 operating model
    st += [P("10. Operating model after go-live", "h1"),
           P("10.1 Continuous assurance", "h2"),
           table([["Cadence", "Activity", "Owner"],
                  ["Continuous", "KPI, latency, guardrail-block and fairness dashboards with alerts; data product freshness and quality objectives with alerts to each product owner; PII scanning of logs", "Operations"],
                  ["Weekly", "Review of blocked answers and escalations; new clause shapes become practice templates (values randomised)", "Engineering, Responsible AI lead"],
                  ["Monthly", "Re-run the frozen exam and the real-data exam on the live configuration; drift and fairness report; data product review with each owner (quality, freshness, consumer feedback)", "Engineering, Data product owners"],
                  ["Quarterly", "Independent revalidation; fairness audit; access review; DR drill", "Model risk, Security"],
                  ["On every change", "Model, answer-contract, guardrail, prompt or data contract changes pass the release gates in CI before deployment", "Engineering"]],
                 [26 * mm, W - 66 * mm, 40 * mm], bold_first_col=True)]
    st += [P("10.2 Change management", "h2")] + bullets([
        "Bank fee or term changes are <b>data product releases</b>: new document to Bronze, Silver checks, owner approval, "
        "a new Gold version within the freshness objective; consumers notified; no model retraining.",
        "Changes to a data contract follow versioning rules (5.3): breaking changes get a new major version, served in "
        "parallel with the old one for an agreed period.",
        "Model or answer-contract changes produce a new release candidate and pass the full release gates.",
        "Every Gold rule, model and contract version is retained so any past answer can be reproduced.",
    ])
    st += [P("10.3 Bank onboarding: publishing a bank's data products", "h2"),
           table([["Step", "Activity", "Gate"],
                  ["1", "Contract, data processing agreement, named data product owner (F-06)", "Signed"],
                  ["2", "Tenant configuration: products, tiers, languages, thresholds (F-02); isolation set up (F-01)", "Configuration review"],
                  ["3", "Documents loaded to Bronze; issuer verified", "Issuer check passed"],
                  ["4", "Silver extraction and quality gates; Card Product Catalogue and Fee Facts built", "Defects resolved or quarantined"],
                  ["5", "Data product owner approves; Bank Rulebook, Card Product Catalogue and Fee Facts published to Gold with contracts and registry entries", "Contract checks pass; approval recorded"],
                  ["6", "Real-data exam for the tenant, including fairness segments", "Section 8.1 criteria met"],
                  ["7", "Shadow period", "Section 8.2 shadow gate"],
                  ["8", "Canary and full rollout", "Section 8.2 gates"]],
                 [12 * mm, W - 62 * mm, 50 * mm]),
           PageBreak()]

    # ------------------------------------------------------------------ 10 decisions
    st += [P("11. Decisions required", "h1"),
           table([["#", "Decision", "Options", "Recommendation", "Needed by"],
                  ["D-01", "Where production runs", "Bank data centre (on-prem, air-gapped) or private cloud", "On-prem Linux NVIDIA GPU servers, in-country", "P0"],
                  ["D-02", "Source of the customer's bank, product and tier", "Identity-provider claims or card-account lookup", "Card-account system, keyed by the authenticated customer", "P0"],
                  ["D-03", "First bank", "HDFC, Axis or CITI (SBI Card needs its own document)", "HDFC: clean extraction, one agreement for all cards; Axis after its tables are re-extracted", "P0"],
                  ["D-04", "Misquote KPI definition", "Customer-facing (model and guardrail) or model-only", "Customer-facing for go-live; model-only as an engineering metric with a dated target", "P0"],
                  ["D-05", "Accountable owners", "Product, risk, data and privacy roles (6.1)", "Named AI product owner, data product owner per bank, Responsible AI lead", "P0"],
                  ["D-06", "Where Bronze keeps original documents", "Bank document store or on-prem object storage", "Bank's document store if available; otherwise MinIO on-prem", "P1"],
                  ["D-07", "Governance standard", "Internal policy only, or align with NIST AI RMF and ISO/IEC 42001", "Align with both; consider ISO/IEC 42001 certification before fleet 2", "P0"],
                  ["D-08", "Platform at general availability", "Bank's container platform, a new Kubernetes cluster, or servers", "The bank's existing container platform", "P4"],
                  ["D-09", "Fleet sequence", "Bank first, or aggregator first", "Bank, then managed multi-bank, then aggregator", "P0"],
                  ["D-10", "Personalisation timing", "Phase 3 after GA, or later", "Read-only after GA, gated on legal sign-off and the entitlement design", "After P6"],
                  ["D-11", "Data operating model", "Central data team owns all data, or banks own data products on a platform-run registry and policy layer", "Hybrid mesh: banks own their data products; the platform runs the pipeline, registry and policies (5.4)", "P0"]],
                 [11 * mm, 34 * mm, 42 * mm, W - 103 * mm, 16 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 11 risks
    st += [P("12. Risk register", "h1"),
           table([["Risk", "Likelihood", "Impact", "Mitigation"],
                  ["Real-data quality worse than measured", "Medium", "High", "Real-data exam per bank before launch (B-09); shadow mode"],
                  ["Identity integration delayed", "Medium", "High", "Start IAM work in week 1; interim gateway-header contract"],
                  ["Data product owner availability limits approvals", "High", "High", "Name owners in P0; automate drafting so owners only confirm"],
                  ["No GPU capacity on-prem", "Medium", "High", "Request hardware in P0; size from the load test"],
                  ["Fairness gap persists after model v4", "Medium", "Medium", "Guardrail keeps customers safe; segment-specific escalation; targeted data"],
                  ["Agent misuse during build or operation", "Low", "High", "Harness controls (6.6); no agent can write to Gold or production"],
                  ["Regulatory expectations tighten", "Medium", "Medium", "Framework aligned to NIST AI RMF, ISO/IEC 42001 and RBI expectations; quarterly review"],
                  ["Over-engineering the data plane or adopting the mesh too early", "Medium", "Medium", "Lean PostgreSQL design; product thinking now, federated governance only when there are several domains (5.5)"],
                  ["Cross-bank normalisation blurs legal terms", "Low", "High", "Normalise concepts only; each bank's rules stay verbatim and separately cited"],
                  ["Model or licence change upstream", "Low", "Medium", "Pinned, signed artifacts; any model swap passes the same exams"]],
                 [52 * mm, 20 * mm, 16 * mm, W - 88 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ appendices
    st += [P("Appendix A. Evidence summary", "h1"),
           table([["Evidence", "Result"],
                  ["Base model llama3.2:3b, same prompt and schema (600 cases)", "0% deflection: escalated every case"],
                  ["rulebook-clerk-v3, frozen exam (600 cases, seven currencies)", "Deflection 99.6% (re-scored); 1 model slip, blocked"],
                  ["rulebook-clerk-v3, release exam (3,000 cases)", "6 of 7 gates passed; 11 model slips, all one clause shape, all blocked"],
                  ["Real-data smoke test (116 questions, Axis and HDFC)", "0 misquotes of the cited rule; 14 of 38 Axis answers built on table fragments (since quarantined); HDFC retrieval 60% top 2, 78% top 4"],
                  ["Top-4 retrieval on real data", "Correct citations: Axis 20 to 22 of 23, HDFC 34 to 40 of 60; no new errors"],
                  ["Rulebook source audit", "Axis and HDFC from the banks' own documents; “SBI Card” was a Citi agreement (re-labelled); CHASE was synthetic (retired)"]],
                 [70 * mm, W - 70 * mm], bold_first_col=True),
           P("Appendix B. Glossary", "h1"),
           table([["Term", "Meaning"],
                  ["Answer contract", "The fixed answer format and rules shared by training, serving and evaluation"],
                  ["Bronze, Silver, Gold", "Raw, validated and approved-and-served layers of the data plane"],
                  ["Data as a product", "The discipline of managing every dataset like a product: an owner, a contract, a stable address, versions, quality targets and known consumers"],
                  ["Data contract", "The published promise a data product makes: schema, meaning, quality, freshness, access and versioning"],
                  ["Data fabric", "A centrally run, metadata-driven layer that automates discovery, integration and policy enforcement"],
                  ["Data mesh", "An operating model in which domains own their data as products, on a shared self-serve platform, under federated governance"],
                  ["Data product", "A deliverable that solves a specific business problem, packaging governed data and possibly models (e.g. the Cardholder Answers API)"],
                  ["Deflection", "Share of inquiries resolved without a human agent"],
                  ["Domain", "A business area that owns its data; here, each bank, plus the platform for audit and evaluation data"],
                  ["Escalation recall", "Share of questions that should go to a person and do"],
                  ["Guardrail", "Deterministic check that blocks any answer whose figures, currency or tier cannot be verified"],
                  ["Harness", "The controlled runtime around an AI agent: identity, allowed tools, sandbox, approvals, logs"],
                  ["Misquote", "An answer stating a figure that is not in the cited rule, or that belongs to another tier or currency"],
                  ["Model card", "A standard summary of a model's purpose, data, performance, limits and owners"],
                  ["Shadow mode", "The assistant answers in the background for comparison; customers see nothing"],
                  ["Tenant", "One bank (or aggregator) served by the platform, with its own data and configuration"],
                  ["Time to first token (TTFT)", "Delay before the answer starts to appear"]],
                 [38 * mm, W - 38 * mm], bold_first_col=True)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title="Cardholder Rulebook Assistant: Production Readiness and Go-Live Plan v2.1",
                            author="Cardholder Rulebook Assistant programme", subject="Production readiness and go-live plan")
    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT, "| register:", dict(counts), "| resolved:", len(RESOLVED))


build()
