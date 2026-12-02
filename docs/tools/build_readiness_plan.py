"""Build docs/Production-Readiness-Plan.pdf, version 3.0: the production readiness and go-live plan for the
credit card help desk, restructured around its purpose, Fleet 1 (banks) and the bank key facts intake.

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
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]  # repo root
OUT = ROOT / "docs" / "Production-Readiness-Plan.pdf"
VERSION = "3.0"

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
        canvas.drawString(18 * mm, A4[1] - 12 * mm, f"CREDIT CARD HELP DESK · PRODUCTION READINESS AND GO-LIVE PLAN · v{VERSION}")
        canvas.setStrokeColor(colors.HexColor("#c7d0db"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(18 * mm, 10 * mm, "Issued for review · confidential")
    canvas.restoreState()


# ---------------------------------------------------------------------------------------------------------------
# Readiness register: the single source of truth for every count in the document.
# Phases: P0 Mobilise · P1 Secure foundation · P2 Trusted data and bank intake · P3 Model assurance
#         P4 Operational readiness · P5 Governance approval · P6 Controlled launch
# ---------------------------------------------------------------------------------------------------------------
REGISTER = [
    # ---- blockers
    ("B-01", "Blocker", "Security", "No authentication on the chat API",
     "orchestrator/app.py: POST /api/v1/chat accepts any caller", "Authenticate through the bank's API gateway (mTLS or OAuth 2.0); rate limits", "P1", "Engineering, Security"),
    ("B-02", "Blocker", "Security", "The customer's bank and card come from the request body",
     "ChatRequest.customer_tier and vendor_id, defaulting to standard_credit / CHASE", "Resolve bank and card product from the authenticated identity or the card-account system, never from the client", "P1", "Engineering, IAM"),
    ("B-03", "Blocker", "Security", "Database (5432) and model server (11434) published on the host network",
     "docker-compose.yml; the model server has no authentication", "Private network only; service-to-service authentication; secrets manager; TLS everywhere", "P1", "Engineering, Infrastructure"),
    ("B-04", "Blocker", "Privacy", "Customer questions stored unmasked, with no retention policy or privacy impact assessment",
     "api.chat_audit_log.user_query and api.query_embedding_cache.raw_query hold raw text; customers type card numbers and names", "Mask PII before any write; retention and deletion jobs; DPIA under the DPDP Act", "P1, P5", "Engineering, DPO"),
    ("B-05", "Blocker", "Data", "No governed data plane: extracted rules go straight to the live rulebook",
     "PDF → model extraction → core.bank_rulebook; no raw copy, quality gates or approval", "Medallion data plane in PostgreSQL: Bronze (originals), Silver (validated), approval, Gold (served), published as the Bank Rulebook data product under its contract (6.3)", "P2", "Engineering, Data product owner"),
    ("B-06", "Blocker", "Data", "Card products are not separated within a bank",
     "One tier label per bank; Axis clauses name 5+ products; search returns every product's rules", "Card Product Catalogue (ontology slice 1) from the bank's product master; rules tagged with their products; search filtered by the customer's product", "P2", "Engineering, Data product owner"),
    ("B-07", "Blocker", "Data", "Known content defects in the live rulebooks",
     "Axis fee tables flattened into context-free numbers (26 rules quarantined); 17 HDFC rules carry titles that do not match their text", "Table-aware re-extraction for Axis; regenerate and verify HDFC titles; approval by the data product owner", "P2", "Engineering, Data product owner"),
    ("B-08", "Blocker", "Data", "No intake from the bank's key facts process, so fee changes can go stale",
     "Ingestion is an operator command: bank and tier typed by hand; each run replaces a whole tier; the URL downloader fetches any address", "Intake service (section 5): inbound contract card-product-terms/v1; PDF document set or contract data; issuance and document-publication triggers; event, webhook or batch drop; reconciliation by supersedes; fetches only from the bank's document store", "P2", "Engineering, Bank integration team"),
    ("B-09", "Blocker", "Platform & operations", "No production serving platform",
     "GPU inference only through the native macOS app; Docker on a Mac is CPU-only; Ollama is a single-user server", "Linux NVIDIA GPU servers; vLLM (or equivalent) with batching; model re-quantised and re-examined on that hardware", "P1, P3", "Engineering, Infrastructure"),
    ("B-10", "Blocker", "Model & quality", "No end-to-end exam on real bank data has been passed",
     "Smoke test: right rule in the top 2 for 60% of HDFC questions (78% in the top 4); 57 of its 100 questions were about fees, interest or billing and none about grievances, closure, add-on cards, EMI or procedures", "Coverage-based real-data exam per bank: every topic family (2.1) from every document type, answered where the documents cover it and escalated where they do not; RETRIEVAL_K=4; gate calibration", "P3", "Engineering, Data product owner"),
    ("B-11", "Blocker", "Governance & legal", "No model risk approval",
     "No model card, independent validation, model inventory entry or go-live board decision", "Model risk tiering, independent validation, model card, approval by the go-live board", "P5", "Model risk, AI product owner"),
    ("B-12", "Blocker", "Platform & operations", "No monitoring, incident response or tested rollback",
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
     "TIER_NAMES lists three synthetic tiers; real banks name products, so cross-product leaks are not caught", "Guardrail reads product names from the Card Product Catalogue and figures from Fee Facts", "P2", "Engineering"),
    ("M-12", "Major", "Data", "A live HDFC clause contradicts itself",
     "“minimum of Rs. 550/- (Rupees Five Hundred only)”", "Data product owner checks the source document; the intake's text-versus-figure check rejects such clauses (5.3)", "P2", "HDFC data product owner"),
    ("M-13", "Major", "Governance & legal", "Licence and regulatory reviews outstanding",
     "Llama 3.2 Community License; DPDP Act; RBI credit card, outsourcing, data-localisation and AI expectations not yet reviewed", "Legal review and recorded opinions before the go-live board", "P5", "Legal, Compliance"),
    ("M-14", "Major", "Agentic AI", "No harness policy for AI agents used in building and running the system",
     "AI agents already write code, extract rules and generate exams without a written policy", "Agent harness policy (7.6): identity, tool allowlists, sandboxing, approvals, trace logs", "P0", "Responsible AI lead, Engineering"),
    ("M-15", "Major", "Privacy", "No PII scanning or deletion process",
     "No automated detection of personal data in logs; no process for erasure requests", "PII scanner on logs and caches; erasure workflow; access logging", "P1", "Engineering, DPO"),
    ("M-16", "Major", "Data", "Data is managed as tables, not as products",
     "The assistant, exams and reports read core.bank_rulebook directly, with no contract, registry entry, owner record or version", "Product registry in PostgreSQL; a published contract per data product (6.3); contract checks in CI; consumers read only contract views", "P2", "Engineering, AI product owner"),
    ("M-17", "Major", "Data", "No freshness or quality objectives",
     "Nothing records when the bank changed its key facts versus when Gold was updated", "Freshness objective agreed with the bank (proposed: live within 5 business days of the key facts change, before it takes effect where possible); quality objectives; breach alerts", "P2, P4", "Engineering, Data product owner"),
    ("M-18", "Major", "Data", "Extraction misses definitions and procedures and records no document type",
     "The extraction prompt skips definitions; it targets policy rules, fees and obligations, so usage-guide procedures are likely dropped; it uses US terms (APR, dollar) and its “billing cycle condition” example is the likely cause of the 17 mistitled HDFC rules; usage guides may fail the relevance check", "Extraction schema with document type and topic family; definitions and procedures (as ordered steps) extracted; market-neutral prompt without title examples; relevance check that accepts usage guides", "P2", "Engineering"),
    ("M-19", "Major", "Data", "Documents of a set are processed independently",
     "The same fee in the KFS and the MITC becomes two rules; references such as “as per the Schedule of Charges” lose their figures; disagreements between documents go unnoticed", "Set-level step in PDF mode (5.3): merge duplicates citing both sources; report disagreements to the bank; link references; collect definitions into a glossary; retire per document", "P2", "Engineering"),
    ("M-20", "Major", "Model & quality", "Training data and tests are weighted towards fees",
     "20 of 34 training templates cover fees, interest, rewards and currency conversion; none covers procedures, definitions, grievance redressal, add-on cards, EMI or closure; no KFS or usage guide has been ingested or tested", "Measure first with the coverage exam (B-10); add templates for the families it shows weak in model v4; ingest a KFS and a usage guide for the first bank", "P3", "Engineering, Responsible AI lead"),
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
     "The training-report generator was lost; release-exam reports sit in ignored folders", "Recreate the training-report generator; archive exam evidence with each release", "P0", "Engineering"),
    ("m-06", "Minor", "Platform & operations", "Repository hygiene",
     ".gitignore lists about 5,700 individual virtual-environment files (440 KB)", "Replace with directory patterns", "P0", "Engineering"),
]

RESOLVED = [
    ("R-01", "Answer contract: fixed JSON schema; the model can only cite rules that were retrieved, for the authenticated card"),
    ("R-02", "Guardrail: every figure, currency (INR, Rs., lakh grouping, European formats) and tier attribution checked before an answer is shown"),
    ("R-03", "Fine-tuned model v3: 6 of 7 KPI gates on 3,000 held-out cases; 0 misquotes reached a customer"),
    ("R-04", "KPI harness and frozen exam; per-kind and per-currency reporting"),
    ("R-05", "“SBI Card” rules found to be a Citi (US) agreement; re-labelled CITI"),
    ("R-06", "CHASE synthetic demo rules retired"),
    ("R-07", "29 fragment, worked-example and metadata rules quarantined (reversible, reasons recorded)"),
    ("R-08", "RETRIEVAL_K setting added (4 measured better on real data; default 2 until re-examined)"),
    ("R-09", "Audit trail extended: cited rule, guardrail violations, model, contract version, time to first token; daily KPI view"),
]

# Required before the hosted multi-bank deployment (2.2); not needed for the first bank-hosted go-live.
MULTIBANK_ITEMS = [
    ("H-01", "Tenant isolation", "Row-level security per bank; per-bank encryption keys; bank-scoped caches, logs, model context and backups"),
    ("H-02", "Tenant configuration", "Products, integration mode (PDF or contract data), event transport, thresholds, languages, branding and escalation channels per bank"),
    ("H-03", "Bank onboarding gate", "Per-bank initial load, approval, real-data exam and shadow period before go-live (playbook 11.3)"),
    ("H-04", "Contractual accountability", "Bank owns the accuracy of its key facts; the platform owns faithful processing; data processing agreements and SLAs per bank"),
    ("H-05", "Data residency", "Bank data held in its jurisdiction (India for Indian card data); separate deployments where required"),
    ("H-06", "Federated data governance", "A council of participating banks agrees the shared fee vocabulary and the inbound contract versions (6.4)"),
]

PHASES = [  # id, name, start week, duration, colour
    ("P0", "Mobilise and decide", 0, 1, "#102a43"),
    ("P1", "Secure foundation", 0, 3, "#ec4647"),
    ("P2", "Trusted data and bank intake", 0, 4, "#ec4647"),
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


def _wrap(text, limit):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > limit:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + [cur]


def architecture(width):
    bands = [  # label, contents, fill, stroke
        ("Channels", "Bank mobile app and web · agent desktop", "#eef2f7", "#c7d0db"),
        ("Edge and identity", "Bank API gateway · authentication · bank and card product resolved from the card-account system · rate limits · AI disclosure", "#eef2f7", "#c7d0db"),
        ("Help desk pipeline", "Gatekeeper → retrieve the customer's card rules → generate (fixed answer schema) → verify every figure → audit · enhancements: fee calculator, personalisation", "#e6f2ff", "#257de0"),
        ("Model serving", "vLLM on Linux GPUs · fine-tuned 3B help desk model · signed artifacts from the model registry", "#e6f2ff", "#257de0"),
        ("Data products", "PostgreSQL: Bank Rulebook, Card Product Catalogue, Fee Facts (Bronze → Silver → approval → Gold) · registry and contracts · Answer Audit and KPI", "#e8f7f1", "#00b894"),
        ("Bank intake", "Inbound contract card-product-terms/v1 · PDF document set or contract data, as the bank decides · event, webhook or batch drop · validation report", "#fff4e0", "#a15c00"),
        ("Bank sources", "Card issuance: key facts generation (KFS, MITC) · document publication (cardmember agreement, usage guide) · product master", "#eef2f7", "#c7d0db"),
    ]
    bh, gap = 14.5 * mm, 3.2 * mm
    H = len(bands) * (bh + gap)
    d = Drawing(width, H)
    side = 30 * mm
    mid_w = width - 2 * side - 6 * mm
    x0 = side + 3 * mm
    for i, (label, body, fill, stroke) in enumerate(bands):
        y = H - (i + 1) * (bh + gap) + gap
        d.add(Rect(x0, y, mid_w, bh, rx=3, ry=3, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke), strokeWidth=0.9))
        d.add(String(x0 + 4, y + bh - 9, label, fontName="Arial-Bold", fontSize=8.2, fillColor=NAVY))
        for j, ln in enumerate(_wrap(body, 92)[:2]):
            d.add(String(x0 + 4, y + bh - 18 - j * 8.6, ln, fontName="Arial", fontSize=6.9, fillColor=colors.HexColor(INK)))
        if i < len(bands) - 1:
            ax = x0 + mid_w / 2
            d.add(Line(ax, y, ax, y - gap + 0.8, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
    for k, (label, items, col) in enumerate([
        ("Governance plane", ["Model inventory", "Model registry", "Data product registry", "Data contracts", "Exams and gates", "Fairness monitors", "Model cards", "Approvals"], "#6a4ce2"),
        ("Security and privacy", ["Identity and keys", "Secrets manager", "PII masking", "Bank isolation", "Retention jobs", "Access logs", "Audit trail"], "#ec4647"),
    ]):
        x = 0 if k == 0 else width - side
        d.add(Rect(x, 0, side, H, rx=3, ry=3, fillColor=colors.white, strokeColor=colors.HexColor(col), strokeWidth=1.1))
        d.add(String(x + side / 2, H - 9, label, fontName="Arial-Bold", fontSize=7.6, fillColor=colors.HexColor(col), textAnchor="middle"))
        for j, it in enumerate(items):
            d.add(String(x + side / 2, H - 24 - j * 13.2 * mm, it, fontName="Arial", fontSize=6.9,
                         fillColor=colors.HexColor(INK), textAnchor="middle"))
    return d


def issuance_flow(width):
    """The bank's card issuance process with the help desk intake attached to key facts generation."""
    steps = ["Application", "Underwriting", "Approval", "Key facts\ngenerated", "Customer\naccepts", "Card issued"]
    H = 44 * mm
    d = Drawing(width, H)
    n, gap = len(steps), 4 * mm
    bw = (width - (n - 1) * gap) / n
    top_y = H - 15 * mm
    d.add(String(0, H - 4 * mm, "Bank's credit card issuance process", fontName="Arial-Bold", fontSize=7.8, fillColor=colors.HexColor(INK2)))
    for i, s in enumerate(steps):
        x = i * (bw + gap)
        hot = i == 3
        d.add(Rect(x, top_y, bw, 10 * mm, rx=2.5, ry=2.5, fillColor=colors.HexColor("#fff4e0" if hot else "#eef2f7"),
                   strokeColor=colors.HexColor("#a15c00" if hot else "#c7d0db"), strokeWidth=1.1 if hot else 0.8))
        lines = s.split("\n")
        for j, ln in enumerate(lines):
            d.add(String(x + bw / 2, top_y + 10 * mm / 2 + (len(lines) - 1) * 4.2 - j * 8.4 - 2.6, ln, fontName="Arial-Bold" if hot else "Arial",
                         fontSize=7.4, fillColor=colors.HexColor(INK), textAnchor="middle"))
        if i < n - 1:
            ax = x + bw
            d.add(Line(ax + 0.6, top_y + 5 * mm, ax + gap - 1.2, top_y + 5 * mm, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
            d.add(Polygon([ax + gap - 1.2, top_y + 5 * mm, ax + gap - 3.4, top_y + 5 * mm + 1.6, ax + gap - 3.4, top_y + 5 * mm - 1.6],
                          fillColor=colors.HexColor("#8a97a8"), strokeColor=None))
    hx = 3 * (bw + gap) + bw / 2
    d.add(Line(hx, top_y - 0.6, hx, 13.4 * mm, strokeColor=colors.HexColor("#a15c00"), strokeWidth=1.1))
    d.add(Polygon([hx, 12.4 * mm, hx - 1.8, 15 * mm, hx + 1.8, 15 * mm], fillColor=colors.HexColor("#a15c00"), strokeColor=None))
    d.add(String(hx + 3, top_y - 7 * mm, "event: product key facts published (asynchronous; never blocks issuance)",
                 fontName="Arial-Italic", fontSize=7, fillColor=colors.HexColor("#a15c00")))
    bx, bwid = 0, width
    d.add(Rect(bx, 0, bwid, 12 * mm, rx=3, ry=3, fillColor=colors.HexColor("#e6f2ff"), strokeColor=ACCENT, strokeWidth=0.9))
    d.add(String(bx + 5, 7.4 * mm, "Credit card help desk: intake → validate → bank approves → Gold → cardholders get plain-language answers",
                 fontName="Arial-Bold", fontSize=7.6, fillColor=NAVY))
    d.add(String(bx + 5, 3 * mm, "PDFs or contract data, as the bank decides · also fed by document publication (cardmember agreement, usage guide)",
                 fontName="Arial", fontSize=7, fillColor=colors.HexColor(INK)))
    return d


def build():
    W = A4[0] - 36 * mm
    counts = Counter(r[1] for r in REGISTER)
    st = []

    # ------------------------------------------------------------------ cover
    st += [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"),
           P("Production readiness and go-live plan", "subtitle"), Spacer(1, 5 * mm),
           P("What it takes to launch, with a first bank, an AI help desk that explains each cardholder's card terms in plain "
             "language, accurately and with a citation, from the bank's Key Fact Statement, MITC, cardmember agreement and usage "
             "guide: the readiness verdict, how the help desk receives those documents or their data, the data products it is built on, every open issue by severity, a chronological plan with exit gates, "
             "and the responsible-AI governance that runs through design, development and production."), Spacer(1, 7 * mm),
           table([["Document control", ""],
                  ["Version", f"{VERSION}: restructured around the product's purpose and full scope (four document types, twelve "
                              "topic families), Fleet 1 (banks), and intake from the bank's processes. Supersedes v2.1 (docs/archive)"],
                  ["Status", "Issued for review. Becomes Approved when decisions D-01 to D-05 are taken, owners are named and the "
                             "go-live board signs off. Effort and timing are indicative"],
                  ["Date", date.today().strftime("%d %B %Y")],
                  ["Owner", "AI product owner (to be named, decision D-05)"],
                  ["Model candidate", "rulebook-clerk-v3: Llama 3.2 3B with a LoRA adapter; answer contract rulebook-answer-v1"],
                  ["Code baseline", "Branch feature/model-training-kpis; code as of commit 50fef2e (later commits change documents only)"],
                  ["Evidence base", "3,000-case release exam (28 Nov 2026); real-data smoke test on Axis and HDFC (28-29 Nov 2026); code and database review"],
                  ["Companion", "docs/Model-Training-Report.pdf (training and evaluation detail)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True),
           Spacer(1, 6 * mm),
           P("<b>Contents.</b> 1 Executive summary · 2 The product · 3 Current state · 4 Target architecture · "
             "5 Bank integration: document and data intake · 6 Data products · 7 Responsible AI and governance · 8 Readiness register · "
             "9 Go-live roadmap · 10 Acceptance criteria · 11 Operating model · 12 Decisions · 13 Risks and assumptions · Appendices", "small"),
           PageBreak()]

    # ------------------------------------------------------------------ 1 executive summary
    st += [P("1. Executive summary", "h1"),
           P(f"<b>Verdict: not ready for go-live.</b> {counts['Blocker']} blocking issues, {counts['Major']} major and "
             f"{counts['Minor']} minor issues are open; {len(RESOLVED)} have been resolved. None of the blockers is in the "
             f"answer model itself. They are in security and identity, privacy, the data and its intake from the bank, the "
             f"production platform, operations and governance approval. With the decisions in section 12 taken in the first "
             f"week, the first bank can reach full rollout in about <b>12 weeks</b>: six weeks of readiness work, then six "
             f"weeks of shadow and canary launch.", "verdict")]
    st += [P("The product", "h2"),
           P("A <b>credit card help desk</b> that answers what a cardholder can learn from their card's Key Fact Statement, MITC, "
             "cardmember agreement and usage guide: fees and interest, billing and payments, limits, rewards and benefits, using "
             "the card and its services, lost cards and fraud, disputes, closure, grievance redressal, privacy, and what terms "
             "mean, in plain language. Every answer comes from the bank's approved documents for that customer's card, every "
             "figure is checked before it is shown, and anything the help desk cannot answer safely goes to a person. It is sold to <b>banks</b> (Fleet 1) as a vertical AI product delivered as "
             "a service. Aggregators are a later fleet; personalisation is a later enhancement.")]
    st += [P("What is proven", "h2")] + bullets([
        "<b>The answer model is ready as a release candidate.</b> On 3,000 held-out cases it resolved 99.5% of answerable "
        "questions, cited the right rule 99.96% of the time, escalated 98.4% of the questions it should, started answering "
        "in 111 ms at the 95th percentile, and cost about $0.00016 per resolved answer. No misquote reached a customer: "
        "the guardrail blocked all 11 slips the model made.",
        "<b>The safety design works on real bank data.</b> In a smoke test on Axis and HDFC rules, the model never "
        "misquoted the rule it cited.",
    ])
    st += [P("What blocks go-live", "h2")] + bullets([
        "<b>Security and identity:</b> no authentication; the customer's bank and card are taken from the request; the "
        "database and model server are reachable on the network (B-01 to B-03).",
        "<b>Privacy:</b> customer questions are stored unmasked, with no retention policy or impact assessment (B-04).",
        "<b>Data and intake:</b> rules reach production without quality gates or approval; card products are mixed; known "
        "content defects; and ingestion is a manual command, so a fee change at the bank would not reach the help desk "
        "(B-05 to B-08). This is the largest real-world risk: a stale fee is a misquote. Extraction and testing also need to "
        "cover the full scope, not mainly fees (M-18 to M-20).",
        "<b>Platform, quality and operations:</b> no production GPU serving, no passed real-data exam, no monitoring or "
        "rollback drill (B-09, B-10, B-12).",
        "<b>Governance:</b> no model risk approval (B-11).",
    ])
    st += [P("How the bank's information reaches the help desk", "h2"),
           P("The help desk is a downstream consumer of the bank's own processes: <b>key facts generation</b> in card issuance "
             "(KFS and MITC) and <b>document publication</b> (cardmember agreement and usage guide). When any of them is "
             "published or changed, the bank sends it either as PDFs or as structured contract data, as the bank decides and "
             "its contract with us records; the help desk validates them, the bank approves, and they go "
             "live (section 5). The model is never retrained for a bank or a fee change.")]
    st += [P("Decisions needed this week", "h2"),
           P("Where production runs; where the customer's bank and card come from; the first bank (recommended: HDFC); named "
             "owners; how the misquote KPI is defined; the governance standard; the data operating model; the first bank's "
             "integration mode, approval mode and event transport. Details and recommendations are in section 12.")]
    st += [PageBreak()]

    # ------------------------------------------------------------------ 2 the product
    st += [P("2. The product", "h1"),
           P("2.1 Purpose and scope", "h2"),
           P("<b>Purpose:</b> help cardholders understand their card's terms, charges, benefits and how to use it, quickly and "
             "correctly, without calling an agent; and hand them to a person whenever an answer cannot be given safely."),
           P("<b>Source documents.</b> The <b>Key Fact Statement (KFS)</b> and <b>Most Important Terms and Conditions (MITC)</b> "
             "from the bank's issuance process; the <b>cardmember agreement</b> (terms and conditions) and the <b>membership or "
             "usage guide</b> published by the bank. Each rule records which document it came from."),
           table([["Topic family", "What customers ask", "Main source"],
                  ["Fees and charges", "Joining and annual fee and waivers; late payment; over-limit; cash withdrawal; card replacement; reward redemption; taxes on fees", "KFS, MITC"],
                  ["Interest", "Finance charges, how interest is calculated, the interest-free period", "KFS, MITC"],
                  ["Billing and payments", "Statement and due dates, minimum amount due, payment methods, how payments are allocated", "MITC, agreement"],
                  ["Limits", "Credit and cash limits, how they are set and changed, over-limit consent", "MITC"],
                  ["Currency conversion", "Foreign currency markup, dynamic currency conversion, international use", "KFS, MITC, usage guide"],
                  ["Rewards and benefits", "Earning and redeeming points, expiry, milestones, lounges, membership tiers", "Usage guide"],
                  ["Card usage and services", "Activation, PIN, contactless and online use, EMI conversion, add-on cards, balance transfer", "Usage guide"],
                  ["Lost cards, fraud and liability", "How to report, timelines, the customer's liability", "MITC, agreement"],
                  ["Disputes", "How to dispute a transaction, time limits, what happens next", "Agreement"],
                  ["Closure, renewal and default", "Closing or renewing the card, default, recovery, credit bureau reporting", "MITC, agreement"],
                  ["Grievance redressal", "How to complain, escalation levels, nodal officer, RBI Ombudsman", "MITC"],
                  ["Privacy and definitions", "How data is shared; what a term means (e.g. minimum amount due)", "Agreement, all documents"]],
                 [36 * mm, W - 76 * mm, 40 * mm], bold_first_col=True),
           Spacer(1, 2 * mm),
           table([["", "In scope at go-live", "Not in scope at go-live"],
                  ["Questions", "Any of the topic families above, for the customer's own card", "The customer's own transactions, statements, limit or rate (personalisation)"],
                  ["Actions", "Explain how to do something (the steps from the usage guide); hand over to a person, with the reason", "Doing it: blocking a card, raising a dispute, changing a limit"],
                  ["Answers", "Plain language, exact figures and steps, the source document and clause; escalation when unsure", "Calculated amounts (e.g. the fee on a $100 purchase): the fee calculator is the first enhancement (2.4)"]],
                 [24 * mm, (W - 24 * mm) / 2, (W - 24 * mm) / 2], bold_first_col=True)]
    st += [P("2.2 Customers and delivery", "h2"),
           table([["", "Fleet 1: banks (this plan)", "Fleet 2: aggregators (deprioritised)"],
                  ["Customer", "A card issuer, for its own cardholders", "A finance app serving cardholders of many banks"],
                  ["Content", "The bank's own card documents (KFS, MITC, cardmember agreement, usage guide) or the same as contract data", "Many banks' public card documents"],
                  ["Delivery", "<b>Bank-hosted:</b> in the bank's data centre, licensed with managed support (first bank). "
                               "<b>Hosted multi-bank:</b> run by us in-country for several banks, as SaaS (after the first bank; H-01 to H-06)", "Hosted"],
                  ["Status", "Go-live target", "Revisit after the hosted multi-bank service is stable; needs neutrality, consent and content-stewardship rules not covered here"]],
                 [24 * mm, (W - 24 * mm) * 0.6, (W - 24 * mm) * 0.4], bold_first_col=True)]
    st += [P("2.3 Positioning and commercial model", "h2"),
           P("<b>A vertical AI product for card servicing, delivered as a service and API-first.</b> Banks buy a finished "
             "capability (accurate, cited answers about card terms) rather than a platform to build on, so the offering is "
             "not PaaS; the hosted variant is SaaS and the bank-hosted variant is licensed software with managed support. "
             "The multi-bank platform underneath could later support other bank products, which is a possible platform "
             "play, not the starting proposition."),
           P("<b>Pricing per resolved inquiry</b> (outcome-based) matches what the product measures: compute costs about "
             "$0.00016 per resolved inquiry against the playbook's $0.002 target and roughly $6 for an agent-handled "
             "contact. At the targeted 70-85% deflection, the bank's saving is driven by contact volume.", "small")]
    st += [P("2.4 Growth path", "h2"),
           table([["Direction", "Step", "What it adds", "Prerequisites"],
                  ["Horizontal: more customers", "Further banks, bank-hosted", "Same product, new bank", "Onboarding playbook (11.3)"],
                  ["", "Hosted multi-bank service", "Several banks on one in-country platform", "H-01 to H-06; Kubernetes"],
                  ["", "More markets and languages", "Currencies are supported; languages need work (M-05)", "Multilingual evaluation"],
                  ["Vertical: deeper capability", "1. Fee calculator", "Exact amounts (fee on a purchase abroad, interest on a balance) computed by deterministic code; the model only explains the result", "Fee Facts product; calculator exams"],
                  ["", "2. Personalisation (read-only)", "Explains the customer's own transactions, statements, limit and rate", "Customer Context product; consent; DPIA update; 8B model and router"],
                  ["", "3. Actions", "Block a card, raise a dispute", "Confirmation, step-up authentication, extended audit"],
                  ["New fleet", "Aggregators", "Cross-bank answers for many banks' cardholders", "Neutrality, consent, content stewardship (2.2)"]],
                 [30 * mm, 36 * mm, W - 108 * mm, 42 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 3 current state
    st += [P("3. Current state", "h1"),
           P("The playbook's five-step answer design is implemented; the data around it is not yet production-grade.")]
    st += [table([["Component", "State", "Evidence"],
                  ["1 Gatekeeper", tag("Built", GREEN), "Rejects questions whose best rule match is below 0.70 similarity; not yet calibrated per bank (M-04)"],
                  ["2 Knowledge (retrieval)", tag("Built, needs work", AMBER), "PostgreSQL 18 + pgvector; right rule in the top 2 for 60% of real HDFC questions, 78% in the top 4"],
                  ["3 Translation (model)", tag("Release candidate", GREEN), "rulebook-clerk-v3; 3,000-case exam: 6 of 7 gates passed; trained only on synthetic data with randomised values"],
                  ["4 Verification (guardrail)", tag("Built", GREEN), "Figures, currencies and tier attribution checked; 110 automated tests"],
                  ["5 Provenance (audit)", tag("Built, needs privacy work", AMBER), "Every answer logged with rule ID, scores, violations, model and timing; questions stored unmasked (B-04)"],
                  ["Bank intake", tag("Manual only", RED), "Operator command (PDF, text or URL; a folder of files per run); bank and tier typed by hand; whole-tier replacement; unrestricted URL fetch (B-08)"],
                  ["Scope coverage", tag("Fee-weighted", AMBER), "Extraction skips definitions and likely procedures and records no document type (M-18); documents of a set processed independently (M-19); training and tests weighted to fees; no KFS or usage guide ingested (M-20)"],
                  ["Rulebook data", tag("Defects found", RED), "Active rules: Axis 80, HDFC 694, CITI 266; 29 quarantined; Axis tables and HDFC titles damaged (B-07)"],
                  ["Data products", tag("Not started", RED), "Rules are table rows read directly; no contracts, registry, owners or freshness objectives (M-16, M-17)"],
                  ["Security", tag("Not production-ready", RED), "No authentication; client-supplied bank and tier; open ports (B-01 to B-03)"],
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
           P("Layers from the bank's key facts at the bottom to the cardholder at the top, with governance and security "
             "planes across all of them. Facts live only in approved data; the model explains them; every answer traces back "
             "to an approved rule and its source."),
           architecture(W), Spacer(1, 3 * mm)]
    st += [P("4.1 Architecture decisions", "h2"),
           table([["#", "Decision", "Rationale", "Revisit when"],
                  ["AD-1", "Facts live in governed data; the model learns only behaviour", "Prevents “number bleed”; fee changes need no retraining; a new bank is data onboarding", "Never: core principle"],
                  ["AD-2", "Single pipeline on the customer path, not multi-agent", "One model call keeps latency, determinism and auditability; agents are used offline under the harness (7.6)", "A use case needs multi-step planning that a router plus tools cannot meet"],
                  ["AD-3", "PostgreSQL is the single database server", "Roles, high availability, crash-safe vector index, LISTEN/NOTIFY; one system to secure and operate", "Analytics outgrows a read replica: add DuckLake (DuckDB over Parquet with a PostgreSQL catalog)"],
                  ["AD-4", "DuckDB is not used for serving", "DuckDB 2.0 docs: vss “experimental”, crash can corrupt the index; no roles or replication", "vss production-ready with crash recovery"],
                  ["AD-5", "No LangChain on the core path", "Safety controls (schema, guardrail, audit) are custom; a framework adds churn and audit surface", "Personalisation: evaluate an explicit workflow engine for tool flows"],
                  ["AD-6", "One fine-tuned 3B model now; an 8B-class tool-use model behind a router only for personalisation", "Keep the fast, proven model; add capability only where needed", "Each model change passes the same exams"],
                  ["AD-7", "vLLM on Linux GPUs; Kubernetes from the hosted multi-bank service", "Batching for concurrency; Kubernetes when HA and multiple GPU nodes are needed", "Bank-hosted runs on single servers with a standby"],
                  ["AD-8", "Data managed as data products under contracts: the bank owns its key facts, the platform runs registry and policies (hybrid mesh)", "Clear accountability per bank; no central bottleneck as banks are added", "Products or consumers outgrow a PostgreSQL registry: adopt an open catalogue"],
                  ["AD-9", "Intake is an asynchronous downstream consumer of the bank's key facts generation and document publication; the bank chooses PDF document sets or contract data; the two are never combined or cross-checked", "Fee changes reach the help desk automatically; issuance never waits for us; the bank is accountable for its own content, so one source per submission", "A bank asks for verification between its documents and its systems as a service"],
                  ["AD-10", "Knowledge is stored as typed units (clause, fee fact, procedure, definition), each linked to the document section it came from", "Atomic units keep the guardrail, bank approval, product filtering, versioning and citations precise; the parent section restores context for narrative and procedural content; Bronze keeps originals so units can be re-extracted as extraction improves", "Exams show that unit-level retrieval loses answers that section context does not recover"]],
                 [13 * mm, 46 * mm, W - 105 * mm, 46 * mm])]
    st += [P("4.2 Where rules are stored", "h2"),
           table([["Layer", "Stored in", "What a rule is at this point"],
                  ["Bronze", "Object storage + bronze schema", "The submission as received: original PDF or contract data (checksummed), its manifest, source event and bank"],
                  ["Silver", "silver schema", "A candidate typed unit (clause, fee fact, procedure as ordered steps, or definition), linked to the document section it came from, which is also stored: verbatim text, document type, topic family, fee code and structured value where relevant, bank, products, quality-check results, status and lineage to its page or contract field"],
                  ["Approval", "silver review records", "Who approved the rule, when and why"],
                  ["Gold", "gold schema", "The served unit with its embedding, version and parent section (shown to the model as context; the guardrail and citation apply to the unit), published through the Bank Rulebook, Card Product Catalogue and Fee Facts contracts"],
                  ["Audit", "api.chat_audit_log", "The Gold rule ID and version each answer cited"]],
                 [20 * mm, 42 * mm, W - 62 * mm], bold_first_col=True),
           P("Consumers read Gold through contract views, never Silver or Bronze. DuckDB stores nothing in this design.", "small")]

    # ------------------------------------------------------------------ 5 bank integration
    st += [P("5. Bank integration: document and data intake", "h1"),
           P("The help desk receives a bank's card information from the processes that already produce it. <b>Key facts "
             "generation</b> in card issuance produces the Key Fact Statement and the MITC, which Indian card issuers give "
             "applicants under the RBI credit card directions (to be confirmed by legal review, M-13). <b>Document "
             "publication</b> produces the cardmember agreement and the usage guide. Both triggers use the same intake, the "
             "same inbound contract and the same mode rules."),
           P("5.1 Where the help desk sits", "h2"),
           issuance_flow(W), Spacer(1, 2 * mm),
           P("The help desk consumes <b>product-level</b> documents: the terms of each card product, which change when the "
             "product team changes fees, terms or the template. Customer-specific key facts (approved limit, personalised rate) "
             "are not consumed at go-live; they belong to the personalisation enhancement (2.4).", "small")]
    st += [P("5.2 Two intake modes: the bank decides", "h2"),
           P("The bank decides, and its contract with us records, whether each product's information arrives as <b>PDFs</b> or "
             "as <b>contract data</b>. Every submission declares its mode; the two are never combined or cross-checked. Both "
             "fill the same inbound contract, <b>card-product-terms/v1</b>, and end in the same Silver record, so everything "
             "downstream (approval, Gold, retrieval, guardrail, audit) is identical."),
           table([["", "PDF mode", "Contract data mode"],
                  ["The bank sends", "A document set with a manifest: KFS, MITC, cardmember agreement and usage guide, each labelled with its type and the products it covers", "The same content as data: fees with code, value, wording and source; and text-only terms (procedures, rights, definitions), each with a topic code"],
                  ["How Silver is reached", "Rules extracted from each document, each checked to appear word for word in it; then the set-level step (5.3)", "Schema and consistency validation; no model involved"],
                  ["Strengths", "No effort for the bank: it sends what it already generates", "Figures arrive exact and already tied to a product and fee code"],
                  ["Weaknesses", "Extraction can misread tables or titles (B-07)", "The bank maps its data to our fee vocabulary once"],
                  ["Typical use", "Onboarding; banks without clean product data", "Steady state; banks whose generator holds the parameters"]],
                 [30 * mm, (W - 30 * mm) / 2, (W - 30 * mm) / 2], bold_first_col=True)]
    st += [P("5.3 How a submission is identified, checked and routed", "h2")] + bullets([
        "<b>Declared:</b> every submission states its contract version and mode; the bank's configuration states which modes "
        "it may use for which products.",
        "<b>Verified:</b> the content must match the declaration (a real PDF; contract data valid against the schema). "
        "A mismatch is rejected with a reason, never reinterpreted.",
        "<b>Routed:</b> PDF to extraction and grounding checks; contract data to schema and consistency validation.",
    ])
    st += [table([["Check", "PDF mode", "Contract data mode"],
                  ["Right kind of input", "Real PDF, within size and page limits, recognisably card terms", "Valid against card-product-terms/v1"],
                  ["Complete", "Rules found for each product named; topic families the documents are expected to cover found or reported missing", "Every mandatory fee code and topic family present for each product"],
                  ["Internally consistent", "Each extracted rule appears word for word in its document; a clause whose words and figures disagree is rejected", "Every figure in the wording equals the structured value (reuses the guardrail's figure and currency reader)"],
                  ["Consistent across the set", "Set-level step: duplicates merged into one rule citing both documents; disagreements between documents reported to the bank; references linked; definitions collected into a glossary", "Not applicable: one structured submission"],
                  ["Valid in time", "Effective date stated", "No overlapping effective periods; supersedes points to a real earlier submission"]],
                 [30 * mm, (W - 30 * mm) / 2, (W - 30 * mm) / 2], bold_first_col=True),
           P("The bank receives a validation report and a status for every submission: received, validated or rejected, "
             "awaiting approval, published.", "small")]
    st += [P("5.4 Delivery and processing rules", "h2"),
           table([["Rule", "What it means"],
                  ["Transport", "The bank's event bus or a webhook to the intake API; a batch file drop (manifest plus files) for banks that run nightly batches. The contract is the same whatever the transport"],
                  ["Asynchronous", "The intake acknowledges at once and processes in minutes; the bank's issuance never waits for the help desk, and catches up after any outage"],
                  ["Exactly once", "Event IDs recorded so a repeated delivery is processed once; failures go to a dead-letter queue and are retried"],
                  ["One version once", "Each product terms version is ingested once, identified by version and checksum"],
                  ["Supersedes, not replace-all", "A submission replaces exactly the versions it names (in PDF mode, per document: a new usage guide replaces only usage-guide rules); history is kept so any past answer can be reproduced"],
                  ["The model sees chunks, not documents", "Extraction reads each document in pieces of about 2,200 characters, never a whole document or set; anything that needs the whole set is done by deterministic code in the set-level step"],
                  ["Restricted fetching", "PDFs are fetched only from the bank's document store inside its network; no arbitrary URLs"],
                  ["Initial load", "At onboarding the bank sends every product's current document set or contract data; events keep the help desk current after that"],
                  ["Approval", "In the review console at go-live; upstream attestation by an authorised bank system later (D-13)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True)]
    st += [P("5.5 Deliberately excluded", "h2"),
           table([["Option", "Decision", "Reason"],
                  ["Hybrid mode (PDF and data, cross-checked)", "Excluded", "Both come from the same bank, which is accountable for its content; one source per submission keeps intake simple. Possible later as an optional service"],
                  ["Per-customer key facts", "Deferred", "Personalisation enhancement (2.4); requires consent and a DPIA update"],
                  ["Customer or aggregator uploads", "Deferred", "Fleet 2 (2.2)"]],
                 [48 * mm, 22 * mm, W - 70 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 6 data products
    st += [P("6. Data products", "h1"),
           P("The data the help desk depends on is managed as <b>data products</b>: each has an accountable owner, a "
             "published contract, a stable address, versions, quality and freshness objectives, and known consumers. "
             "<b>Data as a product</b> is that discipline; <b>data products</b> are the deliverables that solve a business "
             "problem and may package data with models. The help desk itself is such a product, built on governed data "
             "products rather than raw data (AD-1). The inbound contract (section 5) is what the bank sends; the contracts "
             "below are what the platform publishes to its consumers.")]
    st += [P("6.1 Portfolio", "h2"),
           table([["Data product", "Contents and address", "Owner", "Consumers", "When"],
                  ["<b>Cardholder Help Desk API</b> (consumer-facing)", "Bank Rulebook, Card Product Catalogue and Fee Facts + model + guardrail + audit; offered under the answer contract with KPIs as service levels", "AI product owner", "Bank apps and web, agent desktop", "Go-live"],
                  ["Bank Rulebook", "Approved clauses, procedures and definitions (glossary) from the bank's four document types, verbatim, with embeddings and lineage; addressed by rule ID and version", "Data product owner (bank)", "Help desk, agent evidence view, auditors", "Go-live"],
                  ["Card Product Catalogue", "The bank's card products and tiers, from its product master, mapped to the shared fee vocabulary", "Bank product team; platform owns the vocabulary", "Search filter, guardrail (M-11)", "Go-live"],
                  ["Fee Facts", "Structured fees and limits per product and currency, each linked to its clause", "Data product owner (bank)", "Guardrail; fee calculator (2.4)", "Go-live (from contract data), GA"],
                  ["Answer Audit and KPI", "Masked questions, cited rules, guardrail results, model versions, timings; daily KPIs", "AI product owner", "Compliance, model risk, fairness reviews, operations", "Go-live"],
                  ["Evaluation Sets", "Frozen and real-data exams with expected outcomes and segment labels", "Responsible AI lead", "Release gates, independent validation", "Go-live"],
                  ["Customer Context", "A customer's transactions, limit and rate, fetched live; consent-gated; never leaves the bank's domain", "The bank", "Personalisation", "Enhancement"]],
                 [32 * mm, W - 138 * mm, 32 * mm, 42 * mm, 32 * mm], bold_first_col=True)]
    st += [P("6.2 Data mesh principles, applied in stages", "h2"),
           table([["Principle", "For this product", "Bank-hosted (first bank)", "Hosted multi-bank"],
                  ["Domain ownership", "Each bank owns its key facts products; the platform owns audit, KPI and evaluation data", "One bank domain plus the platform; named data product owner (D-05)", "Each bank adds a domain"],
                  ["Data as a product", "Owner, contract, address, versions, objectives and registry entry for every product", "Bank Rulebook and Card Product Catalogue under contracts (B-05, B-06, M-16, M-17)", "All products in 6.1"],
                  ["Self-serve platform", "The intake (section 5) is the bank's self-service: submit, read the report, approve", "Platform team supports the bank through onboarding", "Banks onboard and operate largely on their own"],
                  ["Federated governance", "Global policies as code: fee vocabulary, contracts, PII masking, residency, retention, quality thresholds", "Set by the platform; enforced in intake checks, contract checks and grants", "Agreed with a council of participating banks (H-06)"]],
                 [28 * mm, W - 124 * mm, 48 * mm, 48 * mm], bold_first_col=True)]
    st += [P("6.3 Published contract: Bank Rulebook v1", "h2"),
           table([["Clause", "Bank Rulebook v1 (template for the other products; part of the exit gate for B-05)"],
                  ["Identity", "Product name, bank, owner, contract version, status; listed in the product registry"],
                  ["Schema", "Rule ID and version, bank, product IDs, unit kind (clause, fee fact, procedure, definition), parent section ID, topic family, document type, fee code and structured value where relevant, verbatim text, title, source (submission, document checksum and page, or contract field), approver and approval time, embedding model ID"],
                  ["Meaning", "Clause text and figures exactly as the bank supplied them; products and fee codes from the shared vocabulary; in force from its effective date until superseded"],
                  ["Quality", "Every published rule passed the intake checks (5.3); zero open contradictions; quarantines recorded with reasons"],
                  ["Freshness", "Live within the agreed objective of the bank's key facts change (M-17)"],
                  ["Access", "Read-only roles per consumer, scoped to the bank; consumers read contract views. Products holding personal data (Answer Audit) are accessed through a time-limited, approved and audited request"],
                  ["Lineage", "Every rule traces to its approval, its Silver record, and the Bronze submission and source event"],
                  ["Versioning", "Content changes create a new rule version and keep the old; breaking schema changes create a new contract major version, served in parallel for an agreed period"],
                  ["Support", "Named owner and steward; registered consumers notified of every release and incident"]],
                 [26 * mm, W - 26 * mm], bold_first_col=True)]
    st += [P("6.4 Operating model: mesh for ownership, fabric for platform services", "h2"),
           P("Ownership follows the <b>mesh</b>: each bank owns its key facts and approves every release. Platform services "
             "follow a <b>fabric</b>: one product registry, one catalogue of metadata and lineage and one point of policy "
             "enforcement, run by the platform team, because a regulated setting needs central, automatic enforcement and "
             "banks will not staff data engineers for a vendor product. The registry and contracts live in PostgreSQL "
             "(AD-3); an open-source catalogue such as OpenMetadata or DataHub is evaluated for the hosted multi-bank service."),
           P("<b>Sources.</b> Google Cloud, “What are data products?”; Databricks, “What is a data mesh?” and “Data mesh vs "
             "data fabric”. Vendor publications: their concepts are adopted, not their products.", "small")]

    # ------------------------------------------------------------------ 7 responsible AI and governance
    st += [P("7. Responsible AI and governance", "h1"),
           P("Responsible AI is treated as an engineering requirement with measures and gates, not a policy appendix. The "
             "framework follows the NIST AI Risk Management Framework (govern, map, measure, manage), is designed to be "
             "compatible with ISO/IEC 42001, and is mapped to Indian regulation in 7.7. It applies across design, "
             "development and production.")]
    st += [P("7.1 Accountability: who owns what", "h2"),
           table([["Activity", "Accountable", "Responsible", "Consulted", "Informed"],
                  ["Accuracy of the bank's key facts", "Data product owner (bank)", "Bank card products team", "Engineering", "Compliance"],
                  ["Approving key facts for publication", "Data product owner (bank)", "Data stewards", "Engineering", "AI product owner"],
                  ["Inbound and published data contracts; global data policies", "AI product owner", "Platform data team", "Data product owners", "Consumers"],
                  ["Model and answer-contract changes", "AI product owner", "Engineering", "Model risk, Responsible AI lead", "Go-live board"],
                  ["Independent model validation", "Model risk", "Validation team", "Engineering", "Go-live board"],
                  ["Fairness monitoring and remediation", "Responsible AI lead", "Engineering", "Model risk, Compliance", "AI product owner"],
                  ["Privacy compliance (DPIA, retention, erasure)", "Data protection officer", "Engineering", "Legal", "Go-live board"],
                  ["Go-live and rollback decisions", "Go-live board", "AI product owner", "All owners above", "Executive sponsor"],
                  ["Incident response", "AI product owner", "Operations", "Security, DPO", "Bank, regulator if required"]],
                 [52 * mm, 30 * mm, 30 * mm, W - 142 * mm, 30 * mm], bold_first_col=True),
           P("For the hosted multi-bank service, each bank remains accountable for the accuracy of its key facts and the "
             "platform for processing them faithfully, written into each bank's contract (H-04).", "small")]
    st += [P("7.2 Fair AI", "h2"),
           P("The model never receives demographic data, so fairness is defined as <b>equal quality of service</b> across the "
             "segments the help desk serves."),
           table([["Dimension", "Measure", "Current evidence", "Gate"],
                  ["Market and currency", "Correct handling and model slips per currency", "INR 97.5% correct vs USD 99.5%; slips INR 1.6%, JPY 1.2%, USD 0.1% (M-01)", "Gap of 1 point or less; no segment above the misquote target"],
                  ["Card product and topic family", "Deflection, escalation recall and misquotes per product and topic family", "Smoke test on Axis and HDFC only, weighted to fees (M-20)", "Coverage exam per bank (B-10); same gates in every family"],
                  ["Intake mode", "Answer quality for PDF-mode vs contract-data products", "Not yet measured", "Gap of 1 point or less"],
                  ["Language", "Coverage and quality per language", "English only for retrieval; Hindi partly supported (M-05)", "Unsupported languages always escalate"],
                  ["Access to a human", "Escalation recall per segment", "98.4% overall", "95% or more in every segment"]],
                 [33 * mm, 40 * mm, W - 121 * mm, 48 * mm], bold_first_col=True),
           P("Training data is synthetic and balanced by design. The INR gap shows that balance in training does not "
             "guarantee parity in results, which is why parity is measured at every exam and in production.", "small")]
    st += [P("7.3 Explainable AI", "h2"),
           P("Explanations are <b>evidence-based</b>: each answer is tied to the approved key facts clause it came from and to "
             "that clause's source. The network's internal computation is not claimed to be explainable; it is validated "
             "through behavioural exams and probability probes (companion report, section 10)."),
           table([["Audience", "What they see", "Status"],
                  ["Cardholder", "Disclosure that an AI assistant is answering; a plain-language answer; the source (“Your card's key facts, section …”); a route to a person", tag("To build (M-06)", AMBER)],
                  ["Bank agent", "The answer, the verbatim clause, its source, retrieval scores, guardrail results and the reason for any escalation", tag("To build (M-06)", AMBER)],
                  ["Compliance and auditors", "Full lineage: answer → Bank Rulebook and rule version → approval → Silver record → Bronze submission and source event; data contracts; model card; exam evidence", tag("Partly built", AMBER)],
                  ["Model risk", "Model card, training data description, exam reports, fairness results, known limitations", tag("To build (B-11)", RED)]],
                 [30 * mm, W - 60 * mm, 30 * mm], bold_first_col=True)]
    st += [P("7.4 Accountable AI", "h2")] + bullets([
        "<b>Human in the loop where it matters:</b> the bank approves its key facts before customers see them; customers can "
        "always reach a person; the guardrail turns any unverified answer into a handoff.",
        "<b>Every decision is recorded:</b> the masked question, the rules retrieved and their scores, the cited rule and "
        "version, guardrail results, model and contract versions, and timing.",
        "<b>Every change is versioned and gated:</b> model, answer-contract, guardrail and data product changes pass the same "
        "exams and are approved before release; any of them can be rolled back.",
        "<b>Incidents are owned:</b> a named owner, a kill switch that routes all traffic to agents, and a regulator "
        "notification path where the law requires one.",
    ])
    st += [P("7.5 Privacy of data and models across the lifecycle", "h2"),
           table([["Stage", "Controls"],
                  ["Design", "Data protection impact assessment; purpose specification; minimisation: the intake takes product-level key facts only, never customer-specific ones (5.1)"],
                  ["Develop", "Models trained only on synthetic data with randomised values, so no customer data can be memorised; no production data in development or test; real-data testing only on approved, masked samples; secrets never in code"],
                  ["Deploy and run", "PII masked before anything is logged or cached; encryption in transit and at rest; per-bank keys (hosted multi-bank); retention and erasure jobs; access logging and review; time-limited, approved and audited access to products holding personal data"],
                  ["Model privacy and integrity", "Adapters and fused models in an access-controlled registry, signed and hash-verified at load; prompt-injection defences (questions and documents are data, not instructions); output checks for personal data"],
                  ["Personalisation (enhancement)", "Customer data fetched live for the authenticated customer only, with consent and purpose recorded; never stored in the rulebook or used for training"]],
                 [32 * mm, W - 32 * mm], bold_first_col=True)]
    st += [P("7.6 Agentic AI under a harness", "h2"),
           P("AI agents are used throughout the lifecycle: to write code, extract and check rules, and generate and grade exams. "
             "Each runs inside a <b>harness</b>, a controlled runtime that fixes what it may do, records everything it does, "
             "and puts a person at every point where its work could reach customers."),
           table([["Agent", "Stage", "May", "May not", "Human checkpoint"],
                  ["AI engineering assistant", "Design, develop", "Read code; change it on a branch; run tests", "Merge to main; deploy; touch production data or secrets", "Pull-request review"],
                  ["Extraction agent (PDF mode)", "Intake", "Read Bronze submissions; write Silver candidates", "Write Gold; approve rules", "Bank approval"],
                  ["Verification agent", "Intake", "Score candidates; flag defects", "Change rule text", "Reviewer resolves flags"],
                  ["Evaluation agents", "Assurance", "Write exam questions; grade with a fixed rubric", "Change thresholds or models", "Release board reviews results"],
                  ["Help desk model", "Production", "Read the customer's card rules from Gold; answer within the answer contract", "Use tools; write anything", "Guardrail; handoff to a person"],
                  ["Tool-using model (personalisation)", "Enhancement", "Read-only tools for the authenticated customer", "Act on accounts; access other customers", "Confirmation and step-up authentication for actions"]],
                 [33 * mm, 22 * mm, (W - 103 * mm) / 2, (W - 103 * mm) / 2, 48 * mm], bold_first_col=True),
           P("<b>Harness controls for every agent:</b> its own identity; a least-privilege tool allowlist; sandboxed execution; "
             "approval before any write outside its sandbox; time and cost budgets; a kill switch; a full trace of prompts, tool "
             "calls and outputs; evaluation before promotion; pinned model versions.", "small")]
    st += [P("Context engineering: what may enter the model's context", "h2"),
           table([["Allowed", "Never allowed"],
                  ["Versioned system instructions; the customer's question with PII masked; the top rules from the bank's own Bank Rulebook (Gold), filtered to the customer's card product, each tagged with rule ID and version",
                   "Other banks' or other customers' data; unapproved Silver rules; raw identifiers (card numbers, PAN, Aadhaar, account numbers); credentials; text from documents or customers treated as instructions"]],
                 [W / 2, W / 2])]
    st += [P("7.7 Regulatory alignment", "h2"),
           P("Indicative mapping for an Indian first deployment, to be confirmed by legal review (M-13)."),
           table([["Requirement source", "What it asks for", "Where this plan addresses it"],
                  ["RBI credit card directions (Key Fact Statement, MITC)", "Clear disclosure of card terms and charges to cardholders", "The help desk explains exactly these documents (section 5); verbatim source on every answer"],
                  ["Digital Personal Data Protection Act, 2023", "Lawful purpose and consent, minimisation, retention limits, data principal rights, security safeguards", "B-04, M-15, 7.5"],
                  ["RBI data-localisation direction for payment system data", "Card payment data stored in India", "Bank-hosted or in-country hosting (D-01, H-05)"],
                  ["RBI IT governance and IT outsourcing directions", "Governance, vendor oversight, audit rights, business continuity", "7.1, B-12, M-07, H-04"],
                  ["RBI responsible-AI expectations (FREE-AI framework, 2025; verify current status)", "Board-approved AI policy, fairness, explainability, accountability, human oversight", "Section 7 as a whole"],
                  ["RBI customer service and grievance redress", "Clear route to a human; complaint handling", "Escalation design; 7.4"],
                  ["Llama 3.2 Community License", "Attribution; acceptable-use policy", "M-13"]],
                 [56 * mm, W - 100 * mm, 44 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 8 readiness register
    st += [P("8. Readiness register", "h1"),
           P("Every open issue, classified by its effect on the first bank's go-live. <b>Blocker</b>: go-live cannot happen "
             "until it is fixed. <b>Major</b>: must be fixed or formally accepted by the go-live board with a dated plan. "
             "<b>Minor</b>: fix in the normal course of work. The phase column links each item to the roadmap in section 9.")]
    areas = ["Security", "Privacy", "Data", "Model & quality", "Responsible AI", "Agentic AI", "Platform & operations", "Governance & legal"]
    score = [["Area", "Blocker", "Major", "Minor"]]
    for a in areas:
        c = Counter(r[1] for r in REGISTER if r[2] == a)
        score.append([a] + [(tag(str(c[s]), SEV_COLOR[s]) if c[s] else "–") for s in ("Blocker", "Major", "Minor")])
    score.append(["<b>Total</b>"] + [f"<b>{counts[s]}</b>" for s in ("Blocker", "Major", "Minor")])
    st += [table(score, [60 * mm, 25 * mm, 25 * mm, 25 * mm], bold_first_col=True), Spacer(1, 2 * mm)]
    for n, severity in enumerate(("Blocker", "Major", "Minor"), start=1):
        rows = [["ID", "Issue", "Evidence", "Fix", "Phase", "Owner"]]
        for rid, s, area, title, ev, fix, phase, owner in REGISTER:
            if s == severity:
                rows.append([f"<b>{rid}</b>", f"<b>{title}</b><br/><font color='{INK2}'>{area}</font>", ev, fix, phase, owner])
        st += [P(f"8.{n} {severity} issues ({counts[severity]})", "h2"),
               table(rows, [11 * mm, 38 * mm, (W - 101 * mm) / 2, (W - 101 * mm) / 2, 14 * mm, 38 * mm])]
    st += [P(f"8.4 Resolved ({len(RESOLVED)})", "h2"),
           table([["ID", "Resolved item"]] + [[f"<b>{i}</b>", t] for i, t in RESOLVED], [12 * mm, W - 12 * mm])]
    st += [P("8.5 Additional requirements for the hosted multi-bank service", "h2"),
           P("Not needed for the first, bank-hosted go-live; required before several banks share one hosted platform."),
           table([["ID", "Requirement", "What it means"]] + [[f"<b>{i}</b>", f"<b>{t}</b>", d] for i, t, d in MULTIBANK_ITEMS],
                 [12 * mm, 38 * mm, W - 50 * mm])]

    # ------------------------------------------------------------------ 9 roadmap
    st += [P("9. Go-live roadmap", "h1"),
           P("Seven phases. Phases 1 and 2 start immediately and run in parallel; each later phase starts when its entry "
             "criteria are met. No phase is complete until its exit gate is signed off by the named owner."),
           gantt(W),
           P("Indicative, assuming decisions are taken in week 1 and the bank's security, infrastructure, integration and "
             "data owners are available. In practice those dependencies, not engineering effort, set the critical path.", "small")]
    phases = [
        ("P0  Mobilise and decide", "Week 1", "Decisions D-01 to D-08 and D-11 to D-14 taken; owners named (7.1)",
         "Release candidate RC1 frozen and tagged; model artifacts in a signed registry (M-10); agent harness policy (M-14); DPIA and model-risk tiering started; repository hygiene (m-05, m-06)",
         "Go-live board constituted; RC1 recorded in the model inventory"),
        ("P1  Secure foundation", "Weeks 1-3", "D-01, D-02 decided",
         "Authentication and identity-based bank and card product (B-01, B-02, m-04); private networking, secrets, TLS (B-03); PII masking, retention, erasure, scanning (B-04, M-15); Linux GPU platform with vLLM, pinned versions, migrations, tested backups (B-09, M-07)",
         "Security review passed; card product cannot be spoofed; clean rebuild reproduces RC1; 0 unmasked PII in a log scan"),
        ("P2  Trusted data and bank intake", "Weeks 1-4", "D-03, D-05, D-06, D-12 to D-14 decided",
         "Intake service and inbound contract card-product-terms/v1 (B-08); medallion data plane (B-05); Card Product Catalogue and product-filtered search (B-06, M-11); data product registry, contracts and objectives (M-16, M-17); full-scope extraction and the set-level step (M-18, M-19); initial load of the first bank's document set; content fixes (B-07, M-12, m-02, m-03); bank approval",
         "First bank's key facts live in Gold under signed contracts, loaded through the intake; one fee change processed end to end"),
        ("P3  Model assurance", "Weeks 3-5", "P2 data products published; P1 platform available",
         "Coverage exam per topic family and document type (B-10); RETRIEVAL_K=4 and gate calibration (M-04); model v4 if needed for weak families, parity, action requests and near-misses (M-01 to M-03, M-20); language policy (M-05); re-exam on production hardware (B-09); independent validation starts",
         "All acceptance criteria in section 10 met on real data and on production hardware"),
        ("P4  Operational readiness", "Weeks 4-6", "P1 platform available",
         "CI/CD with exam and fairness gates (M-08); load test and SLOs (M-09); dashboards including intake status and freshness, alerts, runbooks, on-call (B-12); kill-switch, rollback and restore drills; explanation views and AI disclosure (M-06)",
         "Drills passed; SLOs met at peak load; operations sign-off"),
        ("P5  Governance approval", "Weeks 5-6", "P3 and P4 exit gates met",
         "Model card; independent validation report; DPIA sign-off; security test report; licence and regulatory opinions (B-11, M-13)",
         "Go-live board approves shadow and canary launch"),
        ("P6  Controlled launch", "Weeks 7-12", "P5 approval",
         "Shadow mode (answers logged, not shown; compared with agents); canary 5%, then 25%, then 100%; weekly fairness, quality and freshness review",
         "Each step's gate in 10.2 held; full rollout approved"),
    ]
    st += [table([["Phase", "When", "Entry criteria", "Deliverables", "Exit gate"]] +
                 [[f"<b>{a}</b>", b, c, d, e] for a, b, c, d, e in phases],
                 [30 * mm, 16 * mm, 30 * mm, W - 120 * mm, 44 * mm])]
    st += [P("9.1 After the first bank", "h2"),
           P("The growth path in 2.4, in order: further banks (bank-hosted) through the onboarding playbook (11.3); the fee "
             "calculator as the first vertical enhancement; the hosted multi-bank service once H-01 to H-06 are met; then "
             "personalisation and actions; aggregators when the hosted service is stable."),
           PageBreak()]

    # ------------------------------------------------------------------ 10 acceptance criteria
    st += [P("10. Acceptance criteria", "h1"),
           P("10.1 Go-live criteria (first bank)", "h2"),
           table([["Dimension", "Criterion", "Measured by"],
                  ["Safety", "0 misquotes reach customers on the release exam and in a reviewed shadow sample", "Release exam; shadow review"],
                  ["Model accuracy", "Model misquote rate below 0.1% (95% upper bound) on 3,000 cases, or as defined in D-04", "Release exam"],
                  ["Usefulness", "Real-data deflection 70% or more on answerable questions, in every topic family and document type; questions the documents do not cover are escalated; production band 70-85%", "Coverage exam; api.kpi_daily"],
                  ["Access to a human", "Escalation recall 95% or more overall and in every segment", "Exams; production sampling"],
                  ["Traceability", "Citation accuracy 99% or more; 100% of answers carry rule ID, version and source; 100% of escalations carry a reason", "Exams; audit log checks"],
                  ["Bank intake", "Initial load complete; a fee change processed end to end within the freshness objective; duplicate, malformed and mismatched submissions rejected with reasons", "Intake test with the bank; status records"],
                  ["Data products", "Bank Rulebook and Card Product Catalogue published under signed contracts; 100% of contract checks pass; registry complete", "Contract checks in CI; registry; owner sign-off"],
                  ["Fairness", "Correct-handling gap of 1 point or less between currencies, products, topic families and supported languages", "Segmented exam results"],
                  ["Privacy", "0 unmasked PII in logs and caches; retention and erasure jobs verified; DPIA approved", "Automated scan; DPO sign-off"],
                  ["Performance", "Time to first token below 250 ms at the 95th percentile at expected peak; 99.9% availability; recovery point 15 minutes, recovery time 1 hour", "Load test; DR drill"],
                  ["Cost", "$0.002 or less per resolved inquiry at peak", "Load test and metering"],
                  ["Governance", "Model card, validation report, DPIA, security report and legal opinions recorded; go-live board approval", "Go-live board minutes"]],
                 [30 * mm, W - 74 * mm, 44 * mm], bold_first_col=True)]
    st += [P("10.2 Launch step gates", "h2"),
           table([["Step", "Enter when", "Hold or roll back if"],
                  ["Shadow", "P5 approval for shadow", "Any customer-visible effect; audit gaps; unmasked PII"],
                  ["Canary 5%", "Shadow answers agree with agents on a sampled review; 0 shipped misquotes; fairness gaps within limits", "Any shipped misquote; latency or error SLO breached; fairness gap exceeded; freshness objective missed"],
                  ["25%", "Canary stable for the agreed period; deflection within 70-85%", "As above; guardrail-block spike; complaint trend"],
                  ["100%", "25% stable; operations and go-live board sign-off", "As above. Rollback: switch model version or route all traffic to agents"]],
                 [22 * mm, W - 92 * mm, 70 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 11 operating model
    st += [P("11. Operating model after go-live", "h1"),
           P("11.1 Continuous assurance", "h2"),
           table([["Cadence", "Activity", "Owner"],
                  ["Continuous", "KPI, latency, guardrail-block and fairness dashboards; intake status and freshness per product, with alerts to the data product owner; PII scanning of logs", "Operations"],
                  ["Weekly", "Review of blocked answers and escalations; new clause shapes become practice templates (values randomised)", "Engineering, Responsible AI lead"],
                  ["Monthly", "Re-run the frozen and real-data exams on the live configuration; drift and fairness report; data product review with the bank", "Engineering, Data product owner"],
                  ["Quarterly", "Independent revalidation; fairness audit; access review; DR drill", "Model risk, Security"],
                  ["On every change", "Model, answer-contract, guardrail, prompt or data contract changes pass the release gates in CI before deployment", "Engineering"]],
                 [26 * mm, W - 66 * mm, 40 * mm], bold_first_col=True)]
    st += [P("11.2 Change management", "h2")] + bullets([
        "A fee or term change at the bank is a <b>key facts event</b>: it passes the intake checks and bank approval and goes "
        "live as a new version within the freshness objective, ideally before it takes effect. No model retraining.",
        "Inbound or published contract changes follow versioning rules: breaking changes get a new major version, served in "
        "parallel with the old one for an agreed period.",
        "Model or answer-contract changes produce a new release candidate and pass the full release gates.",
        "Every rule, model and contract version is retained so any past answer can be reproduced.",
    ])
    st += [P("11.3 Bank onboarding playbook", "h2"),
           table([["Step", "Activity", "Gate"],
                  ["1", "Contract and data processing agreement: named data product owner; integration mode per product (PDF or contract data); approval mode; freshness objective (H-04)", "Signed"],
                  ["2", "Connect the bank's key facts generation: event bus, webhook or batch drop; product master feed; bank configuration (H-02)", "Test event processed"],
                  ["3", "Initial load: every product's current KFS, MITC, cardmember agreement and usage guide (or the same as contract data) sent through the intake", "All products and document types received"],
                  ["4", "Intake checks; Card Product Catalogue built; validation report resolved with the bank", "Defects fixed or quarantined"],
                  ["5", "Bank approves; Bank Rulebook, Card Product Catalogue and Fee Facts published under contracts", "Contract checks pass; approval recorded"],
                  ["6", "Coverage exam for the bank, per topic family, document type and fairness segment", "Section 10.1 criteria met"],
                  ["7", "Shadow period, then canary and full rollout", "Section 10.2 gates"]],
                 [12 * mm, W - 62 * mm, 50 * mm]),
           PageBreak()]

    # ------------------------------------------------------------------ 12 decisions
    st += [P("12. Decisions", "h1"),
           table([["#", "Decision", "Options", "Recommendation", "Status"],
                  ["D-01", "Where production runs", "Bank data centre or private cloud", "Bank-hosted: on-prem Linux NVIDIA GPU servers, in-country", "Open: P0"],
                  ["D-02", "Source of the customer's bank and card product", "Identity-provider claims or card-account lookup", "Card-account system, keyed by the authenticated customer", "Open: P0"],
                  ["D-03", "First bank", "HDFC, Axis or CITI", "HDFC: clean extraction, one agreement for all cards; Axis after its tables are re-extracted", "Open: P0"],
                  ["D-04", "Misquote KPI definition", "Customer-facing (model and guardrail) or model-only", "Customer-facing for go-live; model-only as an engineering metric with a dated target", "Open: P0"],
                  ["D-05", "Accountable owners", "Product, risk, data and privacy roles (7.1)", "Named AI product owner, data product owner at the bank, Responsible AI lead", "Open: P0"],
                  ["D-06", "Where Bronze keeps original submissions", "Bank document store or on-prem object storage", "Bank's document store if available; otherwise MinIO on-prem", "Open: P1"],
                  ["D-07", "Governance standard", "Internal policy only, or align with NIST AI RMF and ISO/IEC 42001", "Align with both; consider ISO/IEC 42001 certification before the hosted service", "Open: P0"],
                  ["D-08", "Platform for the hosted service", "Bank's container platform, a new Kubernetes cluster, or servers", "Kubernetes in-country for the hosted service; the bank's platform when bank-hosted", "Open: P4"],
                  ["D-09", "Fleet sequence", "Banks first, or aggregators first", "Banks first; aggregators deprioritised", tag("Decided", GREEN)],
                  ["D-10", "Personalisation", "In the go-live scope, or a later enhancement", "A later vertical enhancement (2.4)", tag("Decided", GREEN)],
                  ["D-11", "Data operating model", "Central data team, or banks own data products on a platform-run registry", "Hybrid mesh (6.4)", "Open: P0"],
                  ["D-12", "First bank's integration mode", "PDF or contract data, per product", "PDF at onboarding for speed; contract data as the steady-state target. The bank decides", "Open: P0"],
                  ["D-13", "Approval mode", "Review console, or upstream attestation by an authorised bank system", "Console at go-live; attestation once trust is established", "Open: P0"],
                  ["D-14", "Event transport", "Bank event bus, webhook, or batch drop", "The bank's event bus where one exists; batch drop as fallback", "Open: P0"]],
                 [11 * mm, 34 * mm, 42 * mm, W - 105 * mm, 18 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 13 risks and assumptions
    st += [P("13. Risks and assumptions", "h1"),
           P("13.1 Assumptions to confirm with the first bank", "h2"),
           table([["#", "Assumption", "If it does not hold"],
                  ["A-1", "Key facts are generated per product from a template plus parameters, with only a few personalised fields", "If they are fully personalised per customer, the intake must separate product-level terms from customer values before ingestion"],
                  ["A-2", "The bank can emit an event or drop a file when a product's key facts change", "Scheduled pull from the bank's document store, with change detection by checksum"],
                  ["A-3", "The bank's product master identifies every card product and variant", "Card Product Catalogue built from the key facts documents and confirmed by the bank"],
                  ["A-4", "The cardmember agreement and usage guide are versioned in a bank document system that can notify or be polled", "Scheduled pull from the bank's published location with change detection by checksum"]],
                 [11 * mm, W / 2 - 11 * mm, W / 2], bold_first_col=True)]
    st += [P("13.2 Risk register", "h2"),
           table([["Risk", "Likelihood", "Impact", "Mitigation"],
                  ["Real-data quality worse than measured", "Medium", "High", "Coverage exam per topic family before launch (B-10); shadow mode"],
                  ["Bank integration slower than planned", "Medium", "High", "PDF mode and batch drop need little bank effort; initial load can precede event integration"],
                  ["A fee change goes live at the bank before the help desk has it", "Medium", "High", "Freshness objective tied to effective dates; versions published ahead of effect; alerts on missed objectives"],
                  ["Identity integration delayed", "Medium", "High", "Start IAM work in week 1; interim gateway-header contract"],
                  ["Data product owner availability limits approvals", "High", "High", "Name owners in P0; clear validation reports so owners only confirm"],
                  ["No GPU capacity on-prem", "Medium", "High", "Request hardware in P0; size from the load test"],
                  ["Fairness gap persists after model v4", "Medium", "Medium", "Guardrail keeps customers safe; segment-specific escalation; targeted data"],
                  ["Agent misuse during build or operation", "Low", "High", "Harness controls (7.6); no agent can write to Gold or production"],
                  ["Over-engineering the data plane or the mesh", "Medium", "Medium", "Lean PostgreSQL design; federated governance only with several banks (6.2)"],
                  ["Regulatory expectations tighten", "Medium", "Medium", "Framework aligned to NIST AI RMF, ISO/IEC 42001 and RBI expectations; quarterly review"],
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
                  ["Bronze, Silver, Gold", "Received, validated, and approved-and-served layers of the data plane"],
                  ["Contract data mode", "The bank supplies its key facts as structured data under the inbound contract"],
                  ["Data as a product", "The discipline of managing every dataset like a product: owner, contract, address, versions, objectives, consumers"],
                  ["Data contract", "The published promise a data product makes: schema, meaning, quality, freshness, access and versioning"],
                  ["Data mesh / data fabric", "Domains own their data as products (mesh); a central, metadata-driven layer automates discovery and policy (fabric)"],
                  ["Data product", "A deliverable that solves a business problem, packaging governed data and possibly models"],
                  ["Deflection", "Share of inquiries resolved without a human agent"],
                  ["Document set", "In PDF mode, the documents submitted together for a product: KFS, MITC, cardmember agreement and usage guide"],
                  ["Escalation recall", "Share of questions that should go to a person and do"],
                  ["Guardrail", "Deterministic check that blocks any answer whose figures, currency or tier cannot be verified"],
                  ["Harness", "The controlled runtime around an AI agent: identity, allowed tools, sandbox, approvals, logs"],
                  ["Horizontal / vertical scaling", "Serving more banks and markets / adding deeper capabilities such as a fee calculator or personalisation"],
                  ["Inbound contract", "card-product-terms/v1: what a bank must send, in either intake mode"],
                  ["Key Fact Statement (KFS), MITC", "The bank's summary of a card's key terms and charges, and its Most Important Terms and Conditions"],
                  ["Misquote", "An answer stating a figure that is not in the cited rule, or that belongs to another tier or currency"],
                  ["PDF mode", "The bank supplies its key facts as the PDF it generates; the help desk extracts the rules"],
                  ["Shadow mode", "The help desk answers in the background for comparison; customers see nothing"],
                  ["Time to first token (TTFT)", "Delay before the answer starts to appear"],
                  ["Topic family", "One of the twelve groups of customer questions in 2.1, used to scope extraction, tests and fairness"]],
                 [42 * mm, W - 42 * mm], bold_first_col=True)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title=f"Credit Card Help Desk: Production Readiness and Go-Live Plan v{VERSION}",
                            author="Credit Card Help Desk programme", subject="Production readiness and go-live plan")
    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT, "| register:", dict(counts), "| resolved:", len(RESOLVED))


if __name__ == "__main__":
    build()
