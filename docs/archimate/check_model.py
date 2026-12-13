#!/usr/bin/env python3
"""Checks docs/archimate/model.yaml.

1. Every element has a unique id, a known ArchiMate 3.2 type and, where it is a system element, a status.
2. Every relationship joins two existing elements and is allowed by the ArchiMate 3.2 relationship table
   (rules/relationships.xml, copied from the Archi project; see NOTICE.md).
3. Traceability: every requirement is realised by at least one element and realises a goal or outcome;
   every goal is realised by something; no element is left without a relationship.

Usage: python3 check_model.py [--summary]
Exit code 0 when there are no errors.  Warnings do not fail the run.
"""
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CODES = {"Access": "a", "Composition": "c", "Flow": "f", "Aggregation": "g", "Assignment": "i", "Influence": "n",
         "Association": "o", "Realization": "r", "Specialization": "s", "Triggering": "t", "Serving": "v"}
LAYERS = {
    "Motivation": {"Stakeholder", "Driver", "Assessment", "Goal", "Outcome", "Principle", "Requirement", "Constraint", "Meaning", "Value"},
    "Strategy": {"Resource", "Capability", "ValueStream", "CourseOfAction"},
    "Business": {"BusinessActor", "BusinessRole", "BusinessCollaboration", "BusinessInterface", "BusinessProcess", "BusinessFunction",
                 "BusinessInteraction", "BusinessEvent", "BusinessService", "BusinessObject", "Contract", "Representation", "Product"},
    "Application": {"ApplicationComponent", "ApplicationCollaboration", "ApplicationInterface", "ApplicationFunction", "ApplicationInteraction",
                    "ApplicationProcess", "ApplicationEvent", "ApplicationService", "DataObject"},
    "Technology": {"Node", "Device", "SystemSoftware", "TechnologyCollaboration", "TechnologyInterface", "Path", "CommunicationNetwork",
                   "TechnologyFunction", "TechnologyProcess", "TechnologyInteraction", "TechnologyEvent", "TechnologyService", "Artifact"},
    "Implementation and migration": {"WorkPackage", "Deliverable", "ImplementationEvent", "Plateau", "Gap"},
}
LAYER_OF = {t: layer for layer, ts in LAYERS.items() for t in ts}
SYSTEM_LAYERS = {"Application", "Technology"}
STATUSES = {"Built", "Partial", "Designed", "Planned"}


def load_rules():
    root = ET.parse(HERE / "rules" / "relationships.xml").getroot()
    rules = {}
    for s in root.findall("source"):
        for t in s.findall("target"):
            rules[(s.get("concept"), t.get("concept"))] = t.get("relations")
    return rules


def main():
    model = yaml.safe_load((HERE / "model.yaml").read_text(encoding="utf-8"))
    rules = load_rules()
    known_types = {k[0] for k in rules} | {k[1] for k in rules}
    errors, warnings = [], []

    els = {}
    for e in model["elements"]:
        if e["id"] in els:
            errors.append(f"duplicate id {e['id']}")
        els[e["id"]] = e
        t = e["type"]
        if t not in known_types:
            errors.append(f"{e['id']}: unknown ArchiMate type {t}")
        layer = LAYER_OF.get(t)
        if layer is None:
            errors.append(f"{e['id']}: type {t} is not in a known layer")
        st = e.get("status")
        if layer in SYSTEM_LAYERS and not e.get("ext") and st not in STATUSES:
            errors.append(f"{e['id']}: a system element needs a status (Built, Partial, Designed, Planned)")
        if st and st not in STATUSES:
            errors.append(f"{e['id']}: unknown status {st}")

    rels = []
    for i, r in enumerate(model["relationships"]):
        typ, s, t = r[0], r[1], r[2]
        if s not in els or t not in els:
            errors.append(f"relationship {i}: {typ} {s} -> {t} uses an unknown id")
            continue
        if typ not in CODES:
            errors.append(f"relationship {i}: unknown type {typ}")
            continue
        st, tt = els[s]["type"], els[t]["type"]
        allowed = rules.get((st, tt), "")
        if CODES[typ] not in allowed:
            errors.append(f"not allowed by ArchiMate 3.2: {st} {s} -{typ}-> {tt} {t}")
        rels.append((typ, s, t))
    dup = [k for k, c in Counter(rels).items() if c > 1]
    for k in dup:
        errors.append(f"duplicate relationship {k}")

    # traceability
    realised_by = defaultdict(list)
    realises = defaultdict(list)
    touched = set()
    for typ, s, t in rels:
        touched.update((s, t))
        if typ == "Realization":
            realised_by[t].append(s)
            realises[s].append(t)
    for i, e in els.items():
        if e["type"] == "Requirement":
            if not [x for x in realised_by[i] if els[x]["type"] != "Requirement"]:
                errors.append(f"{i}: requirement not realised by any element")
            if not [x for x in realises[i] if els[x]["type"] in ("Goal", "Outcome")]:
                errors.append(f"{i}: requirement realises no goal or outcome")
        if e["type"] == "Goal" and not realised_by[i]:
            errors.append(f"{i}: goal realised by nothing")
        if i not in touched:
            warnings.append(f"{i} ({e['type']}) has no relationship")

    layers = Counter(LAYER_OF.get(e["type"], "?") for e in els.values())
    status = Counter(e.get("status", "-") for e in els.values() if LAYER_OF.get(e["type"]) in SYSTEM_LAYERS)
    print(f"{len(els)} elements, {len(rels)} relationships")
    for layer in LAYERS:
        print(f"  {layer:30s} {layers[layer]:4d}")
    print("  system element status:", dict(status))
    types = Counter(e["type"] for e in els.values())
    print("  element types in use:", len(types))
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
