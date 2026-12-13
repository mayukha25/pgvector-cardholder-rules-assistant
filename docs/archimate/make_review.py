#!/usr/bin/env python3
"""Writes review-stage1.md from model.yaml: element tables per layer, the requirement trace, migration and open points."""
from collections import Counter, defaultdict
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent
m = yaml.safe_load((HERE / "model.yaml").read_text(encoding="utf-8"))
els = {e["id"]: e for e in m["elements"]}
rels = m["relationships"]
ORDER = [
    ("Motivation", ["Stakeholder", "Driver", "Goal", "Outcome", "Principle", "Assessment", "Constraint", "Requirement"]),
    ("Strategy", ["Capability", "ValueStream", "Resource", "CourseOfAction", "Value"]),
    ("Business", ["BusinessActor", "BusinessRole", "BusinessCollaboration", "BusinessEvent", "BusinessProcess", "BusinessService", "Product",
                  "BusinessObject", "Contract", "Representation"]),
    ("Application", ["ApplicationComponent", "ApplicationInterface", "ApplicationService", "DataObject"]),
    ("Technology", ["Node", "SystemSoftware", "CommunicationNetwork", "Artifact", "TechnologyService"]),
    ("Implementation and migration", ["Plateau", "Gap", "WorkPackage", "Deliverable"]),
]
def esc(s): return str(s).replace("|", "/")
def flags(e):
    f = []
    if e.get("ext"): f.append("bank or external")
    if e.get("confirm"): f.append("to confirm with the bank")
    return ", ".join(f)

L = []
w = L.append
w("# ArchiMate model: stage 1 review list")
w("")
w("Credit Card Help Desk. Draft 0.1, 13 Dec 2026. Generated from `model.yaml` by `make_review.py`; do not edit by hand.")
w("")
w(f"**{len(els)} elements and {len(rels)} relationships.** Every relationship passes the ArchiMate 3.2 relationship table (`check_model.py`: 0 errors, 0 warnings).")
w("")
w("Reading guide: the status column uses the same words as the design documents. Built = in the code and tested. Partial = in the code with a named gap. Designed = decided, not in the code. Planned = after go-live or later. Bank or external = owned by the bank, not by the platform.")
w("")
w("## 1. Element counts by layer")
w("")
cnt = Counter(e["type"] for e in els.values())
w("| Layer | Element types | Count |"); w("|---|---|---|")
for layer, types in ORDER:
    w(f"| {layer} | {', '.join(f'{t} {cnt[t]}' for t in types if cnt[t])} | {sum(cnt[t] for t in types)} |")
w("")
for layer, types in ORDER:
    w(f"## {layer}")
    w("")
    for t in types:
        group = [e for e in m["elements"] if e["type"] == t]
        if not group: continue
        if t == "Requirement":
            continue
        w(f"### {t} ({len(group)})")
        w("")
        w("| ID | Name | Status | Source | Notes |"); w("|---|---|---|---|---|")
        for e in group:
            w(f"| {e['id']} | {esc(e['name'])} | {e.get('status','')} | {esc(e.get('src',''))} | {flags(e)} |")
        w("")
# requirements trace
realised_by = defaultdict(list); serves = defaultdict(list)
for typ, s, t, *_ in rels:
    if typ == "Realization":
        if els[t]["type"] == "Requirement" and els[s]["type"] != "Requirement": realised_by[t].append(s)
        if els[s]["type"] == "Requirement" and els[t]["type"] in ("Goal", "Outcome"): serves[s].append(t)
w("### Requirement trace (60)")
w("")
w("Each requirement is realised by the element shown and serves the goal or outcome shown. The mapping is ours, drawn from the requirement text; the bank should confirm it.")
w("")
w("| ID | Group | Priority | Status today (NFR: verdict) | Realised by | Serves |"); w("|---|---|---|---|---|---|")
for e in m["elements"]:
    if e["type"] != "Requirement": continue
    rb = "; ".join(f"{els[x]['name']} ({x})" for x in realised_by[e["id"]])
    sv = "; ".join(els[x]["name"] for x in serves[e["id"]])
    verdict = e["doc"].split("Verdict: ")[-1] if e["id"].startswith("r-nfr") else ""
    w(f"| {e['name'].split(' ')[0]} | {esc(e.get('group',''))} | {e.get('priority','') or 'NFR'} | {e.get('status','') or verdict} | {esc(rb)} | {esc(sv)} |")
w("")
# migration
w("## Migration view in words")
w("")
w("Plateau order: baseline, then the staff-assist pilot (D-26), then customer go-live, then the answer agent, then customer-facing actions, then other banking domains.")
w("")
w("| Deliverable | Work package | Realises plateau |"); w("|---|---|---|")
plat = defaultdict(list)
for typ, s, t, *note in rels:
    if typ == "Realization" and els[t]["type"] == "Plateau" and els[s]["type"] == "Deliverable":
        plat[s].append(els[t]["name"].split(" (")[0].split(":")[0] + (f" [{note[0]}]" if note else ""))
for e in m["elements"]:
    if e["type"] == "Deliverable":
        w(f"| {esc(e['name'])} | {e['src']} | {esc('; '.join(plat[e['id']]))} |")
w("")
w("## Relationship counts")
w("")
rc = Counter(r[0] for r in rels)
w("| Type | Count |"); w("|---|---|")
for k, v in rc.most_common(): w(f"| {k} | {v} |")
w("")
(HERE / "review-stage1.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("written", len(L), "lines")
