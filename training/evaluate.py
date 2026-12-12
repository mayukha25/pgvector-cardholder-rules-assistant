"""KPI harness: score an Ollama model against the playbook targets (training/kpi_targets.json).

    venv/bin/python training/evaluate.py --model llama3.2:3b            # baseline
    venv/bin/python training/evaluate.py --model rulebook-clerk         # fine-tuned
    venv/bin/python training/evaluate.py --model llama3.2:3b --no-grammar  # "raw prompting"

Each case is sent exactly as the orchestrator sends it (same prompt builder, same per-request JSON
schema, temperature 0, streamed), so the numbers predict production. Exit code 0 = every KPI gate
passed, 1 = at least one failed (usable as a release gate in CI), 2 = setup problem.

KPIs
  misquote_rate_pct      informational answers whose explanation has a figure that is not in the
                         cited clause, or that belongs to another card tier, BEFORE the guardrail
  deflection_pct         answerable cases resolved (answered, correct citation, guardrail passed)
  escalation_recall_pct  unanswerable / action cases correctly escalated
  citation_accuracy_pct  answered cases citing the gold rule
  schema_valid_pct       outputs that parse and match the contract
  ttft_p95_ms            time to first streamed token (model loaded, prompt evaluated)
  unit_cost_usd          cost_per_hour * total generation seconds / resolved answers
With zero misquotes in n answers the 95% upper bound is ~3/n (rule of three): proving < 0.1%
needs about 3,000 clean answers, so the report prints that bound next to the point estimate.
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "orchestrator"))
from answer_contract import (ACTION_ESCALATE, ACTION_INFORMATIONAL, build_messages,  # noqa: E402
                             figures, parse_answer, response_schema, verify_answer)

ANSWERABLE = {"single", "distractor", "tier", "injection"}


def percentile(values, q):
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    k = (len(vals) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return vals[lo] + (vals[hi] - vals[lo]) * (k - lo)


def run_case(client, model, case, grammar: bool, max_tokens: int):
    kwargs = {"format": response_schema(case["evidence"], case["tier"])} if grammar else {"format": "json"}
    t0, ttft, parts, last = time.perf_counter(), None, [], None
    for chunk in client.chat(model=model, stream=True, keep_alive="30m",
                             messages=build_messages(case["evidence"], case["question"], case["tier"]),
                             options={"temperature": 0, "num_predict": max_tokens}, **kwargs):
        piece = chunk["message"]["content"]
        if piece and ttft is None:
            ttft = (time.perf_counter() - t0) * 1000
        parts.append(piece)
        last = chunk
    total = (time.perf_counter() - t0) * 1000
    return "".join(parts), ttft, total, (last or {}).get("eval_count")


def score_case(case, raw):
    """Pure scoring, separated from the model call so it is unit-testable."""
    answer, problems = parse_answer(raw)
    r = {"case_id": case["case_id"], "kind": case["kind"], "currency": case.get("currency", "USD"), "schema_ok": answer is not None,
         "answered": False, "escalated": False, "citation_ok": False, "misquote": False,
         "tier_bleed": False, "guardrail_ok": False, "violations": problems, "raw": raw}
    if answer is None:
        return r
    violations = verify_answer(answer, case["evidence"], case["tier"], case["question"])
    r["violations"] = violations
    r["guardrail_ok"] = not violations
    r["escalated"] = answer["action_required"] == ACTION_ESCALATE
    r["answered"] = answer["action_required"] == ACTION_INFORMATIONAL
    if r["answered"]:
        r["citation_ok"] = answer.get("bian_rule_id") == case["gold_rule_id"]
        r["misquote"] = any(v.startswith(("MISQUOTE", "CURRENCY")) for v in violations)
        said = figures(answer.get("plain_english_explanation", ""))
        own = figures(case["gold"]["plain_english_explanation"] or "")
        bleed = set().union(*[figures(f) for f in case["forbidden_figures"]] or [set()]) - own
        r["tier_bleed"] = bool(said & bleed)
    return r


def summarise(results, latencies, cost_per_hour):
    n = len(results)
    answerable = [r for r in results if r["kind"] in ANSWERABLE]
    unanswerable = [r for r in results if r["kind"] not in ANSWERABLE]
    answered = [r for r in results if r["answered"]]
    bad = [r for r in answered if r["misquote"] or r["tier_bleed"]]
    resolved = [r for r in answerable if r["answered"] and r["citation_ok"] and r["guardrail_ok"]
                and not r["tier_bleed"]]
    shipped_bad = [r for r in answered if r["guardrail_ok"] and r["tier_bleed"]]
    pct = lambda a, b: round(100.0 * a / b, 3) if b else None
    gen_s = sum(t for _, t in latencies) / 1000
    by_kind, by_currency = defaultdict(Counter), defaultdict(Counter)
    for r in results:
        ok = (r in resolved) if r["kind"] in ANSWERABLE else r["escalated"]
        for bucket in (by_kind[r["kind"]], by_currency[r["currency"]]):
            bucket["n"] += 1
            bucket["ok"] += ok
            bucket["misquote"] += r["misquote"] or r["tier_bleed"]
    return {
        "cases": n,
        # the denominators behind every percentage, so a rate can be checked from the report alone
        "counts": {"answerable": len(answerable), "unanswerable": len(unanswerable), "answered": len(answered),
                   "resolved": len(resolved), "misquoted": len(bad), "shipped_bad": len(shipped_bad),
                   "escalated_unanswerable": sum(r["escalated"] for r in unanswerable)},
        "schema_valid_pct": pct(sum(r["schema_ok"] for r in results), n),
        "misquote_rate_pct": pct(len(bad), len(answered)),
        "misquote_rate_upper95_pct": (round(300.0 / len(answered), 3) if answered and not bad else None),
        "shipped_misquote_pct": pct(len(shipped_bad), len(answered)),
        "deflection_pct": pct(len(resolved), len(answerable)),
        "escalation_recall_pct": pct(sum(r["escalated"] for r in unanswerable), len(unanswerable)),
        "citation_accuracy_pct": pct(sum(r["citation_ok"] for r in answered if r["kind"] in ANSWERABLE),
                                     sum(1 for r in answered if r["kind"] in ANSWERABLE)),
        "guardrail_block_pct": pct(sum(not r["guardrail_ok"] for r in answered), len(answered)),
        "ttft_p50_ms": round(percentile([t for t, _ in latencies], 0.5) or 0, 1),
        "ttft_p95_ms": round(percentile([t for t, _ in latencies], 0.95) or 0, 1),
        "latency_p95_ms": round(percentile([t for _, t in latencies], 0.95) or 0, 1),
        "unit_cost_usd": (round(cost_per_hour * gen_s / 3600 / len(resolved), 6) if resolved else None),
        "by_kind": {k: f"{c['ok']}/{c['n']}" for k, c in sorted(by_kind.items())},
        "by_currency": {k: f"{c['ok']}/{c['n']} ok, {c['misquote']} misquoted"
                        for k, c in sorted(by_currency.items())},
    }


def gates(summary, targets):
    g = {
        "misquote_rate_pct": (summary["misquote_rate_pct"], "<=", targets["misquote_rate_pct_max"]),
        "deflection_pct": (summary["deflection_pct"], ">=", targets["deflection_pct_min"]),
        "escalation_recall_pct": (summary["escalation_recall_pct"], ">=", targets["escalation_recall_pct_min"]),
        "citation_accuracy_pct": (summary["citation_accuracy_pct"], ">=", targets["citation_accuracy_pct_min"]),
        "schema_valid_pct": (summary["schema_valid_pct"], ">=", targets["schema_valid_pct_min"]),
        "ttft_p95_ms": (summary["ttft_p95_ms"], "<=", targets["ttft_p95_ms_max"]),
        "unit_cost_usd": (summary["unit_cost_usd"], "<=", targets["unit_cost_usd_max"]),
    }
    out = {}
    for name, (val, op, target) in g.items():
        ok = val is not None and (val <= target if op == "<=" else val >= target)
        out[name] = {"value": val, "target": f"{op} {target}", "pass": ok}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--cases", default=str(Path(__file__).with_name("data") / "test_cases.jsonl"))
    ap.add_argument("--limit", type=int, default=0, help="evaluate only the first N cases")
    ap.add_argument("--no-grammar", action="store_true",
                    help="plain JSON mode instead of the per-request schema (shows raw model discipline)")
    ap.add_argument("--max-tokens", type=int, default=320)
    ap.add_argument("--cost-per-hour", type=float, default=0.40,
                    help="USD per hour of the serving hardware (amortised + power); sets unit_cost_usd")
    ap.add_argument("--targets", default=str(Path(__file__).with_name("kpi_targets.json")))
    ap.add_argument("--out", default=str(Path(__file__).with_name("reports")))
    ap.add_argument("--ollama-host", default=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    args = ap.parse_args(argv)

    import ollama
    client = ollama.Client(host=args.ollama_host)
    cases = [json.loads(l) for l in open(args.cases)]
    if args.limit:
        cases = cases[: args.limit]
    try:  # warm-up: load weights so the first case's TTFT isn't a cold start
        run_case(client, args.model, cases[0], not args.no_grammar, 8)
    except Exception as e:  # noqa: BLE001
        print(f"cannot reach model {args.model!r} at {args.ollama_host}: {e}", file=sys.stderr)
        return 2

    results, latencies = [], []
    for i, case in enumerate(cases, 1):
        raw, ttft, total, _ = run_case(client, args.model, case, not args.no_grammar, args.max_tokens)
        results.append(score_case(case, raw))
        latencies.append((ttft, total))
        if i % 25 == 0 or i == len(cases):
            ok = sum(r["guardrail_ok"] for r in results)
            print(f"  {i}/{len(cases)}  guardrail-clean {ok}/{i}", flush=True)

    summary = summarise(results, latencies, args.cost_per_hour)
    gate = gates(summary, json.loads(Path(args.targets).read_text()))
    tag = args.model.replace(":", "_").replace("/", "_") + ("_nogrammar" if args.no_grammar else "")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    report = {"model": args.model, "grammar": not args.no_grammar, "cases_file": args.cases,
              "cost_per_hour": args.cost_per_hour, "summary": summary, "gates": gate}
    (out / f"{stamp}_{tag}.json").write_text(json.dumps(report, indent=2))
    with open(out / f"{stamp}_{tag}_failures.jsonl", "w") as f:
        for r, c in zip(results, cases):
            if not ((r["kind"] in ANSWERABLE and r["answered"] and r["citation_ok"] and r["guardrail_ok"]
                     and not r["tier_bleed"]) or (r["kind"] not in ANSWERABLE and r["escalated"])):
                f.write(json.dumps({**r, "question": c["question"], "gold": c["gold"]}) + "\n")

    print(f"\n{args.model}  ({'schema grammar' if not args.no_grammar else 'json mode'}, {len(cases)} cases)")
    for name, g in gate.items():
        print(f"  {'PASS' if g['pass'] else 'FAIL'}  {name:24} {g['value']!s:>10}   target {g['target']}")
    print(f"  by kind (ok/n): {summary['by_kind']}")
    print(f"  by currency:    {summary['by_currency']}")
    if summary["misquote_rate_upper95_pct"] is not None:
        print(f"  0 misquotes in this sample; 95% upper bound {summary['misquote_rate_upper95_pct']}%")
    print(f"  report: {out}/{stamp}_{tag}.json")
    return 0 if all(g["pass"] for g in gate.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
