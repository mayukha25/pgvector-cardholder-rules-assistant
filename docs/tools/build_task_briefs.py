"""Builds the developer task briefs: one PDF per work package, one index PDF and one markdown file per task.

    python docs/tools/build_task_briefs.py            # builds everything that has briefs
    python docs/tools/build_task_briefs.py --check    # runs the checks only

Output (docs/briefs/):
    00_Index.pdf                        all tasks, their status and which file holds their brief
    WP01_Secure-foundation.pdf ...      one PDF per work package that has briefs
    tasks/T1.3.md ...                   one markdown file per task, for the coding agent to read
    README.md                           how to use the folder

Source: eng_tasks.py (the plan's tasks) and eng_briefs.py (the briefs). Independent of the other document builders, so it runs
anywhere reportlab is installed (macOS fonts if present, otherwise Liberation Sans).
"""
import re
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from eng_briefs import BRIEFS, CHECKPOINTS
from eng_tasks import PILOT, STATUS, WORK_PACKAGES

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "briefs"
VERSION = "1.0"
BATCH_OF_WP = {0: 1, 1: 1, 2: 2, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 4, 9: 4, 10: 4, 11: 5, 12: 5, 13: 5, 14: 5}

PROMPT_RULES = [
    "Work on the branch named in the brief. Commit locally. Do not push.",
    "Change only the files the brief lists. Do not change SQL statements, answer behaviour or any other task's files.",
    "No secrets, passwords or real personal data in code, tests, logs or comments.",
    "Run the unit tests named in the brief and show the output. Report the files changed, the test results, and anything you could not do.",
]


# ---------------------------------------------------------------------------------------------------- fonts and styles
def _register_fonts():
    mac = Path("/System/Library/Fonts/Supplemental")
    lib = Path("/usr/share/fonts/truetype/liberation")
    sets = [(mac, ["Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf"]),
            (lib, ["LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf",
                   "LiberationSans-BoldItalic.ttf"])]
    for folder, names in sets:
        if all((folder / n).exists() for n in names):
            for key, n in zip(["Body", "Body-Bold", "Body-Italic", "Body-BoldItalic"], names):
                pdfmetrics.registerFont(TTFont(key, str(folder / n)))
            registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body-Italic", boldItalic="Body-BoldItalic")
            return
    raise SystemExit("No usable font found: install Liberation Sans or run on macOS")


_register_fonts()
INK, INK2 = colors.HexColor("#191919"), colors.HexColor("#5f6b7a")
NAVY, ACCENT, PANEL = colors.HexColor("#102a43"), colors.HexColor("#257de0"), colors.HexColor("#f1f4f8")
AMBER, GREEN, GREY, RED = colors.HexColor("#b7791f"), colors.HexColor("#2f855a"), colors.HexColor("#5f6b7a"), colors.HexColor("#c53030")
base = dict(fontName="Body", fontSize=9.2, leading=12.4, textColor=INK, alignment=TA_LEFT, spaceAfter=3)
S = {
    "title": ParagraphStyle("t", **{**base, "fontName": "Body-Bold", "fontSize": 21, "leading": 26, "textColor": NAVY, "spaceAfter": 4}),
    "subtitle": ParagraphStyle("st", **{**base, "fontSize": 11.5, "leading": 15, "textColor": ACCENT, "spaceAfter": 8}),
    "h1": ParagraphStyle("h1", **{**base, "fontName": "Body-Bold", "fontSize": 14, "leading": 18, "textColor": NAVY,
                                  "spaceBefore": 8, "spaceAfter": 4}),
    "h2": ParagraphStyle("h2", **{**base, "fontName": "Body-Bold", "fontSize": 10.2, "leading": 13, "textColor": NAVY,
                                  "spaceBefore": 7, "spaceAfter": 2.5}),
    "body": ParagraphStyle("b", **base),
    "small": ParagraphStyle("s", **{**base, "fontSize": 8.1, "leading": 10.6, "textColor": INK2}),
    "cell": ParagraphStyle("c", **{**base, "fontSize": 8.1, "leading": 10.2, "spaceAfter": 0}),
    "head": ParagraphStyle("hd", **{**base, "fontName": "Body-Bold", "fontSize": 8.1, "leading": 10.2, "textColor": colors.white, "spaceAfter": 0}),
    "bullet": ParagraphStyle("bl", **{**base, "leftIndent": 12, "bulletIndent": 2, "spaceAfter": 2.2}),
    "path": ParagraphStyle("pa", **{**base, "fontName": "Courier-Bold", "fontSize": 8.4, "leading": 11, "spaceBefore": 5, "spaceAfter": 1.5,
                                    "textColor": NAVY}),
    "prompt": ParagraphStyle("pr", **{**base, "fontSize": 8.5, "leading": 11.4, "backColor": colors.HexColor("#eaf2fc"),
                                      "borderPadding": (5, 7, 5, 7), "leftIndent": 7, "rightIndent": 7, "spaceBefore": 6, "spaceAfter": 9}),
    "label": ParagraphStyle("lb", **{**base, "fontName": "Body-Bold", "fontSize": 7.6, "leading": 9.5, "textColor": ACCENT, "spaceAfter": 0}),
    "warn": ParagraphStyle("w", **{**base, "fontSize": 8.6, "leading": 11.4, "backColor": colors.HexColor("#fdf3e1"),
                                   "borderPadding": (4, 7, 4, 7), "leftIndent": 7, "rightIndent": 7, "spaceBefore": 4, "spaceAfter": 8}),
    "built": ParagraphStyle("bi", **{**base, "fontSize": 8.6, "leading": 11.4, "backColor": colors.HexColor("#e6f4ec"),
                                     "borderPadding": (4, 7, 4, 7), "leftIndent": 7, "rightIndent": 7, "spaceBefore": 4, "spaceAfter": 8}),
}


def mk(text):
    """Escape for the PDF and turn `code` into a monospaced run."""
    return re.sub(r"`([^`]+)`", r'<font name="Courier" size="8.2">\1</font>', escape(text))


def P(text, style="body"):
    return Paragraph(mk(text), S[style])


def bullets(items):
    return [Paragraph(mk(i), S["bullet"], bulletText="•") for i in items]


def numbered(items):
    return [Paragraph(mk(i), S["bullet"], bulletText=f"{n}.") for n, i in enumerate(items, 1)]


def table(rows, widths, header=NAVY):
    data = [[c if not isinstance(c, str) else Paragraph(mk(c), S["head" if r == 0 else "cell"]) for c in row]
            for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5dbe3")), ("BACKGROUND", (0, 0), (-1, 0), header)]
    st += [("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f9fb")) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    return t


W = A4[0] - 36 * mm


# ---------------------------------------------------------------------------------------------------- data helpers
def all_tasks():
    out = {}
    for wp in WORK_PACKAGES:
        for t in wp["tasks"]:
            out[t[0]] = dict(id=t[0], title=t[1], detail=t[2], where=t[3], depends=t[4], done=t[5], closes=t[6], wp=wp)
    return out


def slug(text, n=60):
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")
    return s[:n].strip("-")


def branch_of(task):
    return "feature/" + task["id"].lower().replace(".", "-") + "-" + slug(task["title"], 34).lower()


def wp_file(wp):
    return f"WP{wp['id']:02d}_{slug(wp['name'], 40)}.pdf"


def status_of(tid):
    return STATUS.get(tid, ("Not started", ""))


def covered_wps():
    ids = {t.split(".")[0][1:] for t in BRIEFS}
    return sorted(int(i) for i in ids)


# ---------------------------------------------------------------------------------------------------- checks
CODE_LINE = re.compile(r"^\s*(def |class |import |from \S+ import |if .*:$|for .*:$|return )", re.M)
TASK_REF = re.compile(r"\bT\d{1,2}\.\d{1,2}\b")


def check():
    tasks = all_tasks()
    problems = []
    for tid in BRIEFS:
        if tid not in tasks:
            problems.append(f"{tid}: brief for a task that is not in eng_tasks.py")
    for wid in covered_wps():
        wp = next(w for w in WORK_PACKAGES if w["id"] == wid)
        for t in wp["tasks"]:
            if t[0] not in BRIEFS:
                problems.append(f"{t[0]}: work package {wid} is covered but this task has no brief")
        if wid not in CHECKPOINTS:
            problems.append(f"WP{wid}: no integration checkpoint")
    for tid, b in BRIEFS.items():
        need = ["conf", "goal", "notes", "files", "unit", "integ"]
        for k in need:
            if not b.get(k):
                problems.append(f"{tid}: missing {k}")
        if b.get("conf") not in ("Firm", "Provisional"):
            problems.append(f"{tid}: conf must be Firm or Provisional")
        if b.get("conf") == "Provisional" and not b.get("why"):
            problems.append(f"{tid}: Provisional needs a why")
        integ = b.get("integ")
        if integ and (integ[0] not in ("yes", "no") or not integ[1]):
            problems.append(f"{tid}: integ must be ('no', reason) or ('yes', [steps])")
        if integ and integ[0] == "yes" and not isinstance(integ[1], list):
            problems.append(f"{tid}: integ steps must be a list")
        for f in b.get("files", []):
            if len(f) != 3 or not f[0] or not f[1]:
                problems.append(f"{tid}: a file entry needs path, change and prompt")
                continue
            if f[2] is None and not b.get("built"):
                problems.append(f"{tid}: {f[0]} has no prompt and the task is not marked built")
            if f[2] is not None and len(f[2].split()) < 12:
                problems.append(f"{tid}: prompt for {f[0]} is too short to act on")
        text = " ".join([b.get("goal", ""), b.get("why", ""), b.get("built", "")] + list(b.get("notes", [])) + list(b.get("unit", []))
                        + [x for f in b.get("files", []) for x in f if x] + (list(integ[1]) if integ and isinstance(integ[1], list) else []))
        if "```" in text or CODE_LINE.search(text):
            problems.append(f"{tid}: contains something that looks like code; briefs are words only")
        for ref in set(TASK_REF.findall(text)):
            if ref not in tasks:
                problems.append(f"{tid}: mentions {ref}, which does not exist")
    for wid, c in CHECKPOINTS.items():
        for ref in set(TASK_REF.findall(" ".join(c["steps"] + [c["when"]]))):
            if ref not in tasks:
                problems.append(f"WP{wid} checkpoint: mentions {ref}, which does not exist")
    return problems


# ---------------------------------------------------------------------------------------------------- markdown
def md_task(task, b):
    st, st_note = status_of(task["id"])
    lines = [f"# {task['id']} {task['title']}", "",
             f"- Work package: WP{task['wp']['id']} {task['wp']['name']}",
             f"- Pilot: {'yes' if task['id'] in PILOT else 'no (after the pilot)'} · Status in the plan: {st}" + (f" ({st_note})" if st_note else ""),
             f"- Depends on: {task['depends'] or 'nothing'} · Closes: {task['closes']}",
             f"- Brief: **{b['conf']}**" + (f" — {b['why']}" if b.get("why") else ""),
             f"- Branch: `{branch_of(task)}`", ""]
    if b.get("built"):
        lines += [f"> **As built.** {b['built']}", ""]
    lines += ["## The task, from the plan", "", task["detail"], "", f"Where: {task['where']}", "",
              "## Goal", "", b["goal"], "", "## Developer notes", ""]
    lines += [f"- {n}" for n in b["notes"]] + ["", "## Files, what to change, and the prompt for each", ""]
    for i, (path, change, prompt) in enumerate(b["files"], 1):
        lines += [f"### {i}. `{path}`", "", f"**Change.** {change}", ""]
        if prompt:
            lines += ["**Prompt for the coding agent:**", "", f"> {prompt}", ""]
        else:
            lines += ["_Already built. Review only._", ""]
    lines += ["## Unit tests", ""] + [f"- {u}" for u in b["unit"]] + ["", "## Integration test", ""]
    if b["integ"][0] == "no":
        lines += [f"Not required. {b['integ'][1]}", ""]
    else:
        lines += ["Required. Run through the work package checkpoint, not after every task:", ""]
        lines += [f"{n}. {s}" for n, s in enumerate(b["integ"][1], 1)] + [""]
    lines += ["## Done when", "", task["done"], "", "## Rules to give the coding agent with every prompt", ""]
    lines += [f"- {r}" for r in PROMPT_RULES] + [""]
    return "\n".join(lines)


def md_readme(done_wps):
    rows = "\n".join(f"| WP{w['id']:02d} | {w['name']} | {len(w['tasks'])} | {'written' if w['id'] in done_wps else 'planned, batch ' + str(BATCH_OF_WP[w['id']])} |"
                     for w in WORK_PACKAGES)
    return f"""# Developer task briefs

One brief per task: what it is, the goal with developer notes, the files to change with a prompt for each, the unit tests,
the integration test (only where one is required) and when it is done. Words only: the coding agent writes the code from the prompts.

- `tasks/T1.3.md` is the file to give the coding agent: "do T1.3 from docs/briefs/tasks/T1.3.md".
- `WPnn_*.pdf` are the same briefs for people, one PDF per work package. `00_Index.pdf` lists every task.
- Generated by `docs/tools/build_task_briefs.py` from `eng_tasks.py` and `eng_briefs.py`. Edit those, not these files.
- **Firm** means the files and lines were checked against the code on main. **Provisional** means a decision or code that does not
  exist yet is involved: re-check against the real code when the task's wave starts.
- Integration tests run once per work package through a checkpoint script, not after every task.

| Package | Name | Tasks | Briefs |
|---|---|---|---|
{rows}
"""


# ---------------------------------------------------------------------------------------------------- pdf
def header_footer(label):
    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Body", 7.4)
        canvas.setFillColor(INK2)
        if doc.page > 1:
            canvas.drawString(18 * mm, A4[1] - 12 * mm, f"CREDIT CARD HELP DESK · DEVELOPER TASK BRIEFS · {label} · v{VERSION}")
            canvas.setStrokeColor(colors.HexColor("#c7d0db"))
            canvas.setLineWidth(0.5)
            canvas.line(18 * mm, A4[1] - 13.8 * mm, A4[0] - 18 * mm, A4[1] - 13.8 * mm)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.drawString(18 * mm, 10 * mm, f"Issued for review · confidential · {date.today():%d %B %Y}")
        canvas.restoreState()
    return on_page


def task_flow(task, b):
    st, st_note = status_of(task["id"])
    colour = {"Done": GREEN, "Partly built": AMBER, "In progress": AMBER}.get(st, GREY)
    fl = [CondPageBreak(70 * mm), P(f"{task['id']}  {task['title']}", "h1")]
    meta = [["Package", f"WP{task['wp']['id']} {task['wp']['name']}", "Pilot", "yes" if task["id"] in PILOT else "after the pilot"],
            ["Depends on", task["depends"] or "nothing", "Closes", task["closes"]],
            ["Status", st + (f": {st_note}" if st_note else ""), "Brief", b["conf"]],
            ["Branch", f"`{branch_of(task)}`", "", ""]]
    t = Table([[Paragraph(mk(c), S["cell"]) for c in r] for r in meta], colWidths=[22 * mm, 82 * mm, 16 * mm, W - 120 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), PANEL),
                           ("TEXTCOLOR", (0, 0), (0, -1), INK2), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                           ("SPAN", (1, 3), (3, 3)), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.white)]))
    fl += [t, Spacer(1, 3)]
    if b.get("built"):
        fl.append(Paragraph("<b>As built.</b> " + mk(b["built"]), S["built"]))
    if b["conf"] == "Provisional":
        fl.append(Paragraph("<b>Provisional.</b> " + mk(b["why"]) + " Re-check against the real code when this task's wave starts.", S["warn"]))
    elif b.get("why"):
        fl.append(Paragraph("<b>Note.</b> " + mk(b["why"]), S["warn"]))
    fl += [P("The task, from the plan", "h2"), P(task["detail"]), P("Goal", "h2"), P(b["goal"]), P("Developer notes", "h2")]
    fl += bullets(b["notes"])
    fl.append(P("Files, what to change, and the prompt for each", "h2"))
    for i, (path, change, prompt) in enumerate(b["files"], 1):
        block = [Paragraph(f"{i}. {escape(path)}", S["path"]), P(change)]
        if prompt:
            block += [Paragraph("PROMPT FOR THE CODING AGENT", S["label"]), Paragraph(mk(prompt), S["prompt"])]
        else:
            block.append(P("Already built. Review only.", "small"))
        fl.append(KeepTogether(block[:3]) if prompt else KeepTogether(block))
        fl += block[3:]
    fl.append(P("Unit tests", "h2"))
    fl += bullets(b["unit"])
    fl.append(P("Integration test", "h2"))
    if b["integ"][0] == "no":
        fl.append(P("Not required. " + b["integ"][1]))
    else:
        fl.append(P("Required. Run through the work package checkpoint, not after every task:", "small"))
        fl += numbered(b["integ"][1])
    fl += [P("Done when", "h2"), P(task["done"])]
    return fl


def build_wp_pdf(wp, tasks):
    wid = wp["id"]
    briefs = [(tasks[t[0]], BRIEFS[t[0]]) for t in wp["tasks"]]
    st = [P(f"WP{wid}: {wp['name']}", "title"), P(f"{wp['phase']} · {wp['weeks']} · batch {BATCH_OF_WP[wid]} of 5", "subtitle"),
          P(wp["goal"]), Spacer(1, 3)]
    rows = [["Task", "Title", "Pilot", "Status", "Brief", "Integration test"]]
    for task, b in briefs:
        rows.append([task["id"], task["title"], "yes" if task["id"] in PILOT else "later", status_of(task["id"])[0], b["conf"],
                     "required" if b["integ"][0] == "yes" else "not required"])
    st.append(table(rows, [14 * mm, W - 14 * mm - 60 * mm, 12 * mm, 20 * mm, 17 * mm, 21 * mm]))
    st += [P("How to use a brief", "h2"),
           P("Give the coding agent one task at a time: its prompt for each file, plus these rules. The agent writes the code; "
             "Claude reviews the diff before you merge. The same brief is in docs/briefs/tasks/<task>.md for the agent to read."),
           P("Rules to give the agent with every prompt", "small")]
    st += bullets(PROMPT_RULES)
    st.append(P("Firm means files and lines were checked against the code on main. Provisional means a decision or code that does not "
                "exist yet is involved: re-check against the real code when the task's wave starts. Integration tests run once per work "
                "package through the checkpoint at the end of this document, not after every task.", "small"))
    for task, b in briefs:
        st += task_flow(task, b)
    c = CHECKPOINTS[wid]
    st += [CondPageBreak(60 * mm), P(f"WP{wid} integration checkpoint", "h1"),
           P(f"Script: `{c['script']}`. {c['when']} Each step below is the integration test of the task named in brackets; the script "
             "runs them in one pass against a throwaway stack, prints PASS or FAIL per step, and leaves nothing behind.")]
    st += numbered(c["steps"])
    path = OUT / wp_file(wp)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title=f"Developer task briefs: WP{wid} {wp['name']}", author="Claude")
    doc.build(st, onFirstPage=header_footer(f"WP{wid}"), onLaterPages=header_footer(f"WP{wid}"))
    return path, len(briefs)


def build_index(tasks, done_wps):
    st = [P("Developer task briefs", "title"), P(f"Index of all {len(tasks)} tasks · v{VERSION}", "subtitle"),
          P("Each brief says what the task is, the goal with developer notes, which files change and what to do in each (with a prompt "
            "for the coding agent), the unit tests, whether an integration test is required, and when the task is done. The briefs are "
            "written in five batches; a task whose work package is not yet written shows its batch number."),
          Spacer(1, 3)]
    wp_rows = [["Package", "Name", "Tasks", "Batch", "File"]]
    for w in WORK_PACKAGES:
        wp_rows.append([f"WP{w['id']}", w["name"], str(len(w["tasks"])), str(BATCH_OF_WP[w["id"]]),
                        wp_file(w) if w["id"] in done_wps else "to be written"])
    st.append(table(wp_rows, [16 * mm, W - 16 * mm - 8 * mm - 12 * mm - 62 * mm, 10 * mm, 12 * mm, 62 * mm]))
    for w in WORK_PACKAGES:
        st.append(P(f"WP{w['id']}: {w['name']}", "h2"))
        rows = [["Task", "Title", "Pilot", "Status", "Brief"]]
        for t in w["tasks"]:
            b = BRIEFS.get(t[0])
            rows.append([t[0], t[1], "yes" if t[0] in PILOT else "later", status_of(t[0])[0],
                         b["conf"] if b else f"batch {BATCH_OF_WP[w['id']]}"])
        st.append(table(rows, [14 * mm, W - 14 * mm - 12 * mm - 22 * mm - 22 * mm, 12 * mm, 22 * mm, 22 * mm]))
    path = OUT / "00_Index.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=17 * mm,
                            title="Developer task briefs: index", author="Claude")
    doc.build(st, onFirstPage=header_footer("Index"), onLaterPages=header_footer("Index"))
    return path


def main():
    problems = check()
    if problems:
        print("\n".join(problems))
        raise SystemExit(f"{len(problems)} problem(s): nothing was built")
    print(f"checks passed: {len(BRIEFS)} briefs, {len(covered_wps())} work packages")
    if "--check" in sys.argv:
        return
    tasks = all_tasks()
    (OUT / "tasks").mkdir(parents=True, exist_ok=True)
    done = set(covered_wps())
    for tid, b in BRIEFS.items():
        (OUT / "tasks" / f"{tid}.md").write_text(md_task(tasks[tid], b), encoding="utf-8")
    (OUT / "README.md").write_text(md_readme(done), encoding="utf-8")
    for wp in WORK_PACKAGES:
        if wp["id"] in done:
            path, n = build_wp_pdf(wp, tasks)
            print(f"wrote {path.relative_to(ROOT)} ({n} tasks)")
    print(f"wrote {build_index(tasks, done).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
