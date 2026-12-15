#!/usr/bin/env python3
"""Draws the ArchiMate views of docs/archimate/model.yaml with Graphviz.

Reads model.yaml and views.yaml and writes, per view, views/<id>.svg and views/<id>.png (and views/<id>.json with the
node positions, which export_exchange.py reuses so that the same layout appears in Archi).  Also writes views/legend.png
and views/index.md.

Notation: layer colours and relationship line styles follow ArchiMate 3.2.  Element shapes are approximations chosen
for Graphviz (the type is always printed on the element as a stereotype, so no icon has to be recognised).
Status is shown by the border: Built = thick solid, Partial = solid, Designed = dashed, Planned = dotted.
Elements owned by the bank or outside the platform have a double border.

Usage: python3 build_views.py [view-id ...]       (needs Graphviz `dot` and pyyaml)
"""
import fnmatch
import html
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
OUT = HERE / "views"

LAYER_FILL = {
    "Motivation": "#CCCCFF", "Strategy": "#F5DEAA", "Business": "#FFFFB5", "Application": "#B5FFFF",
    "Technology": "#C9E7B7", "Implementation and migration": "#FFE0E0",
}
LAYER_OF = {}
for layer, types in {
    "Motivation": "Stakeholder Driver Assessment Goal Outcome Principle Requirement Constraint Meaning Value",
    "Strategy": "Resource Capability ValueStream CourseOfAction",
    "Business": "BusinessActor BusinessRole BusinessCollaboration BusinessInterface BusinessProcess BusinessFunction BusinessInteraction BusinessEvent BusinessService BusinessObject Contract Representation Product",
    "Application": "ApplicationComponent ApplicationCollaboration ApplicationInterface ApplicationFunction ApplicationInteraction ApplicationProcess ApplicationEvent ApplicationService DataObject",
    "Technology": "Node Device SystemSoftware TechnologyCollaboration TechnologyInterface Path CommunicationNetwork TechnologyFunction TechnologyProcess TechnologyInteraction TechnologyEvent TechnologyService Artifact",
    "Implementation and migration": "WorkPackage Deliverable ImplementationEvent Plateau Gap",
}.items():
    for t in types.split():
        LAYER_OF[t] = layer

# Graphviz approximation of the ArchiMate element shapes.
SHAPE = {
    "Stakeholder": ("cylinder", ""), "Driver": ("ellipse", ""), "Assessment": ("ellipse", ""), "Goal": ("ellipse", ""),
    "Outcome": ("ellipse", ""), "Principle": ("box", ""), "Requirement": ("parallelogram", ""), "Constraint": ("parallelogram", ""),
    "Value": ("ellipse", ""), "Meaning": ("ellipse", ""),
    "Resource": ("box", "rounded"), "Capability": ("box", "rounded"), "ValueStream": ("cds", ""), "CourseOfAction": ("box", "rounded"),
    "BusinessActor": ("box", ""), "BusinessRole": ("box", "rounded"), "BusinessCollaboration": ("ellipse", ""),
    "BusinessProcess": ("box", "rounded"), "BusinessEvent": ("cds", ""), "BusinessService": ("box", "rounded"),
    "BusinessObject": ("tab", ""), "Contract": ("tab", ""), "Representation": ("note", ""), "Product": ("tab", ""),
    "ApplicationComponent": ("component", ""), "ApplicationInterface": ("ellipse", ""), "ApplicationService": ("box", "rounded"),
    "DataObject": ("tab", ""),
    "Node": ("box3d", ""), "SystemSoftware": ("ellipse", ""), "CommunicationNetwork": ("hexagon", ""), "Artifact": ("note", ""),
    "TechnologyService": ("box", "rounded"),
    "WorkPackage": ("box", "rounded"), "Deliverable": ("note", ""), "Plateau": ("box3d", ""), "Gap": ("hexagon", ""),
}
STATUS_STYLE = {"Built": ("solid", "2.4"), "Partial": ("solid", "1.0"), "Designed": ("dashed", "1.2"), "Planned": ("dotted", "1.6")}

# Relationship notation: (style, arrowhead, arrowtail, dir)
REL = {
    "Composition": ("solid", "none", "diamond", "both"),
    "Aggregation": ("solid", "none", "odiamond", "both"),
    "Assignment": ("solid", "normal", "dot", "both"),
    "Realization": ("dashed", "empty", "none", "forward"),
    "Serving": ("solid", "vee", "none", "forward"),
    "Access": ("dotted", "vee", "none", "forward"),
    "Triggering": ("solid", "normal", "none", "forward"),
    "Flow": ("dashed", "normal", "none", "forward"),
    "Influence": ("dashed", "vee", "none", "forward"),
    "Association": ("solid", "none", "none", "none"),
    "Specialization": ("solid", "empty", "none", "forward"),
}


def load():
    model = yaml.safe_load((HERE / "model.yaml").read_text(encoding="utf-8"))
    views = yaml.safe_load((HERE / "views.yaml").read_text(encoding="utf-8"))["views"]
    return model, views


def expand(patterns, els):
    out = []
    for p in patterns:
        hit = [i for i in els if fnmatch.fnmatchcase(i, p)]
        if not hit:
            raise SystemExit(f"view selection '{p}' matches no element")
        for i in hit:
            if i not in out:
                out.append(i)
    return out


def wrap(text, width):
    return textwrap.wrap(text, width=width, break_long_words=False) or [text]


def node_label(e, width=26, notes=None):
    name_lines = "<br/>".join(html.escape(l) for l in wrap(e["name"], width))
    tag = []
    if e.get("status"):
        tag.append(e["status"])
    if e.get("ext"):
        tag.append("bank-owned" if e["type"] != "Stakeholder" else "")
    tag = [t for t in tag if t]
    small = f'&#171;{e["type"]}&#187;' + (f' · {" · ".join(tag)}' if tag else "")
    extra = ""
    if notes:
        extra = '<br/><font point-size="8" color="#444444">' + "<br/>".join(html.escape(n) for n in notes) + "</font>"
    return f'<<font point-size="8" color="#444444">{small}</font><br/>{name_lines}{extra}>'


def node_attrs(e, width=26, notes=None):
    shape, style = SHAPE.get(e["type"], ("box", ""))
    layer = LAYER_OF[e["type"]]
    fill = LAYER_FILL[layer]
    st, pw = STATUS_STYLE.get(e.get("status"), ("solid", "1.0"))
    styles = ["filled"]
    if style:
        styles.append(style)
    if st != "solid":
        styles.append(st)
    attrs = {
        "label": node_label(e, width, notes), "shape": shape, "style": ",".join(styles), "fillcolor": fill, "color": "#333333",
        "penwidth": pw, "fontname": "Liberation Sans", "fontsize": "10", "margin": "0.10,0.06",
    }
    if e.get("ext"):
        attrs["peripheries"] = "2"
    return attrs


def fmt(attrs):
    parts = []
    for k, v in attrs.items():
        if k == "label" and v.startswith("<"):
            parts.append(f"{k}={v}")
        else:
            parts.append(f'{k}="{v}"')
    return "[" + ", ".join(parts) + "]"


def edge_attrs(rel, label=None):
    style, head, tail, direction = REL[rel]
    a = {"style": style, "arrowhead": head, "arrowtail": tail, "dir": direction, "color": "#444444", "arrowsize": "0.7",
         "fontname": "Liberation Sans", "fontsize": "8", "fontcolor": "#555555"}
    if rel == "Aggregation" or rel == "Composition":
        a["dir"] = "both"
    if label:
        a["label"] = label
    return a


def graph_header(view, extra=""):
    return (f'digraph "{view["id"]}" {{\n  graph [rankdir={view.get("rankdir", "LR")}, fontname="Liberation Sans", fontsize=12, '
            f'nodesep=0.28, ranksep=0.55, pad=0.25, splines=true, compound=true, newrank=true, bgcolor="white"{extra}];\n'
            '  node [fontname="Liberation Sans"];\n')


def render(dot_text, out_base):
    OUT.mkdir(exist_ok=True)
    dot_file = out_base.with_suffix(".dot")
    dot_file.write_text(dot_text, encoding="utf-8")
    subprocess.run(["dot", "-Tsvg", str(dot_file), "-o", str(out_base.with_suffix(".svg"))], check=True)
    subprocess.run(["dot", "-Tpng", "-Gdpi=160", str(dot_file), "-o", str(out_base.with_suffix(".png"))], check=True)
    j = subprocess.run(["dot", "-Tjson", str(dot_file)], check=True, capture_output=True, text=True).stdout
    pos = {}
    data = json.loads(j)
    bb = [float(x) for x in data["bb"].split(",")]
    for o in data.get("objects", []):
        if "pos" in o and not o["name"].startswith("cluster"):
            x, y = (float(v) for v in o["pos"].split(","))
            pos[o["name"]] = {"x": x, "y": y, "w": float(o["width"]) * 72, "h": float(o["height"]) * 72}
    out_base.with_suffix(".json").write_text(json.dumps({"bb": bb, "nodes": pos}, indent=1), encoding="utf-8")
    dot_file.unlink()


def build_graph_view(view, els, rels):
    ids = expand(view["ids"], els)
    sel = set(ids)
    hide = set(view.get("hide_rels", []))
    edges, seen = [], set()
    for r in rels:
        t, s, d = r[:3]
        if s in sel and d in sel and t not in hide and (t, s, d) not in seen:
            seen.add((t, s, d))
            edges.append(r)
    width = view.get("wrap", 26)
    goal_notes = {}
    if view.get("goal_notes"):
        for r in rels:
            if r[0] == "Realization" and r[1].startswith("s-cap-") and r[2].startswith("m-g-"):
                goal_notes.setdefault(r[1], []).append(els[r[2]]["name"])

    def na(i):
        notes = ["Serves: " + "; ".join(goal_notes[i])] if i in goal_notes else None
        return node_attrs(els[i], width, notes)

    # Elements with no drawn relationship are kept only if the view asks for them by name (no globs matched them).
    if view.get("nest"):
        inside = {}
        for g in view.get("groups", []):
            for i in expand(g["ids"], els):
                inside[i] = g["name"]
        edges = [r for r in edges if not (r[1] in inside and inside.get(r[2]) == inside[r[1]])]
    connected = {x for r in edges for x in r[1:3]}
    pruned = []
    if view.get("prune"):
        pruned = [i for i in ids if i not in connected]
        ids = [i for i in ids if i in connected]
        sel = set(ids)
    lines = [graph_header(view)]
    placed = set()
    cl = 0
    if view.get("by_layer"):
        order = ["Motivation", "Strategy", "Business", "Application", "Technology"]
        for layer in order:
            members = [i for i in ids if LAYER_OF[els[i]["type"]] == layer]
            if not members:
                continue
            cl += 1
            lines.append(f'  subgraph cluster_{cl} {{ label="{layer}"; style="rounded,filled"; fillcolor="{LAYER_FILL[layer]}33"; '
                         f'color="{LAYER_FILL[layer]}"; fontname="Liberation Sans Bold"; fontsize=11; labeljust=l;')
            for i in members:
                lines.append(f'    "{i}" {fmt(na(i))};')
                placed.add(i)
            lines.append("  }")
    for g in view.get("groups", []):
        members = [i for i in expand(g["ids"], els) if i in sel and i not in placed]
        if not members:
            continue
        cl += 1
        lines.append(f'  subgraph cluster_{cl} {{ label="{html.escape(g["name"])}"; style="rounded,dashed"; color="#888888"; '
                     f'fontname="Liberation Sans Bold"; fontsize=11; labeljust=l;')
        for i in members:
            lines.append(f'    "{i}" {fmt(na(i))};')
            placed.add(i)
        lines.append("  }")
    for i in ids:
        if i not in placed:
            lines.append(f'  "{i}" {fmt(na(i))};')
    flip = set(view.get("flip_rels", []))
    for r in edges:
        t, s, d = r[:3]
        label = r[3] if len(r) > 3 and t in ("Association", "Aggregation") else None
        a = edge_attrs(t, label)
        if t in flip:
            # drawn from target to source so that the layout puts the target on top; the arrow still points at the target
            a["dir"] = "back" if a["dir"] == "forward" else a["dir"]
            a["arrowtail"], a["arrowhead"] = a["arrowhead"], a["arrowtail"]
            lines.append(f'  "{d}" -> "{s}" {fmt(a)};')
        else:
            lines.append(f'  "{s}" -> "{d}" {fmt(a)};')
    if view.get("stack"):
        for g in view.get("groups", []):
            ms = [i for i in expand(g["ids"], els) if i in sel]
            for a_, b_ in zip(ms, ms[1:]):
                lines.append(f'  "{a_}" -> "{b_}" [style=invis, weight=10];')
    for sr in view.get("same_rank", []):
        members = [i for i in expand(sr, els) if i in sel]
        lines.append("  { rank=same; " + "; ".join(f'"{m}"' for m in members) + "; }")
    # rows: lay the boxes out in a grid. rows is a list of rows, each a list of group names (first element of a group is its anchor)
    grid = view.get("rows")
    if grid:
        gm = {g["name"]: [i for i in expand(g["ids"], els) if i in sel] for g in view.get("groups", [])}
        for row in grid:
            anchors = [gm[n][0] for n in row]
            lines.append("  { rank=same; " + "; ".join(f'"{a}"' for a in anchors) + "; }")
            for a, b in zip(anchors, anchors[1:]):
                lines.append(f'  "{a}" -> "{b}" [style=invis, weight=2];')
        for r1, r2 in zip(grid, grid[1:]):
            for n1, n2 in zip(r1, r2):
                for m in gm[n1]:
                    lines.append(f'  "{m}" -> "{gm[n2][0]}" [style=invis, weight=3];')
    lines.append("}")
    return "\n".join(lines), ids, edges, sorted(set(ids) - connected), pruned


class Canvas:
    """Fixed-position drawing for the views where a grid is clearer than an automatic layout (neato -n2)."""

    def __init__(self, view):
        self.view, self.items, self.edges, self.pos = view, [], [], {}

    def box(self, name, x, y, w, h, title):
        """Dashed group frame with its title at the top. x, y = top-left corner in inches, y growing downwards."""
        self.items.append((f"frame_{name}", {"label": title, "shape": "box", "style": "rounded,dashed", "color": "#888888", "fixedsize": "true",
                                           "labelloc": "t", "fontname": "Liberation Sans Bold", "fontsize": "11"}, x, y, w, h, False))

    def node(self, i, e, x, y, w, notes=None, wrapw=None, extra_lines=None):
        wrapw = wrapw or int(w * 9.2)
        notes = [l for n in (notes or []) for l in wrap(n, int(wrapw * 1.2))] or None
        lines = 1 + len(wrap(e["name"], wrapw)) + len(notes or []) + len(extra_lines or [])
        h = max(0.55, 0.165 * lines + 0.2)
        attrs = node_attrs(e, wrapw, notes)
        if extra_lines:
            lab = attrs["label"][:-1] + '<br/><font point-size="8" color="#444444">' + "<br/>".join(html.escape(t) for t in extra_lines) + "</font>>"
            attrs["label"] = lab
        attrs.update({"fixedsize": "true"})
        self.items.append((i, attrs, x, y, w, h, True))
        return h

    def edge(self, a, b, attrs):
        self.edges.append((a, b, attrs))

    def dot(self, ids_pos_height):
        lines = ['digraph "%s" {' % self.view["id"], '  graph [splines=true, pad=0.25, bgcolor="white", fontname="Liberation Sans"];',
                 '  node [fontname="Liberation Sans"];']
        for name, attrs, x, y, w, h, is_node in self.items:
            a = dict(attrs)
            a.update({"width": f"{w}", "height": f"{h}", "pos": f"{(x + w / 2) * 72:.1f},{-(y + h / 2) * 72:.1f}!"})
            lines.append(f'  "{name}" {fmt(a)};')
            if is_node:
                self.pos[name] = {"x": x * 72, "y": y * 72, "w": w * 72, "h": h * 72}
        for a, b, at in self.edges:
            lines.append(f'  "{a}" -> "{b}" {fmt(at)};')
        lines.append("}")
        return "\n".join(lines)


def render_fixed(dot_text, out_base):
    OUT.mkdir(exist_ok=True)
    dot_file = out_base.with_suffix(".dot")
    dot_file.write_text(dot_text, encoding="utf-8")
    subprocess.run(["neato", "-n2", "-Tsvg", str(dot_file), "-o", str(out_base.with_suffix(".svg"))], check=True)
    subprocess.run(["neato", "-n2", "-Tpng", "-Gdpi=160", str(dot_file), "-o", str(out_base.with_suffix(".png"))], check=True)
    dot_file.unlink()


def build_capmap(view, els, rels):
    """Capability map: one framed box per capability, 3 across, the things that realise it listed inside (nesting means realisation)."""
    members = {}
    for r in rels:
        if r[0] == "Realization" and r[2].startswith("s-cap-") and r[1] in els:
            members.setdefault(r[2], []).append(r[1])
    goals = {}
    for r in rels:
        if r[0] == "Realization" and r[1].startswith("s-cap-") and r[2].startswith("m-g-"):
            goals.setdefault(r[1], []).append(els[r[2]]["name"])
    cv = Canvas(view)
    order = ["s-cap-answer", "s-cap-govern", "s-cap-assure", "s-cap-protect", "s-cap-integrate", "s-cap-operate"]
    W, GAP, PAD = 3.5, 0.35, 0.2
    y0 = 0.0
    ids = []
    for row in range(2):
        caps = order[row * 3:(row + 1) * 3]
        heights = []
        for col, c in enumerate(caps):
            x = col * (W + GAP)
            y = y0 + 0.4
            h = cv.node(c, els[c], x + PAD, y, W - 2 * PAD, ["Serves: " + "; ".join(goals.get(c, []))], wrapw=34)
            y += h + 0.18
            for m in sorted(members.get(c, []), key=lambda i: (LAYER_OF[els[i]["type"]] != "Business", els[i]["type"], i)):
                h = cv.node(m, els[m], x + PAD + 0.2, y, W - 2 * PAD - 0.4, wrapw=28)
                y += h + 0.12
                ids.append(m)
            heights.append(y + PAD - y0)
            ids.append(c)
        hrow = max(heights)
        for col, c in enumerate(caps):
            cv.box(c, col * (W + GAP), y0, W, hrow, els[c]["name"])
        y0 += hrow + GAP
    return cv, ids


def build_motivation(view, els, rels):
    """Drivers on the left, goals in the middle, outcomes on the right, principles in a row underneath."""
    goals = [i for i in els if i.startswith("m-g-")]
    gidx = {g: n for n, g in enumerate(goals)}
    def first_goal(i, t):
        hits = [gidx[r[2]] for r in rels if r[0] == t and r[1] == i and r[2] in gidx]
        return min(hits) if hits else 99
    drivers = sorted((i for i in els if i.startswith("m-drv-")), key=lambda i: first_goal(i, "Influence"))
    outcomes = sorted((i for i in els if i.startswith("m-o-")), key=lambda i: first_goal(i, "Realization"))
    principles = sorted((i for i in els if i.startswith("m-p-")), key=lambda i: first_goal(i, "Influence"))
    cv = Canvas(view)
    W = 3.6
    xd, xg, xo = 0.0, 6.0, 12.0
    H = max(7.6, max(len(drivers), len(outcomes)) * 1.2 + 0.7)
    ids = []
    for col, items, x in ((0, drivers, xd), (1, goals, xg), (2, outcomes, xo)):
        step = 1.2 if col != 1 else (H - 1.5) / (len(goals) - 1) if len(goals) > 1 else 1
        y = 0.4
        for i in items:
            cv.node(i, els[i], x, y, W, wrapw=34)
            y += step
            ids.append(i)
    cv.box("d", -0.2, -0.1, W + 0.4, H, "What is driving us")
    cv.box("g", xg - 0.2, -0.1, W + 0.4, H, "What we want")
    cv.box("o", xo - 0.2, -0.1, W + 0.4, H, "How we will know")
    per = 6
    prow = -(-len(principles) // per)
    pw = 15.6 / per
    py = H + 0.15
    cv.box("p", -0.2, py, 15.8 + 0.4, 0.75 + 1.45 * prow, "How we behave (principles)")
    for n, i in enumerate(principles):
        cv.node(i, els[i], (n % per) * pw + 0.05, py + 0.6 + (n // per) * 1.45, pw - 0.15, wrapw=int(pw * 9))
        ids.append(i)
    sel = set(ids)
    for r in rels:
        t, sx, dx = r[:3]
        if sx in sel and dx in sel and t in ("Influence", "Realization") and not sx.startswith("m-p-"):
            at = edge_attrs(t)
            at["splines"] = "curved"
            cv.edge(sx, dx, at)
    return cv, ids


def build_migration(view, els, rels):
    """Plateaus in a column; the work packages whose deliverable first appears in a plateau flow to its right in lanes of four;
    the go-live blockers sit to the left of the plateau they hold back."""
    chain = ["i-pl-base", "i-pl-pilot", "i-pl-golive", "i-pl-agent", "i-pl-actions", "i-pl-domains"]
    rank = {p: n for n, p in enumerate(chain)}
    del_plateaus, wp_of, notes = {}, {}, {}
    for r in rels:
        t, s, d = r[:3]
        if t == "Realization" and s.startswith("i-d-") and d.startswith("i-pl-"):
            del_plateaus.setdefault(s, []).append(d)
            if len(r) > 3:
                notes[(s, d)] = r[3]
        if t == "Realization" and s.startswith("i-wp") and d.startswith("i-d-"):
            wp_of[d] = s
    first = {d: min(ps, key=lambda p: rank[p]) for d, ps in del_plateaus.items()}
    cv = Canvas(view)
    LANE, WW, WG = 4, 2.45, 0.2
    blockers = [r[1] for r in rels if r[0] == "Association" and r[1].startswith("m-c-") and r[2].startswith("i-pl-")]
    bx, px, wx = 0.0, 3.5, 6.6
    y = 0.0
    ids, prow = [], {}
    for p in chain:
        members = sorted((d for d, f in first.items() if f == p), key=lambda d: int(wp_of[d][4:]))
        lanes = [members[i:i + LANE] for i in range(0, len(members), LANE)] or [[]]
        row_h = 0.0
        ly = y
        for lane in lanes:
            lane_h = 0.0
            for k, d in enumerate(lane):
                e = els[wp_of[d]]
                note = notes.get((d, "i-pl-pilot"))
                if p == "i-pl-pilot":
                    extra = [note] if note else None
                else:
                    extra = ["not in the pilot"] if p == "i-pl-golive" else None
                h = cv.node(wp_of[d], e, wx + k * (WW + WG), ly, WW, extra_lines=extra, wrapw=24)
                lane_h = max(lane_h, h)
                ids.append(wp_of[d])
            ly += lane_h + 0.15
        row_h = max(ly - y - 0.15, 0.85)
        cv.box(p, px - 0.15, y - 0.1, wx + LANE * (WW + WG) - px + 0.05, row_h + 0.2, "")
        ph = cv.node(p, els[p], px, y + (row_h - 0.85) / 2, 2.6, wrapw=26)
        prow[p] = (y, row_h)
        ids.append(p)
        y += row_h + 0.45
    for a, b in zip(chain, chain[1:]):
        gap = next((r for r in rels if r[0] == "Association" and r[1].startswith("i-gap") and r[2] == b), None)
        glabel = els[gap[1]]["name"].replace("Gap: ", "") if gap else ""
        at = edge_attrs("Triggering", glabel)
        at["headport"], at["tailport"] = "n", "s"
        cv.edge(a, b, at)
    by = 0.0
    gy, gh = prow["i-pl-golive"]
    total = sum(0.8 for _ in blockers)
    by = gy + gh / 2 - total / 2
    for b in blockers:
        cv.node(b, els[b], bx, by, 2.9, wrapw=30)
        d = next(r[2] for r in rels if r[0] == "Association" and r[1] == b)
        cv.edge(b, d, edge_attrs("Association"))
        by += 0.8
        ids.append(b)
    return cv, ids


def legend():
    """Compact legend: relationship notation on the left, element borders (status) on the right. Fixed positions (neato -n2)."""
    rels = [("Composition", "owns: whole and part"), ("Aggregation", "groups"), ("Assignment", "is assigned to"), ("Realization", "realises (makes real)"),
            ("Serving", "serves"), ("Access", "reads or writes"), ("Triggering", "triggers"), ("Flow", "passes information"),
            ("Influence", "influences"), ("Association", "is related to")]
    lines = ['digraph legend { graph [splines=line, pad=0.15, bgcolor="white"]; node [fontname="Liberation Sans"];',
             '  head1 [shape=plaintext, fontname="Liberation Sans Bold", fontsize=11, label="Relationships", width=2.4, height=0.3, fixedsize=true, pos="%f,%f!"];' % (1.4 * 72, 0.15 * -72)]
    y0 = 0.55
    for n, (rel, txt) in enumerate(rels):
        y = -(y0 + n * 0.34) * 72
        lines.append(f'  a{n} [shape=point, width=0.01, label="", pos="{0.2 * 72},{y}!"]; b{n} [shape=point, width=0.01, label="", pos="{1.1 * 72},{y}!"];')
        lines.append(f'  t{n} [shape=plaintext, fontsize=10, label="{rel}: {txt}", width=3.0, height=0.3, fixedsize=true, pos="{3.0 * 72},{y}!"];')
        lines.append(f'  a{n} -> b{n} {fmt(edge_attrs(rel))};')
    lines.append('  head2 [shape=plaintext, fontname="Liberation Sans Bold", fontsize=11, label="Element border = how far it has got", width=3.2, height=0.3, fixedsize=true, pos="%f,%f!"];' % (7.3 * 72, 0.15 * -72))
    samples = [("Built", "in the code and tested"), ("Partial", "in the code, with a named gap"), ("Designed", "decided, not in the code"),
               ("Planned", "after go-live or later"), (None, "double border: owned by the bank")]
    for n, (stt, txt) in enumerate(samples):
        y = -(y0 + n * 0.62) * 72
        st_, pw = STATUS_STYLE.get(stt, ("solid", "1.0"))
        styles = "filled" + ("" if st_ == "solid" else "," + st_)
        extra = ', peripheries=2' if stt is None else ""
        lines.append(f'  s{n} [shape=box, style="{styles}", fillcolor="#B5FFFF", penwidth={pw}, label="", width=0.7, height=0.36, fixedsize=true, pos="{5.6 * 72},{y}!"{extra}];')
        label = f"{stt}: {txt}" if stt else txt
        lines.append(f'  st{n} [shape=plaintext, fontsize=10, label="{label}", width=2.9, height=0.3, fixedsize=true, pos="{7.75 * 72},{y}!"];')
    lines.append("}")
    OUT.mkdir(exist_ok=True)
    base = OUT / "legend"
    base.with_suffix(".dot").write_text("\n".join(lines), encoding="utf-8")
    subprocess.run(["neato", "-n2", "-Tsvg", str(base.with_suffix(".dot")), "-o", str(base.with_suffix(".svg"))], check=True)
    subprocess.run(["neato", "-n2", "-Tpng", "-Gdpi=200", str(base.with_suffix(".dot")), "-o", str(base.with_suffix(".png"))], check=True)
    base.with_suffix(".dot").unlink()
    (OUT / "legend.json").unlink(missing_ok=True)


def main():
    model, views = load()
    els = {e["id"]: e for e in model["elements"]}
    rels = model["relationships"]
    OUT.mkdir(exist_ok=True)
    want = set(sys.argv[1:])
    index = ["# ArchiMate views", "", f"Generated from model.yaml {model['model']['version']} by build_views.py. Do not edit; change the model or views.yaml.", ""]
    index += ["| View | Audience | Elements | Relationships |", "|---|---|---|---|"]
    for v in views:
        if want and v["id"] not in want:
            continue
        if v.get("kind") in ("migration", "capmap", "motivation"):
            cv, ids = {"migration": build_migration, "capmap": build_capmap, "motivation": build_motivation}[v["kind"]](v, els, rels)
            dot, edges, loose = cv.dot(ids), cv.edges, []
            render_fixed(dot, OUT / v["id"])
            xs = [p["x"] + p["w"] for p in cv.pos.values()]
            ys = [p["y"] + p["h"] for p in cv.pos.values()]
            (OUT / f'{v["id"]}.json').write_text(json.dumps({"bb": [0, 0, max(xs), max(ys)], "nodes": cv.pos, "topdown": True}, indent=1), encoding="utf-8")
        else:
            dot, ids, edges, loose, pruned = build_graph_view(v, els, rels)
            render(dot, OUT / v["id"])
            if pruned:
                print(f'  pruned (no relationship drawn in this view): {", ".join(pruned)}')
        note = f" (unconnected here: {', '.join(loose)})" if loose else ""
        print(f'{v["id"]}: {len(ids)} elements, {len(edges)} relationships{note}')
        index.append(f'| [{v["title"]}]({v["id"]}.png) | {v["audience"]} | {len(ids)} | {len(edges)} |')
    if not want:
        legend()
        (OUT / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
