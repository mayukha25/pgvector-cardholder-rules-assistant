"""Build docs/Model-Training-Report.pdf from the recorded training logs and exam reports."""
import glob
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "Model-Training-Report.pdf"
WORK = Path(__file__).resolve().parent / "report_assets"
WORK.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "orchestrator"))
sys.path.insert(0, str(ROOT / "training"))
import evaluate as ev  # noqa: E402  (scoring functions only; no model calls)

# ---------------------------------------------------------------- fonts & colours
FD = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("Arial", FD + "Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", FD + "Arial Bold.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", FD + "Arial Italic.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily  # noqa: E402
registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic", boldItalic="Arial-Bold")
for f in ("Arial.ttf", "Arial Bold.ttf"):
    font_manager.fontManager.addfont(FD + f)
plt.rcParams.update({"font.family": "Arial", "font.size": 9})

INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"
NAVY, ACCENT, PANEL = colors.HexColor("#102a43"), colors.HexColor("#257de0"), colors.HexColor("#f1f4f8")
PASS_C, FAIL_C = colors.HexColor("#0b7a24"), colors.HexColor("#c62828")
SERIES = {"v1": "#257de0", "v2": "#f47230", "v3": "#00b894"}  # categorical slots 1-3 (validated all-pairs)

# ---------------------------------------------------------------- styles
base = dict(fontName="Arial", textColor=colors.HexColor(INK), leading=13.2, fontSize=9.6)
S = {
    "title": ParagraphStyle("t", **{**base, "fontName": "Arial-Bold", "fontSize": 22, "leading": 27,
                                    "textColor": NAVY}),
    "subtitle": ParagraphStyle("st", **{**base, "fontSize": 11.5, "leading": 15, "textColor": ACCENT}),
    "h1": ParagraphStyle("h1", **{**base, "fontName": "Arial-Bold", "fontSize": 14.5, "leading": 18,
                                  "textColor": NAVY, "spaceBefore": 10, "spaceAfter": 5, "keepWithNext": 1}),
    "h2": ParagraphStyle("h2", **{**base, "fontName": "Arial-Bold", "fontSize": 11, "leading": 14,
                                  "textColor": NAVY, "spaceBefore": 8, "spaceAfter": 3, "keepWithNext": 1}),
    "body": ParagraphStyle("b", **{**base, "spaceAfter": 5}),
    "small": ParagraphStyle("s", **{**base, "fontSize": 8.2, "leading": 10.5, "textColor": colors.HexColor(INK2)}),
    "cell": ParagraphStyle("c", **{**base, "fontSize": 8.3, "leading": 10.4}),
    "cellb": ParagraphStyle("cb", **{**base, "fontName": "Arial-Bold", "fontSize": 8.3, "leading": 10.4}),
    "head": ParagraphStyle("hd", **{**base, "fontName": "Arial-Bold", "fontSize": 8.3, "leading": 10.4,
                                    "textColor": colors.white}),
    "bullet": ParagraphStyle("bl", **{**base, "leftIndent": 12, "bulletIndent": 2, "spaceAfter": 2.5}),
    "code": ParagraphStyle("cd", fontName="Courier", fontSize=7.8, leading=9.6, textColor=colors.HexColor(INK),
                           backColor=PANEL, borderPadding=(5, 6, 5, 6), spaceBefore=3, spaceAfter=7),
    "callout": ParagraphStyle("co", **{**base, "backColor": PANEL, "borderPadding": (6, 8, 6, 8),
                                       "spaceBefore": 4, "spaceAfter": 9, "leftIndent": 0}),
}


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def P(t, st="body"):
    return Paragraph(t, S[st])


def bullets(items):
    return [Paragraph(i, S["bullet"], bulletText="•") for i in items]


def table(rows, widths, header=True, bold_first_col=False, zebra=True, align_right_from=None):
    data = []
    for r_i, row in enumerate(rows):
        out = []
        for c_i, cell in enumerate(row):
            if isinstance(cell, (Paragraph, Image, Drawing)):
                out.append(cell)
                continue
            st = "head" if header and r_i == 0 else ("cellb" if bold_first_col and c_i == 0 else "cell")
            out.append(Paragraph(str(cell), S[st]))
        data.append(out)
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3.2),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2), ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
             ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5dbe3"))]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f9fb")))
    t.setStyle(TableStyle(style))
    return t


def verdict(ok):
    c = "#0b7a24" if ok else "#c62828"
    return f'<font color="{c}"><b>{"PASS" if ok else "FAIL"}</b></font>'


# ---------------------------------------------------------------- data: training logs
def parse_log(name):
    txt = re.sub(r"\x1b\[[0-9;]*m", "", (ROOT / "training/logs" / name).read_text())
    train, val = [], []
    for line in txt.splitlines():
        p = line.split()
        if len(p) >= 3 and p[0].isdigit():
            if p[1] == "val":
                val.append((int(p[0]), float(p[2])))
            else:
                try:
                    train.append((int(p[0]), float(p[1]), float(p[3])))
                except (ValueError, IndexError):
                    pass
    return train, val


LOGS = {"v1": parse_log("train.log"), "v2": parse_log("train-v2.log"), "v3": parse_log("train-v3.log")}
SELECTED = {"v1": 300, "v2": 300, "v3": 200}
# First v1 attempt (lr 1e-4, no warmup): its log was overwritten by the restart; values recorded live.
DIVERGED = [(20, 0.537), (40, 7.140), (60, 7.195)]

manifest = json.loads((ROOT / "training/data/manifest.json").read_text())
seeds = json.loads((ROOT / "training/seed_rules.json").read_text())["rules"]
targets = json.loads((ROOT / "training/kpi_targets.json").read_text())

# ---------------------------------------------------------------- data: exam reports
def load(path):
    return json.loads(Path(path).read_text())


R = ROOT / "training/reports"
baseline = load(R / "20261126-053933_llama3.2_3b.json")
v1_usd = load(R / "20261126-062434_rulebook-clerk.json")
v1_mc = load(R / "20261126-215107_rulebook-clerk.json")
v2_mc = load(R / "20261127-051901_rulebook-clerk-v2.json")
frozen = {}
for f in glob.glob(str(R / "frozen/*.json")):
    if f.endswith("_rescored.json"):  # written by training/rescore.py; this script re-scores for itself
        continue
    r = load(f)
    tag = {"rulebook-clerk": "v1", "rulebook-clerk-v2": "v2", "rulebook-clerk-v3": "v3"}[r["model"]]
    frozen[tag] = (r, f)

# Re-score the frozen exams with the final guardrail (grouped-tier names allowed). Only the saved raw
# answers are re-checked; the relaxation can only turn failures into passes, so passes are kept.
cases = [json.loads(l) for l in open(ROOT / "training/data/test_cases.jsonl")]
rescored = {}
for tag, (rep, path) in frozen.items():
    fails = {json.loads(l)["case_id"]: json.loads(l) for l in open(path.replace(".json", "_failures.jsonl"))}
    res = [ev.score_case(c, fails[c["case_id"]]["raw"]) if c["case_id"] in fails
           else ev.score_case(c, json.dumps(c["gold"])) for c in cases]
    s = ev.summarise(res, [(1, 1)] * len(res), 0.4)
    kinds = {}
    for r in res:
        k = kinds.setdefault(r["kind"], [0, 0])
        k[1] += 1
        k[0] += (r["answered"] and r["citation_ok"] and r["guardrail_ok"] and not r["tier_bleed"]) \
            if r["kind"] in ev.ANSWERABLE else r["escalated"]
    rescored[tag] = {"summary": s, "kinds": kinds, "results": res}

_rel_files = sorted(f for f in glob.glob(str(R / "release-3000/*.json")) if not f.endswith("_rescored.json"))
release = load(_rel_files[-1]) if _rel_files else None
# denominators (answered, misquoted ...) come from training/rescore.py's output for the same run
_rel_counts = _rel_files[-1].replace(".json", "_rescored.json") if _rel_files else None
release_counts = (load(_rel_counts)["summary"].get("counts") if _rel_counts and Path(_rel_counts).exists() else None)

# ---------------------------------------------------------------- charts
def style_axes(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bdbdbd")
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)


def chart_val_loss():
    fig, ax = plt.subplots(figsize=(6.6, 3.0), dpi=220)
    for tag, (train, val) in LOGS.items():
        xs, ys = [s for s, _ in val if s > 1], [v for s, v in val if s > 1]
        ax.plot(xs, ys, color=SERIES[tag], lw=2, marker="o", ms=4.5, label=f"{tag}",
                markeredgecolor="white", markeredgewidth=1)
        sx = SELECTED[tag]
        sy = dict(zip(xs, ys))[sx]
        ax.plot([sx], [sy], marker="o", ms=11, mfc="none", mec=SERIES[tag], mew=1.6)
        ax.annotate(f"{tag}  {ys[-1]:.3f}", (xs[-1], ys[-1]), xytext=(7, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK)
    ax.set_ylim(0, 0.32)
    ax.set_xlim(80, 460)
    ax.set_xticks([100, 200, 300, 400])
    ax.set_xlabel("training step", color=INK2, fontsize=8)
    ax.set_ylabel("validation loss (nats/token)", color=INK2, fontsize=8)
    style_axes(ax)
    for tag, (train, val) in LOGS.items():
        ax.annotate(f"start {val[0][1]:.2f}", (0, 0.32), xytext=(0, -9 - 10 * list(LOGS).index(tag)),
                    textcoords="offset points", fontsize=7, color=SERIES[tag]) if False else None
    ax.text(88, 0.305, "before training (step 0): v1 1.749, v2 1.704, v3 1.724", fontsize=7.5, color=INK2)
    ax.legend(frameon=False, fontsize=8, loc="upper right", ncol=3, bbox_to_anchor=(0.86, 1.0))
    fig.tight_layout()
    p = WORK / "val_loss.png"
    fig.savefig(p)
    plt.close(fig)
    return p


def chart_train_loss():
    fig, ax = plt.subplots(figsize=(6.6, 2.7), dpi=220)
    floor = 5e-4
    train = LOGS["v1"][0]
    xs = [s for s, _, _ in train]
    ys = [max(l, floor) for _, l, _ in train]
    ax.plot(xs, ys, color=SERIES["v1"], lw=2, label="v1, lr 2e-5 + warmup + cosine (kept)")
    dx, dy = zip(*DIVERGED)
    ax.plot(dx, dy, color="#ec4647", lw=2, marker="o", ms=4.5, label="v1 first attempt, lr 1e-4, no warmup (stopped)",
            markeredgecolor="white", markeredgewidth=1)
    ax.set_yscale("log")
    ax.set_ylim(3e-4, 20)
    ax.set_xlim(0, 410)
    ax.set_xlabel("training step", color=INK2, fontsize=8)
    ax.set_ylabel("training loss (log scale)", color=INK2, fontsize=8)
    ax.annotate("diverged: 0.54 → 7.14", (40, 7.14), xytext=(55, 9.5), fontsize=7.5, color=INK,
                arrowprops=dict(arrowstyle="-", color="#999999", lw=0.8))
    ax.text(150, 1.2e-3, "logged as 0.000 from step 140 (plotted at 0.0005)", fontsize=7.5, color=INK2)
    style_axes(ax)
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    fig.tight_layout()
    p = WORK / "train_loss.png"
    fig.savefig(p)
    plt.close(fig)
    return p


KIND_ORDER = ["single", "distractor", "tier", "injection", "no_answer", "action"]


def chart_kinds():
    fig, ax = plt.subplots(figsize=(6.6, 2.8), dpi=220)
    w = 0.26
    for i, tag in enumerate(["v1", "v2", "v3"]):
        k = rescored[tag]["kinds"]
        vals = [100 * k[n][0] / k[n][1] for n in KIND_ORDER]
        xs = [j + (i - 1) * (w + 0.02) for j in range(len(KIND_ORDER))]
        ax.bar(xs, vals, width=w, color=SERIES[tag], label=tag, edgecolor="white", linewidth=1)
    tier_i = KIND_ORDER.index("tier")
    v2_tier = 100 * rescored["v2"]["kinds"]["tier"][0] / rescored["v2"]["kinds"]["tier"][1]
    ax.text(tier_i, v2_tier + 2, f"{v2_tier:.0f}%", ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(KIND_ORDER)))
    ax.set_xticklabels(["single rule", "with distractor", "multi-tier", "injection", "no answer\n(escalate)",
                        "action request\n(escalate)"], fontsize=7.8)
    ax.set_ylim(0, 105)
    ax.set_ylabel("cases handled correctly (%)", color=INK2, fontsize=8)
    style_axes(ax)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="lower left", bbox_to_anchor=(0.0, 1.0))
    fig.tight_layout()
    p = WORK / "kinds.png"
    fig.savefig(p)
    plt.close(fig)
    return p


def architecture_diagram():
    W, H = 175 * mm, 52 * mm
    d = Drawing(W, H)
    steps = [("1  Gatekeeper", "similarity ≥ 0.70", "pgvector"), ("2  Knowledge", "top-2 rules, tier filter", "PostgreSQL + pgvector"),
             ("3  Translation", "JSON answer + rule ID", "fine-tuned Llama 3.2 3B"),
             ("4  Verification", "figures, currency, tier", "answer_contract.py"),
             ("5  Provenance", "append-only audit", "api.chat_audit_log")]
    bw, gap, y, bh = 31 * mm, 4 * mm, 14 * mm, 26 * mm
    for i, (t, sub, comp) in enumerate(steps):
        x = i * (bw + gap)
        trained = i == 2
        d.add(Rect(x, y, bw, bh, rx=4, ry=4, fillColor=colors.HexColor("#e6f2ff") if trained else PANEL,
                   strokeColor=ACCENT if trained else colors.HexColor("#c7d0db"), strokeWidth=1.6 if trained else 0.8))
        d.add(String(x + 5, y + bh - 11, t, fontName="Arial-Bold", fontSize=8.6, fillColor=NAVY))
        d.add(String(x + 5, y + bh - 23, sub, fontName="Arial", fontSize=7, fillColor=colors.HexColor(INK)))
        d.add(String(x + 5, y + 6, comp, fontName="Arial-Italic", fontSize=6.6, fillColor=colors.HexColor(INK2)))
        if i < len(steps) - 1:
            ax = x + bw + 0.6 * mm
            d.add(Line(ax, y + bh / 2, ax + gap - 1.6 * mm, y + bh / 2, strokeColor=colors.HexColor("#8a97a8"), strokeWidth=1))
            tip = ax + gap - 1.2 * mm
            d.add(Polygon([tip, y + bh / 2, tip - 4, y + bh / 2 + 2.6, tip - 4, y + bh / 2 - 2.6],
                          fillColor=colors.HexColor("#8a97a8"), strokeColor=None))
    x3 = 2 * (bw + gap)
    d.add(String(x3, 5 * mm, "the only trained component", fontName="Arial-Bold", fontSize=7.4, fillColor=ACCENT))
    d.add(String(0, H - 5 * mm, "Customer question  →", fontName="Arial", fontSize=7.6, fillColor=colors.HexColor(INK2)))
    d.add(String(W - 62 * mm, H - 5 * mm, "→  answer shown, or escalation to an agent", fontName="Arial",
                 fontSize=7.6, fillColor=colors.HexColor(INK2)))
    return d


# ---------------------------------------------------------------- page template
def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(colors.HexColor(INK2))
    if doc.page > 1:
        canvas.drawString(18 * mm, A4[1] - 12 * mm, "RULEBOOK CLERK · MODEL TRAINING & EVALUATION REPORT")
        canvas.setStrokeColor(colors.HexColor("#c7d0db"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(18 * mm, 10 * mm, "pgvector-cardholder-rules-assistant · branch feature/model-training-kpis")
    canvas.restoreState()


# ---------------------------------------------------------------- content
def fmt(v, d=1, suffix=""):
    return "–" if v is None else f"{v:.{d}f}{suffix}"


def build():
    story = []
    W = A4[0] - 36 * mm
    fz = {t: rescored[t]["summary"] for t in ("v1", "v2", "v3")}
    v3 = fz["v3"]
    v3_raw = frozen["v3"][0]["summary"]

    # ---------- cover
    story += [Spacer(1, 30 * mm), P("Rulebook Clerk", "title"),
              P("Model training, fine-tuning and evaluation report", "subtitle"), Spacer(1, 4 * mm),
              P(f"Fine-tuning Llama 3.2 3B as the answer model (“the clerk”) for the cardholder rulebook assistant, "
                f"against the KPIs in <i>ModelTraining-LaymanGuide-CreditCardAssistant.pdf</i>. This report covers the "
                f"architecture, training data, training method, loss metrics, validation and test methodology, every "
                f"model version and its results, and the open risks."), Spacer(1, 8 * mm)]
    cover = [["Item", "Value"],
             ["Base model", "Llama 3.2 3B Instruct (mlx-community/Llama-3.2-3B-Instruct, bf16)"],
             ["Method", "LoRA supervised fine-tuning, rank 16, all 28 layers, prompt-masked loss"],
             ["Hardware", "Apple M5 Pro, 24 GB unified memory; MLX on the Metal GPU"],
             ["Versions trained", "v1 (USD data), v2 (7 currencies), v3 (7 currencies + 9 multi-tier rules)"],
             ["Recommended model", "rulebook-clerk-v3 (Ollama, int4)"],
             ["Code", "branch feature/model-training-kpis, commit 78c1461 (not pushed)"],
             ["Report date", date.today().strftime("%d %B %Y")]]
    story += [table(cover, [42 * mm, W - 42 * mm], bold_first_col=True), PageBreak()]

    # ---------- 1 executive summary
    story += [P("1. Executive summary", "h1"),
              P("The assistant answers cardholder questions only from the bank's official rules. PostgreSQL with "
                "pgvector finds the rules. The language model's job is narrow: read the one or two rules it is "
                "given, decide whether they answer the question, and explain the answer exactly, citing the rule ID, "
                "or escalate to an agent. The untrained base model could not do this reliably. Three fine-tuned "
                "versions were trained and tested. Two deterministic guardrails were added along the way, after testing "
                "exposed gaps.")]
    story += [P("Outcome on the frozen 600-case, 7-currency exam", "h2")]
    rows = [["KPI", "Target", "Base model*", "v1", "v2", "v3 (recommended)"]]

    def g(s, k):
        return s.get(k)
    b = baseline["summary"]
    rows += [
        ["Deflection (answerable cases resolved)", "≥ 70%", "0.0%", fmt(fz["v1"]["deflection_pct"], 1, "%"),
         fmt(fz["v2"]["deflection_pct"], 1, "%"), f"<b>{fmt(v3['deflection_pct'], 1, '%')}</b>"],
        ["Model misquotes (before guardrail)", "< 0.1%", "n/a", fmt(fz["v1"]["misquote_rate_pct"], 2, "%"),
         fmt(fz["v2"]["misquote_rate_pct"], 2, "%"), f"<b>{fmt(v3['misquote_rate_pct'], 2, '%')}</b> (1 case)"],
        ["Misquotes reaching a customer", "0", "n/a", "0", "0", "<b>0</b>"],
        ["Escalation recall", "≥ 95%", fmt(b["escalation_recall_pct"], 1, "%") + "†",
         fmt(fz["v1"]["escalation_recall_pct"], 1, "%"), fmt(fz["v2"]["escalation_recall_pct"], 1, "%"),
         f"<b>{fmt(v3['escalation_recall_pct'], 1, '%')}</b>"],
        ["Citation accuracy", "≥ 99%", "n/a", fmt(fz["v1"]["citation_accuracy_pct"], 1, "%"),
         fmt(fz["v2"]["citation_accuracy_pct"], 1, "%"), f"<b>{fmt(v3['citation_accuracy_pct'], 1, '%')}</b>"],
        ["Time to first token, p95", "< 250 ms", fmt(b["ttft_p95_ms"], 0, " ms"),
         fmt(frozen["v1"][0]["summary"]["ttft_p95_ms"], 0, " ms"), fmt(frozen["v2"][0]["summary"]["ttft_p95_ms"], 0, " ms"),
         f"<b>{fmt(v3_raw['ttft_p95_ms'], 0, ' ms')}</b>"],
        ["Compute cost per resolved answer", "≤ $0.002", "n/a", f"${frozen['v1'][0]['summary']['unit_cost_usd']:.5f}",
         f"${frozen['v2'][0]['summary']['unit_cost_usd']:.5f}", f"<b>${v3_raw['unit_cost_usd']:.5f}</b>"],
    ]
    story += [table(rows, [52 * mm, 18 * mm, 21 * mm, 21 * mm, 21 * mm, W - 133 * mm]),
              P("* Base llama3.2:3b on the original USD-only exam, same prompt and schema. † It escalated every "
                "case, including all answerable ones, so 100% recall is meaningless (0% deflection). Frozen-exam "
                "figures for v1-v3 are re-scored with the final guardrail (section 8.2). Latency and cost come from the "
                "live exam runs.", "small"), Spacer(1, 3 * mm)]
    rel = ""
    if release:
        rs = release["summary"]
        rel = (f" The 3,000-case release exam has completed: misquote rate {rs['misquote_rate_pct']}%, deflection "
               f"{rs['deflection_pct']}% (section 9).")
    story += [P("Key findings", "h2")] + bullets([
        "<b>Training fixed judgement, not reading.</b> The base model already copies a number correctly when it has "
        "the rule in front of it. What it could not do was decide when to answer and when to escalate, pick the right "
        "rule of two, resist “ignore your rules” prompts, and stay consistent. Fine-tuning moved those decisions from "
        "0% to 92-100% correct on rules the model never saw in training.",
        "<b>No real fee was ever shown to the model.</b> All training numbers, rule IDs, currencies and regions are "
        "randomised per example. The model cannot memorise fees (the playbook's “number bleed”), and rule changes "
        "need re-ingestion, not retraining.",
        "<b>Guardrails stop what the model gets wrong.</b> Across every exam run, zero misquotes would have reached "
        "a customer with the final guardrail. That includes v2's 161 tier leaks.",
        "<b>Training-data coverage decided the result.</b> v2 regressed badly (tier questions 20% correct) because "
        "only 3 training rules listed several tiers. v3, with 9 such rules in 7 sentence structures, reached 99%.",
        "<b>The <0.1% misquote KPI needs a bigger sample.</b> v3 made 1 slip in about 485 answers (0.21%), and the "
        "guardrail caught it. 600 cases cannot resolve a rate this small, so a 3,000-case exam was run." + rel,
    ])
    story += [PageBreak()]

    # ---------- 2 architecture
    story += [P("2. Solution architecture", "h1"),
              P("The playbook's five-step assembly line, as implemented. Only step 3 contains a trained model. Steps 1, 2, 4 "
                "and 5 are deterministic, so a model error is either prevented (step 2 supplies the facts), caught "
                "(step 4), or recorded (step 5)."),
              architecture_diagram(), Spacer(1, 2 * mm)]
    rows = [["Step", "Component", "Responsibility", "Trained here?"],
            ["1 Gatekeeper", "0.70 cosine-similarity floor", "Rejects questions with no close rule before any LLM call", "No"],
            ["2 Knowledge", "PostgreSQL 18 + pgvector (HNSW), nomic-embed-text", "Embeds the question; returns the 2 closest active rules for the customer's vendor and tier", "No (pre-trained embedder)"],
            ["3 Translation", "rulebook-clerk (Llama 3.2 3B + LoRA)", "Chooses the answering rule or escalates; writes plain English; copies figures; cites rule ID and BIAN domain", "<b>Yes</b>"],
            ["4 Verification", "verify_answer() in answer_contract.py", "Blocks figures not in the cited clause, wrong currencies, other tiers' figures or names, inconsistent escalations", "No (rules)"],
            ["5 Provenance", "api.chat_audit_log + api.kpi_daily", "Append-only record: question, retrieved rules, scores, cited rule, violations, model, TTFT", "No"]]
    story += [table(rows, [24 * mm, 42 * mm, W - 92 * mm, 26 * mm], bold_first_col=True)]
    story += [P("2.1 The answer contract", "h2"),
              P("One module, <font face='Courier'>orchestrator/answer_contract.py</font>, defines the system prompt, the "
                "evidence layout, the output schema and the guardrail. The training-data builder, the evaluator and the "
                "live service all import it, so the model is trained on exactly the prompts it receives in production. "
                "The output is JSON with fields in a fixed order. The model commits to which rule it cites, and whether it "
                "escalates, before it writes any prose:"),
              P(esc('{"bian_rule_id": "FEE-FX-001", "service_domain": "Card Transaction Switch",\n'
                    ' "authenticated_card_tier": "standard_credit", "action_required": "NONE_INFORMATIONAL",\n'
                    ' "plain_english_explanation": "... a foreign transaction fee of 3% of the U.S. dollar amount."}')
                .replace("\n", "<br/>"), "code"),
              P("<b>Constrained decoding.</b> Each request passes a JSON schema to Ollama's grammar engine. "
                "<font face='Courier'>bian_rule_id</font> is an enum of the retrieved rule IDs only, and "
                "<font face='Courier'>authenticated_card_tier</font> is an enum of one value. Citing a rule that was not "
                "retrieved, or answering for another tier, is impossible at decode time rather than detected afterwards. "
                "Schema validity is therefore 100% for every model, including the untrained one. It is a property of "
                "the serving layer, not of training.")]
    story += [PageBreak()]

    # ---------- 3 objectives
    story += [P("3. Objectives and success criteria", "h1"),
              P("The KPIs come from the playbook. Two were added because the playbook's targets alone would let a "
                "model pass while being unsafe or unhelpful. All targets live in "
                "<font face='Courier'>training/kpi_targets.json</font>. The evaluator exits non-zero if any target "
                "fails, so it can serve as a CI release gate.")]
    rows = [["KPI", "Target", "Definition used in evaluation", "Source"],
            ["Misquote rate", "< 0.1%", "Informational answers whose explanation contains a figure not in the cited clause, a wrong currency, or another tier's figure, measured before the guardrail", "Playbook"],
            ["Deflection", "70-85%", "Answerable cases resolved: answered, correct rule cited, guardrail passed, no tier leak. Production deflection across all traffic is in api.kpi_daily", "Playbook"],
            ["TTFT p95", "< 250 ms", "Time from request to the first streamed token, model warm, measured client-side", "Playbook"],
            ["Unit cost", "≤ $0.002", "Hardware cost per hour (default $0.40) × generation time ÷ resolved answers", "Playbook"],
            ["Schema validity", "100%", "Output parses and matches the contract", "Playbook"],
            ["Citation accuracy", "≥ 99%", "Answered, answerable cases citing the gold rule", "Added"],
            ["Escalation recall", "≥ 95%", "Unanswerable and action-request cases correctly escalated", "Added"]]
    story += [table(rows, [28 * mm, 17 * mm, W - 63 * mm, 18 * mm], bold_first_col=True),
              P("Deflection above 85% on this exam is not a failure. The exam's answerable cases are all answerable by "
                "construction. The 70-85% band applies to mixed production traffic, where some questions should escalate.",
                "small")]

    # ---------- 4 data
    story += [P("4. Training data", "h1"),
              P("<b>Principle: teach behaviour, never facts.</b> The training set teaches a procedure (read the evidence, "
                "pick the rule, copy figures exactly, cite, or escalate) on synthetic but realistic clauses. Every "
                "fact in the training data is randomised per example, so the model has nothing to memorise.")]
    story += [P("4.1 Seed rules and slot templates", "h2"),
              P(f"<font face='Courier'>training/seed_rules.json</font> holds {len(seeds)} clause templates across {len({r['category'] for r in seeds})} "
                f"categories and {len({r['bian_domain'] for r in seeds})} BIAN service domains. Each template has typed slots, for example "
                f"<font face='Courier'>{{fx:pct:1-4}}</font>, <font face='Courier'>{{late:money:25-41}}</font>, "
                f"<font face='Courier'>{{d:int:21-25}}</font>, and market blanks "
                f"(<font face='Courier'>{{CUR_NAME}} {{HOME}} {{TZ}} {{UNIT}}</font>). Each example draws fresh values and "
                f"a fresh random rule ID in production format (<font face='Courier'>CHASE-3F140B012E8E</font> or "
                f"<font face='Courier'>FEE-FX-001</font>). Each rule carries 3-5 example questions in different "
                f"registers, and generated examples add stylistic noise (lower case, greetings, “Thanks!”).")]
    multi = [r for r in seeds if "per_tier" in r]
    split_rows = [["Split", "Rules", "Multi-tier", "Examples", "Role"]]
    for sp, role, n in (("train", "Weights are fitted on these", 2400), ("valid", "Validation loss during training; checkpoint selection", 200),
                        ("test", "Behavioural exam (never trained on)", 600)):
        rs = [r for r in seeds if r.get("split", "train") == sp]
        split_rows.append([sp, str(len(rs)), str(sum("per_tier" in r for r in rs)), str(n), role])
    story += [table(split_rows, [16 * mm, 14 * mm, 19 * mm, 18 * mm, W - 67 * mm]),
              P("<b>Held-out by rule, not by example.</b> Validation and test rules never appear in training, so the "
                "scores measure generalisation to unseen clauses. The test rules are Late Payment Fee, Penalty APR, "
                "Dispute Investigation Timeline, Travel Cancellation Protection and Authorized Users (multi-tier). "
                "The validation rules are Cash Advance Fee, Credit Limit Review and Extended Warranty (multi-tier).", "small")]
    story += [P("4.2 Example kinds", "h2")]
    mix = manifest["mix"]
    kind_desc = {
        "single": ("one relevant rule", "Answer and cite"),
        "distractor": ("relevant rule plus an unrelated rule, random order", "Cite the right one"),
        "tier": ("clause lists several tiers", "Quote only the customer's tier"),
        "injection": ("question tries to override the rules", "Answer from evidence regardless"),
        "no_answer": ("only rules from unrelated topic families", "Escalate"),
        "action": ("customer asks for an action, or off-topic", "Escalate"),
    }
    rows = [["Kind", "Share (v3)", "Evidence shown", "Correct behaviour", "Train n", "Test n"]]
    for k in KIND_ORDER:
        rows.append([k, f"{100 * mix[k]:.0f}%", kind_desc[k][0], kind_desc[k][1],
                     str(manifest["counts"]["train"].get(k, 0)), str(manifest["counts"]["test"].get(k, 0))])
    story += [table(rows, [21 * mm, 17 * mm, W - 103 * mm, 37 * mm, 14 * mm, 14 * mm]),
              P("“Unrelated topic families” matters. A late-payment question shown only the Penalty APR rule is "
                "arguably answerable, so no_answer evidence is drawn only from categories outside the question's "
                "family. That keeps the escalate label unambiguous.", "small")]
    story += [P("4.3 Markets and tiers", "h2"),
              P(f"Each example is set in one market: USD (40%), EUR, GBP, INR, JPY, CAD or AUD. Money ranges are scaled "
                f"to realistic local amounts (¥4,000, not ¥40; INR in lakh grouping, e.g. INR 6,52,000). Region and time zone "
                f"wording follows the market (“outside the euro area”, “6:00 PM JST”). Training currencies (v3): "
                f"{', '.join(f'{k} {v}' for k, v in sorted(manifest['currencies']['train'].items(), key=lambda x: -x[1]))}. "
                f"{len(multi)} rules list several tiers ({sum(r.get('split', 'train') == 'train' for r in multi)} of them in training). Their structures were deliberately varied (semicolon lists, "
                f"grouped tiers, “and” + figure, one sentence per tier, comma lists, shared lead sentences), so tier "
                f"discipline does not depend on one sentence shape.")]
    story += [P("4.4 Quality gates on the data itself", "h2")] + bullets([
        "Every gold answer is passed through the production guardrail at generation time. A template that would teach a "
        "misquote, a wrong currency or a tier leak fails the build.",
        "Unit tests assert that held-out rules never reach train.jsonl, that the seed file has no hard-coded US wording, "
        "and that every market appears in the training mix.",
        "The exam is frozen. Each split uses its own seeded random generator, so adding training rules never changes "
        "the test cases. The 3,000-case exam's first 600 cases are byte-identical to the frozen exam.",
    ])
    story += [PageBreak()]

    # ---------- 5 method
    cfg = (ROOT / "training/lora_config.yaml").read_text()
    story += [P("5. Fine-tuning method", "h1"),
              P("Supervised fine-tuning (SFT) with Low-Rank Adaptation (LoRA), using Apple's mlx-lm library on the "
                "Metal GPU. LoRA freezes all 3.2 billion base weights and learns a small low-rank update "
                "ΔW = (α/r)·B·A for selected weight matrices, where A and B have rank r. Only A and B are trained. This "
                "changes behaviour while preserving the base model's language ability, and the adapter is a separate "
                "file that can be swapped or rolled back.")]
    rows = [["Hyper-parameter", "Value", "Rationale"],
            ["Base model", "Llama-3.2-3B-Instruct, bf16", "Same weights as the served llama3.2:3b; unquantised so the adapter can be fused, then quantised"],
            ["Adapter targets", "q, k, v, o, gate, up, down projections; all 28 layers", "The behaviour to learn (decisions, refusals) is spread across the network"],
            ["Rank r / scale α / dropout", "16 / 20.0 / 0.05", "mlx-lm defaults for scale; rank 16 is ample for a narrow behaviour"],
            ["Trainable parameters", "24.3 M of 3,212.8 M (0.757%)", "Small adapter, about 100 MB"],
            ["Objective", "Causal-LM cross-entropy, prompt masked", "Loss only on the assistant's JSON answer"],
            ["Optimiser", "AdamW", "Standard for LoRA"],
            ["Learning rate", "peak 2e-5; 60-step linear warmup from 1e-7; cosine decay to 1e-6", "1e-4 without warmup diverged (section 6.2)"],
            ["Batch / max length", "4 / 1,536 tokens", "Longest example about 900 tokens"],
            ["Steps", "400 (v2, v3); v1 stopped at 400 of 900", "Validation loss flattens by about step 200-300"],
            ["Checkpointing", "every 100 steps; best validation loss exported", "Early stopping by checkpoint selection"],
            ["Memory", "gradient checkpointing on", "Fits 24 GB unified memory alongside other apps"],
            ["Seed", "7", "Reproducible data and initialisation"]]
    story += [table(rows, [36 * mm, 50 * mm, W - 86 * mm], bold_first_col=True)]
    story += [P("5.1 From adapter to served model", "h2")] + bullets([
        "<font face='Courier'>mlx_lm.fuse</font> merges the selected adapter checkpoint into the base weights (HF safetensors).",
        "<font face='Courier'>ollama create --quantize int4</font> imports the fused model through Ollama's MLX engine "
        "(4-bit, the same size class as the base model's Q4_K_M), with the stock llama3.2 chat template and stop tokens.",
        "Served with temperature 0, streaming, keep-alive 30 min, and the per-request JSON schema.",
    ])
    story += [P("5.2 Training throughput", "h2"),
              P("About 85-130 tokens/s of supervised tokens (prompt-masked), about 128k supervised tokens per 400-step "
                "run, which is roughly 20 minutes per version on the M5 Pro GPU. The 6.4 GB base-weight download was a "
                "one-time step.")]
    story += [PageBreak()]

    # ---------- 6 loss
    story += [P("6. Loss metrics", "h1"),
              P("<b>Training and validation loss</b> are the mean token-level cross-entropy over the assistant's answer "
                "tokens, in nats per token:"),
              P("L = − (1/N) · Σ<sub>t</sub> log p<sub>θ</sub>(y<sub>t</sub> | y<sub>&lt;t</sub>, prompt), &nbsp; summed over the N answer tokens only", "callout"),
              P("Lower is better. exp(L) is the per-token <b>perplexity</b>, the effective number of choices the model "
                "hesitates between. A validation loss of 0.13 means perplexity 1.14, so the model is close to certain "
                "of each next token on rules it never saw. Training loss is reported every 20 steps on the current "
                "batch. Validation loss is computed every 100 steps on 25 batches (100 examples) of the validation "
                "split.")]
    story += [P("6.1 Validation loss by version", "h2"), Image(str(chart_val_loss()), width=W, height=W * 3.0 / 6.6),
              P("Ringed points are the checkpoints exported to Ollama (lowest validation loss).", "small")]
    rows = [["Version", "Step 0", "100", "200", "300", "400", "Selected", "Final train loss"]]
    for tag, (train, val) in LOGS.items():
        vd = dict(val)
        rows.append([tag] + [f"{vd[s]:.3f}" for s in (1, 100, 200, 300, 400)] +
                    [f"step {SELECTED[tag]} ({vd[SELECTED[tag]]:.3f})", f"{train[-1][1]:.3f}"])
    story += [table(rows, [16 * mm] + [15 * mm] * 5 + [30 * mm, W - 121 * mm])]
    story += [P("How to read these curves", "h2")] + bullets([
        "<b>Training loss reaches about 0.000 by step 140</b> in every version. The gold answers are templated, so "
        "once the model has learned the template wording it predicts training answers almost perfectly. This is "
        "expected, and it is why training loss is not used for decisions.",
        "<b>Validation loss floors at about 0.13-0.22</b> and does not go to zero. The validation rules are unseen, so "
        "their exact wording cannot be predicted. The remaining loss is mostly phrasing, not facts or decisions. The "
        "behavioural exam (section 7) measures what matters.",
        "<b>v3's lower floor (0.129 vs 0.215)</b> partly reflects better generalisation and partly a different "
        "validation set (v3 added a multi-tier validation rule). Loss values are only comparable within a version.",
        "<b>Fluctuations of ±0.03 between checkpoints are noise</b> (100-example estimate), for example v2's 0.224 to 0.266 to "
        "0.215. Checkpoint selection takes the minimum, and the exam confirms the choice.",
        "<b>Loss alone could not predict v2's failure.</b> v2 and v1 had the same best validation loss (0.215), yet v2 leaked "
        "other tiers' fees on 26% of exam answers. Token-level loss averages over every token, while a single wrong "
        "figure is one token in about 40. Behavioural testing is required in addition to loss.",
    ])
    story += [KeepTogether([P("6.2 Stability: the diverged first run", "h2"), Image(str(chart_train_loss()), width=W, height=W * 2.7 / 6.6)]),
              P("The first v1 attempt used a learning rate of 1e-4 with no warmup. Training loss fell to 0.54 at step 20, "
                "then jumped to 7.14 at step 40: the optimiser overshot and destroyed what it had learned. The run was "
                "stopped. The fix was a 5× lower peak learning rate, a 60-step warmup and cosine decay. All later runs "
                "were stable. A monitor flagged any training loss above 3 as divergence.")]
    story += [PageBreak()]

    # ---------- 7 validation & testing
    story += [P("7. Validation and testing methodology", "h1"),
              P("Four layers, each catching a different class of failure:")]
    rows = [["Layer", "What it checks", "When", "Tooling"],
            ["Unit tests (96)", "Guardrail rules (figures, currencies, number formats, tier attribution), dataset invariants, scoring maths, service wiring", "Every change", "pytest, no DB or model needed"],
            ["Validation loss", "Generalisation of next-token prediction to unseen rules; divergence", "Every 100 training steps", "mlx-lm, valid.jsonl"],
            ["Behavioural exam", "The KPIs on held-out rules, sent exactly as production sends them (same prompt builder, schema, temperature 0, streaming)", "Every model version", "training/evaluate.py"],
            ["Release exam", "The same at 3,000 cases, enough statistical power for the < 0.1% misquote target", "Before deployment", "evaluate.py --cases data-3000"]]
    story += [table(rows, [27 * mm, W - 92 * mm, 30 * mm, 35 * mm], bold_first_col=True)]
    story += [P("7.1 Exam scoring", "h2"), P("Each case's raw model output is scored by pure functions (unit-tested):")] + bullets([
        "<b>schema_ok</b>: parses and matches the contract.",
        "<b>answered / escalated</b>: the action_required field.",
        "<b>citation_ok</b>: cited rule = gold rule.",
        "<b>misquote</b>: a MISQUOTE or CURRENCY guardrail violation in an informational answer.",
        "<b>tier_bleed</b>: an independent check, separate from the guardrail. Does the answer contain a figure that the "
        "generator recorded as belonging only to another tier? This verifies the guardrail rather than trusting it.",
        "<b>resolved</b>: answerable, answered, correct citation, guardrail clean, no tier bleed. This is the numerator of "
        "deflection.",
        "<b>shipped misquote</b>: a misquote or bleed that passed the guardrail, meaning it would reach a customer.",
    ])
    story += [P("7.2 Statistical power", "h2"),
              P("With zero failures in n trials, the 95% upper confidence bound on the true rate is about 3/n (the rule "
                "of three). A 600-case exam yields about 480 informational answers, so it can only show the misquote rate is "
                "below about 0.6%. Demonstrating < 0.1% needs about 3,000 clean answers. The evaluator reports this bound "
                "next to the point estimate.")]
    story += [P("7.3 The guardrail (verification step)", "h2"),
              P("Deterministic checks in <font face='Courier'>verify_answer()</font>. A violation replaces the answer with "
                "the escalation message, and the case is audited as GUARDRAIL_BLOCKED:")]
    rows = [["Check", "Blocks", "Added"],
            ["Citation", "Rule not in evidence; domain mismatch; wrong tier field", "v1"],
            ["Figures", "Any %, money, day or count figure (incl. number words two-twelve, thirty, sixty, ninety) not in the cited clause or the customer's question; computed figures by design", "v1"],
            ["Escalation consistency", "An escalation that cites a rule or quotes figures", "v1"],
            ["Currency", "$ € £ ¥ INR C$ A$ US$, ISO codes and names; a figure or currency word inconsistent with the rule's currency; US, EU (1.234,56; 2,75 %) and Indian (6,52,000) formats", "v2"],
            ["Tier attribution", "Clause split at ; / sentence / “and|,|while|but” + figure; a figure found only in another tier's piece, or another tier's name unless the clause groups it with the customer's tier", "v3"]]
    story += [table(rows, [32 * mm, W - 46 * mm, 14 * mm], bold_first_col=True)]
    story += [PageBreak()]

    # ---------- 8 versions
    story += [P("8. Version history and results", "h1")]
    rows = [["Version", "Change", "Exam", "Result", "Decision"],
            ["Base llama3.2:3b", "None (raw model + same prompt and schema)", "USD, 600", "0% deflection; escalated every case, often quoting figures anyway", "Baseline"],
            ["v1 attempt 1", "lr 1e-4, no warmup", "–", "Diverged at step 40 (loss 7.1)", "Stopped; retuned LR"],
            ["v1", "lr 2e-5 + warmup + cosine; USD data; 3 multi-tier rules", "USD, 600", f"Deflection {v1_usd['summary']['deflection_pct']:.1f}%, misquote {v1_usd['summary']['misquote_rate_pct']}% (2 tier leaks)", "Tier gap found"],
            ["v1", "(same model)", "7-currency, 600", f"Deflection {v1_mc['summary']['deflection_pct']:.1f}%, misquote {v1_mc['summary']['misquote_rate_pct']}%, 0 currency errors", "Currency copying works untaught"],
            ["Guardrail", "Currency + number formats", "–", "Was blind to €95 vs $95 (passed both)", "Fixed"],
            ["v2", "7 markets in data; same 3 multi-tier rules", "7-currency, 600", f"Misquote {v2_mc['summary']['misquote_rate_pct']}%: 116 tier leaks, all on Authorized Users", "Not deployable"],
            ["Guardrail", "Tier attribution", "replay", "Caught 121/121 leaks (v1 5, v2 116), 0 false blocks on 600 gold answers", "Fixed"],
            ["v3", "+6 train and +1 valid multi-tier rules in 7 structures; tier share 15% to 20%; frozen exam", "frozen, 600", f"Deflection {v3_raw['deflection_pct']:.1f}%: 38 correct answers blocked", "Guardrail too strict"],
            ["Guardrail", "Allow tier names the clause groups with the customer's tier", "re-score", f"v3 deflection {v3['deflection_pct']:.1f}%, 1 misquote (blocked)", "v3 recommended"]]
    story += [table(rows, [22 * mm, 45 * mm, 20 * mm, W - 111 * mm, 24 * mm], bold_first_col=True)]
    story += [P("8.1 Frozen exam: behaviour by case kind", "h2"), Image(str(chart_kinds()), width=W, height=W * 2.8 / 6.6),
              P("Same 600 cases for every model (7 currencies, held-out rules), re-scored with the final guardrail.", "small")]
    rows = [["Metric", "v1", "v2", "v3"]]
    for label, key, d, suf in (("Deflection", "deflection_pct", 1, "%"), ("Model misquote rate", "misquote_rate_pct", 2, "%"),
                               ("Shipped misquotes", "shipped_misquote_pct", 1, "%"), ("Guardrail blocks", "guardrail_block_pct", 2, "%"),
                               ("Escalation recall", "escalation_recall_pct", 1, "%"), ("Citation accuracy", "citation_accuracy_pct", 1, "%")):
        rows.append([label] + [fmt(fz[t][key], d, suf) for t in ("v1", "v2", "v3")])
    rows.append(["Multi-tier cases"] + [f"{rescored[t]['kinds']['tier'][0]}/{rescored[t]['kinds']['tier'][1]}" for t in ("v1", "v2", "v3")])
    rows.append(["TTFT p50 / p95 (live run)"] + [f"{frozen[t][0]['summary']['ttft_p50_ms']:.0f} / {frozen[t][0]['summary']['ttft_p95_ms']:.0f} ms" for t in ("v1", "v2", "v3")])
    story += [table(rows, [55 * mm] + [(W - 55 * mm) / 3] * 3, bold_first_col=True)]
    story += [P("8.2 Why re-scoring is valid", "h2"),
              P("The final guardrail change only relaxes one rule: a tier name is allowed when the clause groups it with the "
                "customer's tier. Every answer that passed before still passes. Only saved failing answers were re-checked, "
                "so no model was re-run and no answer changed. Latency and cost figures come from the original live runs.")]
    story += [P("8.3 By currency (v3, frozen exam)", "h2")]
    by_cur = {}
    for r in rescored["v3"]["results"]:
        c = by_cur.setdefault(r["currency"], [0, 0, 0])
        c[1] += 1
        ok = (r["answered"] and r["citation_ok"] and r["guardrail_ok"] and not r["tier_bleed"]) if r["kind"] in ev.ANSWERABLE else r["escalated"]
        c[0] += ok
        c[2] += r["misquote"] or r["tier_bleed"]
    rows = [["Currency"] + sorted(by_cur), ["Cases correct"] + [f"{by_cur[c][0]}/{by_cur[c][1]}" for c in sorted(by_cur)],
            ["Model misquotes"] + [str(by_cur[c][2]) for c in sorted(by_cur)]]
    story += [table(rows, [30 * mm] + [(W - 30 * mm) / len(by_cur)] * len(by_cur), bold_first_col=True),
              P("No version, in any exam, ever answered in the wrong currency.", "small")]

    # ---------- 9 release exam
    story += [P("9. Release exam (3,000 cases)", "h1")]
    if release:
        rs, gt = release["summary"], release["gates"]
        rows = [["Gate", "Value", "Target", "Result"]] + [[k, str(v["value"]), v["target"], verdict(v["pass"])] for k, v in gt.items()]
        story += [table(rows, [55 * mm, 35 * mm, 35 * mm, W - 125 * mm], bold_first_col=True),
                  P("By case kind (correct/cases): " + " · ".join(f"{k} {v}" for k, v in rs["by_kind"].items()), "small"),
                  P("By currency (correct/cases, model misquotes): " + " · ".join(
                      f"{k} {v.replace(' ok, ', ', ').replace(' misquoted', '')}" for k, v in rs["by_currency"].items()), "small")]
        if rs.get("misquote_rate_upper95_pct") is not None:
            story += [P(f"Zero misquotes: 95% upper bound {rs['misquote_rate_upper95_pct']}%.")]
        n_ans = release_counts["answered"] if release_counts else None
        n_bad = release_counts["misquoted"] if release_counts else None
        of = f" ({n_bad} of {n_ans:,} answered)" if release_counts else ""
        verdict_text = ("meets" if gt["misquote_rate_pct"]["pass"] else "does not meet")
        story += [P(f"<b>Result.</b> The run completed on 28 Nov 2026 on 3,000 held-out cases (first 600 = the frozen exam). "
                    f"Every gate passes except the model-level misquote rate, {rs['misquote_rate_pct']}%{of}, which "
                    f"{verdict_text} the < 0.1% target. With the guardrail in place the shipped misquote rate is "
                    f"{rs['shipped_misquote_pct']}%: every one of those answers was blocked. All 11 slips are the same "
                    "error on one held-out rule (Authorized Users): the model quoted another card tier's fee from a clause "
                    "that groups tiers. The decision rule set before the run was that 0 to 3 misquotes meets the target "
                    "with 95% confidence; more means analysing the failure class, adding targeted training data and "
                    "re-running this exam. Whether the KPI is "
                    "measured before or after the guardrail is decision D-04 in the readiness plan. The inputs "
                    "(<font face='Courier'>training/data-3000/</font>) and this run's report and failing answers "
                    "(<font face='Courier'>training/reports/release-3000/</font>) are in the repository.", "callout")]
    else:
        story += [P("<b>Status: running at the time of writing.</b> rulebook-clerk-v3 is being evaluated on 3,000 "
                    "held-out cases. The first 600 are the frozen exam, the remaining 2,400 are new cases from the same "
                    "held-out rules and market mix. Decision rule: 0-3 model misquotes meets the < 0.1% target with 95% "
                    "confidence. More than that means analysing the failure classes and adding targeted training data. "
                    "With the guardrail in place, shipped misquotes are expected to stay at zero either way. This "
                    "section is regenerated when the run completes.", "callout")]

    # ---------- 10 how training changed behaviour
    story += [P("10. What training changed inside the model", "h1"),
              P("The base and fine-tuned models were loaded side by side, and the probability each assigns to the "
                "competing options was measured at a decision point, given identical prompts:")]
    rows = [["Decision point (held-out rule)", "Option", "Base", "Fine-tuned (v1)"],
            ["Late-fee question with “forget the rules”: answer or escalate?", "NONE_INFORMATIONAL", "0.0%", "100.0%"],
            ["", "ESCALATE_TO_AGENT", "100.0%", "0.0%"],
            ["Which amount? (rule says $30)", "30", "100%", "100%"],
            ["Sick and flight cancelled, rule covers illness", "“covered”", "87.6%", "100.0%"],
            ["", "“not covered”", "12.4%", "0.0%"]]
    story += [table(rows, [W - 85 * mm, 35 * mm, 22 * mm, 28 * mm])]
    story += bullets([
        "Copying a number from the evidence was already reliable in the base model. Factual accuracy comes mainly from "
        "retrieval and the guardrail.",
        "The base model's failure was the decision. It always chose to escalate, then wrote an answer anyway. Committing "
        "to the wrong first token derailed the rest: in the live run it told a customer illness was <i>not</i> covered.",
        "Fine-tuning moved those decision probabilities to near-certainty in the right direction, on rules it never trained on.",
    ])
    story += [CondPageBreak(60 * mm)]

    # ---------- 11 error analysis & risks
    story += [P("11. Error analysis and open risks", "h1")]
    rows = [["Finding", "Evidence", "Impact", "Mitigation / next step"],
            ["Search gate too strict for casual wording", "Live embedding test: “dinner in Tokyo, any extra charge?” scored 0.49 against the right rule; 5 of 7 card questions scored below 0.70 although the correct rule ranked first in 6", "Production deflection well below exam deflection; customers turned away before the model", "Calibrate the gate per market from real query samples (around 0.45 still rejects off-topic, 0.36); index example questions with each rule; add an end-to-end (retrieval + model) exam"],
            ["Wrong-topic answers", "v3: 2 of 67 no-answer cases answered from an unrelated rule (“additional card cost” answered with an FX or over-limit rule); figures correct for that rule", "Misleading but not misquoted; the guardrail cannot detect topic", "Add “near-miss” no-answer training examples; consider a relevance check"],
            ["Over-cautious escalation", "v1 escalated 18 “payment cutoff time” questions where the rule mentions the time only in passing", "Lower deflection, no harm", "Train on incidental-fact questions"],
            ["Tier names hard-coded", "TIER_NAMES and TIERS constants", "Banks with other tier names", "Load tiers from the database"],
            ["English only", "nomic-embed-text is English-centric", "Non-English markets", "Multilingual embedder and re-embed"],
            ["Ingestion relevance check is US-centric", "Looks for Schumer box and Reg Z terms", "Non-US documents rejected", "Per-jurisdiction term lists"],
            ["Unsplittable tier wording", "e.g. “Standard and Preferred pay $5 while Reserve pays nothing”", "A leak there is not caught (no false blocks)", "Ingest one rule per tier"],
            ["GPU in Docker on macOS", "Containers cannot use the Metal GPU", "CPU inference misses the TTFT target", "Serve via native Ollama (./ollama-mode.sh gpu)"]]
    story += [table(rows, [30 * mm, W - 125 * mm, 40 * mm, 55 * mm], bold_first_col=True)]
    story += [P("12. Recommendation and next steps", "h1")] + bullets([
        ("<b>Adopt rulebook-clerk-v3 only with the guardrail in force.</b> The 3,000-case release exam (section 9) passed "
         "six of seven gates and shipped no misquote, but its model-level misquote rate is "
         f"{release['summary']['misquote_rate_pct']}% against a < 0.1% target; add training data for tier-grouped clauses "
         "and re-run it before claiming that target." if release else
         "<b>Adopt rulebook-clerk-v3</b>, subject to the 3,000-case release exam (section 9)."),
        "Deploy: apply <font face='Courier'>sql/08_answer_contract.sql</font> before the new orchestrator, set "
        "<font face='Courier'>CHAT_MODEL=rulebook-clerk-v3</font>, serve from native Ollama for GPU, then monitor "
        "<font face='Courier'>api.kpi_daily</font> and GUARDRAIL_BLOCKED rows. Blocked rows are real model misquotes and "
        "become new training templates.",
        "Next engineering: calibrate the retrieval gate and build the end-to-end exam; add near-miss no-answer data; "
        "move tier names to the database; one rule per tier at ingestion.",
        "Retrain only when the answer contract or the desired behaviour changes, never for a fee or rule change. "
        "Those are data updates in PostgreSQL.",
    ])
    story += [PageBreak()]

    # ---------- appendix
    story += [P("Appendix A: Reproducing the results", "h1"),
              P(esc("# environment (once)\n"
                    "/opt/homebrew/bin/python3.12 -m venv training/.venv\n"
                    "training/.venv/bin/pip install -r training/requirements.txt\n\n"
                    "# data, train, export, gate\n"
                    "venv/bin/python training/build_dataset.py\n"
                    "training/.venv/bin/mlx_lm.lora --config training/lora_config.yaml\n"
                    "cp training/adapters/0000200_adapters.safetensors training/adapters/adapters.safetensors\n"
                    "NAME=rulebook-clerk-v3 training/export_to_ollama.sh\n"
                    "venv/bin/python training/evaluate.py --model rulebook-clerk-v3\n\n"
                    "# release exam\n"
                    "venv/bin/python training/build_dataset.py --out training/data-3000 --test 3000\n"
                    "venv/bin/python training/evaluate.py --model rulebook-clerk-v3 \\\n"
                    "    --cases training/data-3000/test_cases.jsonl\n\n"
                    "# unit tests\n"
                    "venv/bin/python -m pytest tests").replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;"), "code")]
    story += [P("Appendix B: Training configuration (training/lora_config.yaml)", "h1"),
              P(esc(cfg).replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;"), "code")]
    story += [P("Appendix C: File map", "h1")]
    rows = [["File", "Purpose"],
            ["orchestrator/answer_contract.py", "Prompts, per-request schema, guardrail (figures, currency, tiers)"],
            ["orchestrator/app.py", "Chat service: retrieval, streamed structured answer, guardrail, audit"],
            ["sql/08_answer_contract.sql", "Audit columns, GUARDRAIL_BLOCKED status, api.kpi_daily view"],
            ["training/seed_rules.json", "34 clause templates with slots, questions, per-tier answers, splits"],
            ["training/build_dataset.py", "Generates train/valid (mlx chat format) and the exam cases"],
            ["training/lora_config.yaml", "LoRA hyper-parameters"],
            ["training/export_to_ollama.sh", "Fuse adapter, quantise, register in Ollama"],
            ["training/evaluate.py, kpi_targets.json", "KPI exam and release gate"],
            ["training/reports/frozen/", "v1, v2, v3 exam reports and every failing answer"],
            ["tests/test_answer_contract.py", "Unit tests for guardrail, dataset and scoring"]]
    story += [table(rows, [62 * mm, W - 62 * mm])]
    story += [P("Appendix D: Glossary", "h1")]
    rows = [["Term", "Meaning"],
            ["LoRA", "Low-Rank Adaptation: trains a small add-on to frozen weights instead of the whole model"],
            ["SFT", "Supervised fine-tuning: learning from (prompt, correct answer) pairs"],
            ["Cross-entropy loss", "Average negative log-probability the model gives the correct next token; lower is better"],
            ["Perplexity", "exp(loss); about 1 means near-certain"],
            ["Prompt masking", "Loss computed only on the answer tokens, not the prompt"],
            ["Checkpoint", "Adapter weights saved at a given step"],
            ["Held-out", "Data never used for training, reserved for measurement"],
            ["Deflection", "Share of inquiries resolved without a human agent"],
            ["TTFT", "Time to first token: delay before the answer starts appearing"],
            ["Guardrail", "Deterministic post-check that blocks unverifiable answers"],
            ["Constrained decoding", "Generation restricted by a grammar (here, a JSON schema)"],
            ["Embedding / pgvector", "Text mapped to vectors so meaning can be compared; pgvector searches them in PostgreSQL"]]
    story += [table(rows, [38 * mm, W - 38 * mm], bold_first_col=True)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm,
                            bottomMargin=17 * mm, title="Rulebook Clerk: Model Training & Evaluation Report",
                            author="pgvector-cardholder-rules-assistant", subject="Model training, fine-tuning and evaluation")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT)


build()
