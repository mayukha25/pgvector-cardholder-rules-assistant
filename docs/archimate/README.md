# ArchiMate model of the Credit Card Help Desk

One model, many views. `model.yaml` is the single source. Every view, table and diagram is generated from it, so the
views cannot disagree with each other.

| File | What it is |
|---|---|
| `model.yaml` | Elements and relationships (ArchiMate 3.2). Status of each system element: Built, Partial, Designed, Planned. |
| `check_model.py` | Checks the model. Run `python3 check_model.py` (needs `pyyaml`). Exit code 0 means no errors. |
| `make_review.py` | Writes `review-stage1.md`, the readable list for review. |
| `views.yaml` | The 12 views: which elements each one selects and how they are laid out. |
| `build_views.py` | Draws the views from the model with Graphviz into `views/` (SVG and PNG, plus `.json` layout). Needs `dot` and `neato` (Graphviz) and `pyyaml`. |
| `export_exchange.py` | Writes `help-desk-model.xml` (ArchiMate Open Exchange Format) for Archi and other tools, with the same views and layout. Run `build_views.py` first. |
| `views/` | The generated pictures (`index.md` lists them) and `legend.png`. |
| `rules/relationships.xml` | The ArchiMate 3.2 relationship table. See `NOTICE.md`. |

What the checker enforces:
1. Unique ids, known ArchiMate types, and a status on every system element the platform owns.
2. Every relationship is allowed by the ArchiMate 3.2 table.
3. Traceability: every requirement is realised by at least one element and serves a goal or outcome; every goal is realised by something; no element stands alone.

Source of the content: the requirement registers in `docs/tools/build_application_explained.py`, the work packages in
`docs/tools/eng_tasks.py`, the decision and blocker registers in the design documents, and the code on `main`.
Items marked `confirm: bank` were drafted by us and should be confirmed with the bank.

To rebuild everything after a change to the model: `python3 check_model.py && python3 build_views.py && python3 export_exchange.py`.

The two documents (`docs/Business-and-Information-Architecture.pdf` and `docs/Application-and-Technology-Architecture.pdf`) are generated from the same model and views by `docs/tools/build_archimate_docs.py`. Run it after the three commands above so the tables and pictures in the documents match the model.

Notation: layer colours and line styles follow ArchiMate 3.2. Element shapes are Graphviz approximations; the element type is always printed
on the element, so no icon needs to be recognised. Border shows status (thick = Built, thin = Partial, dashed = Designed, dotted = Planned);
a double border means the bank owns the element.

Changes after stage 1: model 0.2 adds 23 `Realization` relationships from processes, services and components to the six capabilities,
so the capability map and the layered view can show what realises each capability.

Not yet verified: the Open Exchange file passes our own structural checks (unique identifiers, references, counts, non-negative coordinates)
but could not be validated against the official XSD or imported into Archi from the build environment. Open it in Archi once and report anything it rejects.

Status: stage 2 (view generator and export) built; the views are with the reviewer. The documents come in the next stage.

## v0.3 (15 Dec 2026): frozen design stages 1 and 2

Model v0.3 adds 30 elements and about 70 relationships for two design stages the team froze on 15 Dec 2026: stage 1 (resilience: independent failure domains, the degradation ladder L0 to L4, people-only switch, cold standby) and stage 2 (struggle signals, easy exit, warm handover note, weekly learning loop). New elements carry a `phase` key (Pilot or Go-live) and a `src` naming the stage. Two views were added: `v10-resilience` and `v11-handover`; the motivation view was widened for the extra drivers and principles. The plan carries them as tasks T11.13 to T11.20 and T10.5 to T10.9 (risks M-49 and M-50).
