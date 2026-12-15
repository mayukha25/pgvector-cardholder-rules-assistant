"""Builds docs/Engineering-Implementation-Guide.pdf: the engineer's to-do for implementing the architecture.

Kept local like the other document generators (never committed). Reuses the readiness plan's styles and diagrams.
Run from docs/tools with an environment that has reportlab, e.g.  python build_engineering_guide.py
"""
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, SimpleDocTemplate, Spacer

import build_readiness_plan as plan
from build_readiness_plan import (ACCENT, AMBER, GREEN, GREY, INK, INK2, NAVY, RED, REGISTER, P, _arrow, _box, _text,
                                  agent_intake_flow, bullets, figure, gantt, table, tag)
from eng_tasks import COMPLETED, LATER, PILOT, STATUS, WORK_PACKAGES, days, pilot_check

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "Engineering-Implementation-Guide.pdf"
VERSION = "1.17"
W = A4[0] - 36 * mm
STATUS_COLOUR = {"Not started": GREY, "In progress": AMBER, "Partly built": AMBER, "Done": GREEN}


def status_of(tid):
    return STATUS.get(tid, ("Not started", ""))


def progress_counts(tasks):
    c = Counter(status_of(t[0])[0] for t in tasks)
    return c["Done"], c["In progress"] + c["Partly built"], c["Not started"]


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.4)
    canvas.setFillColor(colors.HexColor(INK2))
    if doc.page > 1:
        canvas.drawString(18 * mm, A4[1] - 12 * mm, f"CREDIT CARD HELP DESK · ENGINEERING IMPLEMENTATION GUIDE · v{VERSION}")
        canvas.setStrokeColor(colors.HexColor("#c7d0db"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(18 * mm, 10 * mm, "Issued for review · confidential")
    canvas.restoreState()


# ---------------------------------------------------------------------------------------------------- diagrams
def planes_diagram(width):
    bands = [
        ("Governance and oversight plane", "#fdecea", "#ec4647",
         ["Go-live board", "Release board", "Bank approver", "Model risk and validation", "DPO and legal", "Weekly review"]),
        ("Control plane (agentcore)", "#f1ecff", "#6a4ce2",
         ["Agent and tool registries", "Policy checks", "Workflow and approvals", "Budgets and kill switch", "Run traces", "Evaluation gate"]),
        ("Knowledge pipeline", "#e8f7f1", "#00b894",
         ["Object store (originals)", "Source corpus", "Intake checks", "Candidate store", "Publishing", "Approved index + registry + api views"]),
        ("Serving plane", "#e6f2ff", "#257de0",
         ["Gateway and auth", "Input understanding", "Router", "Fast path / answer agent", "Guardrail", "Audit log"]),
    ]
    bh, gap, lab = 15 * mm, 7.5 * mm, 33 * mm
    H = len(bands) * bh + (len(bands) - 1) * gap
    d = Drawing(width, H)
    inner = width - lab - 2 * mm
    n = 6
    bw = (inner - (n - 1) * 2 * mm) / n
    for i, (name, fill, stroke, items) in enumerate(bands):
        y = H - (i + 1) * bh - i * gap
        d.add(Rect(0, y, width, bh, rx=3, ry=3, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(stroke), strokeWidth=1))
        words = name.split(" (")[0]
        for k, ln in enumerate(plan._wrap(words, 17)):
            d.add(String(3 * mm, y + bh - 9 - k * 8.4, ln, fontName="Arial-Bold", fontSize=7.4, fillColor=NAVY))
        for j, it in enumerate(items):
            x = lab + j * (bw + 2 * mm)
            _box(d, x, y + 2.2 * mm, bw, bh - 4.4 * mm, plan._wrap(it, 15)[:3], "#ffffff", stroke, size=6.3, sw=0.7)
    labels = ["approves, releases, reviews", "controls and records every agent step", "serves the approved index only"]
    for i in range(len(bands) - 1):
        y_top = H - (i + 1) * bh - i * gap
        x = lab + inner / 2
        _arrow(d, x, y_top, x, y_top - gap + 0.6, col="#8a97a8")
        _text(d, x + 3 * mm, y_top - gap / 2 - 2, labels[i], size=6.4, italic=True, col=INK2)
    return d


def deps_diagram(width):
    lanes = ["Foundation", "Data", "Control", "Serving and assurance", "Operate and approve"]
    boxes = {  # wp: (lane, column, label)
        0: (0, 0, "WP0 Mobilise"), 1: (0, 1, "WP1 Secure"),
        2: (1, 1, "WP2 Data"), 3: (1, 2, "WP3 Perceive"), 4: (1, 3, "WP4 Catalogue"), 6: (1, 4, "WP6 Intake"),
        5: (2, 3, "WP5 Core"), 7: (2, 5, "WP7 Agents"),
        8: (3, 4, "WP8 Serving"), 9: (3, 5, "WP9 Assurance"), 10: (3, 6, "WP10 Explain"),
        11: (4, 6, "WP11 Operate"), 12: (4, 7, "WP12 Govern"), 13: (4, 8, "WP13 Launch"), 14: (4, 9, "WP14 Agent"),
    }
    edges = [(0, 1), (0, 2), (2, 4), (3, 4), (4, 6), (5, 6), (6, 7), (7, 9), (1, 8), (8, 9), (9, 11),
             (11, 12), (12, 13), (13, 14)]
    lab, cols = 27 * mm, 10
    cw = (width - lab) / cols
    bw, bh, lh = cw - 2.5 * mm, 9.5 * mm, 14 * mm
    H = len(lanes) * lh + 2 * mm
    d = Drawing(width, H)
    for i, name in enumerate(lanes):
        y = H - (i + 1) * lh
        d.add(Rect(0, y, width, lh - 1, fillColor=colors.HexColor("#f7f9fb" if i % 2 == 0 else "#eef2f7"), strokeColor=None))
        d.add(String(2, y + lh / 2 - 3, name, fontName="Arial-Bold", fontSize=6.8, fillColor=NAVY))
    pos = {}
    col_of = {"Foundation": "#102a43", "Data": "#00b894", "Control": "#6a4ce2", "Serving and assurance": "#257de0", "Operate and approve": "#a15c00"}
    for wp, (lane, c, lbl) in boxes.items():
        x = lab + c * cw + 1.5 * mm
        y = H - (lane + 1) * lh + (lh - bh) / 2 - 0.5
        pos[wp] = (x, y)
        a, b = lbl.split(" ", 1)
        _box(d, x, y, bw, bh, [a, b], "#ffffff", col_of[lanes[lane]], bold=True, size=5.9, sw=0.9)
    for a, b in edges:
        (xa, ya), (xb, yb) = pos[a], pos[b]
        if boxes[a][1] == boxes[b][1]:  # same column, vertical
            _arrow(d, xa + bw / 2, ya if ya > yb else ya + bh, xb + bw / 2, yb + bh if ya > yb else yb, col="#b0b8c4", w=0.7, head=2.6)
        else:
            _arrow(d, xa + bw, ya + bh / 2, xb, yb + bh / 2, col="#b0b8c4", w=0.7, head=2.6)
    return d


def states_diagram(width):
    H = 44 * mm
    d = Drawing(width, H)
    main = [("Candidate", "extracted or loaded", "#e6f2ff", "#257de0"), ("Checked", "automatic checks and verification", "#e6f2ff", "#257de0"),
            ("Pending approval", "in a batch with its summary", "#fff4e0", "#a15c00"), ("Approved", "by the bank's approver", "#fff4e0", "#a15c00"),
            ("Published", "in the approved index, version bumped", "#e8f5e9", "#0b7a24")]
    n, gap = len(main), 5 * mm
    bw = (width - (n - 1) * gap) / n
    y = H - 15 * mm
    xs = []
    for i, (t, sub, f, s) in enumerate(main):
        x = i * (bw + gap)
        xs.append(x)
        _box(d, x, y, bw, 11 * mm, [t] + plan._wrap(sub, 22)[:2], f, s, bold=True, size=6.5)
        if i < n - 1:
            _arrow(d, x + bw + 0.4, y + 5.5 * mm, x + bw + gap - 0.4, y + 5.5 * mm)
    yb = 6 * mm
    _box(d, xs[0], yb, bw, 9 * mm, ["Quarantined", "failed a check; reason kept"], "#fdecea", "#c62828", bold=True, size=6.3)
    _box(d, xs[4], yb, bw, 9 * mm, ["Retired", "removed or superseded"], "#eef2f7", "#8a97a8", bold=True, size=6.3)
    _box(d, xs[2], yb, bw, 9 * mm, ["Rejected", "reason recorded"], "#fdecea", "#c62828", bold=True, size=6.3)
    _arrow(d, xs[0] + bw / 2, y, xs[0] + bw / 2, yb + 9 * mm, col="#c62828")
    _arrow(d, xs[2] + bw / 2, y, xs[2] + bw / 2, yb + 9 * mm, col="#c62828")
    _arrow(d, xs[4] + bw / 2, y, xs[4] + bw / 2, yb + 9 * mm, col="#8a97a8")
    _text(d, 0, 1, "Only the publisher role, through one database function, may move a unit to Published. A rejected unit returns to candidate after a fix.", size=6.4, italic=True, col=INK2)
    return d


# ---------------------------------------------------------------------------------------------------- content
def wp_tables():
    """Per work package: a heading, the goal and the task table. Returns (flowables, task index)."""
    st, index = [], {}
    for wp in WORK_PACKAGES:
        head = [P(f"WP{wp['id']}: {wp['name']}", "h2"),
                P(f"<b>{wp['phase']} · {wp['weeks']}.</b> {wp['goal']}", "small")]
        rows = [["ID", "Task", "Where", "Needs", "Done when", "Status"]]
        for tid, title, detail, where, deps, done, closes in wp["tasks"]:
            index[tid] = (wp["id"], title, closes)
            stat, note = status_of(tid)
            cell = tag(stat, STATUS_COLOUR[stat]) + (f"<br/><font color='{GREY}' size='7'>{note}</font>" if note else "")
            mark = f"<br/><font color='#6a4ce2' size='7'><b>PILOT</b></font>" if tid in PILOT else ""
            rows.append([f"<b>{tid}</b>{mark}<br/><font color='{GREY}'>{closes}</font>", f"<b>{title}.</b> {detail}", where, deps or "none", done, cell])
        st += head + [table(rows, [13 * mm, 58 * mm, 26 * mm, 13 * mm, 38 * mm, W - 148 * mm])]
    return st, index


def traceability(index):
    covers = defaultdict(list)
    for tid, (_, _, closes) in index.items():
        for c in [x.strip() for x in closes.split(",") if x.strip()]:
            covers[c].append(tid)
    missing = [r[0] for r in REGISTER if r[0] not in covers]
    assert not missing, f"register items with no task: {missing}"
    unknown = [c for c in covers if c not in {r[0] for r in REGISTER} and not c.startswith("FR-")]  # FR-: a requirement, not a gap
    assert not unknown, f"tasks cite unknown register items: {unknown}"
    rows = [["Item", "Severity", "Issue", "Tasks"]]
    for r in REGISTER:
        sev = {"Blocker": RED, "Major": AMBER, "Minor": GREY}[r[1]]
        rows.append([f"<b>{r[0]}</b>", tag(r[1], sev), r[3], ", ".join(sorted(covers[r[0]], key=lambda t: (int(t[1:].split('.')[0]), int(t.split('.')[1]))))])
    return rows


def check_dependencies(index):
    ids = set(index)
    for wp in WORK_PACKAGES:
        for tid, _, _, _, deps, _, _ in wp["tasks"]:
            for dep in [x.strip() for x in deps.split(",") if x.strip()]:
                assert dep in ids, f"{tid} depends on unknown {dep}"
    graph = {t[0]: [x.strip() for x in t[4].split(",") if x.strip()] for wp in WORK_PACKAGES for t in wp["tasks"]}
    state = {}

    def visit(n):
        if state.get(n) == 1:
            raise AssertionError(f"dependency cycle through {n}")
        if state.get(n) == 2:
            return
        state[n] = 1
        for m in graph[n]:
            visit(m)
        state[n] = 2

    for n in graph:
        visit(n)


def build():
    all_tasks = [t for wp in WORK_PACKAGES for t in wp["tasks"]]
    wp_flow, index = wp_tables()
    check_dependencies(index)
    pilot_check()
    st = []

    # ---------------------------------------------------------------- cover
    st += [Spacer(1, 24 * mm), P("Credit Card Help Desk", "title"),
           P("Engineering implementation guide and to-do", "subtitle"), Spacer(1, 5 * mm),
           P("How to build the system the Production Readiness Plan describes, in the order it should be built: the knowledge pipeline "
             "(Source corpus, candidate store, approved index and knowledge bases), the control plane (the platform core that every agent runs inside), the "
             "serving plane (the customer's question to a checked answer), and the governance plane (approvals, gates and evidence). "
             f"{len(all_tasks)} tasks in {len(WORK_PACKAGES)} work packages, each with where it lives in the code, what it depends on, "
             "and how you know it is done. Every open item in the readiness register is closed by at least one task (section 7)."),
           Spacer(1, 7 * mm),
           table([["Document control", ""],
                  ["Version", f"{VERSION}: adds 13 tasks for design stages 1 and 2 (T10.5 to T10.9, T11.13 to T11.20; 165 tasks, 63 in the pilot) and a PgBouncer note to T1.10. 1.16: adds Figures 4, 9 and 10 to section 4 (diagrams). Adds the code basis and status labels. 1.14: intake checks replace document parsing; PDF tasks reworded to contract data (D-37); WP3 renamed. References re-pointed after the documents were split into the Product Overview, Solution Architecture, Architecture Decision Records and the Readiness and Go-live Plan; no task changed. 1.11 names the starting safety models (T8.12) and moves the legal and regulatory opinions (T12.4) into the pilot, before its approval. 1.10 adds the safety layers, testing standard, red-team suite, human-confirmed training, context budget, pre-production and regulatory control map (T8.12 revised, T8.13, T9.10 to T9.12, T11.12, T12.9; D-31 to D-36); T9.10 and T11.12 join the pilot. 1.9 adds the content policy tasks (T8.11, T8.12, T9.9; D-30). 1.8 records D-20 as decided and adds saved history, voice input and the spend summary (T14.9 to T14.11). 1.7 adds the connection fix, answer-meaning check, coverage gate and simulations (T8.9, T8.10, T9.8, T11.11) and marks the coverage exam partly built. 1.6 records D-26 as decided and T6.16 as partly built (BIAN names corrected in code). 1.5 marks the staff-assist pilot tasks and sizes the work (section 3); adds architecture governance, reference data, metadata, data quality and the BIAN correction (T0.8, T2.14 to T2.16, T6.16). 1.4 added unit_link (T2.13, T6.15, T14.8), staff sign-on, handover and security events (T1.15, T10.4, T11.8), the product package and managed environment (T11.9, T11.10, T12.7), and the agentic environment and deployment references (4.6, 4.7). 1.3 added the tasks from the design review against industry guidance (plan 4.8): threat model and agent sandbox (T1.14, T5.12), judge calibration (T7.8), retrieval bake-off (T9.7), repeated-run reliability (T14.4). 1.2 added the model bake-off task (T9.6) and the licence task for the Llama obligations (T12.4), from plan 4.7 and M-29. 1.1 added a status for every task, a progress summary and the list of completed items (section 3). 1.0 was the first issue. Written from the readiness plan v3.10 and the code as it stands on branch feature/model-training-kpis"],
                  ["Date", date.today().strftime("%d %B %Y")],
                  ["Code basis", "Code as of commit e193a94 on branch feature/model-training-kpis (origin/main b1f2959 has the same code), checked 12 Dec 2026. Built = in the code and tested; Partial = in the code with a named gap; Designed = decided, not in the code; Planned = after go-live or later"],
                  ["Audience", "Engineers building the system: platform, data, ML and operations. Business readers should use the Product Overview and the readiness plan"],
                  ["Source of truth", "Why a thing is designed this way is in docs/Solution-Architecture.pdf and docs/Architecture-Decision-Records.pdf; when it is needed is in docs/Production-Readiness-Plan.pdf; what to build, where and in what order is here. If they disagree, those documents win and this guide is corrected"],
                  ["Status of the code", "Built today: retrieval and gate, answer contract, guardrail, audit log, embedding worker, KPI view, single-step extraction (section 3 lists the completed items with evidence). No task in this guide is done yet; the rest is to be built"],
                  ["Companions", "docs/CreditHelpdeskApplication-Explained.pdf (Product Overview) · docs/Solution-Architecture.pdf · docs/Architecture-Decision-Records.pdf · docs/Production-Readiness-Plan.pdf · docs/Model-Training-Report.pdf"]],
                 [34 * mm, W - 34 * mm], bold_first_col=True),
           Spacer(1, 6 * mm),
           P("<b>Contents.</b> 1 How to use this guide · 2 The system and its four planes · 3 Build order and progress · 4 Reference specifications "
             "(data, control, serving and governance planes; interfaces) · 5 Work packages WP0 to WP14, the to-do · 6 Testing and "
             "definition of done · 7 Traceability to the readiness register · 8 Later stages and open decisions · 9 Risks for engineers", "small"),
           PageBreak()]

    # ---------------------------------------------------------------- 1
    st += [P("1. How to use this guide", "h1"),
           P("Work through the work packages in order. A task is ready when everything in its <i>Depends on</i> column is done. "
             "Tasks inside a package that do not depend on each other can run in parallel."),
           table([["Convention", "Meaning"],
                  ["Task ID", "T&lt;package&gt;.&lt;number&gt;, for example T5.3. Cite it in commit messages and pull requests"],
                  ["Register ID", "The small grey text under a task ID names the readiness-register items it closes (B- blocker, M- major, m- minor)"],
                  ["Where", "The file or component. A path that exists today is a change to it; “new” means it does not exist yet"],
                  ["Depends on", "Tasks that must be done first. “none” means it can start at once. A few tasks depend on a later package's measurement, noted in the row"],
                  ["Done when", "The check that proves it. A task is not done until that check passes in CI or has been demonstrated and recorded"],
                  ["Status", "Not started, In progress, Partly built (something already in the repository covers part of it; the note says what) or Done. Kept in docs/tools/eng_tasks.py (STATUS), updated in the same pull request that merges the work, and only with evidence"],
                  ["Phases", "P0 to P6 are the plan's phases (section 9 of the plan): P0 mobilise, P1 secure foundation, P2 trusted data and bank intake, P3 model assurance, P4 operational readiness, P5 governance approval, P6 controlled launch"]],
                 [28 * mm, W - 28 * mm], bold_first_col=True),
           P("Rules of engagement", "h2")]
    st += bullets([
        "<b>Facts live only in approved data.</b> No model, prompt or code carries a fee, rate or limit. The guardrail checks every figure against what was retrieved.",
        "<b>Agents propose; people and code decide.</b> No agent can publish content or change production. Every path to the approved index goes through the approval and the publishing function.",
        "<b>One PostgreSQL.</b> Source corpus, candidate store, approved index and the control plane are schemas in one database (plus object storage for original files). DuckDB stores nothing and is not used for serving.",
        "<b>No agent framework on the core path (D-19).</b> The platform core is our own thin runtime; revisit at the actions stage.",
        "<b>Contracts, not tables.</b> Consumers read api.* views under a published contract. A breaking change gets a new major version.",
        "<b>Mask before you write.</b> Nothing containing personal data is stored or logged unmasked.",
        "<b>Every change passes the release gates.</b> Model, prompt, answer-contract, guardrail or data-contract changes run the exam in CI before they deploy.",
        "<b>Terminology.</b> “Agent” means an AI agent only. People in the contact centre are contact-centre staff.",
    ])
    st += [P("Definition of done for any task", "h2")]
    st += bullets([
        "Code merged by pull request with a human review (the engineering assistant may write the branch, never merge).",
        "Tests added: unit tests for logic, a contract or integration test where it crosses a boundary, and an exam case where it changes answers.",
        "Migration is idempotent, applies to an empty and to a copy of the current database, and is reversible or has a documented roll-forward.",
        "Least privilege checked: the role or agent identity has no more access than the task needs.",
        "Logged and traced: a failure is visible in the run trace or audit log; no personal data in logs.",
        "The task's status is updated in the same pull request, and the readiness register item it closes is updated when all its tasks are done.",
    ])
    st += [PageBreak()]

    # ---------------------------------------------------------------- 2
    st += [P("2. The system and its four planes", "h1"),
           P("The system is easiest to build when you keep four planes apart. Each has its own components, owners and tests, and "
             "each only talks to the others through a defined surface.", "body"),
           planes_diagram(W), Spacer(1, 2 * mm),
           table([["Plane", "Purpose", "Main components", "Test it with"],
                  ["<b>Serving</b>", "Turn a customer's question into a checked answer, fast", "Gateway authentication, input understanding, router, fast path, answer agent (later), guardrail, audit log, model serving", "Release and coverage exams; load test; latency SLOs"],
                  ["<b>Knowledge pipeline</b>", "Turn the bank's documents or data into approved, versioned, queryable rules", "Object store, source corpus, intake checks, candidate store, approval, publishing, approved index, registry and contracts, api views, embedding worker", "Golden extraction set; contract checks; role matrix; reconciliation"],
                  ["<b>Control</b>", "Run every agent inside a harness: identity, tools, policy, budgets, kill switch, trace, evaluation", "agentcore package and the ctl schema", "Refusal tests (ungranted tool, over budget, kill switch); trace completeness"],
                  ["<b>Governance and oversight</b>", "People decide, with evidence", "Bank approver console, release board, go-live board, weekly review, model risk, DPO, legal", "Approval records; agreement measures; board minutes"]],
                 [27 * mm, 45 * mm, W - 125 * mm, 53 * mm], bold_first_col=False),
           *figure("fig_02"), Spacer(1, 3 * mm),
           P("Layered architecture from the plan (section 4). The four planes above cut across these layers.", "small"),
           P("What exists today and what it becomes", "h2"),
           table([["Component", "Today (in the repository)", "Becomes", "Package"],
                  ["Chat API", "orchestrator/app.py: handle_chat does one search, gates at 0.70, one model call, verify, audit. No authentication; bank and card from the request", "Authenticated, identity-resolved, product-scoped, routed (fast path, later an agent path)", "WP1, WP4, WP8, WP14"],
                  ["Guardrail and answer contract", "orchestrator/answer_contract.py: schema, figure, currency and tier checks (R-01, R-02)", "Reads product names and Fee Facts from the approved index; wider number words", "WP4, WP8"],
                  ["Rulebook", "core.bank_rulebook, written directly by the loader; retire-not-delete lifecycle (sql/06)", "approved.bank_rulebook behind the source corpus, candidate store and approval; versioned", "WP2"],
                  ["Ingestion", "ingestion/parse_disclosure.py: pypdf text, character chunks, whole-set re-extraction, loads straight to the rulebook", "Intake checks, intake service, delta processing, set-level step, loads to the candidate store only", "WP3, WP6"],
                  ["Embeddings", "workers/embedding_worker.py with a trigger and job queue (incremental)", "Same pattern, pointed at the approved index; the pattern is reused for the agent work queue", "WP2, WP5"],
                  ["Database roles", "rule_loader, embed_worker, mcp_assistant (sql/01_roles.sh)", "Role per stage and per agent; publisher is the only writer to the approved index", "WP2, WP5"],
                  ["Audit and KPI", "api.chat_audit_log (one table), api.kpi_daily", "Partitioned, masked, linked to run traces", "WP1, WP5"],
                  ["Models", "Ollama; rulebook-clerk-v3 (3B, LoRA via mlx-lm); training/ and evaluate.py", "vLLM on Linux GPUs; model registry; 8B tool-using model later", "WP0, WP8, WP14"],
                  ["Agents and harness", "None (extraction is a plain script)", "agentcore and the back-office agents; answer agent later", "WP5, WP7, WP14"]],
                 [27 * mm, 62 * mm, W - 123 * mm, 34 * mm], bold_first_col=True),
           PageBreak()]

    # ---------------------------------------------------------------- 3
    st += [P("3. Build order", "h1"),
           P("The plan's phases with the work packages mapped onto them. The week numbers show order, not a forecast: see the sizing below.", "small"),
           gantt(W), Spacer(1, 3 * mm),
           P("Build the pilot first", "h2"),
           P(f"The first release is a staff-assist pilot (plan 9.2): <b>{len(PILOT)} tasks marked PILOT</b> in section 5, about "
             f"{sum(map(days, PILOT))} person-days, or roughly {round(sum(map(days, PILOT)) / 14)} weeks with four engineers and "
             f"{round(sum(map(days, PILOT)) / 21)} with six. All {len(all_tasks)} tasks come to about {sum(days(t[0]) for t in all_tasks)} person-days. "
             "These are judgement-based sizes (2, 5 or 10 days a task at 70% focus), exclude waiting time, and could be out by 40% either way. "
             "Where a pilot task depends on one that is left out, the plan states how the pilot meets it another way."),
           P("Dependencies between work packages", "h2"), deps_diagram(W), Spacer(1, 2 * mm),
           P("Arrows show the main hard dependencies; each task's own dependencies are in its row.", "small"),
           P("Critical path and what can run in parallel", "h2")]
    st += bullets([
        "<b>Critical path:</b> WP0 (migrations, registry) → WP2 (knowledge pipeline) → WP6 (intake, first bank loaded) → WP9 (real-data exam) → WP11 (load test, drills) → WP12 (approvals) → WP13 (shadow, canary, full).",
        "<b>Start at once, in parallel:</b> WP1 security and privacy; WP3 intake checks and change detection (needs a sample of each bank's contract data); WP5 platform core (needs the migration tool and schemas from WP0 and WP2).",
        "<b>Long lead items to start in week 1:</b> bank's product master and API access; Linux GPU hosts; DPIA with the DPO; independent validator; legal reviews; the first bank's documents and approvers.",
        "<b>Not on the critical path to go-live:</b> the answer agent, session memory and MCP (WP14) start only after full rollout, by decision D-18.",
    ])
    st += [P("Work packages at a glance", "h2"),
           table([["WP", "Name", "Phase", "Weeks", "Tasks", "Done", "Partly", "Closes (examples)"]] +
                 [[f"<b>WP{w['id']}</b>", w["name"], w["phase"], w["weeks"], str(len(w["tasks"])),
                   str(progress_counts(w["tasks"])[0]), str(progress_counts(w["tasks"])[1]),
                   ", ".join(sorted({c.strip() for t in w["tasks"] for c in t[6].split(",")}, key=lambda x: (x[0] != "B", x))[:5])] for w in WORK_PACKAGES] +
                 [["", "<b>All work packages</b>", "", "", f"<b>{len(all_tasks)}</b>", f"<b>{progress_counts(all_tasks)[0]}</b>", f"<b>{progress_counts(all_tasks)[1]}</b>", ""]],
                 [11 * mm, 50 * mm, 15 * mm, 22 * mm, 12 * mm, 12 * mm, 13 * mm, W - 135 * mm]),
           P("Progress so far", "h2"),
           P(f"Of {len(all_tasks)} tasks, <b>{progress_counts(all_tasks)[0]} are done</b>, {progress_counts(all_tasks)[1]} are partly built and "
             f"{progress_counts(all_tasks)[2]} are not started. “Partly built” means something already in the repository covers part of the task, noted in its row; "
             "it does not mean the task is nearly finished. Statuses were checked against the code on 4 December 2026. No task is done because "
             "the work that exists today was built before this task list: it is recorded below as completed items, and the tasks extend or replace it.", "small"),
           P("Completed before this guide", "h2"),
           table([["Item", "What is done", "Evidence"]] + [[f"<b>{a}</b>", b, c] for a, b, c in COMPLETED],
                 [13 * mm, W - 13 * mm - 62 * mm, 62 * mm]),
           P("Three items (R-05 to R-07) are changes to database content, recorded in the plan; this guide did not re-query the database to confirm them.", "small"),
           PageBreak()]

    # ---------------------------------------------------------------- 4
    st += [P("4. Reference specifications", "h1"),
           P("The proposed shapes of the data, control and serving components. Names are proposals to be confirmed in review; "
             "the behaviour is what matters. SQL belongs in migrations (T0.6), never in ad-hoc scripts.", "small"),
           P("4.1 Knowledge pipeline", "h2"),
           P("Knowledge pipeline stages in one PostgreSQL, plus object storage for original files. The source corpus is the bank's content exactly as received; "
             "the candidate store holds extracted, checked units awaiting approval; the approved index is what the assistant serves; the registry holds each knowledge base's contract.", "small"),
           agent_intake_flow(W), Spacer(1, 2 * mm),
           P("Intake as a workflow (plan 7.6). Structured contract data skips the extraction steps: validate, apply unit deltas, approve.", "small"),
           states_diagram(W), Spacer(1, 2 * mm),
           table([["Table", "Key columns", "Written by", "Read by"],
                  ["source.document", "doc_id, bank, doc_type, products, mode, transport, sha256, object_uri, received_at, supersedes", "intake service", "intake checks, audit"],
                  ["source.contract_message", "bank, contract_version, sequence, cursor, payload (jsonb)", "intake, subscription client", "contract loader"],
                  ["source.intake_run", "run_id, trigger, status, validation report (jsonb)", "intake service", "operations, bank"],
                  ["candidate.section / table_block", "section_id, doc_id, ordinal, heading, source reference; table headers, rows and cell references", "intake checks", "extraction agents"],
                  ["candidate.unit", "unit_id (content-addressed), type (rule, fee, definition, procedure step), title, text, figures, products, topic_family, state, source ref, carried_from", "extraction, set-level step, contract loader", "verification, approver console"],
                  ["candidate.unit_history, finding, approval_batch", "transitions with actor; check results and document disagreements; batch summary and decision", "checks, agents, approver", "evidence view, reports"],
                  ["approved.bank_rulebook", "rule_id, text, version, effective_from, effective_to, products, doc_type, topic_family, embedding", "publishing function only", "embed_worker, api.rulebook_vw"],
                  ["candidate.unit_link, approved.unit_link", "from_unit_id, link_type, target_type, target_id, source_ref, origin, state, version, effective dates; no weights", "set-level step, contract loader, approver; approved index by publishing only", "approver console, follow_link tool"],
                  ["approved.card_product, approved.fee_fact", "product id, name, aliases, tier group; fee type, amount, currency, period, source cell", "publishing function", "guardrail, retrieval filter"],
                  ["registry.*", "data_product, contract, contract_version, owner, consumer, freshness_check", "release process", "CI, consumers"],
                  ["api.* views", "rulebook_vw (product-scoped), kpi_daily, audit views", "migrations", "assistant, exams, reports"]],
                 [38 * mm, W - 38 * mm - 62 * mm, 33 * mm, 29 * mm], bold_first_col=False),
           *plan.figure("fig_04"), *plan.figure("fig_09"), *plan.figure("fig_10"),
           P("Database roles (least privilege)", "h2"),
           table([["Role", "Source corpus", "Candidate store", "Approved index", "ctl (control)", "api"],
                  ["source_writer (intake)", "write", "none", "none", "none", "none"],
                  ["agent_&lt;name&gt; (one per agent)", "read", "write candidates, findings", "none", "write own trace", "none"],
                  ["publisher", "none", "read", "write, only through the publishing function", "read approvals", "none"],
                  ["embed_worker (exists)", "none", "none", "read; update embedding columns only", "none", "none"],
                  ["mcp_assistant (exists)", "none", "none", "none", "write trace", "read views; insert audit"],
                  ["rule_loader (exists, legacy)", "none", "none", "none until WP6 retires it", "none", "none"]],
                 [43 * mm, 18 * mm, 34 * mm, 36 * mm, 24 * mm, W - 155 * mm], bold_first_col=True),
           P("4.2 Control plane (agentcore)", "h2"),
           P("A Python package of small modules over the ctl schema. Agents never touch each other directly: they read and write state, and the workflow runner moves work.", "small"),
           table([["ctl table", "Holds", "Module"],
                  ["agent", "agent_id, name, version, role, model_id, prompt_version, autonomy level, owner, status", "registry.py"],
                  ["tool, agent_tool_grant", "tool schema, side-effect class (read, write to the candidate store), which agent may call which tool", "tools.py"],
                  ["policy", "pre- and post-call rules per agent: input size, data classes, write targets", "policy.py"],
                  ["run, step", "one run per unit of work; per step: tool, input hash, output reference, tokens, cost, time, status", "workflow.py, trace.py"],
                  ["approval", "subject, required role, decision, decider, reason, timeout; links to candidate.approval_batch", "approvals.py"],
                  ["budget, kill_switch", "limits per run and agent; switch state per agent, tool or global", "budgets.py, killswitch.py"],
                  ["model_registry, eval_run", "model digest, signer, exam report, status; evaluation results and the gate decisions", "models.py, evalgate.py"]],
                 [36 * mm, W - 36 * mm - 38 * mm, 38 * mm], bold_first_col=True),
           P("Run lifecycle", "h2"),
           P("queued → running → (waiting for approval) → done · or failed · or stopped (budget exceeded, policy refusal or kill switch). "
             "Workers claim a run with SELECT ... FOR UPDATE SKIP LOCKED and are woken by LISTEN/NOTIFY, the pattern workers/embedding_worker.py already uses. "
             "Every transition writes a step row; a run with no trace is a defect.", "small"),
           P("Autonomy levels", "h2"),
           table([["Level", "Allowed", "Gate to move up"],
                  ["L0", "Fixed workflow, no planning (fast path, intake code, guardrail)", "not applicable"],
                  ["L1", "Plan a few read-only steps within a budget; guardrail is the final gate (answer agent)", "path-level exam, shadow, canary (plan 10.3)"],
                  ["L2", "Do the work, propose; a person approves everything (all back-office agents)", "agreement with approvers on measured evidence; board approval"],
                  ["L3 and L4", "Fast-track low-risk content; actions with confirmation; autonomous goals", "not planned (D-15, D-17)"]],
                 [20 * mm, W - 20 * mm - 60 * mm, 60 * mm], bold_first_col=True),
           P("4.3 Serving plane", "h2"),
           *figure("fig_05"), Spacer(1, 2 * mm),
           P("One request, today's fast path first, the agent path after go-live (plan 4.5).", "small"),
           table([["Step", "Behaviour", "Config today", "Task"],
                  ["Authenticate", "Validate the gateway token; resolve bank and card product; rate limit", "none (open endpoint)", "T1.3, T1.4"],
                  ["Understand input", "Mask personal data, detect language, intent hint", "none", "T3.5"],
                  ["Retrieve", "Embed the masked question (cache), search the customer's product, top K", "RETRIEVAL_K=2 (4 planned); nomic-embed-text; DB_POOL_MAX=10", "T4.3, T8.3"],
                  ["Gate", "Abstain below the confidence threshold", "CONFIDENCE_THRESHOLD=0.70 (calibrate per bank)", "T8.4"],
                  ["Generate", "Structured answer in the fixed schema; only retrieved rules may be cited", "CHAT_MODEL=llama3.2:3b (rulebook-clerk-v3), ANSWER_MAX_TOKENS=320", "T8.1, T8.2"],
                  ["Verify", "Every figure, currency and tier checked against the retrieved clause and Fee Facts; escalate on any failure", "answer_contract.verify_answer", "T4.5, T8.6"],
                  ["Record", "Masked question, matched rules, scores, status, timings, model, contract version, run id", "api.chat_audit_log", "T1.6, T5.9"],
                  ["Show", "Answer, source line, AI disclosure; or hand over with a reason", "response JSON only", "T10.1"]],
                 [24 * mm, W - 24 * mm - 103 * mm, 66 * mm, 37 * mm], bold_first_col=True),
           P("4.4 Interfaces", "h2"),
           table([["Interface", "Contract", "Notes"],
                  ["POST /api/v1/chat (exists)", "Request: masked question and session id only. Response: answer in rulebook-answer-v1, source line, AI disclosure, status, run id", "Bank and card come from the token (B-02); remove customer_tier and vendor_id from the request"],
                  ["Intake: events, webhooks, batch drop", "card-product-terms/v1 structured contract data; receipt with a validation report", "Idempotent on hash and sequence; fetch only from the bank's document store"],
                  ["Intake: API subscription", "Snapshot then change feed with a cursor; per-bank adapter to card-product-terms/v1", "Gap detection and scheduled snapshot reconciliation"],
                  ["Approver console", "Pending batches, change summaries, flagged items, approve or reject with a reason", "Role-based; writes ctl.approval"],
                  ["Evidence view", "Clause, source and page, scores, checks, model and contract version, agent steps", "For contact-centre staff and compliance"],
                  ["Contact-centre handover", "Reason code, masked question, matched rules, run id; returns a case reference", "Adapter per bank; fallback text if down (T10.4)"],
                  ["Staff sign-on", "OIDC or SAML to the bank's identity provider; roles from its groups", "No local accounts (T1.15)"],
                  ["Security events", "Structured events without personal data by syslog or OpenTelemetry", "To the bank's monitoring (T11.8)"],
                  ["MCP server (later)", "Read-only tools exposed to the bank's own assistants", "Harness still governs each call (T14.6)"]],
                 [40 * mm, W - 40 * mm - 54 * mm, 54 * mm], bold_first_col=True),
           P("4.5 Governance plane: gates and evidence", "h2"),
           P("Engineering produces evidence; others decide. Each gate has an owner who is not the builder.", "small"),
           table([["Gate", "Who decides", "Evidence engineering supplies", "Tasks"],
                  ["Bank approval of content", "Bank's card products team", "Change summary, flagged items, source references", "T6.13, T7.3"],
                  ["Release (any model, prompt, contract or guardrail change)", "Release board", "Exam results, fairness gap, regression report, rollback plan", "T9.2, T9.3, T11.4"],
                  ["Agent release", "Release board", "Agreement with human decisions, budget and trace evidence", "T5.10, T7.4"],
                  ["Model risk", "Model risk and independent validator", "Validation pack, model card, lineage", "T12.1 to T12.3"],
                  ["Privacy and legal", "DPO, Legal", "DPIA inputs, masking evidence, licence and regulatory material", "T1.9, T12.4, T12.5"],
                  ["Go-live and each launch step", "Go-live board", "Criteria 10.1 with evidence; hold and rollback conditions 10.2, 10.3", "T12.6, WP13, T14.4"],
                  ["Weekly review", "Engineering and the Responsible AI lead", "Blocked answers and escalations grouped by the triage agent", "T14.7"]],
                 [42 * mm, 34 * mm, W - 123 * mm, 47 * mm], bold_first_col=False),
           P("4.6 Agentic environment", "h2"),
           P("Fixed by the plan (4.10): our own agentcore package, no agent framework or general-purpose assistant agent; workflow agents "
             "and one planning agent; state and queue in PostgreSQL; typed tools only, no raw SQL or open web access; self-hosted models "
             "behind one gateway; containers with outbound network denied by default; one identity and database role per agent; traces in "
             "the database with OpenTelemetry spans; releases through the evaluation gate.", "small"),
           P("4.7 Deployment profiles and package", "h2"),
           *figure("fig_03"), Spacer(1, 2 * mm),
           P("One package, three profiles (plan 4.11). Nothing in a profile may send data or model calls outside the environment. "
             "Build it with T11.9 and T11.10.", "small"),
           PageBreak()]

    # ---------------------------------------------------------------- 5
    st += [P("5. Work packages: the to-do", "h1"),
           P("In build order. Within a package, tasks with “none” or already-met dependencies can start together.", "small")]
    st += wp_flow
    st += [PageBreak()]

    # ---------------------------------------------------------------- 6
    st += [P("6. Testing and definition of done", "h1"),
           table([["Level", "What it covers", "Where it runs", "Examples"],
                  ["Unit", "Pure logic: masking, guardrail parsing, state transitions, budget arithmetic", "Every commit", "tests/test_answer_contract.py (exists), tests/test_pii.py (T1.5)"],
                  ["Database", "Migrations, role matrix, state machine, publishing function, contract views", "Every commit, against a disposable PostgreSQL", "tests/test_embedding_scheme.py (exists), role matrix test (T2.1)"],
                  ["Contract", "Inbound contract, published contracts, bank adapters against recorded samples", "Every commit", "T2.10, T6.11"],
                  ["Golden extraction", "Fee schedules keep every row and header per bank", "On change to intake checks or extraction", "T3.4"],
                  ["Refusal", "Ungranted tool, over budget, policy block, kill switch, unauthenticated call", "Every commit", "T1.3, T5.3 to T5.8"],
                  ["Exam", "Frozen release exam and the real-data coverage exam; fairness parity", "Release candidate, on a GPU runner", "training/evaluate.py; T9.1 to T9.3"],
                  ["Load and failover", "Expected peak and headroom; database time and model time separately; failover and restore", "Before each release to production", "T11.5, T11.6, T1.12"],
                  ["Drill", "Kill switch, rollback, erasure request, key rotation", "Before launch, then quarterly", "T5.8, T11.3, T1.7"]],
                 [25 * mm, W - 25 * mm - 92 * mm, 44 * mm, 48 * mm], bold_first_col=True),
           P("Exam gates to keep green", "h2")]
    st += bullets([
        "Model misquote rate below 0.1% on the release exam; 0 misquotes reach customers (plan 10.1).",
        "Deflection 70% or more on answerable questions in every topic family and document type; escalation recall 95% or more overall and in every segment.",
        "Correct-handling gap of 1 point or less across currencies, products, topic families and supported languages.",
        "Time to first token below 250 ms at the 95th percentile at expected peak; database time below 20 ms per question at the 95th percentile.",
        "Every agent has an identity, allowlist, budget and a full trace; the kill switch works; none can write to the approved index.",
    ])
    st += [P("Test data rules", "h2")]
    st += bullets([
        "Training data is synthetic only, with values randomised so the model learns the procedure and not the figures. Never train on a bank's real figures or customer text.",
        "Exam and golden sets are versioned and hashed; a changed exam is a new exam and is reported as such.",
        "Real bank documents are used only inside the bank's environment, for extraction and the coverage exam.",
    ])

    # ---------------------------------------------------------------- 7
    st += [PageBreak(), P("7. Traceability to the readiness register", "h1"),
           P(f"Every item in the plan's register ({Counter(r[1] for r in REGISTER)['Blocker']} blockers, {Counter(r[1] for r in REGISTER)['Major']} majors, "
             f"{Counter(r[1] for r in REGISTER)['Minor']} minors) is closed by at least one task; the generator of this guide refuses to build otherwise. "
             "An item is closed when all the tasks listed against it are done.", "small"),
           table(traceability(index), [14 * mm, 17 * mm, W - 14 * mm - 17 * mm - 52 * mm, 52 * mm])]

    # ---------------------------------------------------------------- 8
    st += [PageBreak(), P("8. Later stages and open decisions", "h1"),
           P("Not build tasks yet. Each needs a decision or its own design first.", "small"),
           table([["Ref", "Topic", "What is needed before it is built"]] + [[f"<b>{a}</b>", b, c] for a, b, c in LATER],
                 [26 * mm, 45 * mm, W - 71 * mm]),
           P("Decisions that unblock tasks", "h2"),
           table([["Decision", "Unblocks", "State"],
                  ["D-05 Named product owner", "Approvals and the go-live board (T12.6)", "Open: needed before P5"],
                  ["D-20 Conversation memory", "T14.5 session memory; T14.9 saved history", "Decided 8 Dec 2026: opt-in, expiry, deletion"],
                  ["D-15 Agent autonomy", "Moving any agent above L2", "Open"],
                  ["D-17 Customer-facing actions", "Anything that acts on an account", "Open"],
                  ["D-18 Bounded answer agent after go-live", "WP14", "Decided 3 Dec 2026"],
                  ["D-19 Own thin agent runtime", "WP5 (no LangChain or LangGraph on the core path)", "Decided 4 Dec 2026"],
                  ["D-21 Model selection", "T9.6 bake-off; T14.2", "Proposed: decide after the bake-off"],
                  ["D-22 Workflow agents and one planning agent", "T5.2 agent kinds", "Decided 7 Dec 2026"],
                  ["D-24 Typed links, no graph database or rule engine", "T2.13, T6.15, T14.8", "Decided 7 Dec 2026"],
                  ["D-25 Ship ready to run", "T11.9, T11.10, T12.7", "Decided 7 Dec 2026"],
                  ["D-26 Staff-assist pilot first", "T1.16, T12.8, T13.4 and the PILOT tasks", "Decided 7 Dec 2026"],
                  ["D-30 Content policy", "T8.11, T8.12, T9.9", "Decided 8 Dec 2026"],
                  ["D-31 Safety layers", "T1.5, T8.11, T8.12", "Decided 10 Dec 2026"],
                  ["D-32 Testing standard", "T9.10, T9.11", "Decided 10 Dec 2026"],
                  ["D-33 Judges and human review", "T7.8, T9.12", "Decided 10 Dec 2026"],
                  ["D-34 Conversation context", "T8.13, T14.5", "Decided 10 Dec 2026"],
                  ["D-35 Rule definition", "T4.4", "Decided 10 Dec 2026"],
                  ["D-36 Pre-production", "T11.12", "Decided 10 Dec 2026"],
                  ["D-28 One region, recovery in India", "T11.6, T11.11", "Decided 8 Dec 2026"],
                  ["D-27 TOGAF, BIAN, DAMA-DMBOK used selectively", "T0.8, T2.14 to T2.16, T6.16", "Decided 7 Dec 2026"],
                  ["D-23 Managed-model option", "Any use of a managed model for non-customer roles", "Proposed: after the outsourcing and data-residency review"]],
                 [60 * mm, W - 60 * mm - 50 * mm, 50 * mm], bold_first_col=True)]

    # ---------------------------------------------------------------- 9
    st += [P("9. Risks for engineers", "h1"),
           table([["Risk", "What to do"],
                  ["Table fidelity stays imperfect in a new bank's contract data", "Golden set per bank in CI (T3.4); schema validation of contract data; approver sees flagged tables"],
                  ["Migrating the live rulebooks breaks citations in the audit log", "Keep rule ids; reconciliation test that every matched_rule_id resolves (T2.12)"],
                  ["The pooler changes session behaviour (timeouts, prepared statements)", "Test the mcp_assistant role's statement_timeout and prepared statements through the pooler (T1.10)"],
                  ["Agent work queue contends with the embedding queue", "Separate queues and worker pools; load test both (T5.5, T11.5)"],
                  ["Product filter reduces vector-search recall", "Measure recall with the filter and the partial HNSW index before release (T4.3)"],
                  ["Building our own runtime costs more than expected", "Keep it thin: registries, policy, runner, trace. Revisit at the actions stage (D-19)"],
                  ["Real-data exam shows weaker families than expected", "Time-box the v4 training round (T9.4); escalate unanswerable families instead of answering poorly"],
                  ["Bank's API or documents arrive late", "Start the contract, product master and API access in week 1; use a structured export file from the bank's generation system as the fallback"]],
                 [70 * mm, W - 70 * mm], bold_first_col=True)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title=f"Credit Card Help Desk: Engineering Implementation Guide v{VERSION}", author="Credit Card Help Desk programme")
    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT} | tasks: {len(all_tasks)} in {len(WORK_PACKAGES)} work packages")


if __name__ == "__main__":
    # The PDFs are now assembled by build_all.py; run that so the split structure is kept.
    import runpy
    runpy.run_path(__file__.replace(__file__.split("/")[-1], "build_all.py"), run_name="__main__")
