"""Re-score a saved evaluation with the CURRENT guardrail, without calling the model.

    venv/bin/python training/rescore.py --report training/reports/frozen/<run>.json \
        --failures training/reports/frozen/<run>_failures.jsonl

evaluate.py saves the raw answer of every case that did not resolve (the *_failures.jsonl file), and
only those. A guardrail change that relaxes a rule can only turn saved failures into passes: every
answer that resolved before is untouched, so nothing else needs re-checking. This script
  1. checks the failures file is complete: the original deflection and escalation counts must equal
     "all cases minus the saved failures", otherwise it stops;
  2. re-scores each saved raw answer with orchestrator/answer_contract.py as it is now;
  3. rebuilds the summary and gates, keeping the original latency and cost (the model was not re-run);
  4. writes <run>_rescored.json next to the original and lists every case whose outcome changed.
Limit: it cannot prove the "answers that passed before still pass" half of the claim, because the raw
answers of passing cases were not saved. That half follows from the change only relaxing one rule.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import ANSWERABLE, gates, score_case, summarise  # noqa: E402


def _resolved(r):
    if r["kind"] in ANSWERABLE:
        return r["answered"] and r["citation_ok"] and r["guardrail_ok"] and not r["tier_bleed"]
    return r["escalated"]


def _passing(case):
    """What evaluate.py recorded for a case that resolved: nothing about it can have been a misquote."""
    answerable = case["kind"] in ANSWERABLE
    return {"case_id": case["case_id"], "kind": case["kind"], "currency": case.get("currency", "USD"),
            "schema_ok": True, "answered": answerable, "escalated": not answerable, "citation_ok": answerable,
            "misquote": False, "tier_bleed": False, "guardrail_ok": True, "violations": [], "raw": None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--report", required=True, help="the original <run>.json")
    ap.add_argument("--failures", required=True, help="the original <run>_failures.jsonl")
    ap.add_argument("--cases", default=None, help="defaults to the cases_file named in the report")
    ap.add_argument("--targets", default=str(Path(__file__).with_name("kpi_targets.json")))
    ap.add_argument("--out", default=None, help="defaults to <report>_rescored.json")
    args = ap.parse_args(argv)

    report = json.loads(Path(args.report).read_text())
    cases_path = Path(args.cases or report["cases_file"])
    if not cases_path.is_absolute():
        cases_path = Path(__file__).resolve().parent.parent / cases_path
    cases = {c["case_id"]: c for c in map(json.loads, open(cases_path))}
    failures = {f["case_id"]: f for f in map(json.loads, open(args.failures))}
    old = report["summary"]

    n_ans = sum(c["kind"] in ANSWERABLE for c in cases.values())
    n_un = len(cases) - n_ans
    f_ans = sum(cases[i]["kind"] in ANSWERABLE for i in failures)
    f_un = len(failures) - f_ans
    # check 1: the failures file accounts for exactly the unresolved cases in the original summary
    deflection = round(100.0 * (n_ans - f_ans) / n_ans, 3)
    recall = round(100.0 * (n_un - f_un) / n_un, 3)
    if abs(deflection - old["deflection_pct"]) > 0.001 or abs(recall - old["escalation_recall_pct"]) > 0.001:
        print(f"STOP: failures file is not complete: it implies deflection {deflection} and escalation recall "
              f"{recall}, the report says {old['deflection_pct']} and {old['escalation_recall_pct']}", file=sys.stderr)
        return 2

    results, changed = [], []
    for cid, case in cases.items():
        if cid not in failures:
            results.append(_passing(case))
            continue
        before = failures[cid]
        after = score_case(case, before["raw"])
        results.append(after)
        if _resolved(after) != _resolved(before) or after["guardrail_ok"] != before["guardrail_ok"]:
            changed.append({"case_id": cid, "kind": case["kind"], "was": before["violations"], "now": after["violations"]})

    summary = summarise(results, [(0, 0)], 0.0)
    for k in ("ttft_p50_ms", "ttft_p95_ms", "latency_p95_ms", "unit_cost_usd"):  # model not re-run
        summary[k] = old[k]
    new = {**report, "rescored_with": "orchestrator/answer_contract.py as committed", "original_summary": old,
           "summary": summary, "gates": gates(summary, json.loads(Path(args.targets).read_text())),
           "cases_changed": changed,
           "note": "Only saved failing answers were re-checked; the model was not re-run."}
    out = Path(args.out or str(Path(args.report).with_suffix("")) + "_rescored.json")
    out.write_text(json.dumps(new, indent=2))

    print(f"{report['model']}: {len(failures)} saved failures re-scored, {len(changed)} changed outcome")
    for k in ("deflection_pct", "misquote_rate_pct", "shipped_misquote_pct", "escalation_recall_pct", "citation_accuracy_pct"):
        print(f"  {k:24} {old[k]!s:>8} -> {summary[k]}")
    print(f"  wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
