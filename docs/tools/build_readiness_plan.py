"""Build docs/Production-Readiness-Plan.pdf, version 3.14: the production readiness and go-live plan for the
credit card help desk, the first domain pack on the Agentic AI Platform (2.3, 7.6), with a bounded answer agent after go-live (7.6, 10.3), with intake mode per document type
and API subscription (5.2, 5.4), delta change handling (5.5) and database scaling (4.3).

Run: python -m venv .venv && .venv/bin/pip install reportlab && .venv/bin/python docs/tools/build_readiness_plan.py
(macOS: uses the system Arial fonts.)"""
import math
from collections import Counter
from datetime import date
from pathlib import Path

from eng_tasks import PILOT, PILOT_WAIVED, WORK_PACKAGES, days, pilot_check

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]  # repo root
OUT = ROOT / "docs" / "Production-Readiness-Plan.pdf"
VERSION = "3.24"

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
    ("B-05", "Blocker", "Data", "No governed knowledge pipeline: extracted rules go straight to the live rulebook",
     "Prototype only, retired for production (D-37): PDF → model extraction → core.bank_rulebook; no raw copy, quality gates or approval", "Knowledge pipeline in PostgreSQL: source corpus (originals), candidate store (validated), approval, approved index (served), published as the Bank Rulebook knowledge base under its contract (6.3)", "P2", "Engineering, Knowledge base owner"),
    ("B-06", "Blocker", "Data", "Card products are not separated within a bank",
     "One tier label per bank; Axis clauses name 5+ products; search returns every product's rules", "Card Product Catalogue (ontology slice 1) from the bank's product master; rules tagged with their products; search filtered by the customer's product", "P2", "Engineering, Knowledge base owner"),
    ("B-07", "Blocker", "Data", "Known content defects in the live rulebooks",
     "Axis fee tables flattened into context-free numbers (26 rules quarantined); 17 HDFC rules carry titles that do not match their text", "Table-aware re-extraction for Axis; regenerate and verify HDFC titles; approval by the knowledge base owner", "P2", "Engineering, Knowledge base owner"),
    ("B-08", "Blocker", "Data", "No intake from the bank's key facts process, so fee changes can go stale",
     "Ingestion is an operator command: bank and tier typed by hand; each run replaces a whole tier; the URL downloader fetches any address", "Intake service (section 5): inbound contract card-product-terms/v1 (structured contract data only, no PDF, D-37); issuance and document-publication triggers; event, webhook or batch drop; reconciliation by supersedes; fetches only from the bank's document store", "P2", "Engineering, Bank integration team"),
    ("B-09", "Blocker", "Platform & operations", "No production serving platform",
     "GPU inference only through the native macOS app; Docker on a Mac is CPU-only; Ollama is a single-user server", "Linux NVIDIA GPU servers; vLLM (or equivalent) with batching; model re-quantised and re-examined on that hardware", "P1, P3", "Engineering, Infrastructure"),
    ("B-10", "Blocker", "Model & quality", "No end-to-end exam on real bank data has been passed",
     "First coverage exam (160 questions, 8 Dec 2026): an accepted rule in the top 4 for 82.9% (target 85%); 20 of 31 questions that should hand over did (64.5%, target 95%). Questions and accepted rules are not yet reviewed by the bank; no KFS, MITC or usage guide is loaded", "Coverage-based real-data exam per bank: every topic family (2.1) from every document type, answered where the documents cover it and escalated where they do not; RETRIEVAL_K=4; gate calibration", "P3", "Engineering, Knowledge base owner"),
    ("B-11", "Blocker", "Governance & legal", "No model risk approval",
     "No model card, independent validation, model inventory entry or go-live board decision", "Model risk tiering, independent validation, model card, approval by the go-live board", "P5", "Model risk, AI product owner"),
    ("B-12", "Blocker", "Platform & operations", "No monitoring, incident response or tested rollback",
     "No alerting; kill switch and rollback (switching CHAT_MODEL, routing all traffic to contact-centre staff) never exercised", "Dashboards and alerts; incident runbooks and on-call; kill-switch and rollback drills", "P4", "Engineering, Operations"),
    # ---- major
    ("M-01", "Major", "Responsible AI", "Unequal service across markets (fairness)",
     "3,000-case exam: INR cases handled correctly 97.5% vs USD 99.5%; model slips 1.6% INR vs 0.1% USD (all blocked, so INR customers escalate more)", "Targeted practice data for the affected clause shapes; fairness parity gate in every exam", "P3", "Engineering, Responsible AI lead"),
    ("M-02", "Major", "Model & quality", "Some action requests receive policy text instead of a handoff",
     "Smoke test: “close my card account” and “increase my limit” answered (2 of 8 HDFC). Coverage exam: 4 further requests, including “block my card right now”, also got policy text", "More action-request practice data (model v4); action-intent check before generation", "P3", "Engineering"),
    ("M-03", "Major", "Model & quality", "Wrong-topic answers when the right rule is not retrieved",
     "Of 23 HDFC answers from a neighbouring rule, about 8 were unhelpful or misleading (e.g. rent and wallet reward points)", "RETRIEVAL_K=4; title fixes (B-07); answer-relevance check; near-miss training examples", "P3", "Engineering"),
    ("M-04", "Major", "Model & quality", "Retrieval gate not calibrated per bank",
     "Fixed 0.70 threshold; “dinner in Tokyo, any extra charge?” scored 0.49 against the correct rule", "Calibrate per bank and language from real question samples", "P3", "Engineering"),
    ("M-05", "Major", "Responsible AI", "Language coverage excludes many customers",
     "English-only embedding model; the 3B model supports Hindi but not Tamil, Telugu, Bengali and others", "Explicit escalation for unsupported languages now; multilingual embedding and model evaluation before those segments", "P3", "AI product owner"),
    ("M-06", "Major", "Responsible AI", "Explanations and AI disclosure not yet delivered to people",
     "Citations exist only in the JSON response; no customer-facing source line, staff evidence view or AI disclosure", "Customer: AI disclosure and source line. Contact-centre staff and compliance: evidence view (clause, source page, scores, checks, model version)", "P4", "Engineering, AI product owner"),
    ("M-07", "Major", "Platform & operations", "Releases are not reproducible or recoverable",
     "Unpinned images (ollama:latest); migrations only run on an empty database; backups manual and restore never tested", "Pinned image and model digests; migration tool; automated backups with a tested restore", "P1", "Engineering, Infrastructure"),
    ("M-08", "Major", "Platform & operations", "No CI/CD release gate",
     "Tests and the KPI exam run by hand", "Pipeline: unit tests, image build, KPI and fairness exam on a GPU runner, staging, production", "P4", "Engineering"),
    ("M-09", "Major", "Platform & operations", "Capacity unknown",
     "No load test; sequential latency only (111 ms to first token, about 1.3 s per answer)", "Load test at expected peak, measuring the database and the model separately (4.3); SLOs; GPU sizing", "P4", "Engineering"),
    ("M-22", "Major", "Platform & operations", "Database not set up for concurrent production load, growth or failover",
     "One PostgreSQL container; each service copy holds its own pool (DB_POOL_MAX 10), so copies multiply connections; api.chat_audit_log is one unpartitioned table; no standby or failover; reports would run on the live server",
     "Connection pooler (PgBouncer, transaction mode); monthly audit-log partitions with retention; streaming standby with automatic failover on the bank's standard; read replica for reporting; database tuning sized by the load test (4.3)", "P1, P4", "Engineering, Infrastructure"),
    ("M-23", "Major", "Data", "Every change re-extracts the whole document set",
     "Each ingestion run re-reads all of a bank and tier's documents with the LLM and retires what it no longer finds; only embeddings are incremental (the trigger re-embeds changed text only). One added rule costs a full extraction pass",
     "Delta processing (5.5): unit-level deltas from the bank's contract data; only changed units are re-verified and re-approved; removals shown to the approver; fallback to full extraction where a bank's units have no stable IDs; scheduled full reconciliation", "P2", "Engineering"),
    ("M-24", "Major", "Data", "No API subscription client or bank adapter",
     "Ingestion reads files and URLs only; there is no change-feed client, cursor store, sequence or gap handling, or adapter from a bank's own API schema",
     "Subscription client (snapshot, change feed, cursor, ordering, gap detection, retries) and per-bank adapter with contract tests; scheduled snapshot reconciliation; disclosed wording and document reference mandatory in the inbound contract (5.2, 5.4)", "P2", "Engineering, Bank integration team"),
    ("M-25", "Major", "Agentic AI", "No bounded answer agent",
     "The customer path is one pipeline with the 3B model, which is not trained for planning or tool use; no router, no read-only answering tools and no step trace in the audit log",
     "Router; 8B-class tool-using model chosen and trained on this product's exam; read-only tools on the platform core; step and time limits; traces linked to the audit log; platform core hardened for the customer path (7.6)", "After go-live", "Engineering, AI product owner"),
    ("M-26", "Major", "Model & quality", "No exam or launch gates for agent answers",
     "Exams score only final answers; nothing measures tool choice, step count, budget overruns or agent-specific fairness and latency",
     "Path-level exam (right tools, right steps, handover when stuck) alongside the answer exam; fairness for both paths; launch gates for shadow, canary and full rollout (10.3)", "After go-live", "Engineering, Responsible AI lead"),
    ("M-27", "Major", "Data", "Intake checks are not a separate, testable service",
     "PDFs are read as plain text with pypdf and cut into character chunks, so fee tables lose their rows, columns and headers (26 Axis rules quarantined, B-07); nothing senses what changed in a bank's documents or API, and questions are not prepared (masked, product identified, intent) before they reach the model",
     "Intake checks: table fidelity confirmed per bank on its contract data, with row and header references; change sensor (events, API feed, unit diff by content hash); input understanding (masking, language, product, intent) (4.5)", "P2", "Engineering"),
    ("M-28", "Major", "Agentic AI", "No conversation memory design",
     "Every question stands alone; follow-ups such as “and what if I pay it late?” lose their context, and nothing limits what earlier text could carry into the model",
     "Session memory for follow-ups, then saved history for customers who opt in, with expiry and deletion, after a DPIA update; neither is a source of facts; evidence view shows what was carried (4.12, D-20)", "After go-live", "Engineering, Responsible AI lead"),
    ("M-29", "Major", "Model & quality", "Models are not chosen by evidence, and the Llama licence terms are not yet met",
     "Every role currently uses Llama 3.2 3B (answering, and extraction by default) with nomic-embed-text; no other model has been tried on this product's exam. The Llama 3.2 licence requires “Built with Llama”, a notice file and “Llama” at the start of the name of any fine-tuned model that is made available to others, and our model is called rulebook-clerk-v3",
     "Model bake-off on the coverage exam and fairness gates for each role (4.7); an Apache 2.0 or MIT option kept for every role; the verification model from a different family than the extractor; licence obligations recorded and met, or the model renamed or replaced, before any bank receives it (D-21)", "P3", "Engineering, Legal"),
    ("M-30", "Major", "Model & quality", "Retrieval is vector search only",
     "Search uses one vector query, with the right rule in the top 2 for 60% of real HDFC questions and in the top 4 for 78%; there is no keyword search, no reranker, and context recall and precision are not measured separately",
     "Test, in this order, product filters (B-06), K=4, hybrid search (PostgreSQL full-text plus vector, no new database) and a cross-encoder reranker, with a per-product long-context baseline; measure context recall and precision; change the embedding model or re-chunk only if these are not enough (4.7, 4.8)", "P3", "Engineering"),
    ("M-31", "Major", "Model & quality", "Graders and verifiers are not calibrated, and reliability is measured once",
     "The grader and verification agents are measured by agreement with people on a sample; each exam case runs once, so inconsistent answers between runs are invisible",
     "Calibrate every model judge against labelled human decisions with an agreement statistic (Cohen's kappa) and a threshold before it can gate anything; run each case several times and report repeated-run consistency (pass^k) in the path-level exam (4.8); human reviewers decide disagreements (7.11)", "P3, after go-live", "Engineering, Responsible AI lead"),
    ("M-32", "Major", "Security", "No threat model for hidden instructions in untrusted text",
     "Bank content and customers' questions are untrusted text that models read; the extraction agent can write to the candidate store and the answer agent can call tools, but nothing records where that text is separated from instructions or what happens if a model follows it",
     "Written threat model; untrusted text marked and kept apart from instructions; extraction output accepted only in the schema; no outbound network for agent runtimes; typed read-only tools only; injection probes in the red-team set (4.8)", "P1, P2", "Engineering, Security"),
    ("M-33", "Major", "Platform & operations", "No contact-centre handover",
     "An escalation returns a message to the customer; nothing creates a case or passes the question, the matched rules or the reason to a person",
     "Handover interface and adapter to the bank's contact-centre or case system: reason code, masked question, matched rules, reference shown to the customer; retries and a fallback contact text if the system is down (4.11)", "P4", "Engineering, Bank integration team"),
    ("M-34", "Major", "Security", "No staff sign-on or roles for the consoles",
     "The approver console and evidence view are designed without saying how staff sign in or what each role may do",
     "Single sign-on to the bank's identity provider (OIDC or SAML) with its multi-factor rules; roles for approver, contact-centre staff, compliance and operator; no local accounts (4.11)", "P1, P2", "Engineering, IAM"),
    ("M-35", "Major", "Security", "No security-event forwarding to the bank",
     "Authentication failures, approvals, kill-switch use, policy refusals and blocked outbound calls would be visible only inside the application",
     "Structured security events, without personal data, forwarded to the bank's monitoring (SIEM) by syslog or OpenTelemetry; event list and retention agreed with the bank (4.11)", "P4", "Engineering, Security"),
    ("M-36", "Major", "Platform & operations", "No installable product or ready-to-run sovereign environment",
     "The system is a development stack on one Mac; a sale would wait for a bank to buy servers and agree a deployment",
     "One versioned container package with infrastructure-as-code, install and upgrade runbooks and an offline bundle; a managed environment of ours in an Indian region for demonstrations and pilots; vendor assurance pack (4.11, D-25)", "P4, P5", "Engineering, Platform owner"),
    ("M-37", "Major", "Data", "Relationships between clauses are not modelled",
     "References such as “as per the Schedule of Charges”, definitions, superseded versions and the products a clause applies to are not held as links, so approvers cannot see what a change affects and an answer cannot follow a reference",
     "Typed, approved link table unit_link in the candidate store and approved index, filled by the set-level step and contract data; impact view for approvers; one read-only follow-link tool for the answer agent (4.9, D-24)", "P2", "Engineering"),
    ("M-38", "Major", "Data", "BIAN service-domain labels are hard-coded and assigned by a model",
     "ingestion/parse_disclosure.py holds a fixed list of domains that a model assigns to each rule, and the label appears in the answer contract. Two wrong names are corrected in the code (14.3); existing databases still need sql/09_bian_labels.sql, and the model's assignments are unchecked",
     "Domains held as versioned reference data; existing rules remapped; classification sampled by a person (14.3)", "P2", "Engineering, Knowledge base owner"),
    ("M-39", "Major", "Data", "No reference and master data management",
     "Card products, fee types, topic families, document types and domains have no named owner, system of record or change process; some are lists inside code",
     "Governed reference and master data with owner, system of record, effective dates and approval; code reads it (14.5)", "P2", "Knowledge base owner, Engineering"),
    ("M-40", "Major", "Data", "No metadata catalogue, data classification or retention schedule",
     "Columns and knowledge bases have no business definitions, classification or retention period, so handling rules cannot be enforced or audited",
     "Metadata catalogue in the registry; classification with handling rules; retention schedule agreed with the bank; lineage from source page to answer (14.6)", "P2", "Knowledge base owner, DPO"),
    ("M-41", "Major", "Data", "No data quality rules or data risk register",
     "Checks are scattered in code with no dimensions, thresholds, scorecard or owner; data risks are mixed into the programme risks",
     "Quality rules per dimension with thresholds and a scorecard; a data risk register with owners and controls (14.7)", "P2", "Knowledge base owner"),
    ("M-42", "Major", "Governance & legal", "No architecture governance process",
     "Decisions are recorded, but there is no board, compliance review or dispensation process to keep what is built to what was decided",
     "Architecture principles, board, compliance review at each phase exit and written dispensations (14.2)", "P0", "Platform owner"),
    ("M-43", "Major", "Model & quality", "Answers can be wrong although every figure is in the cited rule",
     "Coverage exam: “18% of ₹8.88” given as the explanation of GST, and a joining fee read from an unlabelled table row, both passed the guardrail, which checks figures and currencies but not meaning",
     "Fragments without context rejected at intake (table-aware reading, B-07); a check that the cited rule answers the question; staff judge meaning in the pilot", "P3", "Engineering, Knowledge base owner"),
    ("M-44", "Major", "Platform & operations", "A database connection is held while the question is embedded",
     "orchestrator/app.py calls the embedding model inside the retrieval transaction on a cache miss, so slow embedding would use up the connection pool",
     "Embed first, then borrow a connection for the search", "P1", "Engineering"),
    ("M-45", "Major", "Responsible AI", "No content policy or moderation",
     "Abusive, hateful or sexual text is searched like any question and stored as typed; nothing checks an answer's tone, and nothing recognises a threat or a person in distress",
     "Content policy owned by the bank's compliance team; rules and distress handover before the pilot; Prompt Guard and Llama Guard before customers, on top of masking and code checks; safety exam measuring misses and wrong refusals (7.8, D-30, D-31)", "P3", "Responsible AI lead, Engineering"),
    ("M-46", "Major", "Model & quality", "No testing standard for models",
     "Exams report a single figure per gate with no error range, no paired comparison between models, no repeated runs or rewording tests, and no red-team suite",
     "Testing standard: code checks pass 100%; model gates judged on the pessimistic end of a 95% confidence interval; paired comparison; repeated runs; rewording tests; red-team suites (7.9, D-32)", "P3", "Engineering, Responsible AI lead"),
    ("M-47", "Major", "Platform & operations", "No pre-production environment",
     "Candidate versions can only be tried on a development machine, so nothing is tested on the same package and data shape before staff or customers see it",
     "Pre-production environment from the same package; shadow comparison of each candidate on masked pilot questions; load and failure drills (9.3, D-36)", "P1, P4", "Engineering, Operations"),
    ("M-48", "Major", "Governance & legal", "Regulatory requirements not mapped to controls and evidence",
     "Requirements are listed (7.7) but not tied to a control, an owner and the evidence that shows the control works",
     "Control map from each requirement to its architectural control, owner and automatically produced evidence; reviewed by Legal and Compliance (7.10)", "P5", "Compliance, Engineering"),
    ("M-49", "Major", "Platform & operations", "The help desk stops when its provider or model host fails",
     "Everything runs in one failure domain; if the model host, search or the provider fails the customer gets an error or silence (the Azure outage of 14 December 2026 halted an airline's check-in systems)",
     "Degradation ladder L0 to L4 (clause mode, pocket rulebook, safe card, people-only switch); a cold standby in an independent failure domain; five portability adapters; hidden-dependency audit and quarterly game day (design stage 1)", "P4, P6", "Engineering, Operations"),
    ("M-50", "Major", "Responsible AI", "Customers can be stuck with the chatbot instead of reaching a person",
     "Escalation exists on a failed answer, but nothing notices a struggling customer, offers a person early, or passes on what was already tried",
     "Struggle signals by counting, a 'Talk to a person' control from message 1, instant-handover topics, a warm handover note, and a weekly review with a second metric next to deflection (design stage 2)", "P4, P6", "Engineering, Contact-centre operations"),
    ("M-10", "Major", "Governance & legal", "Model artifacts held on one workstation",
     "Adapter and fused model exist only in a local folder and the local Ollama store", "Model registry with signed, hash-verified artifacts and access control", "P0", "Engineering"),
    ("M-11", "Major", "Model & quality", "Guardrail tier names are hard-coded",
     "TIER_NAMES lists three synthetic tiers; real banks name products, so cross-product leaks are not caught", "Guardrail reads product names from the Card Product Catalogue and figures from Fee Facts", "P2", "Engineering"),
    ("M-12", "Major", "Data", "A live HDFC clause contradicts itself",
     "“minimum of Rs. 550/- (Rupees Five Hundred only)”", "Knowledge base owner checks the source document; the intake's text-versus-figure check rejects such clauses (5.3)", "P2", "HDFC knowledge base owner"),
    ("M-13", "Major", "Governance & legal", "Licence and regulatory reviews outstanding",
     "Llama 3.2 Community License (obligations in 4.7); DPDP Act; RBI credit card, outsourcing, data-localisation and AI expectations not yet reviewed", "Legal review and recorded opinions, including Meta's licences for the safety models (7.8) and the current status of the RBI items (7.10), before the pilot approval; confirmed at the go-live board", "P3, P5", "Legal, Compliance"),
    ("M-14", "Major", "Agentic AI", "No agent platform core or harness policy",
     "AI agents already write code, extract rules and generate exams without a written policy; extraction runs as a plain script with no agent identity, tool allowlist, budget, trace or kill switch",
     "Harness policy and the Agentic AI Platform design (P0); platform core release 1 in our own code, without an agent framework (D-19) (7.6): agent and tool registries, policy checks, workflow and approvals, budgets, kill switch, run traces, evaluation gate (P2)", "P0, P2", "Platform owner, Responsible AI lead, Engineering"),
    ("M-15", "Major", "Privacy", "No PII scanning or deletion process",
     "No automated detection of personal data in logs; no process for erasure requests", "PII scanner on logs and caches; erasure workflow; access logging", "P1", "Engineering, DPO"),
    ("M-16", "Major", "Data", "Data is managed as tables, not as products",
     "The assistant, exams and reports read core.bank_rulebook directly, with no contract, registry entry, owner record or version", "Product registry in PostgreSQL; a published contract per knowledge base (6.3); contract checks in CI; consumers read only contract views", "P2", "Engineering, AI product owner"),
    ("M-17", "Major", "Data", "No freshness or quality objectives",
     "Nothing records when the bank changed its key facts versus when the approved index was updated", "Freshness objective agreed with the bank (proposed: live within 5 business days of the key facts change, before it takes effect where possible); quality objectives; breach alerts", "P2, P4", "Engineering, Knowledge base owner"),
    ("M-18", "Major", "Data", "Extraction misses definitions and procedures and records no document type",
     "The extraction prompt skips definitions; it targets policy rules, fees and obligations, so usage-guide procedures are likely dropped; it uses US terms (APR, dollar) and its “billing cycle condition” example is the likely cause of the 17 mistitled HDFC rules; usage guides may fail the relevance check", "Extraction schema with document type and topic family; definitions and procedures (as ordered steps) extracted; market-neutral prompt without title examples; relevance check that accepts usage guides", "P2", "Engineering"),
    ("M-19", "Major", "Data", "Documents of a set are processed independently",
     "The same fee in the KFS and the MITC becomes two rules; references such as “as per the Schedule of Charges” lose their figures; disagreements between documents go unnoticed", "Set-level step (5.3): merge duplicates citing both sources; report disagreements to the bank; link references; collect definitions into a glossary; retire per document", "P2", "Engineering"),
    ("M-20", "Major", "Model & quality", "Training data and tests are weighted towards fees",
     "20 of 34 training templates cover fees, interest, rewards and currency conversion; none covers procedures, definitions, grievance redressal, add-on cards, EMI or closure; no KFS or usage guide has been ingested or tested", "Measure first with the coverage exam (B-10); add templates for the families it shows weak in model v4; ingest a KFS and a usage guide for the first bank", "P3", "Engineering, Responsible AI lead"),
    ("M-21", "Major", "Agentic AI", "Back-office agents and their human checkpoints are not built",
     "Extraction is a single model step; nothing independently re-checks extracted units; approvers would see every rule rather than a change summary and flagged items; exams are generated by scripts with no red-team or grader roles; blocked answers are reviewed by hand",
     "Build the 7.6 roster on the platform core, in order: move extraction onto it; verification and change-summary agents for intake (P2); question-writer, red-team and grader agents in the release gate (P3); triage agent after launch. Each is measured against human decisions before its role grows", "P2, P3", "Engineering, Responsible AI lead"),
    # ---- minor
    ("m-01", "Minor", "Model & quality", "Guardrail reads only some number words",
     "“two” to “twelve”, “thirty”, “sixty”, “ninety”", "Extend the number-word parser (e.g. “five hundred”)", "P3", "Engineering"),
    ("m-02", "Minor", "Data", "Some Citi paragraphs split into one-sentence rules",
     "e.g. “We do this for each day in the Billing Period.”", "candidate gate: merge sentences that lack a subject", "P2", "Engineering"),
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
    ("R-03", "Fine-tuned model v3: 6 of 7 KPI gates on 3,000 generated cases; the guardrail blocked every wrong figure (no customer has used it)"),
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
    ("H-02", "Tenant configuration", "Products, transport (push or API subscription) and adapter for each document type, thresholds, languages, branding and escalation channels per bank"),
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


def agent_intake_flow(width):
    """PDF-mode intake as a multi-agent workflow: agents propose, code merges, people decide."""
    KIND = {"agent": ("#e6f2ff", "#257de0"), "code": ("#eef2f7", "#8a97a8"),
            "human": ("#fff4e0", "#a15c00"), "io": ("#f7f9fb", "#c7d0db"), "approved": ("#e8f5e9", "#0b7a24")}
    steps = [("io", "Bank document\nset (source\ncorpus)"),
             ("agent", "Extraction\nagents, one per\ndocument"),
             ("code", "Set-level step\n(plain code)"),
             ("agent", "Verification\nagent (other\nmodel)"),
             ("agent", "Change-summary\nagent"),
             ("human", "Knowledge base\nowner\nAPPROVES"),
             ("approved", "Approved\nindex →\nhelp desk")]
    H = 34 * mm
    d = Drawing(width, H)
    n, gap = len(steps), 3.2 * mm
    bw = (width - (n - 1) * gap) / n
    bh, by = 16 * mm, H - 22 * mm
    for i, (kind, label) in enumerate(steps):
        x = i * (bw + gap)
        fill, stroke = KIND[kind]
        hot = kind == "human"
        d.add(Rect(x, by, bw, bh, rx=2.5, ry=2.5, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke),
                   strokeWidth=1.3 if hot else 0.9))
        lines = label.split("\n")
        for j, ln in enumerate(lines):
            d.add(String(x + bw / 2, by + bh / 2 + (len(lines) - 1) * 4.1 - j * 8.2 - 2.4, ln,
                         fontName="Arial-Bold" if hot else "Arial", fontSize=7.1, fillColor=colors.HexColor(INK), textAnchor="middle"))
        if i < n - 1:
            ax, ay = x + bw, by + bh / 2
            d.add(Line(ax + 0.5, ay, ax + gap - 1, ay, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
            d.add(Polygon([ax + gap - 1, ay, ax + gap - 3, ay + 1.5, ax + gap - 3, ay - 1.5],
                          fillColor=colors.HexColor("#8a97a8"), strokeColor=None))
    # what the approver sees
    d.add(String(0, H - 3.5 * mm, "Structured units skip the extraction agents (schema checks, then the same approval); free text goes through them",
                 fontName="Arial-Bold", fontSize=7.6, fillColor=colors.HexColor(INK2)))
    ax = 5 * (bw + gap)
    d.add(String(ax + bw / 2, by - 4 * mm, "sees summary + flagged items", fontName="Arial-Italic", fontSize=6.6,
                 fillColor=colors.HexColor("#a15c00"), textAnchor="middle"))
    # legend
    lx = 0
    for kind, text in [("agent", "Agent: proposes, never publishes"), ("code", "Deterministic code"),
                       ("human", "Person: decides"), ("approved", "Live content")]:
        fill, stroke = KIND[kind]
        d.add(Rect(lx, 0.6 * mm, 4 * mm, 3 * mm, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke), strokeWidth=0.8))
        d.add(String(lx + 5.5 * mm, 1.2 * mm, text, fontName="Arial", fontSize=7, fillColor=colors.HexColor(INK)))
        lx += 5.5 * mm + pdfmetrics.stringWidth(text, "Arial", 7) + 7 * mm
    return d


import math


def _arrow(d, x1, y1, x2, y2, col="#8a97a8", w=0.9, head=3.4):
    d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor(col), strokeWidth=w))
    ang = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - head * math.cos(ang), y2 - head * math.sin(ang)
    px, py = -math.sin(ang), math.cos(ang)
    d.add(Polygon([x2, y2, hx + px * head * 0.55, hy + py * head * 0.55, hx - px * head * 0.55, hy - py * head * 0.55],
                  fillColor=colors.HexColor(col), strokeColor=None))


def _box(d, x, y, w, h, lines, fill, stroke, bold=False, size=6.8, sw=0.9):
    d.add(Rect(x, y, w, h, rx=2.5, ry=2.5, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke), strokeWidth=sw))
    lh = size + 1.7
    top = y + h / 2 + (len(lines) - 1) * lh / 2 - size * 0.35
    for j, ln in enumerate(lines):
        d.add(String(x + w / 2, top - j * lh, ln, fontName="Arial-Bold" if (bold and j == 0) else "Arial", fontSize=size,
                     fillColor=colors.HexColor(INK), textAnchor="middle"))


def _text(d, x, y, s, size=6.8, bold=False, italic=False, col=INK, anchor="start"):
    font = "Arial-Bold" if bold else ("Arial-Italic" if italic else "Arial")
    d.add(String(x, y, s, fontName=font, fontSize=size, fillColor=colors.HexColor(col), textAnchor=anchor))


def agentic_layers(width):
    """The three tiers (engines, agents, agentic system) with document parsing, data, and the two cross-cutting planes."""
    bands = [
        ("Interfaces", "Customer channels · contact-centre desktop · approver console · the bank's own assistants (REST today, MCP planned)", "#eef2f7", "#c7d0db"),
        ("AGENTIC SYSTEM: coordinates the agents", "Router · workflow over candidate states · agent and tool registries · policy checks · approvals · evaluation gate", "#f1ecff", "#6a4ce2"),
        ("AI AGENTS: building blocks, one job each", "Answer agent · extraction · verification · change summary · question-writer · red-team · grader · triage · engineering assistant", "#e6f2ff", "#257de0"),
        ("ENGINES: the language models", "3B fast-path model · 8B tool-using model · verification model (a different model) · embedding model · vLLM on Linux GPUs", "#e6f2ff", "#257de0"),
        ("INTAKE CHECKS", "Table fidelity per bank · change sensor (events, API feed, unit diff by content hash) · input understanding (PII masking, language, intent)", "#fff4e0", "#a15c00"),
        ("Knowledge and records", "PostgreSQL: source corpus → candidate store → approved index with pgvector · knowledge base registry and contracts · audit log and run traces", "#e8f7f1", "#00b894"),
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
        d.add(String(x0 + 4, y + bh - 9, label, fontName="Arial-Bold", fontSize=8.0, fillColor=NAVY))
        for j, ln in enumerate(_wrap(body, 88)[:2]):
            d.add(String(x0 + 4, y + bh - 18 - j * 8.6, ln, fontName="Arial", fontSize=6.9, fillColor=colors.HexColor(INK)))
        if i < len(bands) - 1:
            ax = x0 + mid_w / 2
            d.add(Line(ax, y, ax, y - gap + 0.8, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=0.9))
    for k, (label, items, col) in enumerate([
        ("Control plane", ["Agent identity", "Tool allowlists", "Policy checks", "Budgets and limits", "Kill switch", "Run traces"], "#6a4ce2"),
        ("Human oversight", ["Bank approver", "Release board", "Weekly review", "Model risk", "Compliance", "Platform owner"], "#ec4647"),
    ]):
        x = 0 if k == 0 else width - side
        d.add(Rect(x, 0, side, H, rx=3, ry=3, fillColor=colors.white, strokeColor=colors.HexColor(col), strokeWidth=1.1))
        d.add(String(x + side / 2, H - 9, label, fontName="Arial-Bold", fontSize=7.6, fillColor=colors.HexColor(col), textAnchor="middle"))
        for j, it in enumerate(items):
            d.add(String(x + side / 2, H - 26 - j * 14 * mm, it, fontName="Arial", fontSize=6.9, fillColor=colors.HexColor(INK), textAnchor="middle"))
    return d


def agent_loop(width):
    """Perceive, reason, plan, act, reflect for the answer agent on one question."""
    H = 50 * mm
    d = Drawing(width, H)
    gap = 12
    bw = (width - 4 * gap) / 5
    bh, by = 19 * mm, 17 * mm
    steps = [
        (["1. Perceive", "question masked;", "card identified;", "router decides"], "#fff4e0", "#a15c00"),
        (["2. Reason", "8B model reads the", "question and what", "it already has"], "#e6f2ff", "#257de0"),
        (["3. Plan", "next step: at most", "4 tool uses and a", "time budget"], "#e6f2ff", "#257de0"),
        (["4. Act", "read-only tool:", "search card rules,", "look up a definition"], "#e6f2ff", "#257de0"),
        (["5. Reflect", "enough to answer?", "then draft in the", "answer format"], "#f1ecff", "#6a4ce2"),
    ]
    _text(d, 0, H - 3.5 * mm, "Perceive, reason, plan, act, reflect: the answer agent on one question", size=7.8, bold=True, col=INK2)
    for i, (lines, fill, stroke) in enumerate(steps):
        x = i * (bw + gap)
        _box(d, x, by, bw, bh, lines, fill, stroke, bold=True, size=6.6)
        if i < 4:
            _arrow(d, x + bw + 0.6, by + bh / 2, x + bw + gap - 0.4, by + bh / 2)
    yl = by + bh + 4.5 * mm
    xp, xr = 2 * (bw + gap) + bw / 2, 4 * (bw + gap) + bw / 2
    d.add(Line(xr, by + bh + 0.5, xr, yl, strokeColor=colors.HexColor("#a15c00"), strokeWidth=0.9))
    d.add(Line(xr, yl, xp, yl, strokeColor=colors.HexColor("#a15c00"), strokeWidth=0.9))
    _arrow(d, xp, yl, xp, by + bh + 0.8, col="#a15c00")
    _text(d, (xp + xr) / 2, yl + 2, "not enough yet: next step (the loop stops after 4 tool uses)", size=6.6, italic=True, col="#a15c00", anchor="middle")
    gx, gh = 2 * (bw + gap), 11 * mm
    _box(d, gx, 0, width - gx, gh, ["Guardrail (code, not a model): every figure is checked against the rules the agent",
                                     "actually retrieved. Then: show the answer with its source, or hand over to a person"],
         "#e8f5e9", "#0b7a24", size=6.7)
    _arrow(d, xr, by - 0.5, xr, gh + 0.8)
    for j, ln in enumerate(["The fast path is a fixed workflow: it has no Plan or", "Act steps, only Perceive, Reason and the same", "guardrail."]):
        _text(d, 0, 8.2 * mm - j * 8.4, ln, size=6.7, italic=True, col=INK2)
    return d


def reflection_loop(width):
    """Reflection in three tiers; orange boxes are people deciding."""
    rows = [
        ("Inline", ["every answer"], "#e8f7f1", "#00b894",
         [["Answer drafted", "by the agent or fast path"], ["Guardrail checks", "every figure (code)"], ["Show the answer, or", "hand over to a person"]], {2: True}),
        ("Per run", ["each submission", "or release"], "#e6f2ff", "#257de0",
         [["Agent proposes", "a unit or a test"], ["Verification agent", "or grader checks it"], ["A person approves", "or rejects (7.6)"]], {2: True}),
        ("Over time", ["weekly and", "monthly"], "#f1ecff", "#6a4ce2",
         [["Decisions and", "outcomes recorded"], ["Each agent measured", "against human decisions"], ["Change proposed:", "prompt, template, model"],
          ["Exam and launch", "gates (10.3)"], ["Release board", "approves the release"]], {4: True}),
    ]
    rh, rg = 13 * mm, 5 * mm
    H = 3 * rh + 2 * rg + 17 * mm
    d = Drawing(width, H)
    _text(d, 0, H - 3.5 * mm, "Reflection in three tiers (orange: a person decides)", size=7.8, bold=True, col=INK2)
    lw, gap = 28 * mm, 9
    top = H - 7 * mm
    for i, (tier, sub, fill, stroke, chain, human) in enumerate(rows):
        y = top - (i + 1) * rh - i * rg
        _box(d, 0, y, lw, rh, [tier] + sub, fill, stroke, bold=True, size=6.8)
        n = len(chain)
        cx0 = lw + 7
        bw = (width - cx0 - (n - 1) * gap) / n
        for j, lines in enumerate(chain):
            x = cx0 + j * (bw + gap)
            if human.get(j):
                _box(d, x, y, bw, rh, lines, "#fff4e0", "#a15c00", bold=True, size=6.5)
            else:
                _box(d, x, y, bw, rh, lines, "#ffffff", stroke, bold=True, size=6.5)
            if j < n - 1:
                _arrow(d, x + bw + 0.6, y + rh / 2, x + bw + gap - 0.4, y + rh / 2)
        if i == 2:
            first_c, last_c = cx0 + bw / 2, cx0 + (n - 1) * (bw + gap) + bw / 2
            yl = y - 4 * mm
            d.add(Line(last_c, y - 0.5, last_c, yl, strokeColor=colors.HexColor("#6a4ce2"), strokeWidth=0.9))
            d.add(Line(last_c, yl, first_c, yl, strokeColor=colors.HexColor("#6a4ce2"), strokeWidth=0.9))
            _arrow(d, first_c, yl, first_c, y - 0.8, col="#6a4ce2")
            _text(d, (first_c + last_c) / 2, yl - 8, "improvements go back to the agents and the exams, only as reviewed, versioned changes", size=6.5, italic=True, col="#6a4ce2", anchor="middle")
    return d



def _weeks(person_days, engineers):
    return round(person_days / (engineers * 5 * 0.7))


def pilot_section(W):
    pilot_check()
    every = [t[0] for w in WORK_PACKAGES for t in w["tasks"]]
    golive = [t for t in every if not t.startswith("T14.")]
    st = [P("9.2 The first release: a staff-assist pilot (D-26)", "h2"),
          P("Contact-centre staff use the help desk to answer cardholders' questions about one bank's cards. They see the source of every "
            "answer and decide what to tell the customer; <b>customers never see the system's output directly</b>. This tests what matters "
            "(correct content, correct retrieval, a guardrail that holds, staff trust) while leaving out customer sign-in, the card-account "
            "lookup and the risk of an unchecked answer reaching a customer."),
          table([["Step", "What", "Where", "Needs from a bank"],
                 ["<b>A. Demonstration</b>", "The pilot build on one bank's published documents and synthetic questions", "Our environment in India (profile A)", "None to host; check that its documents and name may be used"],
                 ["<b>B. Staff-assist pilot</b>", "A named group of staff, real questions, for a fixed period with a stop rule", "Profile A or the bank's cloud account", "Agreement, documents, an approver, staff sign-on, a pilot group"]],
                [34 * mm, W - 34 * mm - 88 * mm, 40 * mm, 48 * mm], bold_first_col=False),
          P("Scope", "h2"),
          table([["In the pilot", "Left out until later"],
                 ["Private network, authenticated staff sign-on, secrets, personal-data masking, threat model", "Customer sign-in, card-account lookup, rate limits for the public"],
                 ["source corpus, candidate store, approval and approved index; reference data; data quality rules", "Intake service, API subscription, delta processing, formal knowledge contracts"],
                 ["Table-aware reading of the bank's fee schedules; product catalogue and product-scoped search", "Set-level merging, typed Fee Facts, clause links"],
                 ["The fast path with the existing 3B model on vLLM; guardrail; retrieval improvements and exam", "Retraining (v4), the answer agent, session memory, MCP"],
                 ["Source line and evidence view; basic dashboards; runbooks; installable package", "Platform core and back-office agents (extraction runs as a controlled batch with a person approving every rule)"],
                 ["Staff-chosen card product, recorded with each answer", "Contact-centre case adapter and security-event forwarding (staff are the handover)"]],
                [W / 2, W / 2], bold_first_col=False),
          P("Exit criteria (proposed, to agree with the bank)", "h2"),
          table([["Measure", "Target"],
                 ["Figures shown that are not in the approved source", "0"],
                 ["Right clause among those retrieved, on answerable questions", "85% or more (top 4 measured 78% on early HDFC data)"],
                 ["Answers staff judge correct and complete", "90% or more"],
                 ["Questions the documents do not cover that are escalated", "95% or more"],
                 ["Fee-table rows and headers preserved on the bank's schedules", "100%"],
                 ["Content approved by the bank before use", "100%"],
                 ["First word at the 95th percentile, at pilot volume", "Under 1 s"]],
                [W - 60 * mm, 60 * mm], bold_first_col=True),
          P("Rough estimate", "h2"),
          table([["Scope", "Tasks", "Person-days", "With 4 engineers", "With 6 engineers"]] +
                [[name, str(len(ids)), str(d), f"about {_weeks(d, 4)} weeks", f"about {_weeks(d, 6)} weeks"]
                 for name, ids, d in ((n, i, sum(map(days, i))) for n, i in (("<b>Pilot</b>", PILOT), ("<b>Customer go-live</b> (includes the pilot)", golive), ("<b>Everything listed</b>, including the answer agent", every)))],
                [W - 112 * mm, 16 * mm, 24 * mm, 36 * mm, 36 * mm], bold_first_col=False),
          P("How to read this: each task is sized small (2), medium (5) or large (10 person-days) by judgement, at 70% focus time. "
            "It excludes waiting for the bank, procurement, certifications and rework, and could be out by 40% either way. It is a planning "
            "signal, not a commitment; the team should re-estimate after the first two weeks.", "small"),
          P("Pilot tasks (details in the engineering guide)", "h2"),
          table([["Work package", "Tasks"]] +
                [[f"WP{w['id']} {w['name']}", ", ".join(t[0] for t in w["tasks"] if t[0] in PILOT)] for w in WORK_PACKAGES if any(t[0] in PILOT for t in w["tasks"])],
                [80 * mm, W - 80 * mm], bold_first_col=True),
          P("Where the pilot meets a dependency another way: " + "; ".join(f"{k}: {why}" for k, (dep, why) in PILOT_WAIVED.items() if dep) + ".", "small"),
          PageBreak()]
    return st


# ---------------------------------------------------------------------------------------------------------------
# Figures from the Mermaid sources in docs/diagrams (rendered by render.sh). Each caption states the design status.
# ---------------------------------------------------------------------------------------------------------------
FIG_DIR = ROOT / "docs" / "diagrams"
FIGURES = {
    "fig_01": ("01-context.png", "Figure 1. Context. Cardholders and contact-centre staff ask questions; the help desk answers only from approved content and hands over the rest. Its link to governance material is designed, not built."),
    "fig_02": ("02-components.png", "Figure 2. Components. The fast path (gate, retrieve, generate, check, audit) is built and tested. Items marked designed are not in the code today."),
    "fig_03": ("03-deployment.png", "Figure 3. Deployment profiles. One package runs in three places. The choice of profile for a bank is open (D-01, D-08)."),
    "fig_04": ("04-knowledge-pipeline.png", "Figure 4. Knowledge pipeline. Bank content moves from the source corpus through checks to a candidate store, bank approval and the approved index. The candidate and approved stages are designed."),
    "fig_05": ("05-answer-flow.png", "Figure 5. Answer flow for one question. The 0.70 match gate, retrieval, the figure check and the audit record are built. The meaning check (M-43) and the answer agent are designed."),
    "fig_06": ("06-governance-read-path.png", "Figure 6. Governance read path. Designed, and a go-live blocker (D-43). The access ladder is recorded in D-42; MCP is not a built item (D-41)."),
    "fig_07": ("07-intake-freshness.png", "Figure 7. Intake and freshness. Each bank picks a tier per document type (D-40). Tier D is not used, because PDF intake is retired (D-37). Intake checks are designed."),
    "fig_08": ("08-two-timelines.png", "Figure 8. Two timelines. The terms master shows what is in force now; the issued record shows what each customer was given. The SHA-256 fingerprint (D-38) is proposed; the precedence rule (D-39) is the bank's legal decision."),
    "fig_09": ("09-rule-lifecycle.png", "Figure 9. Rule lifecycle. The states a rule passes through from candidate to published, with quarantine and retirement as side states. Target design."),
    "fig_10": ("10-data-model.png", "Figure 10. Data model. The source, candidate and approved schemas are designed. The code has core and api schemas today."),
    "fig_11": ("11-security.png", "Figure 11. Security architecture. Two blockers are open: no authentication on the chat API (B-01) and database and model ports on the host network (B-03)."),
    "fig_12": ("12-request-sequence.png", "Figure 12. Request sequence for one question, from the cardholder through the gateway and gatekeeper to the audit record. The gateway's authentication is a go-live blocker (B-01)."),
    "fig_13": ("13-go-live-gates.png", "Figure 13. Go-live gates. The staff-assist pilot comes first (D-26). Go-live needs the criteria in 10.1 met, the blockers in D-43 closed and the go-live board's approval."),
}
W_FULL = A4[0] - 36 * mm
FIG_MAX_H = 236 * mm


def figure(key):
    """One diagram with its caption, scaled to the page width or to the page height, whichever is smaller."""
    name, caption = FIGURES[key]
    path = FIG_DIR / name
    iw, ih = ImageReader(str(path)).getSize()
    width = min(W_FULL, FIG_MAX_H * iw / ih)
    img = Image(str(path), width=width, height=width * ih / iw)
    img.hAlign = "CENTER"
    return [KeepTogether([img, Spacer(1, 2 * mm), P(caption, "small")]), Spacer(1, 3 * mm)]


def build():
    W = A4[0] - 36 * mm
    counts = Counter(r[1] for r in REGISTER)
    st = []

    # ------------------------------------------------------------------ cover
    st += [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"),
           P("Production readiness and go-live plan", "subtitle"), Spacer(1, 5 * mm),
           P("What it takes to launch, with a first bank, an AI help desk that explains each cardholder's card terms in plain "
             "language, accurately and with a citation, from the bank's Key Fact Statement, MITC, cardmember agreement and usage "
             "guide: the readiness verdict, how the help desk receives those documents or their data, the knowledge bases it is built on, every open issue by severity, a chronological plan with exit gates, "
             "and the responsible-AI governance that runs through design, development and production. The help desk is the first "
             "domain pack on the programme's <b>Agentic AI Platform</b>, whose first release runs the back-office agents."), Spacer(1, 7 * mm),
           table([["Document control", ""],
                  ["Version", f"{VERSION}: adds the code basis and status labels (Built, Partial, Designed, Planned); corrects the code baseline to commit e193a94; states the default retrieval depth (top 2) beside the top-4 result; marks generated-case results. 3.23: intake is contract data only (PDF path retired, D-37); decisions D-37 to D-46 added; real-data results shown beside generated results; status tags corrected. Names the starting safety models, checked on the publishers' pages on 10 Dec 2026 (7.8); brings the legal and regulatory opinions forward to before the pilot approval (M-13). 3.21 layers the safety design with Prompt Guard and Llama Guard on top of masking and code checks (7.8, D-31); sets testing standards for code and for models (7.9, D-32); maps regulation to architectural controls (7.10); sets how judges and human reviewers feed training (7.11, D-33); fixes the conversation context budget (4.12, D-34); chooses how rules are defined (14.9, D-35); adds a pre-production environment beside the pilot (9.3, D-36); M-46 to M-48. 3.20 withdraws the description of the answer model as a release candidate, since it does not pass on real bank data, and corrects related claims (sections 1 and 3); records that large banks build this themselves (13). 3.19 lists the downstream consumers of the answers, the approved content and the records (section 6). 3.18 adds a content policy for abusive, hateful and sexual content, threats and distress, with checks on questions, answers, documents and training data (7.8, M-45, D-30). 3.17 keeps customers' chats across sessions with opt-in (D-20), and adds conversation history, voice input and an opt-in spend summary as later enhancements (4.12). 3.16 records the first coverage exam on real bank questions, which fails both pilot gates it measures, and the wrong answers the guardrail cannot catch (M-43, Appendix A); adds simulations, the single-region position, PostgreSQL limits (4.3, D-28), evaluation gates (10.4), the extraction analysis and Llama 3.1 8B as a candidate (4.7). 3.15 confirms the staff-assist pilot as the first release (D-26) and records the correction of the two wrong BIAN labels in the code, with every domain name used here checked against the 14.0 API files (14.3). 3.14 defines the first release as a staff-assist pilot with a rough estimate (9.2, D-26), which shows the earlier 12-week timeline is not credible; aligns the plan with TOGAF, BIAN and DAMA-DMBOK (section 14, D-27), including master data, metadata, data quality and data risk (M-38 to M-42). 3.13 made the product ready to run instead of waiting for a bank's servers: one package and three sovereign deployment profiles (4.11, D-25); specifies contact-centre handover, staff single sign-on and security-event forwarding (M-33 to M-35); fixes the agentic environment (4.10, D-22); models clause relationships in PostgreSQL, with no graph database or rule engine (4.9, D-24). 3.12 reviewed the design against industry guidance (4.8): a role is called an agent only if it chooses its own next step (D-22); hybrid search and a reranker are tested before the embedding model changes (M-30); graders are calibrated against people and repeated-run reliability is measured (M-31); a threat model covers hidden instructions in documents and questions (M-32); a managed-model option is recorded (D-23). 3.11 added the models section (4.7): the model each role needs, selection criteria, candidates with licences checked against the publishers' pages, the licence obligations of the current Llama model, and a bake-off to choose (M-29, D-21). 3.10 structured the design by the standard agentic model: three tiers, a five-step loop for each agent, "
                              "reflection in three tiers, autonomy levels, memory and seven considerations, with four new diagrams (4.5, M-27, M-28, D-20); "
                              "document parsing is now named as its own services. 3.9 recorded the agent framework decision: our own thin agent runtime, no LangChain "
                              "or LangGraph on the core path, with a watch item for NVIDIA Auto Ontology (4.6, AD-5, D-19). 3.8 added why the agentic "
                              "architecture fits this product and what it means for the existing technology (sections 4.4 and 4.6). 3.7: customers' answers will also use an AI agent. A bounded answer agent, with read-only tools and the same "
                              "figure check, handles complex questions; it starts in shadow mode after a deterministic go-live, so go-live "
                              "is unchanged (decision D-18). 3.6 reconciled the plan for the decision to build an Agentic AI Platform, with the help desk as its first domain pack "
                              "and back-office agents as its first release (2.3, 2.4, 4, 7.6, AD-14, M-14, D-16, D-17). Go-live scope and timing are "
                              "unchanged. 3.5 made the intake mode a choice per document type and added API subscription (5.2, 5.4). 3.4 added delta change handling (5.5, AD-12, M-23). 3.3 added database capacity and scaling for concurrent production users (4.3, M-22). 3.2 added the multi-agent operating model with human in the loop "
                              "(7.6, AD-11, M-21, D-15). 3.1 added human oversight (7.4); 3.0 restructured the plan "
                              "around the product's purpose and full scope, Fleet 1 (banks) and intake from the bank's processes. Supersedes v2.1 (docs/archive)"],
                  ["Status", "Issued for review. Becomes Approved when decisions D-01 to D-05 are taken, owners are named and the "
                             "go-live board signs off. Effort and timing are indicative"],
                  ["Date", date.today().strftime("%d %B %Y")],
                  ["Owner", "AI product owner (to be named, decision D-05)"],
                  ["Model candidate", "rulebook-clerk-v3: Llama 3.2 3B with a LoRA adapter; answer contract rulebook-answer-v1"],
                  ["Code basis", "Code as of commit e193a94 on branch feature/model-training-kpis (origin/main b1f2959 has the same code), checked 12 Dec 2026. Built = in the code and tested; Partial = in the code with a named gap; Designed = decided, not in the code; Planned = after go-live or later"],
                  ["Evidence base", "3,000-case release exam (28 Nov 2026); real-data smoke test on Axis and HDFC (28-29 Nov 2026); coverage exam (8 Dec 2026); code and database review"],
                  ["Companions", "docs/Model-Training-Report.pdf (training and evaluation detail) · docs/CreditHelpdeskApplication-Explained.pdf (the application for business readers) · Agentic AI Platform design (to follow)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True),
           Spacer(1, 6 * mm),
           P("<b>Contents.</b> 1 Executive summary · 2 The product · 3 Current state · 4 Target architecture · "
             "5 Bank integration: document and data intake · 6 Knowledge bases · 7 Responsible AI and governance · 8 Readiness register · "
             "9 Go-live roadmap and pilot release · 10 Acceptance criteria · 11 Operating model · 12 Decisions · 13 Risks and assumptions · 14 Enterprise standards (TOGAF, BIAN, DAMA) · Appendices", "small"),
           PageBreak()]

    # ------------------------------------------------------------------ 1 executive summary
    st += [P("1. Executive summary", "h1"),
           P(f"<b>Verdict: not ready for go-live.</b> {counts['Blocker']} blocking issues, {counts['Major']} major and "
             f"{counts['Minor']} minor issues are open; {len(RESOLVED)} have been resolved. The answer path has not passed on real bank "
             f"data (B-10), and the other blockers are in security and identity, privacy, the data and its intake from the bank, the "
             f"production platform, operations and governance approval. The first release is a <b>staff-assist pilot</b>, roughly "
             f"{_weeks(sum(map(days, PILOT)), 6)} to {_weeks(sum(map(days, PILOT)), 4)} weeks of work for six to four engineers; customer go-live "
             f"takes several times longer (9.2). These are rough sizes that exclude waiting for the bank.", "verdict")]
    st += [P("The product", "h2"),
           P("A <b>credit card help desk</b> that answers what a cardholder can learn from their card's Key Fact Statement, MITC, "
             "cardmember agreement and usage guide: fees and interest, billing and payments, limits, rewards and benefits, using "
             "the card and its services, lost cards and fraud, disputes, closure, grievance redressal, privacy, and what terms "
             "mean, in plain language. Every answer comes from the bank's approved documents for that customer's card, every "
             "figure is checked before it is shown, and anything the help desk cannot answer safely goes to a person. It is sold to <b>banks</b> (Fleet 1) as a vertical AI product delivered as "
             "a service. Aggregators are a later fleet; personalisation is a later enhancement."),
           P("The help desk is built as the <b>first domain pack on an Agentic AI Platform</b> (D-16). The platform's first "
             "release runs the back-office agents the help desk needs anyway (reading, checking and testing the bank's content "
             "under human approval), so go-live scope and timing are unchanged. Customers' answers will also use an agent: a "
             "<b>bounded answer agent</b> for complex questions, with read-only tools and the same check on every figure. It "
             "starts in shadow mode after a deterministic go-live and goes live only through its own gates (D-18, 10.3). "
             "Actions on accounts and other banking domains remain later stages, each approved separately (D-17)."),
           P("<b>The first release is a staff-assist pilot (9.2).</b> Contact-centre staff use the help desk with one bank's content; "
             "customers do not see it. A rough sizing of the task list shows that reaching customer go-live takes several times longer "
             "than the 12 weeks shown in earlier versions."),
           P("The design follows the standard agentic model (4.5): three tiers (engines, agents and the agentic system that "
             "coordinates them), a five-step loop for each agent (perceive, reason, plan, act, reflect), and reflection that "
             "people govern: agents never change themselves.")]
    st += [P("What is proven", "h2")] + bullets([
        "<b>On generated cases the answer model does well.</b> On 3,000 cases built from 5 rule templates kept out of training, it "
        "resolved 99.5% of answerable questions, cited the right rule 99.96% of the time and escalated 98.4% of the questions it "
        "should. The guardrail blocked all 11 wrong figures. Its raw misquote rate (0.46%) is above the 0.1% target.",
        "<b>On real bank data it is not yet good enough.</b> The coverage exam (160 Axis and HDFC questions) found an accepted rule "
        "in the top four for 82.9% (target 85%) and handed over 20 of 31 questions that should be (target 95%). The guardrail "
        "stops figures that are not in the cited rule, but not real figures used wrongly (M-43). The model is therefore not a "
        "release candidate.",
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
             "published or changed, it arrives as structured contract data from the bank's own systems, never as a PDF, pushed by the bank or read from its "
             "APIs, as the bank decides and "
             "its contract with us records; the help desk validates them, the bank approves, and they go "
             "live (section 5). The model is never retrained for a bank or a fee change. Behind the scenes, AI agents do "
             "the heavy reading, checking and testing; the customer path stays one disciplined pipeline; and people approve "
             "everything that becomes true or goes live (7.6).")]
    st += [P("Decisions needed this week", "h2"),
           P("Where production runs; where the customer's bank and card come from; the first bank (recommended: HDFC); named "
             "owners; how the misquote KPI is defined; the governance standard; the data operating model; the first bank's "
             "integration mode, approval mode and event transport. Details and recommendations are in section 12.")]
    st += [PageBreak()]

    # ------------------------------------------------------------------ 2 the product
    st += [P("2. The product", "h1"),
           P("2.1 Purpose and scope", "h2"),
           P("<b>Purpose:</b> help cardholders understand their card's terms, charges, benefits and how to use it, quickly and "
             "correctly, without calling the contact centre; and hand them to a person whenever an answer cannot be given safely."),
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
                  ["Delivery", "<b>One package, three profiles (4.11):</b> managed by us in an Indian region, one isolated environment per bank; in the bank's own cloud account; or in its data centre. "
                               "<b>Hosted multi-bank</b> (shared platform) follows later (H-01 to H-06)", "Hosted"],
                  ["Status", "Go-live target", "Revisit after the hosted multi-bank service is stable; needs neutrality, consent and content-stewardship rules not covered here"]],
                 [24 * mm, (W - 24 * mm) * 0.6, (W - 24 * mm) * 0.4], bold_first_col=True)]
    st += [P("2.3 Positioning and commercial model", "h2"),
           P("Two layers, decided on 3 December 2026 (D-16): a <b>product</b> banks buy today, built on a <b>platform</b> the "
             "programme owns and grows."),
           table([["Layer", "What it is", "First release", "Later"],
                  ["<b>Product:</b> Credit Card Help Desk", "A vertical AI product for card servicing, delivered as a service and API-first: verified, cited answers about card terms. SaaS when we run it; licensed software with managed support in the bank's cloud account or data centre", "Go-live with the first bank (this plan)", "Fee calculator; personalisation; more banks (2.4)"],
                  ["<b>Platform:</b> Agentic AI Platform", "The controlled environment AI agents run in: agent runtime and harness, tool registry, policy checks, approvals, run traces, budgets, kill switch and evaluation gate, on the same PostgreSQL. The help desk is its first <b>domain pack</b>", "<b>Back-office agents</b> at go-live: extraction, verification, change summary, testing and triage. <b>Bounded answer agent</b> after go-live, shadow first (7.6)", "Customer-facing actions; other banking domains; builder tools for the bank's teams (D-17)"]],
                 [36 * mm, W - 120 * mm, 42 * mm, 42 * mm], bold_first_col=True),
           P("<b>How to describe it, accurately.</b> At go-live: “A verified AI help desk for credit card terms, built on an "
             "agentic AI platform; every figure checked before it is shown.” Once the answer agent is live: “An agentic AI help "
             "desk for credit card terms: an AI agent answers, and every figure is checked before it is shown.” Claims about "
             "acting on accounts wait for that stage (D-17). Overstated AI claims are a regulatory and reputational risk (13.2).", "small"),
           P("<b>Pricing per resolved inquiry</b> (outcome-based) matches what the product measures: compute costs about "
             "$0.00016 per resolved inquiry against the playbook's $0.002 target and roughly $6 for an staff-handled "
             "contact. At the targeted 70-85% deflection, the bank's saving is driven by contact volume.", "small")]
    st += [P("2.4 Growth path", "h2"),
           table([["Direction", "Step", "What it adds", "Prerequisites"],
                  ["Horizontal: more customers", "Further banks, bank-hosted", "Same product, new bank", "Onboarding playbook (11.3)"],
                  ["", "Hosted multi-bank service", "Several banks on one in-country platform", "H-01 to H-06; Kubernetes"],
                  ["", "More markets and languages", "Currencies are supported; languages need work (M-05)", "Multilingual evaluation"],
                  ["Vertical: deeper capability", "1. Fee calculator", "Exact amounts (fee on a purchase abroad, interest on a balance) computed by deterministic code; the model only explains the result", "Fee Facts product; calculator exams"],
                  ["", "2. Personalisation (read-only)", "Explains the customer's own transactions, statements, limit and rate", "Customer Context product; consent; DPIA update; 8B model and router"],
                  ["", "Saved chat history", "Opted-in customers read past conversations (4.12)", "Customer sign-in; masking; DPIA update"],
                  ["", "Voice input", "Speak a question instead of typing it (4.12)", "Self-hosted speech recognition; accuracy exam; languages (M-05)"],
                  ["", "Spend summary", "Opted-in customers get totals and highlights each statement cycle (4.12)", "Personalisation (step 2); consent; DPIA update"],
                  ["", "3. Actions", "Block a card, raise a dispute", "Confirmation, step-up authentication, extended audit"],
                  ["Platform: agentic", "Release 1: back-office agents", "Agent runtime and harness running the intake, assurance and triage agents (7.6)", "Needed for customer go-live; the staff-assist pilot (D-26, 9.2) runs before it without the platform core (M-14, M-21)"],
                  ["", "Release 2: bounded answer agent", "Complex and multi-part questions answered by an agent with read-only tools; shadow, then canary, after go-live", "Platform core in production; agent model and exams (M-25, M-26); D-18"],
                  ["", "Release 3: customer-facing actions", "The answer agent extended to the customer's own data, then to actions with confirmation and a guardrail for actions (every action checked by code before it runs)", "Steps 2 and 3 above; D-17; model-risk revalidation"],
                  ["", "Release 4: other banking domains", "Domain packs beyond cards (loans, deposits) and builder tools for the bank's teams", "D-17; the bank's demand"],
                  ["New fleet", "Aggregators", "Cross-bank answers for many banks' cardholders", "Neutrality, consent, content stewardship (2.2)"]],
                 [30 * mm, 36 * mm, W - 108 * mm, 42 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 3 current state
    st += [P("3. Current state", "h1"),
           P("The playbook's five-step answer design is implemented; the data around it is not yet production-grade.")]
    st += [table([["Component", "State", "Evidence"],
                  ["1 Gatekeeper", tag("Built", GREEN), "Rejects questions whose best rule match is below 0.70 similarity; not yet calibrated per bank (M-04)"],
                  ["2 Knowledge (retrieval)", tag("Partial", AMBER), "PostgreSQL 18 + pgvector. Coverage exam on 160 real questions: accepted rule in the top 4 for 82.9% of answerable questions (target 85%). Code default is top 2 (RETRIEVAL_K=2); top 4 is measured, not yet the default"],
                  ["3 Translation (model)", tag("Partial", AMBER), "rulebook-clerk-v3; 3,000 generated cases: 6 of 7 gates passed; real-data coverage exam failed (B-10); trained only on synthetic data"],
                  ["4 Verification (guardrail)", tag("Partial", AMBER), "Figures, currencies and tier attribution checked by code; meaning is not (M-43)"],
                  ["5 Provenance (audit)", tag("Built, needs privacy work", AMBER), "Every answer logged with rule ID, scores, violations, model and timing; questions stored unmasked (B-04)"],
                  ["Bank intake", tag("Manual only", RED), "Operator command (PDF, text or URL; a folder of files per run); bank and tier typed by hand; whole-tier replacement; unrestricted URL fetch (B-08)"],
                  ["Document parsing (prototype)", tag("Text only", RED), "PDF text read with pypdf and cut into character chunks; tables flattened (B-07); no change sensor; questions not masked (M-27, B-04)"],
                  ["Scope coverage", tag("Fee-weighted", AMBER), "Extraction skips definitions and likely procedures and records no document type (M-18); documents of a set processed independently (M-19); training and tests weighted to fees; no KFS or usage guide ingested (M-20)"],
                  ["Rulebook data", tag("Defects found", RED), "Active rules: Axis 80, HDFC 694, CITI 266; 29 quarantined; Axis tables and HDFC titles damaged (B-07)"],
                  ["Knowledge bases", tag("Not started", RED), "Rules are table rows read directly; no contracts, registry, owners or freshness objectives (M-16, M-17)"],
                  ["Security", tag("Not production-ready", RED), "No authentication; client-supplied bank and tier; open ports (B-01 to B-03)"],
                  ["Platform and operations", tag("Development only", RED), "macOS GPU path; manual migrations and backups; no CI, monitoring or alerting"],
                  ["Governance", tag("Not started", RED), "Training report exists; no model card, validation, DPIA or approvals"]],
                 [36 * mm, 30 * mm, W - 66 * mm], bold_first_col=True)]
    st += [P("Release exam results (rulebook-clerk-v3, 3,000 held-out cases, seven currencies)", "h2"),
           table([["Measure", "Result", "Target", "Status"],
                  ["Deflection (answerable cases resolved)", "99.5% on generated cases; not yet measured end to end on real questions", "70% or more", tag("Pass on generated cases", AMBER)],
                  ["Escalation recall, generated cases", "98.4%", "95% or more", tag("Pass on generated cases", AMBER)],
                  ["Escalation recall, 160 real questions", "64.5%", "95% or more", tag("Fail", RED)],
                  ["Citation accuracy, generated cases", "99.96%", "99% or more", tag("Pass on generated cases", AMBER)],
                  ["Schema validity", "100%", "100%", tag("Pass", GREEN)],
                  ["Time to first token, 95th percentile", "111 ms", "below 250 ms", tag("Pass", GREEN)],
                  ["Compute cost per resolved answer", "$0.00016 (generated cases only)", "$0.002 or less", tag("Pass", GREEN)],
                  ["Model misquotes before the guardrail", "0.46% (11 of 2,379 answered)", "below 0.1%", tag("Fail", RED)],
                  ["Misquotes reaching a customer", "0", "0", tag("Pass", GREEN)]],
                 [70 * mm, 32 * mm, 32 * mm, W - 134 * mm], bold_first_col=True),
           P("All 11 model slips were the same error on one held-out rule: quoting another card tier's fee from a clause "
             "that groups tiers. Whether the misquote KPI is measured before or after the guardrail is decision D-04.", "small")]

    # ------------------------------------------------------------------ 4 target architecture
    st += [P("4. Target architecture", "h1"),
           P("Layers from the bank's key facts at the bottom to the cardholder at the top, with governance and security "
             "planes across all of them. Facts live only in approved data; the model explains them; every answer traces back "
             "to an approved rule and its source."),
           Spacer(1, 3 * mm)]
    st += [P("4.1 Architecture decisions", "h2"),
           table([["#", "Decision", "Rationale", "Revisit when"],
                  ["AD-1", "Facts live in governed data; the model learns only behaviour", "Prevents “number bleed”; fee changes need no retraining; a new bank is data onboarding", "Never: core principle"],
                  ["AD-2", "Customer path: a deterministic fast path, plus one bounded answer agent for complex questions (after go-live); not several cooperating agents. The guardrail is the final gate on both paths", "Simple questions keep one model call, low latency and determinism; complex and multi-part questions, and failed first searches, get an agent that can search again and combine sources; one agent is far easier to test and audit than several", "Exams show a question type that one bounded agent cannot handle"],
                  ["AD-3", "PostgreSQL is the single database server", "Roles, high availability, crash-safe vector index, LISTEN/NOTIFY; one system to secure and operate; the workload is operational and its database share is small even at many-bank scale (4.3)", "Analytics outgrows a read replica: add DuckLake (DuckDB over Parquet with a PostgreSQL catalog)"],
                  ["AD-4", "DuckDB is not used for serving", "DuckDB 2.0 docs: vss “experimental”, crash can corrupt the index; no roles or replication", "vss production-ready with crash recovery"],
                  ["AD-5", "Our own thin agent runtime; no LangChain or LangGraph (or other agent framework) on the core path (D-19)", "The controls that matter (identity, allowlists, policy checks, budgets, traces, guardrail, audit) are custom whichever framework is used; the unit states in the candidate store already are the state machine; a framework adds a second state store, churn and audit surface, and SaaS tracing conflicts with data staying in the bank", "Actions on accounts (D-17): long-running flows with confirmations; choose between LangGraph alone, a durable workflow engine and our own runtime"],
                  ["AD-6", "The fine-tuned 3B model serves the fast path; an 8B-class tool-using model serves the answer agent and, later, personalisation, chosen by a router", "Keep the fast, proven model for most questions; add planning ability only where needed", "Each model change passes the same exams"],
                  ["AD-7", "vLLM on Linux GPUs; the whole system ships as one container package that runs on Kubernetes, single-node where small", "Batching for concurrency; the same artifacts install in our environment, the bank's cloud account or its data centre", "A target bank cannot run containers"],
                  ["AD-8", "Data managed as knowledge bases under contracts: the bank owns its key facts, the platform runs registry and policies (hybrid mesh)", "Clear accountability per bank; no central bottleneck as banks are added", "Products or consumers outgrow a PostgreSQL registry: adopt an open catalogue"],
                  ["AD-9", "Intake is an asynchronous downstream consumer of the bank's key facts generation and document publication; the bank supplies each document type as structured contract data, pushed or read from its APIs; every unit has one source", "Fee changes reach the help desk automatically; issuance never waits for us; the bank is accountable for its own content, so one source per unit; figures usually live in product systems while the agreement and guide come from the bank's document system", "A bank asks for verification between its documents and its systems as a service"],
                  ["AD-10", "Knowledge is stored as typed units (clause, fee fact, procedure, definition), each linked to the document section it came from", "Atomic units keep the guardrail, bank approval, product filtering, versioning and citations precise; the parent section restores context for narrative and procedural content; source corpus keeps originals so units can be re-extracted as extraction improves", "Exams show that unit-level retrieval loses answers that section context does not recover"],
                  ["AD-11", "Back-office agents are coordinated by a workflow over candidate states, with a human approval before anything takes effect; no free-form agent-to-agent coordination", "Each step is auditable and restartable; agents are swappable and separately measured; fits AD-5 (no heavy agent framework on the core path)", "Agent work needs dynamic planning that a fixed workflow cannot express"],
                  ["AD-12", "Changes are processed as deltas by unit, with unchanged units carried forward; full re-extraction only as a fallback or a scheduled reconciliation", "Work, cost, verification and approval scale with the change, not the document; unchanged content keeps its approval and embedding", "Units without stable IDs in a bank's content cannot be diffed reliably: process that bank's changes in full"],
                  ["AD-13", "Contract data is pushed by the bank or pulled by API subscription (snapshot plus change feed); a bank's own API schema is mapped to the inbound contract by a per-bank adapter", "Banks already expose product and pricing APIs; the adapter keeps their schema changes from reaching answers silently", "The bank implements card-product-terms/v1 natively: retire its adapter"],
                  ["AD-14", "Back-office agents run on a reusable Agentic AI Platform core (runtime, harness, tool registry, policy checks, approvals, traces, evaluation gate); the help desk is its first domain pack; after go-live it also runs the bounded answer agent, so it becomes part of the customer path", "Go-live needs the harness and agents anyway (M-14, M-21); building them once, reusably, gives every later agent the same controls and one surface for model risk and audit", "Platform work threatens the first bank's go-live: ship the help-desk agents first and generalise after"],
                  ["AD-15", "Relationships between clauses are typed links in PostgreSQL; no graph database and no rule engine (D-24)", "The links are one or two steps deep; a second database adds synchronisation, access control, recovery and a bank security review; card terms are quoted text, not executable rules", "The coverage exam shows multi-step questions that links cannot answer, or account actions need a policy engine (D-17)"],
                  ["AD-16", "Sovereign by default: customer data, rules, models and logs stay in India and inside one bank's environment; no model calls leave it", "Meets the residency expectations of Indian banks without waiting for their hardware", "A bank accepts a managed model for non-customer roles after review (D-23)"]],
                 [13 * mm, 46 * mm, W - 105 * mm, 46 * mm])]
    st += [P("4.2 Where rules are stored", "h2"),
           table([["Layer", "Stored in", "What a rule is at this point"],
                  ["Source corpus", "Object storage + source schema", "The submission as received: the bank's structured contract data (checksummed), its manifest, source event and bank"],
                  ["Candidate store", "candidate schema", "A candidate typed unit (clause, fee fact, procedure as ordered steps, or definition), linked to the document section it came from, which is also stored: verbatim text, document type, topic family, fee code and structured value where relevant, bank, products, quality-check results, status and lineage to its page or contract field"],
                  ["Approval", "candidate store review records", "Who approved the rule, when and why"],
                  ["Approved index", "approved schema", "The served unit with its embedding, version and parent section (shown to the model as context; the guardrail and citation apply to the unit), published through the Bank Rulebook, Card Product Catalogue and Fee Facts contracts"],
                  ["Audit", "api.chat_audit_log", "The approved rule ID and version each answer cited"]],
                 [20 * mm, 42 * mm, W - 62 * mm], bold_first_col=True),
           P("Consumers read the approved index through contract views, never the candidate store or the source corpus. DuckDB stores nothing in this design.", "small")]
    st += [P("4.3 Database capacity and scaling", "h2"),
           P("The help desk is an <b>operational</b> application: it serves individual customers in real time with many small, "
             "concurrent reads and writes, which is the workload PostgreSQL is built for. Its analytics (KPIs, fairness, exam "
             "and intake reports) are reporting about the service, small at this scale, and run on a read replica (AD-3). "
             "Per question, the database does a product lookup, a vector search filtered to one bank's card product over a "
             "few thousand rules, a cache read and write, and one audit insert: about five short statements. An answer-agent "
             "question makes a few more searches and records its steps, still small next to the extra model calls."),
           table([["Scenario", "Questions per day", "Peak per second (about 10× average)", "Database statements per second at peak", "Concurrent answers being generated (about 1.3 s each)"],
                  ["Mid-size bank (100,000 a month)", "About 3,300", "About 0.4", "About 2", "1"],
                  ["Large bank", "100,000", "About 12", "About 60", "About 16"],
                  ["Hosted, many banks", "1,000,000", "About 120", "About 600", "About 160"]],
                 [42 * mm, 26 * mm, 32 * mm, 36 * mm, W - 136 * mm], bold_first_col=True),
           P("Estimates for sizing, to be confirmed by the load test (M-09). One PostgreSQL server handles thousands of "
             "statements like these per second, so even the many-bank case uses a fraction of one server.", "small"),
           P("<b>The bottleneck is GPU generation, not the database.</b> Concurrency is scaled by adding chat-service copies "
             "and GPU nodes with vLLM batching (AD-7); the database stays small. What the database does need for parallel "
             "production users is the following (M-22):")]
    st += [table([["Pressure", "Measure", "When"],
                  ["Many service copies, each with its own pool, exhausting connections", "Connection pooler (PgBouncer, transaction mode) in front of PostgreSQL; per-copy pools sized against it", "Go-live (P1)"],
                  ["Audit log growing by tens of millions of rows a year", "Monthly partitions; retention and erasure per partition (B-04); older history archived to Parquet through DuckLake if analytics needs it (AD-3)", "Go-live (P1)"],
                  ["A server failure", "Streaming standby with automatic failover, on the bank's standard; tested within the recovery objectives (10.1)", "Go-live (P1, drilled in P4)"],
                  ["Reports slowing the live service", "KPI, fairness, exam and intake reports on a read replica", "Go-live (P4)"],
                  ["Intake bursts (a bank's initial load; parallel agents writing to the candidate store)", "Asynchronous queue with bounded workers; embeddings built off the request path (as today, via the job queue)", "Go-live (P2)"],
                  ["Retrieval beyond one server (not expected)", "Route vector searches to read replicas; the HNSW index per bank stays small and in memory", "If the load test shows it"],
                  ["Many banks on one hosted service", "Split by bank: a database or cluster per bank or group of banks, which also serves isolation and residency (H-01, H-05)", "Hosted multi-bank service"]],
                 [50 * mm, W - 92 * mm, 42 * mm], bold_first_col=True),
           P("Neither a second database nor DuckDB would relieve the real constraint, GPU capacity for generation; each "
             "database pressure above has a standard PostgreSQL answer.", "small")]
    st += [P("Simulations before any bank traffic", "h2"),
           P("Nothing below has been run. The same package runs in a scaled copy of production with synthetic data.", "small"),
           table([["Simulation", "How", "What it shows"],
                  ["Database alone", "pgbench replaying the per-question statements at 10,000 to 10 million synthetic vectors", "Where PostgreSQL really gives out"],
                  ["Service without GPU", "k6 or Locust with a stub in place of the model", "Pooling and application limits"],
                  ["Full path", "Synthetic questions at 1× and 3× expected peak", "Response time and GPU count"],
                  ["Long run", "A day at peak with a year of audit rows preloaded", "Slow degradation"],
                  ["Failure drills", "Stop the primary database, a GPU node, then the region", "Whether recovery objectives are met"]],
                 [36 * mm, W - 36 * mm - 52 * mm, 52 * mm], bold_first_col=True),
           P("<b>Regions (D-28).</b> Serving runs in one Indian region with a standby in a second availability zone, so no request crosses "
             "regions. A second Indian region holds a recovery copy only. The proposed 1-hour recovery time needs GPU capacity ready there; "
             "the cheaper fallback is to hand questions to staff until it is up.", "small"),
           P("When to look beyond PostgreSQL", "h2"),
           P("Proposed triggers, not measurements. Reconsider only if one persists after tuning: database time per question above 20 ms at "
             "the 95th percentile at 3× peak; the primary above 60% CPU at peak, mostly from writes; the vector index no longer fitting in "
             "memory (a 768-dimension vector is about 3 KB before index overhead); or search accuracy within one bank's content below the "
             "exam target. First try, in order: a larger server, read replicas, half-precision vectors, partitioning by bank, a database per bank.", "small"),
           table([["Pressure", "Options to assess (licences and feature support to check)"],
                  ["Vector search", "pgvectorscale (stays in PostgreSQL); then Qdrant, Milvus or OpenSearch, fed from the approved index, with the risk that the copy falls behind"],
                  ["Write volume", "Citus; then distributed SQL such as YugabyteDB, retesting the job queue and permissions"],
                  ["Reporting", "DuckLake or ClickHouse"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True)]
    st += [P("4.4 The agentic shift: what changes and why it pays here", "h2"),
           P("The help desk began as a <b>pipeline that answers</b>: one fixed sequence per question, and scripts run by an "
             "operator for everything behind it. It becomes a <b>controlled environment where AI agents do the work</b>, with "
             "deterministic checks and people as the authority. The model's facts still come only from approved data (AD-1), "
             "and the guardrail still checks every figure."),
           table([["Dimension", "Before: pipeline and scripts", "After: agentic architecture"],
                  ["Answering", "One fixed sequence for every question: one search, one answer", "Fast path for single, clear questions; an answer agent that can search again, look up definitions and combine sources for complex ones (AD-2)"],
                  ["Intake", "An operator runs an extraction script over whole documents", "Extraction, verification and change-summary agents process each submission's delta, in parallel (5.5, 7.6)"],
                  ["Quality assurance", "Exams written and run by hand before a release", "Question-writer, red-team and grader agents test every release; a triage agent turns live failures into fixes"],
                  ["Control", "Whatever each script was written to do", "One harness for every agent: identity, allowed tools, policy checks, limits, traces, kill switch (AD-14)"],
                  ["People", "Do the reading, checking and testing", "Decide: approve content and releases, take over what agents cannot answer"],
                  ["Extensibility", "Each new capability is a new script or pipeline", "A new capability is a new agent or tool on the same core; a new domain is a new domain pack"]],
                 [26 * mm, (W - 26 * mm) * 0.42, (W - 26 * mm) * 0.58], bold_first_col=True)]
    st += [P("Benefits specific to this product", "h2"),
           table([["Benefit", "Why it matters for card terms", "Evidence or target"],
                  ["Recovers from a weak first search", "Real customer wording rarely matches a clause; the agent can search again with better terms instead of escalating or answering from a neighbouring rule", "Right rule in the top 2 for only 60% of real HDFC questions; wrong-topic answers (M-03)"],
                  ["Answers multi-part questions", "Card questions come in bundles: the annual fee, how to get it waived, and what happens if it is paid late", "Agent path exam and launch gates (10.3)"],
                  ["Combines the four document types", "A complete answer often needs a KFS figure, a usage-guide procedure and an agreement definition", "Topic families and sources (2.1)"],
                  ["Keeps pace with the bank's changes", "Agents process only what changed, so a fee change reaches customers quickly and the approver makes one decision", "Freshness objective; delta handling (5.5)"],
                  ["Checks extraction independently", "A second agent on a different model catches extraction errors before the bank approves", "Axis tables and HDFC titles damaged by extraction (B-07)"],
                  ["Tests continuously", "Generated and adversarial questions cover every topic family, not mainly fees", "Fee-weighted tests today (M-20)"],
                  ["One control surface for model risk and audit", "Every agent run is traced the same way, instead of each script logging its own way", "Platform core (7.6)"],
                  ["Ready for the next stages", "Personalisation and actions reuse the same agent, tools and guardrail, extended to actions", "Growth path (2.4), D-17"]],
                 [38 * mm, W - 100 * mm, 62 * mm], bold_first_col=True),
           P("<b>The costs</b> are stated with the decision: a stronger model for the agent, slower agent answers (under 1 s "
             "rather than 250 ms), roughly two to five times the compute per agent answer (still well under $0.002), path-level "
             "testing, and a higher model-risk tier. The router keeps most questions on the fast path, and the agent goes live "
             "only through its own gates (D-18, 10.3).", "small")]
    st += [P("4.5 Agentic architecture: the component split", "h2"),
           P("The design follows the standard agentic model: <b>three tiers</b> (engines, agents, and the agentic system that "
             "coordinates them), a <b>five-step loop</b> for each agent (perceive, reason, plan, act, reflect) and <b>seven "
             "considerations</b> for running it responsibly. The reference is Google Cloud, “What is agentic AI?” (updated "
             "16 September 2026). Where this design deliberately differs from it is stated under reflection: people govern "
             "it, and agents never change themselves.")]
    st += [P("Three tiers", "h2"), agentic_layers(W), Spacer(1, 2 * mm),
           P("<b>Engines</b> are the language models, which supply the reasoning. <b>AI agents</b> are the building blocks: "
             "each has one job, its own identity and a defined set of tools. The <b>agentic system</b> coordinates them: it "
             "routes work, tracks each unit's state, enforces policy and approvals, and decides when an agent is published. "
             "<b>Intake checks</b> and the data layer sit underneath, and two planes cut across all of them: the "
             "harness that controls every agent, and the people who oversee them.", "small")]
    st += [P("The five-step loop, applied to each component", "h2"),
           table([["Component (autonomy level)", "Perceives", "Reasons with", "Plans", "Acts by", "Checked by"],
                  ["<b>Fast path</b> (L0, a workflow)", "Masked question; the customer's card", "3B model", "No: a fixed sequence", "Writing the answer in the fixed format", "Guardrail on every figure"],
                  ["<b>Answer agent</b> (L1)", "Masked question; its tool results", "8B-class model", "Bounded: at most 4 read-only steps and a time budget", "Searching the customer's card rules; looking up definitions", "Guardrail; step budget; handover to a person"],
                  ["<b>Extraction agent</b> (L2)", "Changed units from intake checks", "Model", "Fixed", "Writing candidates to the candidate store", "Verification agent, then the bank's approver"],
                  ["<b>Verification agent</b> (L2)", "A unit and its source", "A different model", "Fixed", "Flagging doubts; never changing text", "The approver's decision"],
                  ["<b>Change-summary agent</b> (L2)", "The unit diff", "Model", "Fixed", "Drafting the approver's summary", "The approver reads the source"],
                  ["<b>Question-writer, red-team, grader</b> (L2)", "The rulebook and the answers", "Models", "Fixed", "Writing tests and scores", "Release board"],
                  ["<b>Triage agent</b> (L2)", "Blocked answers and escalations", "Model", "Fixed", "Drafting defect reports and practice templates", "Weekly human review"],
                  ["<b>Engineering assistant</b> (L2)", "The codebase", "Model", "Task by task", "Changes on a branch; runs tests", "Pull-request review"]],
                 [32 * mm, 29 * mm, 19 * mm, 30 * mm, 34 * mm, W - 144 * mm], bold_first_col=False),
           Spacer(1, 3 * mm), agent_loop(W),
           P("The same loop for one question. Plan and Act repeat up to four times; the guardrail, which is code and not a "
             "model, decides whether the result may be shown.", "small"),
           Spacer(1, 2 * mm),
           P("<b>Workflow agents and one planning agent (D-22).</b> Every role whose “Plans” column says fixed is a <b>workflow agent</b>: a model "
             "doing one job inside a fixed sequence. Only the answer agent is a <b>planning agent</b>, which chooses its own next step. Both kinds "
             "run on the platform with the same identity, allowlist, budget and trace, and a workflow agent becomes a planning agent only if the "
             "exam shows planning helps. Claims to banks say exactly that.", "small")]
    st += [P("Intake checks", "h2"),
           P("Intake checks are a named tier because most real-data defects so far came from text that lost its structure before the model saw it, not from reasoning "
             "failures: the model reasoned correctly over text that had already lost its tables.", "small"),
           table([["Service", "What it does", "Today", "Gap"],
                  ["<b>Intake checks</b>", "Confirm that each table row and header in a bank's contract data arrives intact, with a reference to its unit", "pypdf text extraction cut into character chunks; Axis fee tables flattened into context-free numbers", "M-27, B-07"],
                  ["<b>Change sensor</b>", "Detects that something changed: the bank's events, the API change feed, checksums, and the section and unit diff", "None: an operator runs a script", "B-08, M-23, M-24"],
                  ["<b>Input understanding</b>", "Prepares the customer's question: masks personal data, detects language, identifies the card product, and gives the router its intent", "None: the question is stored unmasked and the card tier comes from the request", "B-02, B-04, M-05, M-25"]],
                 [32 * mm, W - 98 * mm, 44 * mm, 22 * mm], bold_first_col=False)]
    st += [P("Reflection: three tiers, governed by people", "h2"), reflection_loop(W), Spacer(1, 2 * mm)]
    st += bullets([
        "<b>Inline reflection is code:</b> the guardrail and the step budget run on every answer, so no model grades its own work.",
        "<b>Per-run reflection is a second model:</b> the verification agent and the grader use a different model from the one that produced the work.",
        "<b>Reflection over time is human-governed:</b> each agent's proposals are compared with the decisions people made on "
        "them (agreement, misses, false alarms); changes to a prompt, practice template or model are proposed by the triage "
        "agent, tested on the exam, approved by the release board and released through the launch gates.",
        "<b>Agents never change themselves.</b> The reference describes agents that learn and adjust with minimal human "
        "intervention. Here an agent improves only through a reviewed, versioned change, which is what a bank's model-risk "
        "function can validate and roll back.",
    ])
    st += [P("Autonomy levels", "h2"),
           table([["Level", "What the agent may do", "Where in this design", "Moves up when"],
                  ["<b>L0</b> Workflow", "Follow a fixed sequence; no planning", "Fast path; intake code; the guardrail", "Not applicable"],
                  ["<b>L1</b> Bounded agent", "Plan a few read-only steps within a budget; the guardrail is the final gate", "Answer agent (after go-live)", "Path-level exam passed, then shadow, canary and full rollout (10.3)"],
                  ["<b>L2</b> Propose, a person approves", "Do the reading, checking and testing; nothing takes effect without approval", "All back-office agents", "Agent proposals agree with the approvers' decisions on measured evidence; board approval"],
                  ["<b>L3</b> Fast-tracked within limits", "Act on low-risk, unchanged content without a person; later, actions with confirmation", "Not before the evidence exists (D-15, D-17)", "Board approval with model-risk revalidation; a guardrail for actions"],
                  ["<b>L4</b> Autonomous goals", "Pursue open-ended goals", "Not planned", "Not applicable"]],
                 [32 * mm, W - 128 * mm, 46 * mm, 50 * mm], bold_first_col=False)]
    st += [P("Memory", "h2"),
           table([["Memory", "What it holds", "Where", "Status"],
                  ["<b>Working</b>", "The tool results inside one run", "Run trace", tag("Designed (M-14)", GREY)],
                  ["<b>Knowledge</b>", "The bank's approved rules, with versions", "PostgreSQL and pgvector (Approved index)", tag("Partial", AMBER)],
                  ["<b>Audit and history</b>", "Every answer, every agent step, every approval", "Audit log and run traces", tag("Partly built", AMBER)],
                  ["<b>Conversation</b>", "Earlier turns in the session, for follow-ups; saved chats for the customer to read", "None today; designed in 4.12 (D-20)", tag("Gap (M-28)", RED)]],
                 [30 * mm, W - 110 * mm, 50 * mm, 30 * mm], bold_first_col=False)]
    st += [P("The seven considerations", "h2"),
           table([["Consideration (Google Cloud)", "Where this plan covers it", "Status"],
                  ["Clear objectives", "Aim, objectives and acceptance criteria (2.1, 10.1)", tag("Covered", GREEN)],
                  ["Data quality and preparation", "Knowledge pipeline stages, knowledge bases, intake validation, delta handling (4.2, 5, 6)", tag("Designed", GREY)],
                  ["Ethical implications", "Fairness by topic family, currency, product and language (7.2)", tag("Covered", GREEN)],
                  ["Governance, security and compliance", "Harness, allowlists, per-agent database roles, synthetic-only training data, regulatory mapping (7.5 to 7.7)", tag("Designed", GREY)],
                  ["Explainability", "Evidence-based: the answer, its clause, its source and each agent step (7.3). Feature-attribution methods such as SHAP or LIME do not apply to generated text, so they are not claimed", tag("Covered, differently", GREEN)],
                  ["Integration", "REST built; MCP, adapters and API subscription planned (5, 4.6)", tag("Partly", AMBER)],
                  ["Monitoring and evaluation", "Run traces, path-level exam, graders, KPIs, weekly review (7.6, 10.3, 11.1)", tag("Partly built", AMBER)]],
                 [48 * mm, W - 90 * mm, 42 * mm], bold_first_col=False)]
    st += [P("4.6 Technology stack: what stays, what adapts, what is added", "h2"),
           P("Most of the existing stack carries over. The agentic architecture adds an agent runtime and a second model, "
             "and changes how the service handles longer-running requests; it does not need a new database or an agent "
             "framework."),
           table([["Component", "Today", "Verdict", "What changes"],
                  ["PostgreSQL 18 + pgvector", "Rules, vectors, cache, audit, job queue", tag("Keep", GREEN), "Also holds the platform: agent and tool registries, runs, steps and approvals, and each unit's workflow state in the candidate store; run steps partitioned like the audit log (4.3)"],
                  ["LISTEN/NOTIFY and the job queue", "Trigger and queue for embedding jobs", tag("Keep, generalise", GREEN), "The same pattern becomes the agents' work queue (workers claim tasks with row locks); no separate message broker at this scale"],
                  ["Database roles", "One role per service (embed_worker, mcp_assistant)", tag("Keep, extend", GREEN), "One role per agent, so the allowlist is enforced by the database as well as by the harness (extraction can write candidate store, never approved index)"],
                  ["Answer contract and guardrail", "Fixed answer schema; figure, currency and tier checks", tag("Keep", GREEN), "The final gate for agent answers too; checked against the rules the agent actually retrieved"],
                  ["nomic-embed-text", "Embeddings for rules and questions", tag("Keep", GREEN), "Also serves the agent's searches; English-only limit unchanged (M-05)"],
                  ["Fine-tuned 3B model", "rulebook-clerk-v3, the answering model", tag("Keep, on trial", AMBER), "Serves the fast path. The model family is reviewed in 4.7: licence obligations (M-29) and Apache 2.0 alternatives for the next version"],
                  ["Model serving", "Ollama (development); vLLM planned (AD-7)", tag("Adapt", AMBER), "vLLM is Designed, not in the code today. Serve two models at once (3B and an 8B-class tool-using model), plus the verification agent's model; tool calling and structured output in vLLM; GPU sizing for both (M-09)"],
                  ["Training and evaluation", "mlx-lm LoRA on Apple silicon; evaluate.py scores final answers", tag("Adapt", AMBER), "Tool-use training data for the agent model; path-level exam (right tools, right steps, handover when stuck) (M-26); larger runs on Linux GPUs"],
                  ["FastAPI service", "REST; one synchronous request per answer, streamed tokens", tag("Adapt", AMBER), "Router; async handling with per-step timeouts for the agent path; progress messages while the agent works; full step trace written to the audit log"],
                  ["Ingestion script", "parse_disclosure.py run by an operator", tag("Rework", AMBER), "Becomes the extraction agent's tools on the platform core, triggered by the intake (B-08, M-21, M-23)"],
                  ["Embedding worker", "Container waking on NOTIFY", tag("Keep", GREEN), "Pattern reused for agent workers"],
                  ["Docker Compose", "Local development stack", tag("Keep for development", GREEN), "Production per AD-7: one container package on Linux GPU servers and Kubernetes (Kubernetes is Designed, not in the code; 4.11)"],
                  ["Agent runtime (platform core)", "None", tag("Add", RED), "Designed, not in the code: agent loop, tool registry, policy checks, budgets, kill switch, traces and evaluation gate, in our own code with no agent framework (AD-5, D-19, M-14); tool and policy interfaces kept independent so a framework can plug in later"],
                  ["Hybrid retrieval and reranker", "Vector search only", tag("Test, then add", AMBER), "PostgreSQL full-text search combined with the vector query (no new database); a cross-encoder reranker served with the other models if the bake-off shows a gain (M-30)"],
                  ["Router", "None", tag("Add", RED), "Designed, not in the code: deterministic choice between the fast path and the agent (M-25)"],
                  ["Tracing and dashboards", "Audit log only", tag("Add", RED), "Designed, not in the code: spans for every agent step (OpenTelemetry or equivalent) feeding the operations dashboards (B-12)"],
                  ["MCP server", "Planned", tag("Add, later", GREY), "Can publish the same tool definitions the agents use, so outside assistants and our agents share one governed tool set"]],
                 [34 * mm, 38 * mm, 24 * mm, W - 96 * mm], bold_first_col=True),
           P("<b>Not needed:</b> a second database, a vector database other than pgvector, a message broker, or a third-party "
             "agent framework on the core path (D-19).", "small")]
    st += [P("Agent frameworks and ontology tools assessed", "h2"),
           table([["Technology", "What it offers", "Verdict", "Why, and when to revisit"],
                  ["LangChain / LangGraph", "Agent loop and tool calling; a graph state machine with a Postgres checkpoint store; interrupts for human approval; durable-execution support when workflows are deterministic and idempotent", tag("Not adopted", AMBER), "The answer agent is a short loop with a hard step limit; the unit states in the candidate store already are the state machine, and approvals are database records; the controls we sell must be custom anyway; SaaS tracing conflicts with data staying in the bank. Revisit at the actions stage (D-17)"],
                  ["NVIDIA NeMo Agent Toolkit", "Wraps LangGraph agents with profiling, evaluation and GPU sizing", tag("Not adopted", AMBER), "Only useful if LangGraph is adopted; our load test (M-09) covers sizing. Not assessed further"],
                  ["Durable workflow engine (e.g. Temporal)", "Each step a retryable activity; survives process failure", tag("Revisit at D-17", GREY), "The Postgres work queue with row locks covers back-office and answer steps; needed only for long-running customer cases with confirmations and compensations"],
                  ["NVIDIA Auto Ontology", "Open-source framework that builds an ontology and semantic layer over relational databases (Databricks, Postgres, Snowflake, DuckDB) to help agents write correct SQL, with human certification, PII detection and an MCP server", tag("Watch, then spike", GREY), "Little fit for answering from the bank's documents, and our fee vocabulary must be governed and certified by banks (H-06), not generated. Possible use: drafting the per-bank adapter mapping (M-24) and, later, a semantic layer for personalisation (D-17). Details come from secondary sources, and its support for APIs, local models and maintenance are unverified: a one-week spike after go-live (9.1)"]],
                 [34 * mm, 48 * mm, 24 * mm, W - 106 * mm], bold_first_col=True)]

    st += [P("4.7 Models: roles, selection criteria and candidates", "h2"),
           P("The architecture needs several different models, and each role needs different things from its model. Choosing them is "
             "a design decision and a licence decision, so it is made by evidence on our own exam, not by public rankings. Today one "
             "family does nearly everything: Llama 3.2 3B answers customers (fine-tuned as rulebook-clerk-v3) and, by default, extracts "
             "rules (EXTRACTION_MODEL), and nomic-embed-text creates the embeddings. The facts below come from the publishers' own model "
             "cards and repositories, read on 4 December 2026; anything we could not confirm there is marked. Candidates are a shortlist for "
             "the bake-off, not a recommendation of a winner.")]
    st += [P("Roles and what each needs", "h2"),
           table([["Role", "Job", "Hard requirements", "Today"],
                  ["<b>Fast-path answerer</b>", "Turn the retrieved rule into a short answer in the fixed format", "Small and fast (first word under 250 ms); fine-tunable with LoRA; reliable structured output; permissive or acceptable licence", "Llama 3.2 3B, rulebook-clerk-v3"],
                  ["<b>Answer agent</b> (after go-live)", "Plan up to four read-only steps and write the answer", "8B-class; reliable tool calling and structured output in the serving stack; fits the GPU budget with the fast-path model; languages of the target segments", "None yet (M-25)"],
                  ["<b>Extraction agent</b>", "Read changed sections and write candidate units", "Accurate on tables and long context; structured output; cost per document set", "Llama 3.2 3B (default)"],
                  ["<b>Verification agent</b>", "Re-check each unit against its source", "<b>A different model family from the extractor</b>, so errors are not shared", "None yet (M-21)"],
                  ["<b>Grader, red-team, question-writer</b>", "Score answers, probe, write exam questions", "Different from the model being tested; larger is acceptable, since they handle only synthetic data and approved content", "Scripts (M-21)"],
                  ["<b>Embedding model</b>", "Vectors for rules and questions", "Dimension fits the index; languages of the target segments; licence; speed on CPU or GPU", "nomic-embed-text, 768 dimensions, English only (M-05)"],
                  ["<b>Intake checks</b>", "Not needed for production intake, which takes no PDF (D-37)", "Keeps every row and header; runs inside the bank's environment; licence", "pypdf plain text (M-27)"]],
                 [34 * mm, 42 * mm, W - 130 * mm, 54 * mm], bold_first_col=False)]
    st += [P("Language-model candidates", "h2"),
           table([["Model (size)", "Licence (from the publisher)", "Tool calling and structured output", "Languages per the model card", "Preliminary view"],
                  ["<b>Llama 3.2 3B</b> (current)", "Llama 3.2 Community License; obligations below", "Used today through the answer contract", "English and Hindi among others (as assessed in M-05)", "Keep for go-live; obligations to be met (M-29)"],
                  ["<b>Llama 3.1</b> 8B", "Llama 3.1 Community License (terms not re-read)", "Not re-checked", "Includes Hindi (not re-checked)", "Candidate: extractor, same family and tooling as today"],
                  ["<b>Qwen3</b> 4B, 8B", "Apache 2.0", "Tool calling documented on the card", "“100+ languages and dialects”", "Candidate: fast path (4B), answer agent (8B)"],
                  ["<b>Qwen3.5</b> 9B", "Apache 2.0", "Tool-call parsers listed for serving", "“201 languages and dialects”; Indian-language quality unverified", "Candidate: answer agent"],
                  ["<b>Ministral 3</b> 3B, 8B, 14B", "Apache 2.0", "“Native function calling and JSON outputting”", "“Dozens”; the list names no Indian language", "Candidate: fast path (3B), extractor or verifier"],
                  ["<b>Granite 4.1</b> 8B; Granite 4.0 micro, tiny, small", "Apache 2.0", "Tool calling documented on the card", "Twelve languages listed, none Indian; the card says fine-tuning for other languages is allowed", "Candidate: verifier or extractor (a different family from the answerer)"],
                  ["<b>Gemma 4</b> E4B, 26B-A4B, 31B", "Apache 2.0 (Gemma 3 used the Gemma terms)", "Not checked", "Not checked", "Candidate to check"],
                  ["<b>Nemotron Nano 9B v2</b>", "NVIDIA licence (“other”): read before use", "Not checked", "Not checked", "Not before the licence is read"]],
                 [32 * mm, 30 * mm, 34 * mm, 38 * mm, W - 134 * mm], bold_first_col=False),
           P("A model that is “open-weight” is not necessarily open source: the licence still sets conditions. Apache 2.0 and MIT licences ask "
             "mainly that notices are kept. Sizes and licences are from Hugging Face model pages and the vendors' cards; quality on our questions "
             "is not yet known for any candidate except Llama 3.2 3B.", "small")]
    st += [P("Extraction: fix the inputs before changing the model", "h2"),
           P("Nothing measured so far shows that extraction needs a larger model. Fix the causes below, then compare Llama 3.1 8B and one "
             "Apache 2.0 candidate with the current 3B on the same pages. The verifier stays a different family from the extractor.", "small"),
           table([["Defect seen", "Cause", "Fix"],
                  ["Fee tables became bare numbers", "pypdf flattens the table before any model sees it", "Check table fidelity in each bank's contract data at onboarding (B-07)"],
                  ["Rules with wrong titles", "Likely the title example in the prompt (M-18)", "Prompt"],
                  ["Definitions and procedures missing", "The prompt tells the model to skip definitions", "Prompt and schema (M-18)"],
                  ["Clauses dropped in dense sections", "Cap of 10 rules per chunk", "Smaller chunks or a higher cap"]],
                 [56 * mm, W - 56 * mm - 46 * mm, 46 * mm], bold_first_col=True)]
    st += [P("Embedding-model candidates", "h2"),
           table([["Model", "Dimensions", "Licence", "Languages and evidence", "What changing it means"],
                  ["<b>nomic-embed-text</b> (current)", "768", "Apache 2.0", "English; the language gap in M-05", "Nothing"],
                  ["<b>nomic-embed-text-v2-moe</b>", "768", "Apache 2.0", "Multilingual per the publisher; Indian-language retrieval not yet tested by us", "Same dimension: re-embed every rule, no schema change"],
                  ["<b>gte-multilingual-base</b>", "768", "Apache 2.0", "Multilingual; not yet tested by us", "Same dimension: re-embed every rule, no schema change"],
                  ["<b>bge-m3</b>", "1024", "MIT", "Multilingual; one third-party Indian-language benchmark scores it highest of the models it compares (not verified by us)", "New dimension: a new column and index (the column is vector(768) today), then re-embed"],
                  ["<b>multilingual-e5-large</b>", "1024", "MIT", "Multilingual; a third-party Hindi benchmark has it behind bge-m3", "New dimension, as above"],
                  ["<b>Qwen3-Embedding-0.6B</b>", "1024", "Apache 2.0", "Multilingual per the publisher; not yet tested by us", "New dimension, as above"]],
                 [36 * mm, 22 * mm, 18 * mm, W - 130 * mm, 54 * mm], bold_first_col=False),
           P("Because each rule is re-embedded by a database trigger and a job queue, re-embedding after a change is routine (sql/03, "
             "workers/embedding_worker.py); the retrieval gate (0.70) and RETRIEVAL_K must then be recalibrated per bank and language (M-04).", "small")]
    st += [P("Table-reading candidates (prototype only)", "h2"),
           table([["Tool", "Licence (repository)", "Notes"],
                  ["<b>pypdf</b> (current)", "Not re-checked here", "Text only: tables lose their rows and headers (B-07, M-27)"],
                  ["<b>pdfplumber</b>", "MIT", "Not needed for production (no PDF intake); needs tuning per layout if used for the prototype"],
                  ["<b>Camelot</b>", "MIT", "Not needed for production (no PDF intake)"],
                  ["<b>Docling</b>", "MIT", "Layout and table-structure models; runs locally"],
                  ["<b>Marker</b>", "Apache 2.0 (code); the licence of its model weights is not confirmed", "Layout-aware conversion; third-party comparisons report it needs a GPU; check the weight terms before use"]],
                 [34 * mm, 52 * mm, W - 86 * mm], bold_first_col=False),
           P("These are compared on each bank's fee schedules (T3.1 in the engineering guide): the metric is every row and header preserved.", "small")]
    st += [P("Licence obligations to meet", "h2"),
           table([["Licence", "What it asks", "Consequence here"],
                  ["Apache 2.0, MIT", "Keep the licence and copyright notices; Apache 2.0 also asks for a notice of changes", "Record in the model card and in the registry (M-10); no naming or user-count conditions"],
                  ["Llama 3.2 Community License", "Pass the licence on; display “Built with Llama”; keep the Notice file; put “Llama” at the start of the name of any fine-tuned model that is distributed or made available; follow the Acceptable Use Policy; request a licence from Meta if the licensee's monthly active users exceeded 700 million on the release date",
                   "Our fine-tuned model is called rulebook-clerk-v3. If it is made available to a bank, it must carry “Llama” at the start of its name and the notices. Legal to confirm how the licence applies to a hosted service and to a bank-hosted deployment (M-13)"],
                  ["Gemma 3 terms; NVIDIA licence", "Separate terms with their own conditions and use policies", "Read in full before any use; not assessed here"]],
                 [34 * mm, W - 100 * mm, 66 * mm], bold_first_col=False),
           P("The Llama 3.2 terms above are from Meta's published licence text. The multimodal-model restriction for the EU in Meta's use policy covers the vision "
             "models, not the 1B and 3B text models we use, according to Meta's FAQ as reported by press; Legal should confirm from the primary documents.", "small")]
    st += [P("Hosted open-weight models only, with a managed-model option (D-23)", "h2"),
           P("All models run inside the bank's environment, which keeps customer data and rules inside the perimeter and lets each version be "
             "pinned by digest. A managed frontier model is stronger on hard reasoning but sends prompts to a third party and can change or be "
             "withdrawn on the vendor's schedule. A model that never sees customer data (exam question writing, red-teaming, grading) could use "
             "one under a data processing agreement; this is recorded as an option, off by default, until the outsourcing and data-residency "
             "review (M-13). Pinned weights are stable, but a model's outputs still vary between runs, which is why repeated-run consistency is measured.", "small")]
    st += [P("How a model is chosen: the bake-off", "h2")]
    st += bullets([
        "<b>Same test for every candidate:</b> the coverage exam on real data (B-10), the frozen release exam, the fairness gates (M-01), and for agent roles the path-level exam (M-26).",
        "<b>Same conditions:</b> the production serving stack (vLLM), the same GPU, the same answer contract with structured output, the same fine-tuning recipe where fine-tuning applies.",
        "<b>Measured per role:</b> answer accuracy and misquotes caught, escalation recall, tool-call accuracy and step counts, first-word latency and throughput, memory use, consistency over repeated runs (pass^k), and the effort to fine-tune.",
        "<b>Baselines included:</b> the base model with a good prompt and the guardrail, against the fine-tuned model; and for retrieval, hybrid search, a reranker and a per-product long-context read, against vector search alone (M-30).",
        "<b>Change one thing at a time:</b> swapping a model changes tool signatures, instruction following and structured-output reliability, so each swap passes the regression gate before it replaces a baseline.",
        "<b>Constraints applied first:</b> the licence must be acceptable to Legal; the model runs inside the bank's environment; weights pinned by digest in the model registry.",
        "<b>Independence rules:</b> the verification model is from a different family than the extractor; the grader is not the model being graded.",
        "<b>Result recorded as D-21,</b> with the exam report attached, and re-run whenever a candidate is replaced.",
    ])
    st += [P("What carries over when a model changes", "h2"),
           table([["Component", "Independent?", "What to check"],
                  ["Guardrail and figure checks", "Yes", "Nothing: it reads text, not the model"],
                  ["Answer contract (JSON schema)", "Mostly", "Structured-output support in the serving stack for that model; the tool-call parser for that family"],
                  ["Training data and recipe", "Mostly", "Chat template and tokeniser differ per family; the synthetic generator and exam are unchanged"],
                  ["Model gateway and registry", "Yes", "Register the new artifact by digest; switch by configuration (T5.11)"],
                  ["Embeddings and retrieval", "No", "Re-embed, recalibrate the gate and RETRIEVAL_K per bank and language"],
                  ["Evidence and audit", "Yes", "Records model id and version on every answer (R-09)"]],
                 [48 * mm, 30 * mm, W - 78 * mm], bold_first_col=True)]

    st += [P("4.8 Design review against industry guidance", "h2"),
           P("The design was reviewed against the <i>AI Engineering and System Design Interview Playbook</i> (LevelUp Labs), a guide to what "
             "experienced AI engineers are expected to weigh. It is interview-preparation material, not a standard, and some of its figures "
             "could not be verified, so only its reasoning is used. Each finding is Aligned, Review (the design is defensible but needs a "
             "recorded answer) or Gap (something is missing).")]
    st += [table([["Topic", "The guidance", "This design", "Finding", "Action"],
                  ["<b>Agents or workflows</b>", "Multi-agent only for parallel, independent work or an overloaded context; coordination through a shared database is not multi-agent", "About eight back-office roles coordinated through the candidate store states; most follow a fixed plan", tag("Review", AMBER), "D-22 decided: workflow agents (fixed steps) and one planning agent, on the same platform"],
                  ["<b>Retrieval</b>", "Fix retrieval cheaply first: metadata filters, hybrid search, a reranker; measure context recall and precision", "Vector search only; right rule in the top 2 for 60% of real questions", tag("Gap", RED), "M-30: product filter, K=4, hybrid search, reranker; re-chunking or a new embedding model only if needed (T9.7)"],
                  ["<b>Judges</b>", "Calibrate model judges against experts with an agreement statistic before they gate a release", "Graders and the verifier are checked by agreement with people on a sample", tag("Gap", RED), "M-31: kappa threshold before a judge can gate (T7.8)"],
                  ["<b>Repeated-run reliability</b>", "A single-run score hides inconsistency; measure pass^k", "Each exam case runs once", tag("Gap", RED), "M-31: repeated runs in the path-level exam (T14.4)"],
                  ["<b>Hidden instructions</b>", "Assume the model can be steered; the application is the cage: egress allowlists, narrow typed tools, human approval", "Allowlists, per-agent database roles, read-only typed tools, human approval and the guardrail; no written threat model for untrusted text", tag("Review", AMBER), "M-32: threat model, schema-only extraction output, no outbound network for agents (T1.14, T5.12)"],
                  ["<b>Model choice</b>", "Do not chase leaderboards; swapping models breaks tools and structured output; settle a baseline", "Bake-off on our exam (D-21); several models planned", tag("Aligned", GREEN), "Fix a baseline per role and a regression gate for each swap (4.7, T9.6)"],
                  ["<b>Fine-tuning</b>", "Not the first step; only when the model has the right context but the wrong form; distilling to a small model is an economics lever", "A fine-tuned 3B model for form and cost", tag("Aligned, check", AMBER), "Record the base-model-with-prompt comparison in the training report (T9.4)"],
                  ["<b>Long context</b>", "Long context suits whole-corpus synthesis, RAG suits lookups; models attend unevenly across long prompts", "RAG with rule-level citations, which the guardrail needs", tag("Review", AMBER), "A per-product long-context baseline in the retrieval bake-off (T9.7)"],
                  ["<b>Latency</b>", "Find the delay in traces; separate time to first token from throughput; stream", "Fast path under 250 ms; agent first word under 1 s with up to four sequential steps", tag("Review", AMBER), "Confirm the agent target from the traced step budget before the gate uses it (10.3, T14.3)"],
                  ["<b>Open-weight or managed</b>", "Route by task; a managed model as an escalation tier for de-identified reasoning", "Open-weight in the bank's environment only", tag("Aligned", GREEN), "D-23: managed option recorded for non-customer roles, off by default"]],
                 [27 * mm, 42 * mm, 40 * mm, 18 * mm, W - 127 * mm], bold_first_col=False),
           P("Already consistent with the guidance: the deterministic guardrail and database enforcement over model compliance; a harness with "
             "allowlists, budgets and a kill switch; the answer agent added only after go-live and launched in shadow mode (D-18); our own thin "
             "runtime over a framework (D-19); and evaluation at the centre, with a frozen exam, fairness gates and launch gates.", "small")]

    st += [P("4.9 Relationships between clauses: unit_link", "h2"),
           P("Card terms are connected: a clause refers to the Schedule of Charges, a definition governs several clauses, a new version "
             "supersedes an old one, a clause applies to some products, a regulation affects many clauses. These are held as <b>typed, "
             "approved links in PostgreSQL</b>. A graph database with a rule engine was assessed and not adopted (D-24, AD-15): our "
             "rulebook is quoted text, not executable rules, so there is no rule engine to convert; the links are one or two steps deep; "
             "and links with learned weights would let software re-weight a bank's terms. <b>Status: Designed, not in the code today.</b>")]
    st += [table([["Column", "Content"],
                  ["link_id, bank_id", "Identity and the owning bank"],
                  ["from_unit_id", "The clause or definition the link starts from"],
                  ["link_type", "refers_to · defines · supersedes · applies_to · governed_by (a closed list; no weights or scores)"],
                  ["target_type, target_id", "unit, product or regulation reference"],
                  ["source_ref", "The document, section and page that justify the link"],
                  ["origin", "set-level step, contract data or approver"],
                  ["state, version, effective_from, effective_to", "Same lifecycle as a unit: proposed in the candidate store, published to the approved index only through approval and the publishing function"]],
                 [48 * mm, W - 48 * mm], bold_first_col=True)]
    st += bullets([
        "<b>Where it lives:</b> candidate.unit_link while proposed; approved.unit_link once approved; consumers read api.unit_link_vw, filtered by the customer's bank and product.",
        "<b>How it is filled:</b> the set-level step finds references, definitions and supersessions; contract data states them where it can; the approver can add or remove one.",
        "<b>How it is queried:</b> ordinary joins, and a recursive query with a depth limit of two, indexed on (from_unit_id, link_type) and (target_type, target_id).",
        "<b>Uses:</b> an approver sees what a change affects; the answer agent gets one read-only follow_link tool; the guardrail still checks every figure against the clauses actually retrieved.",
        "<b>Revisit when:</b> the exam shows multi-step questions that links cannot answer, cross-bank impact analysis outgrows SQL, or account actions need a policy engine (a separate decision from a graph database).",
    ])
    st += [P("4.10 The agentic environment", "h2"),
           P("The environment is fixed as below. Changing any row is an architecture decision, not an implementation choice.", "small"),
           table([["Concern", "Choice", "Why"],
                  ["Runtime", "Our own Python package, agentcore (AD-5, D-19)", "The controls are custom whichever framework is used"],
                  ["Frameworks", "No LangChain, LangGraph or general-purpose assistant agents (such as OpenClaw) on any path", "A bank needs narrow, auditable behaviour; broad machine and account access is the opposite"],
                  ["Agent kinds", "Workflow agents (fixed steps) and one planning agent (D-22)", "Honest claims; planning is earned by evidence"],
                  ["State and queue", "PostgreSQL rows claimed with row locks and woken by notifications", "One place for state, audit and recovery"],
                  ["Tools", "Typed internal functions with a schema and a side-effect class; MCP only as an outward interface, later", "No raw SQL or open web access for any agent"],
                  ["Models", "Self-hosted open-weight models behind one gateway, chosen by bake-off (4.7)", "Residency and pinned versions"],
                  ["Sandbox and network", "Agents run in containers with outbound network denied except the model gateway and database", "A steered model cannot send data out (M-32)"],
                  ["Identity and permissions", "One identity and one database role per agent", "Enforced twice: harness and database"],
                  ["Observability", "Run traces in the database, OpenTelemetry spans, security events forwarded to the bank", "No external tracing service"],
                  ["Release", "Evaluation gate; model, prompt and tool versions in the registry; kill switch and rollback", "Every change is tested and reversible"]],
                 [34 * mm, W - 34 * mm - 62 * mm, 62 * mm], bold_first_col=True)]
    st += [P("4.11 Deployment, sovereign hosting and bank integration", "h2"),
           P("The product is <b>ready to run</b>: a bank does not have to buy servers or agree a design before it can see and pilot it "
             "(D-25). One versioned package installs in three places. Production data of a real bank still needs that bank's contract, "
             "due diligence and approval in every profile.")]
    st += [Spacer(1, 3 * mm),
           table([["", "A. Managed by us", "B. Bank's cloud account", "C. Bank's data centre"],
                  ["<b>Who runs it</b>", "We do, one isolated environment per bank, in an Indian region", "Bank owns the account; we install and support", "Bank's operations, with our package and support"],
                  ["<b>Hardware lead time</b>", "None", "Short: cloud GPU quota in an Indian region", "Procurement of GPU servers"],
                  ["<b>Bank's reviews</b>", "Heaviest: outsourcing due diligence, audit and inspection rights, certifications", "Moderate: access, network and software review", "Software and security review"],
                  ["<b>Best for</b>", "Demonstration, pilot, smaller issuers", "Banks with an approved cloud", "Banks that require on-premises or air-gapped"]],
                 [30 * mm, (W - 30 * mm) / 3, (W - 30 * mm) / 3, (W - 30 * mm) / 3], bold_first_col=False),
           P("<b>Sovereign infrastructure candidates</b> for profile A and B: Indian regions of the large clouds (for example AWS Mumbai and "
             "Hyderabad, or Azure's India regions) and Indian providers with GPU capacity (for example E2E Networks, Yotta, Tata "
             "Communications). The Reserve Bank has announced an Indian Financial Services Cloud for regulated institutions; its current "
             "availability is not confirmed. Provider claims, government empanelment and GPU availability come from vendor and consultancy "
             "pages and must be checked at source before selection.", "small"),
           P("<b>Regulatory points for Legal to confirm</b> (M-13): payment-system data must be stored in India; the Reserve Bank's IT "
             "outsourcing directions put due-diligence, audit and sub-contractor duties on the bank and its provider; and draft guidance on "
             "model risk management (June 2026) covers third-party and AI models, so check whether it has been finalised. These come from "
             "secondary summaries, not our reading of the directions.", "small")]
    st += [P("What ships in the package", "h2")] + bullets([
        "Versioned container images and one Helm chart; pinned model files with their hashes and licences; database migrations.",
        "Infrastructure-as-code for profiles A and B; an offline bundle and install runbook for profile C.",
        "Install, upgrade, rollback, backup and restore runbooks; sizing guide from the load test; health checks and dashboards.",
        "A demonstration environment on public bank documents and synthetic data only, which needs no bank agreement.",
        "Vendor assurance pack: architecture, data flows, threat model, test evidence, model card, and certifications as they are obtained.",
    ])
    st += [P("How it connects to the bank", "h2"),
           table([["Connection", "Interface", "Design", "Item"],
                  ["Customer channels", "REST through the bank's API gateway (mTLS or OAuth 2.0)", "Token carries the customer; no bank or card in the request", "B-01, B-02"],
                  ["Card the customer holds", "Lookup in the card-account system", "Cached briefly; failure escalates, never guesses", "B-02, D-02"],
                  ["Documents and data", "Event, webhook, file drop or API subscription (Designed; not in the code)", "Section 5", "B-08, M-24"],
                  ["Content approval", "Approver console (Designed; not in the code)", "Role-based; nothing goes live without it", "B-05"],
                  ["Contact-centre handover", "Adapter to the case or contact-centre system", "Sends reason code, masked question, matched rules and run id; returns a reference for the customer; retries, and a contact text if unavailable", "M-33"],
                  ["Staff sign-on", "OIDC or SAML to the bank's identity provider", "Roles: approver, staff, compliance, operator; the bank's multi-factor rules; no local accounts", "M-34"],
                  ["Security events", "Syslog or OpenTelemetry to the bank's monitoring", "Sign-in failures, approvals, role changes, kill switch, policy refusals, blocked outbound calls; no personal data", "M-35"],
                  ["Bank's own assistants", "MCP, later", "Read-only tools under the same harness", "T14.6"]],
                 [34 * mm, 46 * mm, W - 100 * mm, 20 * mm], bold_first_col=True)]

    st += [P("4.12 Conversation history, voice and spend summary", "h2"),
           P("Later enhancements, none built. They sit around the answer path and do not change it. None starts ahead of the exam "
             "failures (10.4): history and voice would only deliver wrong answers more conveniently. Order: session memory, saved "
             "history, English voice, spend summary after personalisation.", "small"),
           P("<b>Chat history and memory (D-20)</b>"),
           table([["Layer", "Holds", "Shown to the model?"],
                  ["Session memory", "The last few turns, size-capped", "Yes, only to turn a follow-up into a full question, which is then searched as usual"],
                  ["Saved history", "Past conversations of a signed-in customer who opted in", "No: it is for the customer to read"],
                  ["Preferences", "A few explicit settings, such as language", "Only as settings, never as facts"]],
                 [34 * mm, W - 34 * mm - 76 * mm, 76 * mm], bold_first_col=True),
           Spacer(1, 2 * mm),
           table([["Table (same PostgreSQL)", "Main fields"],
                  ["conversation", "bank, customer reference, card product, channel, consent, started, expires"],
                  ["message", "conversation, order, role, text with personal data masked before writing"],
                  ["answer_evidence", "message, rule and rule version, audit record"],
                  ["preference", "customer reference, setting, consent date"]],
                 [44 * mm, W - 44 * mm], bold_first_col=True),
           P("Fees never come from memory: every question searches the current rules, and a saved answer whose rule has since changed "
             "is marked out of date. History is separate from the audit log, which has its own retention and is not deleted on the "
             "customer's request. A customer sees only their own rows, enforced in the database. In the staff pilot a conversation "
             "belongs to one customer call, never to the staff member across calls.", "small"),
           P("<b>Context budget (D-34).</b> Today each question stands alone: the model receives the instructions, up to four rules "
             "and the question, in a 4,096-token window, with the answer capped at 320 tokens. With session memory: at most the last "
             "4 to 6 turns, about 1,500 tokens (proposed), older turns dropped rather than summarised by a model; earlier turns only "
             "clarify the question and are never evidence; one customer and one card product per context; personal data masked "
             "before reuse; follow-up questions in the exam. A larger window is not better: it adds room for error and more personal "
             "data in the prompt.", "small"),
           P("<b>Voice input</b>"),
           table([["Concern", "Design"],
                  ["Path", "Speech to text, then the same answer path; spoken replies optional and later"],
                  ["Mistakes", "The transcript is shown and can be corrected before answering"],
                  ["Residency", "Speech recognition runs in our environment; no browser feature that sends audio to its vendor"],
                  ["Audio", "Not stored"],
                  ["Candidates", "Whisper; AI4Bharat models for Indian languages. Licences and accuracy not yet checked"],
                  ["Scope", "English first, in the app. Other languages need search and answers to handle them (M-05). Telephone voice is a separate project"]],
                 [30 * mm, W - 30 * mm], bold_first_col=True),
           CondPageBreak(50 * mm),
           P("<b>Spend summary</b> (a fixed workflow, not a planning agent)"),
           table([["Step", "What happens"],
                  ["Trigger", "The bank's statement run"],
                  ["Calculate", "Code computes totals, categories and highlights from the bank's transaction data, fetched for that customer"],
                  ["Word", "The model words the highlights; every figure is checked against the calculation"],
                  ["Send", "Through the bank's own notification channel, only to customers who opted in"],
                  ["Limits", "Must match the official statement and say it is not one; no financial advice; no marketing without separate consent"]],
                 [30 * mm, W - 30 * mm], bold_first_col=True),
           P("Before building it, confirm the bank does not already offer such a summary.", "small")]

    # ------------------------------------------------------------------ 5 bank integration
    st += [P("5. Bank integration: document and data intake", "h1"),
           P("The help desk receives a bank's card information from the processes that already produce it. <b>Key facts "
             "generation</b> in card issuance produces the Key Fact Statement and the MITC, which Indian card issuers give "
             "applicants under the RBI credit card directions (to be confirmed by legal review, M-13). <b>Document "
             "publication</b> produces the cardmember agreement and the usage guide. Both triggers use the same intake, the "
             "same inbound contract and the same mode rules."),
           P("5.1 Where the help desk sits", "h2"),
           Spacer(1, 2 * mm),
           P("The help desk consumes <b>product-level</b> documents: the terms of each card product, which change when the "
             "product team changes fees, terms or the template. Customer-specific key facts (approved limit, personalised rate) "
             "are not consumed at go-live; they belong to the personalisation enhancement (2.4).", "small")]
    st += [P("5.2 Intake: contract data only; the bank chooses push or API", "h2"),
           P("The bank decides, and its contract with us records, how each <b>document type</b> reaches us: as <b>structured contract "
             "data</b>, pushed by the bank or read from its APIs. PDFs are not an intake route (D-37). A typical bank sends the KFS and "
             "MITC figures from its product or pricing system, and the cardmember agreement and usage guide from its document system. "
             "Every unit has exactly one source. Whichever transport the bank picks, the content fills the same inbound contract, "
             "<b>card-product-terms/v1</b>, and ends in the same candidate record, so everything downstream (approval, approved index, "
             "retrieval, guardrail, audit) is identical. The set-level step still works across all of a product's units, "
             "so a disagreement between the KFS and the agreement is reported to the bank as before."),
           table([["", "PDF path (retired)", "Contract data mode"],
                  ["The bank sends", "A document set with a manifest: KFS, MITC, cardmember agreement and usage guide, each labelled with its type and the products it covers", "The same content as data: fees with code, value and source; and text-only terms (procedures, rights, definitions), each with a topic code. Every unit must carry the wording disclosed to the customer and its document reference (document type and section), so answers can cite the disclosed document; a unit without them is rejected"],
                  ["Delivered by", "Event, webhook or batch drop", "Pushed (event, webhook, batch drop) or pulled by API subscription (5.4); a bank's own API schema is mapped by an adapter (AD-13)"],
                  ["How the candidate store is reached", "Rules extracted from each document, each checked to appear word for word in it; then the set-level step (5.3)", "Schema and consistency validation; no model involved"],
                  ["Strengths", "No effort for the bank: it sends what it already generates", "Figures arrive exact and already tied to a product and fee code"],
                  ["Weaknesses", "Extraction can misread tables or titles (B-07)", "The bank maps its data to our fee vocabulary once"],
                  ["Typical use", "Cardmember agreement and usage guide; any document at onboarding; banks without clean product data", "KFS and MITC figures from the bank's product or pricing system; steady state"]],
                 [30 * mm, (W - 30 * mm) / 2, (W - 30 * mm) / 2], bold_first_col=True)]
    st += [P("5.3 How a submission is identified, checked and routed", "h2")] + bullets([
        "<b>Declared:</b> every submission states its contract version and mode; the bank's configuration states which mode "
        "each document type uses, for which products. A submission in the wrong mode for its document type is rejected.",
        "<b>Verified:</b> the content must match the declaration (contract data valid against the schema). "
        "A mismatch is rejected with a reason, never reinterpreted.",
        "<b>Routed:</b> free text to the extraction agents, the set-level step and an independent verification agent; contract "
        "data to schema and consistency validation. Either way the bank approves before anything goes live (7.6).",
    ])
    st += [table([["Check", "PDF path (retired)", "Contract data mode"],
                  ["Right kind of input", "Not applicable: no PDF intake", "Valid against card-product-terms/v1"],
                  ["Complete", "Rules found for each product named; topic families the documents are expected to cover found or reported missing", "Every mandatory fee code and topic family present for each product, in the product's resulting state (current content plus the delta, 5.5)"],
                  ["Internally consistent", "Each extracted rule appears word for word in its document; a clause whose words and figures disagree is rejected", "Every figure in the wording equals the structured value (reuses the guardrail's figure and currency reader)"],
                  ["Consistent across the set", "Set-level step: duplicates merged into one rule citing both documents; disagreements between documents reported to the bank; references linked; definitions collected into a glossary", "Each submitted unit checked against the product's current approved index set: duplicates and disagreements reported to the bank (5.5)"],
                  ["Valid in time", "Effective date stated", "No overlapping effective periods; supersedes points to a real earlier submission"]],
                 [30 * mm, (W - 30 * mm) / 2, (W - 30 * mm) / 2], bold_first_col=True),
           P("The bank receives a validation report and a status for every submission: received, validated or rejected, "
             "awaiting approval, published.", "small")]
    st += [P("5.4 Delivery and processing rules", "h2"),
           table([["Rule", "What it means"],
                  ["Transport", "Push: the bank's event bus or a webhook to the intake API, or a batch file drop (manifest plus files) for banks that run nightly batches. Pull: API subscription to the bank's product or pricing API, for contract data (below). The contract is the same whatever the transport"],
                  ["Asynchronous", "The intake acknowledges at once and processes in minutes; the bank's issuance never waits for the help desk, and catches up after any outage"],
                  ["Exactly once", "Event IDs recorded so a repeated delivery is processed once; failures go to a dead-letter queue and are retried"],
                  ["One version once", "Each product terms version is ingested once, identified by version and checksum; an identical resubmission is a no-op"],
                  ["Supersedes, not replace-all", "A submission replaces exactly the versions it names (per document: a new usage guide replaces only usage-guide rules), and within that, only what changed (5.5); history is kept so any past answer can be reproduced"],
                  ["The model sees chunks, not documents", "Extraction reads each document in pieces of about 2,200 characters, never a whole document or set; anything that needs the whole set is done by deterministic code in the set-level step"],
                  ["Restricted fetching", "Content is fetched only from the bank's APIs or document store inside its network; no arbitrary URLs"],
                  ["Initial load", "At onboarding the bank sends every product's current contract data; events keep the help desk current after that"],
                  ["Approval", "In the review console at go-live, where the approver sees a change summary and every flagged unit with its source (7.6); upstream attestation by an authorised bank system later (D-13)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True)]
    st += [P("API subscription: contract data read from the bank's APIs", "h2"),
           table([["Concern", "How it is handled"],
                  ["Initial load", "A full snapshot of every product's terms through the API"],
                  ["Keeping current", "A change feed read from a stored cursor (everything changed since the last read), or the bank's change events where it offers them; each change is a unit-level delta (5.5)"],
                  ["Order and gaps", "Changes applied in sequence per product; a missing sequence number or an expired cursor triggers a fresh snapshot"],
                  ["Reconciliation", "A scheduled full snapshot (proposed: weekly) compared with the approved index; any difference is a defect"],
                  ["Bank's own schema", "A per-bank adapter maps its fields and fee codes to card-product-terms/v1 and the shared fee vocabulary; versioned, with contract tests, so a change in the bank's API fails the tests instead of silently changing answers"],
                  ["API unavailable", "The help desk keeps serving the last approved version; retries with backoff; an alert when the freshness objective is at risk"],
                  ["Security", "Only allowlisted bank endpoints inside its network; client authentication (mTLS or OAuth client credentials); read-only scope"],
                  ["Approval", "In the review console at go-live, as for any submission; upstream attestation once the bank's product system is trusted as the approval of record (D-13)"]],
                 [36 * mm, W - 36 * mm], bold_first_col=True)]
    st += [P("5.5 Change handling: process the delta, not the document", "h2"),
           P("Most changes are small: one fee revised, one benefit added. Adding one rule must cost about one rule's worth of "
             "extraction, verification, approval and embedding, not a full re-ingestion of a 40-page agreement. The bank's "
             "unit of change is one unit of its contract data; the help desk's processing is a delta."),
           table([["", "Contract data mode", "PDF path (retired)"],
                  ["What the bank sends", "Only the changed units, each marked add, supersede or retire, pushed or read from the API change feed", "A new version of the whole document (a PDF cannot carry one rule)"],
                  ["How the delta is found", "Declared by the bank", "Derived: section diff against the previous version in the source corpus, then unit diff by content hash"],
                  ["What is processed", "The declared units", "Only new or changed sections, through the extraction agents"],
                  ["Unchanged content", "Untouched", "Carried forward to the new document version by reference: no re-extraction, re-verification, re-embedding or re-approval"]],
                 [34 * mm, (W - 34 * mm) / 2, (W - 34 * mm) / 2], bold_first_col=True),
           Spacer(1, 2 * mm),
           table([["Step", "What happens", "Cost for one added rule"],
                  ["1. Checksum", "A submission identical to the current version is a no-op", "None"],
                  ["2. Verify declared units", "Check that each declared unit has a source in the submission and a valid schema", "Code, seconds"],
                  ["3. Extract changed sections", "Only new or changed sections go to the extraction agents", "About one model chunk"],
                  ["4. Unit diff", "Compare new units with the old ones by content hash: added, changed, removed", "Code"],
                  ["5. Scoped validation", "Unit checks and the verification agent only for new or changed units; set-level checks for them against the product's current approved index set (duplicates, disagreements, references), as database queries", "One unit"],
                  ["6. Approval", "The change summary lists added, changed and removed units with their source (7.6)", "One decision"],
                  ["7. Publish", "The new version is the carried-forward units plus the delta; only new or changed units are embedded and added to the vector index", "One embedding"]],
                 [36 * mm, W - 72 * mm, 36 * mm], bold_first_col=True)]
    st += bullets([
        "<b>Removal is a change too:</b> a unit missing from the new version is retired, never deleted, and shown to the "
        "approver as removed. A dropped fee matters as much as an added one.",
        "<b>Fall back to full extraction</b> when the diff cannot be trusted: a new template, sections renumbered or reflowed, "
        "or more than an agreed share of the document changed (proposed: 30%).",
        "<b>Scheduled full reconciliation:</b> re-extract everything when the extraction model or prompt changes, and "
        "quarterly; compare with the delta-built state, and treat any difference as a defect.",
        "<b>Lineage stays complete:</b> carried-forward units record the document version they now belong to, so every "
        "answer traces to the exact document in force.",
    ])
    st += [P("5.6 Deliberately excluded", "h2"),
           table([["Option", "Decision", "Reason"],
                  ["Hybrid mode (PDF and data, cross-checked)", "Excluded", "Both come from the same bank, which is accountable for its content; one source per unit keeps intake simple. A mode per document type is not hybrid: nothing is supplied twice. Cross-checking possible later as an optional service"],
                  ["Per-customer key facts", "Deferred", "Personalisation enhancement (2.4); requires consent and a DPIA update"],
                  ["Customer or aggregator uploads", "Deferred", "Fleet 2 (2.2)"]],
                 [48 * mm, 22 * mm, W - 70 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ 6 knowledge bases
    st += [P("6. Knowledge bases", "h1"),
           P("The data the help desk depends on is managed as <b>knowledge bases</b>: each has an accountable owner, a "
             "published contract, a stable address, versions, quality and freshness objectives, and known consumers. "
             "<b>Knowledge as a product</b> is that discipline; <b>knowledge bases</b> are the deliverables that solve a business "
             "problem and may package data with models. The help desk itself is such a product, built on governed knowledge "
             "bases rather than raw data (AD-1). The inbound contract (section 5) is what the bank sends; the contracts "
             "below are what the platform publishes to its consumers.")]
    st += [P("6.1 Portfolio", "h2"),
           table([["Knowledge base", "Contents and address", "Owner", "Consumers", "When"],
                  ["<b>Cardholder Help Desk API</b> (consumer-facing)", "Bank Rulebook, Card Product Catalogue and Fee Facts + model + guardrail + audit; offered under the answer contract with KPIs as service levels", "AI product owner", "Bank apps and web, contact-centre desktop", "Go-live"],
                  ["Bank Rulebook", "Approved clauses, procedures and definitions (glossary) from the bank's four document types, verbatim, with embeddings and lineage; addressed by rule ID and version", "Knowledge base owner (bank)", "Help desk, staff evidence view, auditors", "Go-live"],
                  ["Card Product Catalogue", "The bank's card products and tiers, from its product master, mapped to the shared fee vocabulary", "Bank product team; platform owns the vocabulary", "Search filter, guardrail (M-11)", "Go-live"],
                  ["Fee Facts", "Structured fees and limits per product and currency, each linked to its clause", "Knowledge base owner (bank)", "Guardrail; fee calculator (2.4)", "Go-live (from contract data), GA"],
                  ["Answer Audit and KPI", "Masked questions, cited rules, guardrail results, model versions, timings; daily KPIs", "AI product owner", "Compliance, model risk, fairness reviews, operations", "Go-live"],
                  ["Evaluation Sets", "Frozen and real-data exams with expected outcomes and segment labels", "Responsible AI lead", "Release gates, independent validation", "Go-live"],
                  ["Customer Context", "A customer's transactions, limit and rate, fetched live; consent-gated; never leaves the bank's domain", "The bank", "Personalisation", "Enhancement"]],
                 [32 * mm, W - 138 * mm, 32 * mm, 42 * mm, 32 * mm], bold_first_col=True)]
    st += [P("Downstream consumers", "h2"),
           table([["Consumes", "Consumer", "What they get", "From"],
                  ["Answers", "Contact-centre staff", "Answers with the source rule", "Staff pilot"],
                  ["", "Cardholders (app, website, chat)", "Plain answers or a handover", "Go-live"],
                  ["", "Case or contact-centre system", "Handed-over questions with context (M-33)", "Go-live"],
                  ["", "The bank's own assistant or staff copilot", "The help desk as a tool over MCP", "After go-live"],
                  ["Approved content", "Fee calculator and other bank applications", "Structured fees and limits by card product", "Enhancement"],
                  ["", "Branch and training teams", "One current, approved source of card terms", "Proposed"],
                  ["", "Card product team", "Disagreements found between their documents (M-19)", "Go-live"],
                  ["Records", "Compliance and auditors", "Question, answer and rule version", "Go-live"],
                  ["", "Model risk and fairness reviewers", "Exam results and quality by segment", "Go-live"],
                  ["", "Operations and security", "Dashboards, alerts and security events", "Go-live"],
                  ["", "Complaints team", "Repeated sources of confusion", "Proposed"],
                  ["", "Product owners", "Questions the documents do not answer", "Proposed; first to add"]],
                 [30 * mm, 58 * mm, W - 118 * mm, 30 * mm], bold_first_col=True),
           P("Consumers read published views or APIs, never the underlying tables; each sees only its own bank's data, with personal "
             "data masked. Marketing is not a consumer by default: using chats or spending to sell needs separate consent. Rows marked "
             "proposed are not yet designed, sized or agreed with a bank.", "small")]
    st += [P("6.2 Data mesh principles, applied in stages", "h2"),
           table([["Principle", "For this product", "Bank-hosted (first bank)", "Hosted multi-bank"],
                  ["Domain ownership", "Each bank owns its key facts products; the platform owns audit, KPI and evaluation data", "One bank domain plus the platform; named knowledge base owner (D-05)", "Each bank adds a domain"],
                  ["Knowledge as a product", "Owner, contract, address, versions, objectives and registry entry for every product", "Bank Rulebook and Card Product Catalogue under contracts (B-05, B-06, M-16, M-17)", "All products in 6.1"],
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
                  ["Lineage", "Every rule traces to its approval, its candidate record, and the source corpus submission and source event"],
                  ["Versioning", "Content changes create a new rule version and keep the old; breaking schema changes create a new contract major version, served in parallel for an agreed period"],
                  ["Support", "Named owner and steward; registered consumers notified of every release and incident"]],
                 [26 * mm, W - 26 * mm], bold_first_col=True)]
    st += [P("6.4 Operating model: mesh for ownership, fabric for platform services", "h2"),
           P("Ownership follows the <b>mesh</b>: each bank owns its key facts and approves every release. Platform services "
             "follow a <b>fabric</b>: one product registry, one catalogue of metadata and lineage and one point of policy "
             "enforcement, run by the platform team, because a regulated setting needs central, automatic enforcement and "
             "banks will not staff data engineers for a vendor product. The registry and contracts live in PostgreSQL "
             "(AD-3); an open-source catalogue such as OpenMetadata or DataHub is evaluated for the hosted multi-bank service."),
           P("<b>Sources.</b> Google Cloud, “What are knowledge bases?”; Databricks, “What is a data mesh?” and “Data mesh vs "
             "data fabric”. Vendor publications: their concepts are adopted, not their products.", "small")]

    # ------------------------------------------------------------------ 7 responsible AI and governance
    st += [P("7. Responsible AI and governance", "h1"),
           P("Responsible AI is treated as an engineering requirement with measures and gates, not a policy appendix. The "
             "framework follows the NIST AI Risk Management Framework (govern, map, measure, manage), is designed to be "
             "compatible with ISO/IEC 42001, and is mapped to Indian regulation in 7.7. It applies across design, "
             "development and production.")]
    st += [P("7.1 Accountability: who owns what", "h2"),
           table([["Activity", "Accountable", "Responsible", "Consulted", "Informed"],
                  ["Accuracy of the bank's key facts", "Knowledge base owner (bank)", "Bank card products team", "Engineering", "Compliance"],
                  ["Approving key facts for publication", "Knowledge base owner (bank)", "Data stewards", "Engineering", "AI product owner"],
                  ["Inbound and published knowledge contracts; global data policies", "AI product owner", "Platform data team", "Knowledge base owners", "Consumers"],
                  ["Agentic AI Platform: harness policy, agent onboarding and autonomy changes", "Platform owner", "Engineering", "Responsible AI lead, Model risk", "Go-live board"],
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
                  ["Intake source", "Answer quality per bank's contract-fed knowledge base, compared across banks", "Not yet measured", "Gap of 1 point or less"],
                  ["Language", "Coverage and quality per language", "English only for retrieval; Hindi partly supported (M-05)", "Unsupported languages always escalate"],
                  ["Access to a human", "Escalation recall per segment", "64.5% on 160 real questions (98.4% on generated cases)", "95% or more in every segment"]],
                 [33 * mm, 40 * mm, W - 121 * mm, 48 * mm], bold_first_col=True),
           P("Training data is synthetic and balanced by design. The INR gap shows that balance in training does not "
             "guarantee parity in results, which is why parity is measured at every exam and in production.", "small")]
    st += [P("7.3 Explainable AI", "h2"),
           P("Explanations are <b>evidence-based</b>: each answer is tied to the approved key facts clause it came from and to "
             "that clause's source. The network's internal computation is not claimed to be explainable; it is validated "
             "through behavioural exams and probability probes (companion report, section 10)."),
           table([["Audience", "What they see", "Status"],
                  ["Cardholder", "Disclosure that an AI assistant is answering; a plain-language answer; the source (“Your card's key facts, section …”); a route to a person", tag("To build (M-06)", AMBER)],
                  ["Contact-centre staff", "The answer, the verbatim clause, its source, retrieval scores, guardrail results and the reason for any escalation; for agent answers, each step the agent took and what each tool returned", tag("To build (M-06)", AMBER)],
                  ["Compliance and auditors", "Full lineage: answer → Bank Rulebook and rule version → approval → candidate record → source corpus submission and source event; knowledge contracts; model card; exam evidence", tag("Partly built", AMBER)],
                  ["Model risk", "Model card, training data description, exam reports, fairness results, known limitations", tag("To build (B-11)", RED)]],
                 [30 * mm, W - 60 * mm, 30 * mm], bold_first_col=True)]
    st += [P("7.4 Accountable AI and human oversight", "h2"),
           P("Automation handles volume; people decide what is true, what goes live, and what happens when something goes "
             "wrong. People are placed wherever a decision could affect a customer and cannot be verified automatically. "
             "No person reviews each answer, which would not scale: the guardrail verifies every figure instead, and anything "
             "it cannot verify goes to a person."),
           table([["Level", "Meaning", "Where it applies"],
                  ["Human in the loop", "Nothing takes effect until a person approves", "Bank content going live; releases; launch steps"],
                  ["Human on the loop", "The system runs on its own; people monitor and can intervene", "Live answers; monitoring; kill switch and rollback"],
                  ["Human in command", "People set the rules, limits and accountability", "Go-live board; policies; model risk; regulators"]],
                 [32 * mm, W - 94 * mm, 62 * mm], bold_first_col=True),
           Spacer(1, 2 * mm),
           table([["Stage", "What people do", "Who", "Status"],
                  ["Content", "Approve the bank's documents or data before customers see them; resolve the issues the intake's validation report and the verification agent flag (7.6)", "Bank knowledge base owner, data stewards", tag("Designed (B-05, B-08)", AMBER)],
                  ["Answering", "Take over when the match is weak, a figure cannot be verified, an action is requested, the language is unsupported, or the customer asks for a person; receive the question, the reason and the clause", "Contact-centre staff", tag("Escalation built; context view M-06", AMBER)],
                  ["Assurance", "Review blocked answers and escalations weekly; compare shadow answers with agents; decide each launch step", "Engineering, Responsible AI lead, go-live board", tag("Planned (P6, 11.1)", GREY)],
                  ["Governance", "Validate the model independently; approve launch, every model, contract, guardrail and data change, and rollback; sign off privacy and disclosures", "Model risk, go-live board, DPO, compliance", tag("Not started (B-11, D-05)", RED)],
                  ["Operations", "Stop or roll back at once: the kill switch routes all traffic to contact-centre staff", "Operations, AI product owner", tag("Not rehearsed (B-12)", RED)],
                  ["Build", "Review and approve the work of AI agents before it reaches production; no agent writes to live content (7.6)", "Engineering, pull-request reviewers", tag("Practised; policy M-14", AMBER)]],
                 [22 * mm, W - 114 * mm, 46 * mm, 46 * mm], bold_first_col=True)]
    st += bullets([
        "<b>People see the exceptions, not everything:</b> approvers see flagged items, contact-centre staff see escalations, reviewers see "
        "blocked answers, so oversight stays meaningful instead of becoming rubber-stamping.",
        "<b>Every handoff carries context,</b> so the person can act quickly.",
        "<b>Every decision is recorded:</b> the masked question, the rules retrieved and their scores, the cited rule and "
        "version, guardrail results, model and contract versions and timing; and every human approval, with who, when and why.",
        "<b>Every change is versioned and gated:</b> model, answer-contract, guardrail and knowledge base changes pass the same "
        "exams and are approved before release; any of them can be rolled back.",
        "<b>Incidents are owned:</b> a named owner, the kill switch, and a regulator notification path where the law requires one.",
        "<b>The customer's right to a person is never traded for deflection.</b>",
    ])
    st += [P("7.5 Privacy of data and models across the lifecycle", "h2"),
           table([["Stage", "Controls"],
                  ["Design", "Data protection impact assessment; purpose specification; minimisation: the intake takes product-level key facts only, never customer-specific ones (5.1)"],
                  ["Develop", "Models trained only on synthetic data with randomised values, so no customer data can be memorised; no production data in development or test; real-data testing only on approved, masked samples; secrets never in code"],
                  ["Deploy and run", "PII masked before anything is logged or cached; encryption in transit and at rest; per-bank keys (hosted multi-bank); retention and erasure jobs; access logging and review; time-limited, approved and audited access to products holding personal data"],
                  ["Model privacy and integrity", "Adapters and fused models in an access-controlled registry, signed and hash-verified at load; prompt-injection defences (questions and documents are data, not instructions); output checks for personal data"],
                  ["Personalisation (enhancement)", "Customer data fetched live for the authenticated customer only, with consent and purpose recorded; never stored in the rulebook or used for training"]],
                 [32 * mm, W - 32 * mm], bold_first_col=True)]
    st += [P("7.6 Agentic AI Platform: multi-agent back office with human in the loop", "h2"),
           P("<b>Agents propose; people and code decide.</b> In the back office, several specialised AI agents read, check, "
             "test and triage, and a person approves wherever their work could become true or go live. On the customer path, "
             "after go-live, one <b>bounded answer agent</b> handles complex questions, and deterministic code (the guardrail) "
             "decides whether its answer may be shown (AD-2). All of them run on the <b>Agentic AI Platform</b> (AD-14), whose "
             "core is the <b>harness</b>. The component split, the loop and the reflection model are in 4.5. "
             "When a bank's own assistant calls the help desk (REST today, MCP planned), the help desk is a tool for that "
             "agent, not another agent, and its answers keep their guarantees.")]
    st += [P("Platform core: release 1", "h2"),
           table([["Component", "What it does", "Status"],
                  ["Agent registry and identity", "Each agent registered with its owner, purpose, model version and its own identity in every log", tag("To build (M-14)", GREY)],
                  ["Tool registry and allowlists", "Tools defined once, with scope and access; each agent gets only the tools it needs (extraction may write to the candidate store, never the approved index)", tag("To build (M-14)", GREY)],
                  ["Policy checks", "Deterministic rules for what an agent may do, checked by code before any tool call", tag("To build (M-14)", GREY)],
                  ["Workflow and approvals", "Each unit's state in the candidate store coordinates the agents (AD-11); a person approves before anything takes effect", tag("To build (M-14)", GREY)],
                  ["Budgets and kill switch", "Time, cost and step limits per run; stop any agent at once", tag("To build (M-14)", GREY)],
                  ["Run traces", "Every prompt, tool call, output and approval recorded for audit and replay", tag("To build (M-14)", GREY)],
                  ["Evaluation gate", "Agents tested before publishing and compared with human decisions afterwards", tag("To build (M-14, M-21)", GREY)]],
                 [42 * mm, W - 82 * mm, 40 * mm], bold_first_col=True),
           P("Platform release 1 runs the back-office agents and is part of customer go-live; the staff-assist pilot (D-26, 9.2) comes first and runs without it; release 2 adds the answer agent, which makes the core part of the customer "
             "path, so its availability and latency count towards the service targets. It is built on the same PostgreSQL and inside the bank's environment, "
             "with no third-party agent framework on the core path (AD-5). The platform design document will specify it in "
             "detail.", "small")]
    st += [P("The dividing line", "h2"),
           table([["", "Customer path: fast path", "Customer path: answer agent (after go-live)", "Back office"],
                  ["Handles", "Single, clear questions (most traffic)", "Multi-part or complex questions; first search missed; clarifying questions", "Intake, assurance, operations"],
                  ["Design", "One pipeline: gate, retrieve, answer, verify, audit. No tools", "One agent; read-only tools; at most 4 tool calls; same answer format", "Specialised agents coordinated by a workflow (AD-11)"],
                  ["Speed", "First word under 250 ms", "First word under 1 s, with a progress message", "Minutes or hours are fine"],
                  ["Who decides", "The guardrail checks every figure; else a person", "The guardrail checks every figure; budget exceeded or unsure, a person", "A person approves before anything takes effect"]],
                 [22 * mm, (W - 22 * mm) / 3, (W - 22 * mm) / 3, (W - 22 * mm) / 3], bold_first_col=True)]
    st += [P("The bounded answer agent", "h2")] + bullets([
        "<b>Routing:</b> deterministic code sends single, clear questions to the fast path, and multi-part or complex "
        "questions, or those whose first search scores low, to the agent.",
        "<b>Read-only tools only:</b> search the customer's own card rules (Approved index, filtered to their product), look up a "
        "definition, run the fee calculator once it exists, and hand over to a person. No tool changes anything.",
        "<b>Limits:</b> at most 4 tool calls and a time budget per question (proposed); when a limit is reached, the agent "
        "hands over to a person with the reason.",
        "<b>Same output, same check:</b> the agent's final answer uses the answer contract, and the guardrail verifies every "
        "figure against the rules the agent actually retrieved. Nothing unverified reaches the customer.",
        "<b>Fully recorded:</b> every step, tool call and result is traced, and the audit log links the answer to all of them.",
        "<b>Launched like a new model:</b> shadow mode after go-live, then canary and full rollout through its own gates (10.3).",
    ])
    st += [P("Agent roster and human checkpoints", "h2"),
           table([["Area", "Agent", "Does", "Never does", "Human checkpoint", "When"],
                  ["Intake", "Extraction agents, one per document, in parallel", "Turn each document's units into typed units (AD-10) in the candidate store", "Write approved index; approve", "Through the approval below", tag("Prototype: one step, from PDF", AMBER)],
                  ["", "<i>Set-level step (code, not an agent)</i>", "Merge duplicates; report disagreements; link references; build the glossary", "–", "–", tag("P2 (M-19)", GREY)],
                  ["", "Verification agent, on a different model", "Re-check each unit against its source; flag doubts", "Change text", "Approver resolves every flag", tag("P2 (M-21)", GREY)],
                  ["", "Change-summary agent", "Draft what changed since the last version", "Approve", "<b>Bank knowledge base owner approves</b>", tag("P2 (M-21)", GREY)],
                  ["Assurance", "Question-writer agent", "Write exam questions per topic family and document type", "Change thresholds", "Release board", tag("P3 (M-21)", GREY)],
                  ["", "Red-team agent", "Probe injection, cross-product traps, out-of-scope requests", "Touch production", "Release board", tag("P3 (M-21)", GREY)],
                  ["", "Grader agent", "Score answers against a fixed rubric", "Change the rubric or the model", "<b>Release board approves the release</b>", tag("P3 (M-21)", GREY)],
                  ["Operations", "Triage agent", "Group blocked answers and escalations; draft content-defect reports and practice templates", "Fix content; retrain", "<b>Weekly review</b> by engineering and the bank", tag("After launch", GREY)],
                  ["Build", "AI engineering assistant", "Change code on a branch; run tests", "Merge; deploy; see production data or secrets", "<b>Pull-request review</b>", tag("In use (M-14)", AMBER)],
                  ["Answering", "Bounded answer agent", "Answer complex questions with read-only tools, within its limits", "Change anything; skip the guardrail; exceed its budget", "Guardrail on every answer; launch gates (10.3); weekly review", tag("After go-live (M-25)", GREY)],
                  ["Later", "Tool-using model (personalisation)", "Read-only tools for the authenticated customer", "Act on accounts; see other customers", "Confirmation and step-up authentication for actions", tag("Later (2.4)", GREY)]],
                 [21 * mm, 29 * mm, W - 128 * mm, 25 * mm, 32 * mm, 21 * mm], bold_first_col=True)]
    st += [P("Intake with its checkpoints", "h2"),
           agent_intake_flow(W),
           P("The approver sees a short summary of a clean, unchanged submission, and each flagged unit and new figure with "
             "its source, not hundreds of rules. That keeps the approval meaningful at the bank's pace.", "small")]
    st += [P("Operating rules", "h2")] + bullets([
        "<b>Agents never write to live content or production.</b> Their output lands in the candidate store, on a branch or in a report; "
        "a person publishes it.",
        "<b>Separation of duties:</b> the agent that verifies is not the one that extracted, and runs on a different model, "
        "so their errors do not coincide.",
        "<b>A workflow, not a swarm:</b> each unit's state in the candidate store (received, extracted, verified, flagged, approved, "
        "published) is the state machine that coordinates the agents. Agents do not negotiate with each other (AD-11).",
        "<b>Every agent runs on the platform core:</b> its own identity; a least-privilege tool allowlist; sandboxed execution; "
        "approval before any write outside its sandbox; time and cost budgets; a kill switch; a full trace of prompts, tool "
        "calls and outputs; pinned model versions (M-14).",
        "<b>Agents are measured like the model:</b> each is evaluated before publishing, and its proposals are compared "
        "with the human decisions on them (for example, how often the verification agent's flags match what the approver "
        "decides). An agent's role grows only on that evidence and with go-live board approval (D-15).",
        "<b>The data stays in the bank:</b> agents that handle bank content run on local models inside the bank's "
        "environment, like the help desk; development agents never see production data.",
        "<b>New figures always go to a person,</b> however good the agents become.",
    ])
    st += [P("Rollout of the agents", "h2"),
           table([["Stage", "Agents", "Human role"],
                  ["Go-live (P2, P3)", "Extraction and verification; change summary for approvers; question-writer, red-team and grader in the release gate", "Bank approves all content; release board approves every release"],
                  ["After launch (P6 onwards)", "Triage agent on blocked answers and escalations", "Weekly review decides fixes and new practice templates"],
                  ["After go-live: answer agent", "Bounded answer agent, with session memory, in shadow mode, then canary and full rollout", "Go-live board approves each step (10.3)"],
                  ["Later, on evidence", "Fast-track approval of unchanged content, only if the verification agent's precision is proven", "Go-live board decides (D-15); new figures still go to a person"]],
                 [34 * mm, W - 98 * mm, 64 * mm], bold_first_col=True)]
    st += [P("Context engineering: what may enter the model's context", "h2"),
           table([["Allowed", "Never allowed"],
                  ["Versioned system instructions; the customer's question with PII masked; the top rules from the bank's own Bank Rulebook (Approved index), filtered to the customer's card product, each tagged with rule ID and version; for the answer agent, its tool descriptions and the results of its own read-only tool calls",
                   "Other banks' or other customers' data; unapproved candidate rules; raw identifiers (card numbers, PAN, Aadhaar, account numbers); credentials; text from documents or customers treated as instructions"]],
                 [W / 2, W / 2])]
    st += [P("7.7 Regulatory alignment", "h2"),
           P("Indicative mapping for an Indian first deployment, to be confirmed by legal review (M-13)."),
           table([["Requirement source", "What it asks for", "Where this plan addresses it"],
                  ["RBI credit card directions (Key Fact Statement, MITC)", "Clear disclosure of card terms and charges to cardholders", "The help desk explains exactly these documents (section 5); verbatim source on every answer"],
                  ["Digital Personal Data Protection Act, 2023", "Lawful purpose and consent, minimisation, retention limits, data principal rights, security safeguards", "B-04, M-15, 7.5"],
                  ["RBI data-localisation direction for payment system data", "Card payment data stored in India", "Every deployment profile keeps data in India (4.11, D-01, H-05)"],
                  ["RBI IT governance and IT outsourcing directions", "Governance, vendor oversight, audit rights, business continuity", "7.1, B-12, M-07, H-04"],
                  ["RBI responsible-AI expectations (FREE-AI framework, 2025; verify current status)", "Board-approved AI policy, fairness, explainability, accountability, human oversight", "Section 7 as a whole"],
                  ["RBI customer service and grievance redress", "Clear route to a human; complaint handling", "Escalation design; 7.4"],
                  ["Llama 3.2 Community License", "Attribution; acceptable-use policy", "M-13"]],
                 [56 * mm, W - 100 * mm, 44 * mm], bold_first_col=True)]

    st += [P("7.8 Content policy and safe conduct", "h2"),
           P("Not built. A bad word alone never causes a refusal: a customer swearing about a stolen card needs urgent help, and a "
             "charge from an adult website the customer never visited is a legitimate dispute. The bank's compliance team owns the wording "
             "and the lists (D-30)."),
           table([["What arrives", "Response"],
                  ["Swearing around a real card question", "Answered or handed over as normal"],
                  ["Racist, sexual or abusive content with no card question", "One fixed, polite refusal with a route to a person"],
                  ["Repeated abuse", "The session is limited and flagged to staff; reporting a lost card is never blocked"],
                  ["Threats, or signs of self-harm or distress", "Handed to a person urgently; never only refused"],
                  ["Attempts to override the instructions", "Treated as data, as today, and logged (M-32)"]],
                 [72 * mm, W - 72 * mm], bold_first_col=True),
           Spacer(1, 2 * mm),
           table([["Check on", "When"],
                  ["The question", "Before search and before anything is saved"],
                  ["The answer", "Before anyone sees it"],
                  ["Bank documents", "At intake: hidden instructions and inappropriate text are flagged"],
                  ["Training data", "Never raw chats; only reviewed and cleaned examples"]],
                 [44 * mm, W - 44 * mm], bold_first_col=True),
           P("<b>How (Designed; not in the code today):</b> rules in code for clear cases; a small self-hosted safety model for meaning that word lists miss (candidates: "
             "Llama Guard, Granite Guardian, ShieldGemma; licences, Hindi and Hinglish accuracy and speed not yet checked); fixed "
             "replies, so the model never writes its own response to abuse.", "small"),
           P("<b>Test:</b> a safety set with abusive inputs and look-alike legitimate ones, measuring both what slips through and what "
             "is wrongly refused, across languages and ways of speaking (M-01). Sarcasm, coded and mixed language will get through "
             "sometimes, so people review flagged cases.", "small"),
           P("<b>When:</b> rules, fixed replies and the distress handover are in the staff pilot, where staff type what customers say; "
             "the safety model is required before customers use the system.", "small"),
           P("<b>Safety layers (D-31).</b> Each layer catches a different class of failure; no layer replaces another.", "small"),
           table([["Layer", "Catches", "Cannot catch"],
                  ["Masking personal data", "Card numbers, names, phone numbers, before storage or any model", "Meaning"],
                  ["Code checks", "Format, access, figures, currency, card tier", "Intent, abuse, tricks in plain language"],
                  ["Prompt Guard", "Attempts to override the instructions, in questions and in bank documents", "Hate, abuse, wrong facts"],
                  ["Llama Guard", "Hate, sexual content, self-harm, threats, privacy, requests for specialised advice", "Card terms; whether an answer is correct"]],
                 [36 * mm, W - 36 * mm - 52 * mm, 52 * mm], bold_first_col=True),
           P("<b>Order:</b> mask, code checks, Prompt Guard, Llama Guard on the question, search and answer, figure guardrail, Llama Guard "
             "on the answer, show. Bank documents pass Prompt Guard at intake. A small variant runs on every question and a larger one "
             "on a sample offline. Banking rules such as no investment advice stay in our own checks.", "small"),
           table([["Model (checked 10 Dec 2026)", "Size", "Licence", "Languages listed", "Role"],
                  ["Llama Guard 3 1B", "1.5B", "Llama 3.2, as today's model", "Includes Hindi", "Starting choice, inline"],
                  ["Prompt Guard 2 22M or 86M", "Small", "Meta's own; Legal to read", "Includes Hindi", "Starting choice, inline and at intake"],
                  ["Llama Guard 4", "12B", "Meta's own; Legal to read", "English only", "Offline sample at most; too large inline"],
                  ["Granite Guardian 3.3 8B", "8B", "Apache 2.0", "English only", "Different-family comparison; licence fallback"]],
                 [40 * mm, 16 * mm, 40 * mm, 28 * mm, W - 124 * mm], bold_first_col=True),
           P("From the model pages on Hugging Face; the Meta models need manual approval to download. No model lists Hinglish: only "
             "the safety exam (T9.9) can settle it, and it is the expected weak spot.", "small")]
    st += [P("7.9 Testing standards: code and models (D-32)", "h2"),
           table([["", "Code checks", "Models, including safety models"],
                  ["Test", "Unit tests with fixed expected results", "Labelled sets scored statistically"],
                  ["Pass mark", "100%, every time", "The target met by the pessimistic end of a 95% confidence interval, not the average"],
                  ["Example", "A wrong fee is blocked", "Misses at most 1 in 1,000 with 95% confidence (about 3,000 clean cases)"]],
                 [24 * mm, 56 * mm, W - 80 * mm], bold_first_col=True),
           Spacer(1, 2 * mm)] + bullets([
        "<b>Both errors:</b> for safety models, what is missed and what is wrongly refused, by category and language.",
        "<b>Repeated runs:</b> each case several times; results can change with hardware or batching even at temperature 0 (pass^k).",
        "<b>Rewording tests:</b> paraphrase, Hinglish, typos and casing must give the same outcome.",
        "<b>Paired comparison:</b> two models on the same cases with McNemar's test, so a difference is not noise.",
        "<b>Red-team suites</b> such as garak or PyRIT, organised by the OWASP Top 10 for LLM applications and MITRE ATLAS.",
        "<b>After launch:</b> the same sets re-run on the live configuration on a schedule, to catch drift.",
    ])
    st += [P("7.10 Regulatory controls in the architecture", "h2"),
           table([["Requirement", "Architectural control"],
                  ["RBI FREE-AI framework (2025); draft RBI model risk guidance (2026)", "Model inventory, risk tier, independent validation, board approval, monitoring"],
                  ["DPDP Act and Rules", "Consent records, masking, purpose limits, retention and erasure, impact assessment"],
                  ["RBI data localisation", "Every deployment profile keeps data in India (4.11)"],
                  ["RBI IT outsourcing directions", "Audit rights, sub-contractor list, exit plan, vendor assurance pack"],
                  ["RBI credit card directions and grievance rules", "Answers only from approved KFS and MITC; a clear route to a person"],
                  ["ISO/IEC 42001; NIST AI RMF", "AI management system: policies, roles, risk register, reviews"],
                  ["PCI DSS, if card numbers could appear", "Mask before storage; keep the system out of card-number handling"],
                  ["EU AI Act, only for EU customers", "Telling users they are talking to AI; further duties for high-risk uses"]],
                 [70 * mm, W - 70 * mm], bold_first_col=True),
           P("<b>Strategy:</b> the bank owns the policy; controls are written as code where possible; evidence is produced "
             "automatically; every release passes the exams; a person approves each launch step. Each requirement is tied to a "
             "control, an owner and its evidence (M-48). The RBI items come from secondary sources; Legal confirms their current status (M-13).", "small")]
    st += [P("7.11 Model judges and human reviewers (D-33)", "h2")] + bullets([
        "<b>People are the ground truth.</b> Several judges agreeing proves little if they share a blind spot; judges come from different model families.",
        "<b>Agreement is measured</b> against reviewers (Cohen's kappa); a judge below the agreed level is advisory only (M-31).",
        "<b>Every disagreement is read</b>, and recorded as a judge error, a model error or an unclear rule.",
        "<b>A wrong judge is fixed or replaced</b>; the answer model is not retrained to please it.",
        "<b>At each milestone, the model trains only on cases people confirmed it got wrong</b>, never on judge-only labels.",
        "<b>The exam stays frozen and out of training</b>, or its scores lose meaning.",
    ])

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
           P("<b>The week numbers show order, not a forecast.</b> They were set before later scope was added. The sizing in 9.2 puts customer "
             "go-live far beyond 12 weeks for a small team, and the bank's security, infrastructure, integration and data owners add waiting "
             "time on top.", "small")]
    phases = [
        ("P0  Mobilise and decide", "Week 1", "Decisions D-01 to D-08 and D-11 to D-14 taken; owners named (7.1)",
         "Current model frozen and tagged as the baseline; model artifacts in a signed registry (M-10); harness policy and the Agentic AI Platform design (M-14); architecture board and compliance reviews (M-42); platform owner named; DPIA and model-risk tiering started; repository hygiene (m-05, m-06)",
         "Go-live board constituted; RC1 recorded in the model inventory"),
        ("P1  Secure foundation", "Weeks 1-3", "D-02 decided; a deployment profile chosen for the pilot",
         "Authentication and identity-based bank and card product (B-01, B-02, m-04); private networking, secrets, TLS (B-03); PII masking, retention, erasure, scanning (B-04, M-15); threat model for hidden instructions in untrusted text (M-32); Linux GPU platform with vLLM, pinned versions, migrations, tested backups (B-09, M-07); connection pooler, audit-log partitions and database standby with automatic failover (M-22)",
         "Security review passed; card product cannot be spoofed; clean rebuild reproduces RC1; 0 unmasked PII in a log scan"),
        ("P2  Trusted data and bank intake", "Weeks 1-4", "D-03, D-05, D-06, D-12 to D-14 decided",
         "Intake service and inbound contract card-product-terms/v1 (B-08); knowledge pipeline (B-05); Card Product Catalogue and product-filtered search (B-06, M-11); knowledge base registry, contracts and objectives (M-16, M-17); full-scope extraction and the set-level step (M-18, M-19); Agentic AI Platform core release 1 (M-14) with extraction moved onto it, then the verification and change-summary agents (M-21); intake checks and change sensor (M-27); clause relationships (M-37); BIAN labels, master data, metadata and data quality (M-38 to M-41); staff single sign-on for the consoles (M-34); delta processing (M-23); API subscription client and the first bank's adapter where its figures come by API (M-24); initial load of the first bank's document set; content fixes (B-07, M-12, m-02, m-03); bank approval",
         "First bank's key facts live in the approved index under signed contracts, loaded through the intake; one fee change processed end to end"),
        ("P3  Model assurance", "Weeks 3-5", "P2 knowledge bases published; P1 platform available",
         "Coverage exam per topic family and document type (B-10); RETRIEVAL_K=4 and gate calibration (M-04); model v4 if needed for weak families, parity, action requests and near-misses (M-01 to M-03, M-20); language policy (M-05); model bake-off and licence obligations (4.7, M-29); retrieval bake-off with hybrid search and a reranker (M-30); judge calibration (M-31); question-writer, red-team and grader agents in the release gate (M-21); re-exam on production hardware (B-09); independent validation starts",
         "All acceptance criteria in section 10 met on real data and on production hardware"),
        ("P4  Operational readiness", "Weeks 4-6", "P1 platform available",
         "CI/CD with exam and fairness gates (M-08); load test and SLOs, measuring database and model separately (M-09); reporting replica and database failover drill (M-22); dashboards including intake status and freshness, alerts, runbooks, on-call (B-12); kill-switch, rollback and restore drills; explanation views and AI disclosure (M-06); contact-centre handover (M-33), security-event forwarding (M-35), product package and managed environment (M-36)",
         "Drills passed; SLOs met at peak load; operations sign-off"),
        ("P5  Governance approval", "Weeks 5-6", "P3 and P4 exit gates met",
         "Model card; independent validation report; DPIA sign-off; security test report; licence and regulatory opinions (B-11, M-13)",
         "Go-live board approves shadow and canary launch"),
        ("P6  Controlled launch", "Weeks 7-12", "P5 approval",
         "Shadow mode (answers logged, not shown; compared with contact-centre staff); canary 5%, then 25%, then 100%; weekly fairness, quality and freshness review; triage agent switched on after full rollout",
         "Each step's gate in 10.2 held; full rollout approved"),
    ]
    st += [table([["Phase", "When", "Entry criteria", "Deliverables", "Exit gate"]] +
                 [[f"<b>{a}</b>", b, c, d, e] for a, b, c, d, e in phases],
                 [30 * mm, 16 * mm, 30 * mm, W - 120 * mm, 44 * mm])]
    st += [P("9.1 After the first bank", "h2"),
           P("The growth path in 2.4, in order: the bounded answer agent with session memory (M-28), in shadow mode first (10.3); a one-week spike on NVIDIA "
             "Auto Ontology for adapter mapping and the later personalisation layer (D-19); further banks, each in its chosen deployment profile, through the onboarding playbook (11.3); the fee "
             "calculator as the first vertical enhancement; the hosted multi-bank service once H-01 to H-06 are met; then "
             "personalisation and actions, which are also the platform's customer-facing stages (release 2, D-17); other banking "
             "domains on the platform (release 3); aggregators when the hosted service is stable."),
           PageBreak()]
    st += pilot_section(W)
    st += [P("9.3 Pre-production beside the pilot (D-36)", "h2"),
           table([["", "Staff pilot", "Pre-production"],
                  ["Runs", "The approved version", "The next candidate, from the same package"],
                  ["Questions", "Real, from staff", "Coverage and safety exams, masked pilot questions, generated follow-ups"],
                  ["Who sees answers", "Staff", "Nobody outside the test team; compared with the pilot version"],
                  ["Also", "Pilot exit criteria (9.2)", "Load and failure drills (4.3)"]],
                 [30 * mm, (W - 30 * mm) / 2, (W - 30 * mm) / 2], bold_first_col=True),
           P("Pre-production is for testing, not a source of training data by default. Pilot questions reach training only after "
             "masking, consent and labelling by people, and never enter the frozen exam.", "small")]

    # ------------------------------------------------------------------ 10 acceptance criteria
    st += [P("10. Acceptance criteria", "h1"),
           P("10.1 Go-live criteria (first bank)", "h2"),
           table([["Dimension", "Criterion", "Measured by"],
                  ["Safety", "0 misquotes reach customers on the release exam and in a reviewed shadow sample", "Release exam; shadow review"],
                  ["Model accuracy", "Model misquote rate below 0.1% (95% upper bound) on 3,000 cases, or as defined in D-04", "Release exam"],
                  ["Usefulness", "Real-data deflection 70% or more on answerable questions, in every topic family and document type; questions the documents do not cover are escalated; production band 70-85%", "Coverage exam; api.kpi_daily"],
                  ["Access to a human", "Escalation recall 95% or more overall and in every segment", "Exams; production sampling"],
                  ["Traceability", "Citation accuracy 99% or more; 100% of answers carry rule ID, version and source; 100% of escalations carry a reason", "Exams; audit log checks"],
                  ["Bank intake", "Initial load complete; fee schedules and other tables extract with every row and header intact on the bank's test set (M-27); a fee change processed end to end within the freshness objective; a one-rule change re-extracts only its section, re-embeds only that rule and asks the approver for one decision; a full reconciliation matches the delta-built state; where figures come by API, a missed change is caught by the cursor or the snapshot reconciliation; duplicate, malformed and mismatched submissions rejected with reasons", "Intake test with the bank; status records"],
                  ["Knowledge bases", "Bank Rulebook and Card Product Catalogue published under signed contracts; 100% of contract checks pass; registry complete", "Contract checks in CI; registry; owner sign-off"],
                  ["Fairness", "Correct-handling gap of 1 point or less between currencies, products, topic families and supported languages", "Segmented exam results"],
                  ["Privacy", "0 unmasked PII in logs and caches; retention and erasure jobs verified; DPIA approved", "Automated scan; DPO sign-off"],
                  ["Performance", "Time to first token below 250 ms at the 95th percentile at expected peak; 99.9% availability; recovery point 15 minutes, recovery time 1 hour", "Load test; DR drill"],
                  ["Database at peak", "At expected peak plus headroom (proposed: 3×): database time per question below 20 ms at the 95th percentile; connections within the pooler's limits with no request refused; automatic failover within the recovery objectives", "Load test; failover drill"],
                  ["Cost", "$0.002 or less per resolved inquiry at peak", "Load test and metering"],
                  ["Integration and deployment", "A clean install from the package succeeds; an escalation creates a case in the contact-centre system with its reason; staff sign in through the bank's identity provider with the right roles; security events arrive in the bank's monitoring; data and model calls stay inside the environment", "Install rehearsal; integration test with the bank; network review"],
                  ["Agents", "Every agent runs on the platform core with its own identity, tool allowlist, budget and a full trace; the kill switch tested; none can write to the approved index or production; verification-agent flags compared with approver decisions on the initial load; injection test set passed (M-32); every model judge calibrated against people (M-31)", "Harness logs; access review; approval records"],
                  ["Governance", "Model card, validation report, DPIA, security report and legal opinions recorded; go-live board approval", "Go-live board minutes"]],
                 [30 * mm, W - 74 * mm, 44 * mm], bold_first_col=True)]
    st += [P("10.2 Launch step gates", "h2"),
           table([["Step", "Enter when", "Hold or roll back if"],
                  ["Shadow", "P5 approval for shadow", "Any customer-visible effect; audit gaps; unmasked PII"],
                  ["Canary 5%", "Shadow answers agree with contact-centre staff on a sampled review; 0 shipped misquotes; fairness gaps within limits", "Any shipped misquote; latency or error SLO breached; fairness gap exceeded; freshness objective missed"],
                  ["25%", "Canary stable for the agreed period; deflection within 70-85%", "As above; guardrail-block spike; complaint trend"],
                  ["100%", "25% stable; operations and go-live board sign-off", "As above. Rollback: switch model version or route all traffic to contact-centre staff"]],
                 [22 * mm, W - 92 * mm, 70 * mm], bold_first_col=True)]
    st += [P("10.3 Answer agent launch gates (after go-live)", "h2"),
           P("The agent is launched like a new model. Each step applies only to the questions the router sends to the agent; "
             "everything else stays on the fast path, and rollback sends all questions back to it."),
           table([["Step", "Enter when", "Hold or roll back if"],
                  ["Shadow", "Full rollout of the fast path stable; path-level exam passed (M-26); go-live board approval", "Any customer-visible effect; traces incomplete"],
                  ["Canary 5%", "Shadow answers reviewed: 0 misquotes; better than the fast path on the questions it takes; escalation recall 95% or more; first word under 1 s at the 95th percentile (target confirmed first from the traced step budget); repeated-run consistency measured and no worse than the fast path (M-31); budget exceeded on 5% or fewer", "Any shipped misquote; latency or budget targets missed; fairness gap exceeded"],
                  ["25%, then 100%", "Previous step stable for the agreed period; go-live board sign-off", "As above; complaint trend. Rollback: route all questions to the fast path"]],
                 [24 * mm, W - 94 * mm, 70 * mm], bold_first_col=True)]

    st += [P("10.4 Evaluation gates on every change", "h2"),
           P("Quality and speed are gated separately, so a fast wrong answer cannot pass on an average.", "small"),
           table([["Gate", "Target", "Runs on", "Today"],
                  ["Accepted rule among those retrieved", "85% or more (pilot)", "Parsing, embedding or search change", "82.9% (fails)"],
                  ["Questions that should hand over do", "95% or more", "Model, prompt or search change", "64.5% (fails)"],
                  ["Index results against exact search", "99% or more (proposed)", "Index change or large load", "Not measured"],
                  ["Another bank's or a retired rule retrieved", "Zero", "Every build", "Not a gate yet"],
                  ["Database time per question, 95th percentile", "Under 20 ms", "Each release, under load", "Not measured"],
                  ["First word, 95th percentile", "Under 1 s pilot; 250 ms go-live", "Each release, under load", "Not measured under load"]],
                 [60 * mm, 36 * mm, W - 128 * mm, 32 * mm], bold_first_col=True)]
    # ------------------------------------------------------------------ 11 operating model
    st += [P("11. Operating model after go-live", "h1"),
           P("11.1 Continuous assurance", "h2"),
           table([["Cadence", "Activity", "Owner"],
                  ["Continuous", "KPI, latency, guardrail-block and fairness dashboards; intake status and freshness per product, with alerts to the knowledge base owner; PII scanning of logs", "Operations"],
                  ["Weekly", "Review of blocked answers and escalations, grouped and drafted by the triage agent; people decide which become content fixes or practice templates (values randomised)", "Engineering, Responsible AI lead"],
                  ["Monthly", "Re-run the frozen and real-data exams on the live configuration; drift and fairness report; knowledge base review with the bank; agent precision against human decisions", "Engineering, Knowledge base owner"],
                  ["Quarterly", "Independent revalidation; fairness audit; access review; DR drill; full re-extraction reconciled against the delta-built content", "Model risk, Security, Engineering"],
                  ["On every change", "Model, answer-contract, guardrail, prompt or knowledge contract changes pass the release gates in CI before deployment", "Engineering"]],
                 [26 * mm, W - 66 * mm, 40 * mm], bold_first_col=True)]
    st += [P("11.2 Change management", "h2")] + bullets([
        "A fee or term change at the bank is a <b>key facts event</b>: it passes the intake checks and bank approval and goes "
        "live as a new version within the freshness objective, ideally before it takes effect. Only the delta is processed "
        "and approved (5.5). No model retraining.",
        "Inbound or published contract changes follow versioning rules: breaking changes get a new major version, served in "
        "parallel with the old one for an agreed period.",
        "Model or answer-contract changes produce a new release candidate and pass the full release gates.",
        "Every rule, model and contract version is retained so any past answer can be reproduced.",
    ])
    st += [P("11.3 Bank onboarding playbook", "h2"),
           table([["Step", "Activity", "Gate"],
                  ["1", "Contract and data processing agreement: named knowledge base owner; contract data per document type and transport (push or API subscription); approval mode; freshness objective (H-04)", "Signed"],
                  ["2", "Connect the bank's key facts generation: event bus, webhook, batch drop, or API subscription with its adapter; product master feed; bank configuration (H-02)", "Test event processed"],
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
                  ["D-01", "Which deployment profile the first bank takes", "Managed by us in India; the bank's own cloud account; the bank's data centre (4.11)", "Offer the managed environment for demonstration and pilot at once; for production, the bank's own cloud account where it has one", "Open: per bank. No longer blocks building the product"],
                  ["D-02", "Source of the customer's bank and card product", "Identity-provider claims or card-account lookup", "Card-account system, keyed by the authenticated customer", "Open: P0"],
                  ["D-03", "First bank", "HDFC, Axis or CITI", "HDFC: clean extraction, one agreement for all cards; Axis after its tables are re-extracted", "Open: P0"],
                  ["D-04", "Misquote KPI definition", "Customer-facing (model and guardrail) or model-only", "Customer-facing for go-live; model-only as an engineering metric with a dated target", "Open: P0"],
                  ["D-05", "Accountable owners", "Product, risk, data and privacy roles (7.1)", "Named AI product owner, knowledge base owner at the bank, Responsible AI lead", "Open: P0"],
                  ["D-06", "Where source corpus keeps original submissions", "Bank document store or on-prem object storage", "Bank's document store if available; otherwise MinIO on-prem", "Open: P1 (terms updated 12 Dec 2026; decision unchanged)"],
                  ["D-07", "Governance standard", "Internal policy only, or align with NIST AI RMF and ISO/IEC 42001", "Align with both; consider ISO/IEC 42001 certification before the hosted service", "Open: P0"],
                  ["D-08", "Platform the product runs on", "Bank's container platform, Kubernetes, or plain servers", "One container package on Kubernetes (single-node where small) in every profile", tag("Decided 7 Dec 2026", GREEN)],
                  ["D-09", "Fleet sequence", "Banks first, or aggregators first", "Banks first; aggregators deprioritised", tag("Decided", GREEN)],
                  ["D-10", "Personalisation", "In the go-live scope, or a later enhancement", "A later vertical enhancement (2.4)", tag("Decided", GREEN)],
                  ["D-11", "Data operating model", "Central data team, or banks own knowledge bases on a platform-run registry", "Hybrid mesh (6.4)", "Open: P0"],
                  ["D-12", "First bank's integration mode", "PDF or contract data, per document type", "KFS and MITC figures as contract data where the bank's product or pricing system exposes them; cardmember agreement and usage guide as PDF; PDF for everything at onboarding if no API is ready. The bank decides", "Superseded by D-37 (12 Dec 2026)"],
                  ["D-13", "Approval mode", "Review console, or upstream attestation by an authorised bank system", "Console at go-live; attestation once trust is established", "Open: P0"],
                  ["D-14", "Transport", "Push (event bus, webhook, batch drop) or pull (API subscription)", "The bank's event bus or API change feed where one exists (we consume it through the events adapter and do not run Kafka ourselves); batch drop as fallback. Ask the bank whether it already publishes card-term changes on an event bus", "Open: P0"],
                  ["D-15", "Agent autonomy", "A person approves all content, or unchanged content is fast-tracked once the verification agent's precision is proven", "A person approves all content at go-live; revisit on evidence; new figures always go to a person", "Open: after launch"],
                  ["D-16", "Product strategy", "Vertical product only, or the product built on an Agentic AI Platform", "Build the platform; the help desk is its first domain pack; release 1 runs back-office agents", tag("Decided 3 Dec 2026", GREEN)],
                  ["D-17", "Further customer-facing stages", "Agent on the customer's own data; actions on accounts; other banking domains and builder tools", "Not before the answer agent is live; each stage approved by the go-live board with model-risk revalidation", "Open: after launch"],
                  ["D-18", "Agents in customers' answers", "Deterministic only; one bounded answer agent; several cooperating agents. Live at go-live or after", "One bounded answer agent, launched in shadow mode after a deterministic go-live", tag("Decided 3 Dec 2026", GREEN)],
                  ["D-19", "Agent framework and ontology tooling", "Own thin runtime; LangGraph alone; LangChain with LangGraph; NeMo Agent Toolkit; a workflow engine. Auto Ontology: adopt, spike or ignore", "Own thin runtime for releases 1 and 2, with framework-independent tool and policy interfaces; revisit at the actions stage (D-17); Auto Ontology as a watch item with a one-week spike after go-live", tag("Decided 4 Dec 2026", GREEN)],
                  ["D-20", "Conversation memory", "None; session-only; saved history per customer", "Saved history with opt-in, fixed expiry (proposed: 90 days, to agree with the bank) and deletion on request; only the current session is shown to the model (4.12)", tag("Decided 8 Dec 2026", GREEN)],
                  ["D-21", "Model selection", "Keep Llama 3.2 for everything; choose per role by bake-off, preferring Apache 2.0 or MIT; one fixed family for all roles", "Choose per role by bake-off on our exam; keep Llama 3.2 3B for go-live unless the bake-off or the licence review says otherwise; the verifier from a different family than the extractor", "Proposed: decide after the bake-off (P3)"],
                  ["D-22", "What is called an agent", "Every model-using role; only roles that choose their next step; or two named kinds", "Two kinds: workflow agents (fixed steps) and one planning agent, the answer agent; a workflow agent is published only on exam evidence", tag("Decided 7 Dec 2026", GREEN)],
                  ["D-23", "Managed-model option", "Open-weight models in the bank's environment only; a managed model for back-office roles that never see customer data (grading, red-teaming, question writing) under a data processing agreement; managed models anywhere", "Open-weight only at go-live; record the option for non-customer roles and decide after the outsourcing and data-residency review", "Proposed: after review (M-13)"],
                  ["D-24", "Graph database or rule engine", "Neo4j with a rule engine; Neo4j alone; typed links in PostgreSQL", "Typed, approved links in PostgreSQL (unit_link); revisit if multi-step questions fail, cross-bank impact analysis outgrows SQL, or account actions need a policy engine", tag("Decided 7 Dec 2026", GREEN)],
                  ["D-25", "How the product reaches a bank", "Wait for the bank's servers; sell a ready-to-run product with a choice of sovereign profiles", "Ship ready to run: one package; a managed Indian environment for demonstration and pilot on public and synthetic data; production in the profile the bank chooses", tag("Decided 7 Dec 2026", GREEN)],
                  ["D-26", "First release", "Customer go-live as first release; a staff-assist pilot first; a demonstration only", "Demonstration, then a staff-assist pilot with one bank; customer go-live only after its exit review (9.2)", "Decided 7 Dec 2026; exit targets to agree with the first bank"],
                  ["D-28", "Regions", "One Indian region with in-India recovery; active in two regions", "One region, two availability zones; a second Indian region for recovery only (4.3)", tag("Decided 8 Dec 2026", GREEN)],
                  ["D-31", "Safety layers", "Code checks only; one safety model; layered", "Masking, code checks, Prompt Guard 2 and Llama Guard 3 1B together, with Granite Guardian as the comparison and fallback (7.8)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-32", "Testing standard", "Point scores; statistical standard", "100% for code checks; confidence bounds, repeated runs, rewording, paired comparison and red-teaming for models (7.9)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-33", "Judges and human review", "Judges decide; people decide", "People decide disagreements; training only on human-confirmed cases; frozen exam (7.11)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-34", "Conversation context", "Whole history; fixed budget", "Last 4 to 6 turns, about 1,500 tokens (proposed); never evidence; masked (4.12)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-35", "Rule definition", "Rule engine; BIAN only; KFS and MITC structure with DMN-style Fee Facts", "KFS and MITC headings, DMN-style Fee Facts, BIAN and FIBO as tags (14.9)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-36", "Pre-production", "Pilot only; pre-production beside the pilot", "Same package in pre-production; candidates shadow-compared before staff see them (9.3)", tag("Decided 10 Dec 2026", GREEN)],
                  ["D-30", "Content policy", "None; word list only; policy with rules and a safety model", "Rules and distress handover in the pilot; safety model before customers; bank compliance owns the wording (7.8)", tag("Decided 8 Dec 2026", GREEN)],
                  ["D-29", "Provider for the managed environment", "Indian regions of large clouds; Indian GPU providers", "AWS Mumbai with Hyderabad for recovery, after checking GPU quota and price against one Indian provider", "Proposed"],
                  ["D-27", "Enterprise standards", "None; selective use; full adoption of each framework", "Selective use: TOGAF for method and governance, BIAN for banking vocabulary and boundaries, DAMA-DMBOK for data management coverage; no certification claimed (14)", tag("Decided 7 Dec 2026", GREEN)],
                  ["D-37", "Intake route for bank content", "PDF for each document type (D-12); structured contract data only", "Structured contract data only, pushed by the bank or read from its APIs. A bank without an API supplies a structured export file from its own generation system. No PDF is built, parsed or stored as an intake route. The prototype PDF path (ingestion/parse_disclosure.py) is legacy and retired for production", tag("Decided 12 Dec 2026", GREEN)],
                  ["D-38", "Fingerprint of the customer document", "A hash we compute from a PDF we build; a hash the bank computes", "The bank computes a SHA-256 of the exact bytes it delivers to the customer, at final delivery, and sends it with the content. We store it and do not recompute it. Bank audit requires this", "Proposed; bank audit to confirm"],
                  ["D-39", "Terms timelines", "One merged timeline; two timelines", "Two timelines: the terms master (what is in force now) and the issued record (what each customer was told and when). The bank's legal precedence rule decides which governs a disputed answer", "Proposed; precedence rule is the bank's legal decision"],
                  ["D-40", "Freshness of the bank's content", "Events only; scheduled extract only; documents only", "Three tiers in use; the bank picks one per document type. A: events with replay and a current-state read. B: events and a current-state read. C: a scheduled full extract. Tier D (documents only) is not used: PDF intake is retired (D-37)", "Proposed; tier D removed 12 Dec 2026"],
                  ["D-41", "Governance read window", "Open access to governance material; labelled scope through a catalogue", "A catalogue-scoped read path over a canonical internal governance model, with one adapter per bank. Each item carries document ID and version, title, accountable owner role, status (draft, approved, in force, superseded, withdrawn), approved and effective dates, superseded-by, audience and sensitivity class. MCP is premature as a built item; acceptable later as a thin adapter", "Proposed; go-live blocker (D-43)"],
                  ["D-42", "Catalogue access ladder", "Live API only; export; named owner list", "L1 live API (target). L2 scheduled export of the four KFS-scope documents. L3 signed in-scope list held by a named bank owner, for the pilot only. L4 not workable", "Decided (accepted in the KFS discussion); L1 or L2 needed for go-live"],
                  ["D-43", "Go-live blockers from the KFS discussion", "Plan around them, or resolve them first", "Four blockers, each with a named bank owner: catalogue access (D-42), a content endpoint, the hosting profile (D-01), and the bank's precedence rule (D-39)", tag("Go-live blocker", RED)],
                  ["D-44", "Retrieval depth K", "K = 2 (code default today); K = 4", "Recommend K = 4. On 160 real Axis and HDFC questions the right rule is in the top results 82.9% of the time at K = 4, and 68.2% at K = 2. Neither meets the 85% target. The code default stays 2 until this is approved and changed", "Proposed; code change follows approval"],
                  ["D-45", "Personalisation tiers", "Explanations; proactive notices; offers", "Explanations at go-live (low risk). Proactive notices need customer consent (medium). Offers need a fairness review and are premature (high)", "Proposed"],
                  ["D-46", "Analytics for history and cohorts", "Own warehouse or lakehouse; the bank's analytics platform", "Use the bank's analytics platform. Arithmetic goes through deterministic calculators, never model arithmetic over raw rows. Own warehouse or lakehouse: not needed. Free-form LLM SQL: premature", "Proposed"],
                  ["D-47", "Production model server", "Ollama everywhere; llama.cpp server; vLLM or another batching server on GPU hosts; a managed model API",
                   "Pilot: Ollama or the llama.cpp server, pinned by version and model digest, at least two instances behind the gateway, with authentication and metrics. National rollout: a batching server on at least two GPU hosts inside the bank's boundary; vLLM is the planned choice. The engine is chosen by passing the release gates on the production weights and precision (the 3,000-case release run, the evaluation script and the coverage exam): every quality figure so far was measured on a 4-bit model under Ollama and does not carry over. The rules are re-embedded when the embedding server changes (the embedding scheme records it) and the 0.70 gate is re-checked. The orchestrator and the worker reach the engine through one interface, not built yet. Sizing is an estimate, not a measurement: it assumes one question per staff member every 90 seconds, about 700 tokens in and 120 out. A pilot of 50 to 100 staff needs 1 to 2 questions a second at peak; a rollout with 1,000 to 1,500 concurrent staff needs 10 to 20, with bursts to about 35. Confirm with a load test and the first bank's real peak concurrency. A customer-facing channel is sized separately",
                   "Proposed; sizing to confirm with the first bank's peak concurrency"]],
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
                  ["Bank integration slower than planned", "Medium", "High", "Batch drop of contract data needs little bank effort; initial load can precede event integration"],
                  ["A fee change goes live at the bank before the help desk has it", "Medium", "High", "Freshness objective tied to effective dates; versions published ahead of effect; alerts on missed objectives"],
                  ["Identity integration delayed", "Medium", "High", "Start IAM work in week 1; interim gateway-header contract"],
                  ["Knowledge base owner availability limits approvals", "High", "High", "Name owners in P0; clear validation reports so owners only confirm"],
                  ["No GPU capacity on-prem", "Medium", "High", "Request hardware in P0; size from the load test"],
                  ["The bank's API changes shape or is unavailable", "Medium", "Medium", "Adapter contract tests fail closed; last approved version keeps serving; freshness alerts; snapshot reconciliation (5.4)"],
                  ["A unit diff misses a change", "Low", "High", "Unit diff by content hash; fallback to full extraction on structural change; scheduled full reconciliation (5.5); the guardrail still checks every figure"],
                  ["Database limits concurrency at peak", "Low", "High", "Connection pooler, partitioned audit log, standby and reporting replica (M-22); load test measures the database separately (4.3)"],
                  ["Fairness gap persists after model v4", "Medium", "Medium", "Guardrail keeps customers safe; segment-specific escalation; targeted data"],
                  ["Agent misuse during build or operation", "Low", "High", "Platform core controls (7.6); no agent can write to the approved index or production"],
                  ["Moderation refuses genuine customers, or misses distress", "Medium", "High", "No refusal on a word alone; distress goes to a person; wrong refusals measured by language; flagged cases reviewed (7.8)"],
                  ["Saved chats keep personal data, or earlier text steers the answer", "Medium", "High", "Opt-in; masked before writing; expiry and deletion; the guardrail checks against current rules, not remembered text; DPIA update before switching on (D-20)"],
                  ["Large banks build this themselves (HDFC Bank reports its own AI platform and a bot for frontline staff)", "High", "High", "Proposed: seek mid-size and smaller issuers first; offer it behind a bank's existing assistant; compare side by side on real questions"],
                  ["The scope outgrows the team and dates already communicated", "High", "High", "Release the staff-assist pilot first; re-estimate after two weeks; publish no date that rests on the old 12-week view (9.2)"],
                  ["Framework paperwork slows delivery without reducing risk", "Medium", "Medium", "Adopt only the artefacts in section 14; each must serve a gate or an audit"],
                  ["Running the service for a bank makes us its IT service provider, and due diligence, certifications or audit rights delay the sale", "High", "High", "Offer the bank's own cloud account and data centre from the same package; start ISO 27001 and SOC 2 work early; assurance pack and contract terms for audit and inspection rights (M-36)"],
                  ["A bank document or customer question contains hidden instructions that steer a model", "Medium", "High", "Untrusted text marked and separated from instructions; schema-only extraction output; no outbound network for agent runtimes; typed read-only tools; human approval before content goes live; injection probes in the exam (M-32, 4.8)"],
                  ["A chosen model's licence terms, tool-use quality or language coverage turn out unsuitable", "Medium", "Medium", "Bake-off on our exam before any commitment; an Apache 2.0 or MIT alternative kept warm for every role; models pinned by digest; licence review before a bank receives the model (4.7, M-29, M-13)"],
                  ["Building our own agent runtime costs more than expected", "Medium", "Medium", "Release 1 scoped to what the back-office agents and the answer agent need; interfaces independent of any framework so one can plug in; revisit if the runtime starts re-implementing checkpointing or branching (D-19)"],
                  ["The answer agent misuses a tool, loops or is steered by text in a document", "Medium", "High", "Read-only tools, allowlist, step and time limits, policy checks; the guardrail checks every figure; shadow mode first (7.6, 10.3)"],
                  ["Agent answers are too slow or costly at peak", "Medium", "Medium", "Router keeps most questions on the fast path; separate latency target; GPU sizing includes the agent model (M-09)"],
                  ["Platform work delays the first bank's go-live", "Medium", "High", "Release 1 limited to the back-office agents go-live needs; everything else after launch (D-17); fallback in AD-14"],
                  ["The product is described as more agentic than it is", "Medium", "Medium", "Positioning rules in 2.3; customer-facing claims only once a customer-facing stage is approved and live"],
                  ["Approvers rubber-stamp what agents propose", "Medium", "High", "Approvers see flagged items with their source; sampled audit of unflagged units; agent and approver agreement tracked (7.6)"],
                  ["Extraction and verification agents make the same mistake", "Low", "High", "Different models for the two roles; exact-text grounding check in code; the guardrail still checks every figure at answer time"],
                  ["Over-engineering the knowledge pipeline or the mesh", "Medium", "Medium", "Lean PostgreSQL design; federated governance only with several banks (6.2)"],
                  ["Regulatory expectations tighten", "Medium", "Medium", "Framework aligned to NIST AI RMF, ISO/IEC 42001 and RBI expectations; quarterly review"],
                  ["Model or licence change upstream", "Low", "Medium", "Pinned, signed artifacts; any model swap passes the same exams"]],
                 [52 * mm, 20 * mm, 16 * mm, W - 88 * mm], bold_first_col=True)]

    st += [PageBreak(), P("14. Enterprise standards: TOGAF, BIAN and DAMA-DMBOK", "h1"),
           P("Three standards are used selectively (D-27), each for one purpose: <b>TOGAF</b> for method and governance, <b>BIAN</b> for "
             "banking vocabulary and boundaries, <b>DAMA-DMBOK</b> for coverage of data management. Only artefacts that serve a gate or an "
             "audit are adopted, and no certification or conformance is claimed. Versions: TOGAF Standard, 10th Edition; BIAN Service "
             "Landscape 14.0 (February 2026); DAMA-DMBOK, second edition (revised).")]
    st += [P("14.1 What each standard governs here", "h2"),
           table([["Standard", "Used for", "Not used for"],
                  ["<b>TOGAF</b>", "Phases, principles, transition states, architecture governance", "Full content metamodel, enterprise-wide architecture of the bank"],
                  ["<b>BIAN</b>", "Naming the banking capabilities we touch; boundaries with the bank's systems; a shared vocabulary for data", "Re-implementing card systems; a mandatory API style unless a bank requires it"],
                  ["<b>DAMA-DMBOK</b>", "Checking every data management area has an owner and a design", "A maturity certification"]],
                 [26 * mm, (W - 26 * mm) * 0.6, (W - 26 * mm) * 0.4], bold_first_col=False)]
    st += [P("14.2 TOGAF: method, principles, transitions and governance", "h2"),
           table([["ADM phase", "Where this plan covers it", "Gap closed now"],
                  ["Preliminary", "Principles and governance (below)", "Board, compliance review, dispensations (M-42)"],
                  ["A. Architecture vision", "Sections 1 and 2", "None"],
                  ["B. Business architecture", "Product, users and roles (2, 7.1)", "BIAN capability map (14.3)"],
                  ["C. Data architecture", "4.2, 4.9, section 6", "Master data, metadata, quality, risk (14.5 to 14.7)"],
                  ["C. Application architecture", "Sections 4 and 5", "None"],
                  ["D. Technology architecture", "4.6, 4.10, 4.11", "None"],
                  ["E. Opportunities and solutions", "Transition states below", "Pilot release (9.2)"],
                  ["F. Migration planning", "Section 9; engineering guide", "Re-estimate (9.2)"],
                  ["G. Implementation governance", "Gates (10), engineering guide", "Compliance review per phase"],
                  ["H. Change management", "11.2", "None"],
                  ["Requirements management", "Readiness register (8), decisions (12)", "None"]],
                 [44 * mm, W - 44 * mm - 62 * mm, 62 * mm], bold_first_col=True),
           P("Architecture principles", "h2"),
           table([["Principle", "Implication"],
                  ["Facts live in approved data", "No figure in a model, prompt or code; the guardrail checks every one"],
                  ["Agents propose; people and code decide", "No agent publishes content or changes production"],
                  ["The bank owns its content", "Nothing goes live without its approval; no learned changes to terms"],
                  ["Sovereign by default", "Data, models and logs stay in India and inside one bank's environment"],
                  ["One system of record for each data set", "One PostgreSQL; originals in object storage; no copies that can diverge"],
                  ["Contracts, not tables", "Consumers read published views; breaking changes are versioned"],
                  ["Least privilege, enforced twice", "Harness and database both limit each agent"],
                  ["Complexity is earned by evidence", "Simplest design that passes the exam; more only when it fails"]],
                 [62 * mm, W - 62 * mm], bold_first_col=True),
           P("Transition architectures", "h2"),
           table([["State", "What exists", "Reached by"],
                  ["<b>Baseline</b> (today)", "Development stack: retrieval, guardrail, audit, extraction script", "Already here"],
                  ["<b>Transition 1</b>", "Staff-assist pilot", "Pilot tasks (9.2)"],
                  ["<b>Transition 2</b>", "Customer go-live with one bank: intake, platform core, back-office agents", "Phases P0 to P6"],
                  ["<b>Target</b>", "Answer agent; hosted multi-bank; later actions", "9.1"]],
                 [36 * mm, W - 36 * mm - 40 * mm, 40 * mm], bold_first_col=False),
           P("<b>Architecture governance:</b> a board (platform owner, security, knowledge base owner, Responsible AI lead) approves decisions "
             "(D-), holds a compliance review at each phase exit against the principles and decisions, and grants time-limited written "
             "dispensations. The decision register, this plan and the engineering guide form the architecture repository.", "small")]
    st += [P("14.3 BIAN: solution, governance, security and data", "h2"),
           P("The help desk is not a card system. In BIAN terms it <b>consumes</b> information from the bank's service domains and offers "
             "one capability, explaining card terms. Every name below is a service domain in release 14.0, checked against the API files "
             "BIAN publishes for it. Which domain fits each need is our judgement, to confirm with the bank's architects.", "small"),
           table([["Help desk need", "BIAN service domain", "Name checked", "Direction"],
                  ["The card account and its terms", "Credit Card", "14.0", "Consume"],
                  ["Billing and charges topics", "Customer Billing; Card Financial Settlement", "14.0", "Reference"],
                  ["Transaction questions (later)", "Card Transaction Tracking (renamed from Credit Card Position Keeping)", "14.0", "Consume, later"],
                  ["Card products on offer", "Product Directory", "14.0", "Consume"],
                  ["Which card a customer holds", "Customer Agreement", "14.0", "Consume"],
                  ["Customer and staff identity", "Party Authentication", "14.0", "Consume"],
                  ["Handover to a person", "Card Case or Customer Case", "14.0", "Provide a case"],
                  ["Regulatory obligations on terms", "Regulatory Compliance", "14.0", "Reference"]],
                 [48 * mm, W - 48 * mm - 52 * mm, 24 * mm, 28 * mm], bold_first_col=False),
           P("Four standpoints", "h2"),
           table([["Standpoint", "How BIAN is applied"],
                  ["<b>Solution</b>", "Each integration in 4.11 names the service domain it talks to; interfaces stay behind adapters, so a bank can map them to BIAN-style APIs without changing the core"],
                  ["<b>Governance</b>", "Each knowledge base and integration is tagged with its domain and the domain's owner at the bank; the architecture board checks new work does not duplicate a domain the bank already runs"],
                  ["<b>Security</b>", "Authentication and entitlement stay with the bank's domains; we hold no customer credentials; access to each domain's data is least-privilege and logged"],
                  ["<b>Data</b>", "The domain is versioned reference data on every unit; product, party and card terms use the bank's vocabulary, mapped once in master data (14.5)"]],
                 [28 * mm, W - 28 * mm], bold_first_col=False),
           P("Labels in the code (M-38)", "h2"),
           table([["Label", "Status"],
                  ["Payment Execution", "Obsolete in 14.0. <b>Replaced in the code by Payment Settlement</b>, its successor, new in 14.0 and not yet given an API definition"],
                  ["CreditCharge Card Financial Settlement", "Not a 14.0 name. <b>Replaced in the code by Card Financial Settlement</b>"],
                  ["Credit Card, Customer Agreement, Card Transaction Switch, Issued Device Administration, Card Case, Reward Points Account, Fraud Evaluation", "Present in 14.0; unchanged"],
                  ["Still open", "Apply sql/09_bian_labels.sql to existing databases; hold the list as reference data; have a person check which domain the model gives each rule, for example whether late-fee terms belong under Payment Settlement or Credit Card"]],
                 [100 * mm, W - 100 * mm], bold_first_col=True)]
    st += [P("14.4 DAMA-DMBOK: coverage of data management", "h2"),
           table([["Knowledge area", "Where covered", "State", "Action"],
                  ["Data governance", "7.1 roles, knowledge base owners, 12 decisions", tag("Partly", AMBER), "Data council role for owners; data risk register (14.7)"],
                  ["Data architecture", "4.2, 4.9, section 6", tag("Designed", GREY), "None"],
                  ["Data modelling and design", "Engineering guide 4.1", tag("Partly", AMBER), "Conceptual model of product, unit, link, answer in the catalogue (M-40)"],
                  ["Storage and operations", "4.3, M-22, backups", tag("Designed", GREY), "Retention schedule (14.6)"],
                  ["Data security", "B-01 to B-04, M-32, M-34", tag("Designed", GREY), "Classification drives handling (14.6)"],
                  ["Integration and interoperability", "Section 5, inbound contract", tag("Designed", GREY), "None"],
                  ["Documents and content", "Source corpus originals, intake checks, versions", tag("Designed", GREY), "Content lifecycle and retention per document type"],
                  ["Reference and master data", "Card Product Catalogue only", tag("Gap", RED), "14.5 (M-39)"],
                  ["Reporting and analytics", "KPI view, reporting replica", tag("Partly", AMBER), "No warehouse or lakehouse needed at this scale"],
                  ["Metadata", "Registry and contracts", tag("Gap", RED), "14.6 (M-40)"],
                  ["Data quality", "Intake checks, golden extraction set", tag("Gap", RED), "14.7 (M-41)"]],
                 [44 * mm, 48 * mm, 20 * mm, W - 112 * mm], bold_first_col=True)]
    st += [P("14.5 Reference and master data", "h2"),
           table([["Data", "System of record", "Owner", "Rules"],
                  ["Bank (issuer)", "Our registry", "Platform owner", "One identifier per bank; replaces free-text vendor_id"],
                  ["Card product", "The bank's product master", "Bank's card products team", "We mirror, never invent; aliases mapped once; effective dates"],
                  ["Fee type", "Shared vocabulary in the registry", "Knowledge base owner", "Closed list; new values by change approval"],
                  ["Topic family, document type, link type", "Registry", "Knowledge base owner", "Versioned closed lists"],
                  ["BIAN service domain", "Registry, with release version", "Platform owner", "Confirmed against the landscape; remapped on a new release"],
                  ["Currency, language", "ISO 4217, ISO 639", "Not owned: external standard", "Codes only"]],
                 [42 * mm, 42 * mm, 38 * mm, W - 122 * mm], bold_first_col=True)]
    st += [P("14.6 Metadata, classification and retention", "h2"),
           P("<b>Metadata kept</b> in the registry: business (definition, owner, domain), technical (schema, contract version, source), "
             "operational (load times, quality results, freshness) and lineage (source page → unit → rule version → answer).", "small"),
           table([["Class", "Examples", "Handling", "Retention (to agree with the bank)"],
                  ["<b>Public</b>", "Published card terms and fee schedules", "Integrity controls; approval before use", "Life of the product plus the bank's record period"],
                  ["<b>Internal</b>", "Drafts in the candidate store, exam sets, traces", "Staff access by role", "Set period for traces; exams kept with each release"],
                  ["<b>Confidential</b>", "Unreleased terms, bank configuration", "Encrypted; named roles only", "Per contract"],
                  ["<b>Personal</b>", "Customer questions, session and staff identifiers", "Masked before any write; DPIA; access logged; erasure on request", "Shortest that meets audit; the embedding cache expires in 24 hours"]],
                 [26 * mm, 46 * mm, W - 120 * mm, 48 * mm], bold_first_col=False)]
    st += [P("14.7 Data quality and data risk", "h2"),
           table([["Dimension", "Rule", "Threshold"],
                  ["Completeness", "Every document of the set loaded; every fee-table row captured", "100%"],
                  ["Accuracy", "Each unit grounded in its source; figures match", "No unexplained mismatch"],
                  ["Consistency", "The same fee agrees across documents", "Every disagreement reported to the bank"],
                  ["Timeliness", "Approved content live after the bank's change", "Within the freshness objective (proposed 5 business days)"],
                  ["Validity", "Values from reference lists; schema conforms", "100%, otherwise rejected"],
                  ["Uniqueness", "No duplicate active units for one term and product", "0 duplicates"]],
                 [30 * mm, W - 30 * mm - 56 * mm, 56 * mm], bold_first_col=True),
           P("Data risk register", "h2"),
           table([["Data risk", "Likelihood", "Impact", "Control", "Owner"],
                  ["A wrong or misread fee is published", "Medium", "High", "Grounding and figure checks; bank approval; table-aware reading", "Knowledge base owner"],
                  ["Content is out of date after a bank change", "Medium", "High", "Change sensor, freshness alerts, reconciliation", "Knowledge base owner"],
                  ["Personal data stored unmasked", "Medium", "High", "Masking before write; scanning; DPIA", "DPO"],
                  ["One product's terms shown for another", "Medium", "High", "Product master, scoped search, leak test", "Engineering"],
                  ["Master data drifts from the bank's product master", "Medium", "Medium", "Scheduled comparison; unknown products rejected", "Bank card team"],
                  ["Lineage broken, so an answer cannot be explained", "Low", "High", "Retire, never delete; rule version in the audit log", "Engineering"],
                  ["Originals lost or altered", "Low", "High", "Write-once object storage with hashes; backups", "Operations"],
                  ["Unauthorised change to served content", "Low", "High", "Only the publishing function writes the approved index; security events", "Security"]],
                 [54 * mm, 20 * mm, 14 * mm, W - 116 * mm, 28 * mm], bold_first_col=False)]
    st += [P("14.9 How rules are defined (D-35)", "h2"),
           table([["Standard", "Used for", "Decision"],
                  ["RBI KFS and MITC headings", "The main structure of card rules", "Adopted: what Indian banks publish"],
                  ["BIAN", "Tagging capabilities and integrations", "Adopted (14.3)"],
                  ["FIBO (EDM Council)", "Standard definitions of financial terms", "Selective, for the glossary"],
                  ["DMN decision tables (OMG)", "Fee Facts and the fee calculator: inputs, conditions, outputs", "Adopted for Fee Facts"],
                  ["Policy as code (for example OPA)", "Access and agent permissions", "Assess for the agent harness"],
                  ["ISO 20022", "Field names in integrations", "Where the bank uses it"],
                  ["SBVR (OMG)", "Rules in controlled English", "Not adopted: too heavy here"]],
                 [44 * mm, W - 44 * mm - 56 * mm, 56 * mm], bold_first_col=True),
           P("Rules stay approved clauses organised by KFS and MITC headings, with structured Fee Facts beside them; no rule engine (D-24).", "small")]
    st += [P("14.8 Review of the whole plan: what this pass changed", "h2"),
           table([["Finding", "Change"],
                  ["The 12-week timeline predates much of the scope", "Relabelled as order, not forecast; pilot release and sizing added (9.2)"],
                  ["Everything was aimed at customer go-live at once", "Staff-assist pilot as the first release (D-26)"],
                  ["BIAN labels partly obsolete and model-assigned", "Two names corrected; M-38 stays open until labels are governed reference data and checked"],
                  ["Card products and code lists had no owner", "Reference and master data (14.5, M-39)"],
                  ["No classification or retention periods behind the privacy controls", "14.6, M-40"],
                  ["Quality checks and data risks were scattered", "14.7, M-41"],
                  ["Decisions had no way to be enforced", "Architecture board, compliance reviews, dispensations (14.2, M-42)"],
                  ["Still open and outside engineering", "Legal and regulatory opinions (M-13); bank choices (D-02, D-03, D-05); model and retrieval evidence (D-21, M-30)"]],
                 [78 * mm, W - 78 * mm], bold_first_col=True)]

    # ------------------------------------------------------------------ appendices
    st += [PageBreak(), P("Appendix A. Evidence summary", "h1"),
           table([["Evidence", "Result"],
                  ["Base model llama3.2:3b, same prompt and schema (600 cases)", "0% deflection: escalated every case"],
                  ["rulebook-clerk-v3, frozen exam (600 cases, seven currencies)", "Deflection 99.6% (re-scored); 1 model slip, blocked"],
                  ["rulebook-clerk-v3, release exam (3,000 cases)", "6 of 7 gates passed; 11 model slips, all one clause shape, all blocked"],
                  ["Real-data smoke test (116 questions, Axis and HDFC)", "0 misquotes of the cited rule; 14 of 38 Axis answers built on table fragments (since quarantined); HDFC retrieval 60% top 2, 78% top 4"],
                  ["Top-4 retrieval on real data", "Correct citations: Axis 20 to 22 of 23, HDFC 34 to 40 of 60; no new errors"],
                  ["Coverage exam, rulebook-clerk-v3, top 4 (160 Axis and HDFC questions, 28 Nov rulebook snapshot)", "Search: accepted rule in the top 4 for 82.9%. With a correct rule always supplied, the model cited an accepted one for 90 of 129; reading 15 of the 35 other citations, about 6 were acceptable and 9 wrong or off the point. Hand-over 20 of 31. Exact search offline, before table fragments were quarantined; accepted rules not reviewed by the bank"],
                  ["Same exam, 2 rules instead of 4 (what the app retrieves today, 12 Dec 2026)", "Search: accepted rule in the top 2 for 68.2% (top 4: 82.9%). The model cited an accepted rule for 77 of 129 (4 rules: 90): 13 questions are answered correctly only with 4 rules, none only with 2. With a correct rule always supplied it does better with 2 rules (98 of 129) than with 4 (90): more rules distract the model, but the search gain outweighs that. Hand-over recall is the same (64.5%). Answer time and cost at 4 rules are not yet measured. Runs and rules export are in training/coverage/"],
                  ["Rulebook source audit", "Axis and HDFC from the banks' own documents; “SBI Card” was a Citi agreement (re-labelled); CHASE was synthetic (retired)"]],
                 [70 * mm, W - 70 * mm], bold_first_col=True),
           P("Appendix B. Glossary", "h1"),
           table([["Term", "Meaning"],
                  ["Adapter", "Per-bank mapping from the bank's own API schema to the inbound contract and the shared fee vocabulary"],
                  ["Agentic AI Platform", "The controlled environment the programme's AI agents run in: runtime and harness, tool registry, policy checks, approvals, traces and evaluation; release 1 runs the back-office agents, release 2 the answer agent"],
                  ["Agentic system", "The coordinating tier: router, workflow, registries, policy checks, approvals and the evaluation gate, which run the agents (4.5)"],
                  ["Autonomy level", "How far an agent may act without a person, from L0 (fixed workflow) to L3 (fast-tracked within limits); an agent moves up only on evidence and board approval (4.5)"],
                  ["Intake checks", "The components that sense and prepare input: table fidelity, the change sensor and input understanding (4.5)"],
                  ["Reflection", "Checking and improving results: inline by code, per run by a second model, and over time by people comparing agents with their decisions (4.5)"],
                  ["Cohen's kappa", "A statistic for how well two raters agree beyond chance; used to check a model judge against people before it may gate a release (4.8)"],
                  ["Hybrid search", "Retrieval that combines keyword matching and vector similarity, so exact terms and meaning both count (4.8)"],
                  ["pass^k", "The share of test cases a system gets right in every one of k repeated runs; it exposes inconsistency that a single-run score hides (4.8)"],
                  ["Prompt injection", "Text in a document or a question that tries to give a model instructions; indirect when it sits in content the model reads (4.8)"],
                  ["Reranker", "A second model that re-orders the retrieved rules by how well each answers the question (4.8)"],
                  ["Workflow agent", "An AI agent that does one job inside a fixed sequence and does not choose its own next step; contrast the planning agent, the answer agent (D-22)"],
                  ["Deployment profile", "One of the three places the same package can run: managed by us, the bank's cloud account, or the bank's data centre (4.11)"],
                  ["Sovereign hosting", "Running so that data, models and logs stay in India and under the bank's control, with no calls to services outside the environment (4.11)"],
                  ["unit_link", "The table of typed, approved links between clauses, definitions, versions, products and regulations (4.9)"],
                  ["ADM", "Architecture Development Method: TOGAF's cycle of architecture phases (14.2)"],
                  ["BIAN", "Banking Industry Architecture Network: a common model of banking service domains (14.3)"],
                  ["DAMA-DMBOK", "DAMA International's Data Management Body of Knowledge; second edition used here (14.4)"],
                  ["Master data", "The agreed record of core business things, such as banks and card products, used across systems (14.5)"],
                  ["Metadata", "Data about data: meaning, structure, owner, classification and lineage (14.6)"],
                  ["Reference data", "Controlled lists of allowed values, such as fee types, currencies and domains (14.5)"],
                  ["Service domain", "In BIAN, one discrete banking capability with its own records and operations (14.3)"],
                  ["Staff-assist pilot", "The first release, in which contact-centre staff use the help desk and customers do not see its output (9.2)"],
                  ["TOGAF", "The Open Group Architecture Framework; the 10th Edition is used here (14.2)"],
                  ["Bake-off", "A head-to-head test of candidate models on the same exam, fairness gates and hardware, used to choose a model for a role (4.7)"],
                  ["Open-weight model", "A model whose trained weights are published for others to run and fine-tune, under a licence that sets conditions; not necessarily open source (4.7)"],
                  ["Answer contract", "The fixed answer format and rules shared by training, serving and evaluation"],
                  ["API subscription", "The help desk reads contract data from the bank's API: a snapshot, then a change feed from a stored cursor"],
                  ["Bounded answer agent", "The one AI agent on the customer path (after go-live): read-only tools, step and time limits, and the same guardrail as every answer"],
                  ["Knowledge pipeline", "The three-stage path from the bank's documents to the answers: source corpus, candidate store, approved index. An operational store, not a warehouse or lakehouse"],
                  ["Source corpus", "The bank's documents or data exactly as received, checksummed and never edited"],
                  ["Candidate store", "Extracted, checked knowledge units (clauses, fee facts, procedures, definitions) with their embeddings, awaiting approval"],
                  ["Approved index", "The approved, versioned units the assistant retrieves from, read only through api views"],
                  ["Publishing", "The one database function that moves an approved batch into the approved index; no other role can write there"],
                  ["Grounding", "Tying each answer to retrieved rules and checking its figures appear in them; the basis of citation and of the guardrail"],
                  ["Retrieval-augmented generation (RAG)", "Retrieving the relevant rules first, then having the model answer from them only"],
                  ["Embedding", "A numeric vector that represents a text's meaning, so similar rules can be found by search"],
                  ["Evaluation set (golden set)", "Questions with expected outcomes and gold rules, frozen per release and used to gate changes"],
                  ["Tool grant", "Permission for a named agent to call a named tool, with its side-effect class; ungranted calls are refused and logged"],
                  ["Agent trace", "The recorded steps, tool calls and outputs of one agent run, kept for audit and evaluation"],
                  ["Contact-centre staff", "The bank's people who handle customer contacts. In this plan, “agent” always means an AI agent"],
                  ["Contract data mode", "The bank supplies a document type's content as structured data under the inbound contract, pushed or through its APIs"],
                  ["Knowledge as a product", "The discipline of managing every dataset like a product: owner, contract, address, versions, objectives, consumers"],
                  ["Knowledge contract", "The published promise a knowledge base makes: schema, meaning, quality, freshness, access and versioning"],
                  ["Data mesh / data fabric", "Domains own their data as products (mesh); a central, metadata-driven layer automates discovery and policy (fabric)"],
                  ["Knowledge base", "A deliverable that solves a business problem, packaging governed data and possibly models"],
                  ["Deflection", "Share of inquiries resolved without a person"],
                  ["Delta / carry forward", "Processing only what changed in a submission / keeping unchanged units, with their approval and embedding, in the new document version"],
                  ["Document set", "The contract data submitted together for a product: KFS, MITC, cardmember agreement and usage guide"],
                  ["Domain pack", "Everything one business domain needs on the platform: its knowledge bases, contracts, guardrails, exams and agents. The card help desk is the first"],
                  ["Escalation recall", "Share of questions that should go to a person and do"],
                  ["Fast path", "The deterministic answer pipeline (gate, retrieve, answer, verify, audit) used for single, clear questions"],
                  ["Guardrail", "Deterministic check that blocks any answer whose figures, currency or tier cannot be verified"],
                  ["Harness", "The controlled runtime around an AI agent: identity, allowed tools, sandbox, approvals, logs"],
                  ["Horizontal / vertical scaling", "Serving more banks and markets / adding deeper capabilities such as a fee calculator or personalisation"],
                  ["Human in / on the loop", "A person approves before anything takes effect / the system runs on its own while people monitor and can intervene"],
                  ["Inbound contract", "card-product-terms/v1: what a bank must send, pushed or read from its APIs"],
                  ["Key Fact Statement (KFS), MITC", "The bank's summary of a card's key terms and charges, and its Most Important Terms and Conditions"],
                  ["Misquote", "An answer stating a figure that is not in the cited rule, or that belongs to another tier or currency"],
                  ["Multi-agent workflow", "Specialised back-office agents (extraction, verification, testing, triage) coordinated by the state of each unit in the candidate store, with people approving (7.6)"],
                  ["OLTP", "Online transaction processing: many small, concurrent reads and writes, as the help desk does per question; as opposed to analytics over large volumes"],
                  ["PDF path (retired)", "Earlier design: the bank's key facts as the PDF it generates, from which the help desk extracted rules. Not built; see D-37"],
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
    # The PDFs are now assembled by build_all.py; run that so the split structure is kept.
    import runpy
    runpy.run_path(__file__.replace(__file__.split("/")[-1], "build_all.py"), run_name="__main__")
