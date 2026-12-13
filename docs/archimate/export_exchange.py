#!/usr/bin/env python3
"""Exports docs/archimate/model.yaml and its views as an ArchiMate Open Exchange Format file (Open Group, schema 3.1/3.2 namespace
http://www.opengroup.org/xsd/archimate/3.0/) that Archi (File > Import > Open Exchange XML) and other ArchiMate tools can open.

Output: help-desk-model.xml.  The views use the layout computed by build_views.py (views/<id>.json), so run build_views.py first.
Group frames and the nesting shown in the PDF pictures are not exported; the elements and the relationships between them are.

After writing, the file is read back and checked: every identifier is unique, every reference resolves, element and relationship counts
match the model, and node coordinates are non-negative integers as the schema requires.

Usage: python3 export_exchange.py
"""
import fnmatch
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
NS = "http://www.opengroup.org/xsd/archimate/3.0/"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
XML = "http://www.w3.org/XML/1998/namespace"
OUT_FILE = HERE / "help-desk-model.xml"
SCHEMA_LOC = "http://www.opengroup.org/xsd/archimate/3.0/ http://www.opengroup.org/xsd/archimate/3.1/archimate3_Diagram.xsd"
COLOURS = {  # ArchiMate layer fill colours, as r, g, b
    "Motivation": (204, 204, 255), "Strategy": (245, 222, 170), "Business": (255, 255, 181), "Application": (181, 255, 255),
    "Technology": (201, 231, 183), "Implementation and migration": (255, 224, 224),
}
PROPS = ["status", "ext", "confirm", "src", "group", "priority", "plan", "doc"]
PROP_LABEL = {"status": "Status", "ext": "Owned by the bank", "confirm": "To confirm", "src": "Source", "group": "Requirement group",
              "priority": "Priority", "plan": "Plan reference"}


def q(tag):
    return f"{{{NS}}}{tag}"


def main():
    sys.path.insert(0, str(HERE))
    import build_views as bv  # layer map and view definitions
    model = yaml.safe_load((HERE / "model.yaml").read_text(encoding="utf-8"))
    views = yaml.safe_load((HERE / "views.yaml").read_text(encoding="utf-8"))["views"]
    els = {e["id"]: e for e in model["elements"]}
    rels = model["relationships"]

    ET.register_namespace("", NS)
    ET.register_namespace("xsi", XSI)
    root = ET.Element(q("model"), {"identifier": "id-model", f"{{{XSI}}}schemaLocation": SCHEMA_LOC})
    n = ET.SubElement(root, q("name"), {f"{{{XML}}}lang": "en"})
    n.text = f"{model['model']['name']} (ArchiMate {model['model']['archimate']}, model {model['model']['version']})"
    d = ET.SubElement(root, q("documentation"), {f"{{{XML}}}lang": "en"})
    d.text = "Generated from docs/archimate/model.yaml by export_exchange.py. Status: Built, Partial, Designed, Planned. Items marked 'To confirm' are drafted by us and need the bank's confirmation."

    pdefs = {k: f"id-pd-{k}" for k in PROPS if k != "doc" and any(k in e for e in els.values())}
    ee = ET.SubElement(root, q("elements"))
    for e in model["elements"]:
        x = ET.SubElement(ee, q("element"), {"identifier": f"id-{e['id']}", f"{{{XSI}}}type": e["type"]})
        ET.SubElement(x, q("name"), {f"{{{XML}}}lang": "en"}).text = e["name"]
        if e.get("doc"):
            ET.SubElement(x, q("documentation"), {f"{{{XML}}}lang": "en"}).text = e["doc"]
        props = [(k, e[k]) for k in pdefs if k in e]
        if props:
            pp = ET.SubElement(x, q("properties"))
            for k, v in props:
                p = ET.SubElement(pp, q("property"), {"propertyDefinitionRef": pdefs[k]})
                ET.SubElement(p, q("value"), {f"{{{XML}}}lang": "en"}).text = str(v)

    rr = ET.SubElement(root, q("relationships"))
    rid = {}
    for n_, r in enumerate(rels, 1):
        t, s, dst = r[:3]
        ident = f"id-rel-{n_}"
        rid[(t, s, dst)] = ident
        x = ET.SubElement(rr, q("relationship"), {"identifier": ident, "source": f"id-{s}", "target": f"id-{dst}", f"{{{XSI}}}type": t})
        if len(r) > 3:
            ET.SubElement(x, q("name"), {f"{{{XML}}}lang": "en"}).text = str(r[3])

    pd = ET.SubElement(root, q("propertyDefinitions"))
    for k, ident in pdefs.items():
        x = ET.SubElement(pd, q("propertyDefinition"), {"identifier": ident, "type": "string"})
        ET.SubElement(x, q("name"), {f"{{{XML}}}lang": "en"}).text = PROP_LABEL[k]

    vv = ET.SubElement(ET.SubElement(root, q("views")), q("diagrams"))
    nconn = 0
    for v in views:
        jf = HERE / "views" / f"{v['id']}.json"
        if not jf.exists():
            sys.exit(f"{jf} missing: run build_views.py first")
        lay = json.loads(jf.read_text(encoding="utf-8"))
        view = ET.SubElement(vv, q("view"), {"identifier": f"id-view-{v['id']}", f"{{{XSI}}}type": "Diagram"})
        ET.SubElement(view, q("name"), {f"{{{XML}}}lang": "en"}).text = v["title"]
        ET.SubElement(view, q("documentation"), {f"{{{XML}}}lang": "en"}).text = f"Audience: {v['audience']}."
        # coordinates: graph views come from Graphviz (centre, y up, points); fixed views are top-left, y down.
        boxes = {}
        for i, p in lay["nodes"].items():
            if i not in els:
                continue
            if lay.get("topdown"):
                x0, y0 = p["x"], p["y"]
            else:
                x0, y0 = p["x"] - p["w"] / 2, lay["bb"][3] - p["y"] - p["h"] / 2
            boxes[i] = [x0, y0, p["w"], p["h"]]
        minx = min(b[0] for b in boxes.values())
        miny = min(b[1] for b in boxes.values())
        node_id = {}
        for i, (x0, y0, w, h) in boxes.items():
            node_id[i] = f"id-node-{v['id']}-{i}"
            node = ET.SubElement(view, q("node"), {"identifier": node_id[i], f"{{{XSI}}}type": "Element", "elementRef": f"id-{i}",
                                                  "x": str(int(round(x0 - minx + 20))), "y": str(int(round(y0 - miny + 20))),
                                                  "w": str(int(round(w))), "h": str(int(round(h)))})
            st = ET.SubElement(node, q("style"))
            rgb = COLOURS[bv.LAYER_OF[els[i]["type"]]]
            ET.SubElement(st, q("fillColor"), {"r": str(rgb[0]), "g": str(rgb[1]), "b": str(rgb[2])})
        hide = set(v.get("hide_rels", []))
        kind = v.get("kind")
        only = {"motivation": {"Influence", "Realization"}, "migration": {"Triggering", "Association"}, "capmap": {"Realization"}}.get(kind)
        seen = set()
        for r_ in rels:
            t, s, dst = r_[:3]
            if s in node_id and dst in node_id and (t, s, dst) not in seen and (only is None and t not in hide or only and t in only):
                if kind == "migration" and t == "Association" and not s.startswith("m-c-"):
                    continue
                seen.add((t, s, dst))
                ET.SubElement(view, q("connection"), {"identifier": f"id-conn-{v['id']}-{nconn}", f"{{{XSI}}}type": "Relationship",
                                                      "relationshipRef": rid[(t, s, dst)], "source": node_id[s], "target": node_id[dst]})
                nconn += 1

    ET.indent(root, space="  ")
    ET.ElementTree(root).write(OUT_FILE, encoding="utf-8", xml_declaration=True)
    check(OUT_FILE, model, views)
    print(f"wrote {OUT_FILE.name}: {len(model['elements'])} elements, {len(rels)} relationships, {len(views)} views, {nconn} view connections")


def check(path, model, views):
    root = ET.parse(path).getroot()
    ids = [x.get("identifier") for x in root.iter() if x.get("identifier")]
    dup = {i for i in ids if ids.count(i) > 1}
    assert not dup, f"duplicate identifiers: {sorted(dup)[:5]}"
    idset = set(ids)
    el = root.find(q("elements"))
    rl = root.find(q("relationships"))
    assert len(el) == len(model["elements"]) and len(rl) == len(model["relationships"]), "count mismatch"
    for r in rl:
        assert r.get("source") in idset and r.get("target") in idset, f"dangling relationship {r.get('identifier')}"
    pdefs = {p.get("identifier") for p in root.iter(q("propertyDefinition"))}
    for p in root.iter(q("property")):
        assert p.get("propertyDefinitionRef") in pdefs, "unknown property definition"
    rel_ends = {r.get("identifier"): (r.get("source"), r.get("target")) for r in rl}
    for view in root.iter(q("view")):
        nodes = {n.get("identifier"): n for n in view.findall(q("node"))}
        for n in nodes.values():
            assert n.get("elementRef") in idset, "node refers to a missing element"
            for a in ("x", "y"):
                assert int(n.get(a)) >= 0, "negative coordinate"
            for a in ("w", "h"):
                assert int(n.get(a)) > 0, "non-positive size"
        for c in view.findall(q("connection")):
            s, t = nodes[c.get("source")].get("elementRef"), nodes[c.get("target")].get("elementRef")
            assert rel_ends[c.get("relationshipRef")] == (s, t), "connection does not match its relationship"
    assert len(list(root.iter(q("view")))) == len(views)


if __name__ == "__main__":
    main()
