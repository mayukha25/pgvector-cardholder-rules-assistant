"""Coverage exam: real bank questions against real rules, separating search mistakes from model mistakes.

    venv/bin/python training/coverage_exam.py --rules-dump logs/<backup>.sql                 # search + model
    venv/bin/python training/coverage_exam.py --rules-dump logs/<backup>.sql --retrieval-only

Rules and their embeddings come from a pg_dump of core.bank_rulebook; questions are embedded exactly
as the orchestrator does it. Search here is EXACT cosine, so it does not measure what the HNSW index
loses, and no database is needed. Two model runs:
  retrieved  what the service does: top k rules, the 0.70 gate, the model, the guardrail
  oracle     a correct rule is always among the k rules and there is no gate: the model's own errors
The gap between them is the search's share. "Cited an accepted rule" is a lower bound on correct
answers: a different rule can also answer, and nothing here judges completeness (people do).
Exit code 0 = every gate passed, 1 = a gate failed, 2 = setup problem.
"""
import argparse
import json
import math
import sys
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "orchestrator"))
import answer_contract as ac  # noqa: E402

TIERS = {"Axis": "standard_credit", "HDFC": "international_credit"}
FAMILIES = ("fees", "interest", "billing_payments", "limits", "currency", "rewards", "usage_services",
            "lost_fraud", "disputes", "closure_renewal", "grievance", "privacy_definitions")
GATES = {"retrieval_hit_pct": 85.0, "escalation_recall_pct": 95.0}  # staff-pilot exit criteria (plan 9.2)
_ESCAPES = {"t": "\t", "n": "\n", "r": "\r", "\\": "\\"}


def _unescape(value):
    if value == "\\N":
        return None
    out, chars = [], iter(value)
    for c in chars:
        if c == "\\":
            nxt = next(chars, "")
            c = _ESCAPES.get(nxt, nxt)
        out.append(c)
    return "".join(out)


def load_rules(dump):
    """Active, embedded rules from the COPY block of a pg_dump of core.bank_rulebook."""
    rules, columns = [], None
    with open(dump, encoding="utf-8") as f:
        for line in f:
            if line.startswith("COPY core.bank_rulebook ("):
                columns = line.split("(", 1)[1].split(")", 1)[0].split(", ")
            elif columns:
                if line.startswith("\\."):
                    break
                row = {k: _unescape(v) for k, v in zip(columns, line.rstrip("\n").split("\t"))}
                if row.get("retired_at") is None and row.get("embedding"):
                    row["vector"] = _unit(json.loads(row.pop("embedding")))
                    rules.append(row)
    return rules


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def rank(question_vector, rules):
    """(similarity, rule) pairs, closest first."""
    q = _unit(question_vector)
    return sorted(((sum(a * b for a, b in zip(q, r["vector"])), r) for r in rules), key=lambda p: -p[0])


def accepted_ids(case, rules):
    """The gold rules plus any rule with the same text (re-extracted duplicates)."""
    norm = lambda r: " ".join(r["clause_text"].lower().split())
    texts = {norm(r) for r in rules if r["rule_id"] in case["gold"]}
    return {r["rule_id"] for r in rules if norm(r) in texts}


def oracle_rows(case, ranked, accepted, k):
    """k rules that include the best-ranked accepted one, in a fixed pseudo-random position."""
    gold = next(r for _, r in ranked if r["rule_id"] in accepted)
    rows = [r for _, r in ranked if r["rule_id"] not in accepted][: k - 1]
    rows.insert(zlib.crc32(case["id"].encode()) % (len(rows) + 1), gold)
    return rows


def outcome(case, answer, violations, cited_ok):
    escalated = answer is None or answer["action_required"] == ac.ACTION_ESCALATE
    if violations:
        return "blocked"
    if escalated:
        return "escalated"
    if case["expect"] == "escalate":
        return "answered_should_escalate"
    return "cited_accepted_rule" if cited_ok else "cited_other_rule"


def ask(client, model, rows, case):
    tier = TIERS[case["bank"]]
    res = client.chat(model=model, messages=ac.build_messages(rows, case["question"], tier),
                      format=ac.response_schema(rows, tier), options={"temperature": 0, "num_predict": 320},
                      keep_alive="30m")
    answer, violations = ac.parse_answer(res["message"]["content"])
    if answer is not None:
        violations = ac.verify_answer(answer, rows, tier, case["question"])
    return answer, violations


def pct(n, d):
    return round(100.0 * n / d, 1) if d else None


def tally(results, run):
    counts = defaultdict(int)
    for r in results:
        counts[r[run]] += 1
    return dict(counts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules-dump", required=True)
    ap.add_argument("--questions", default=str(ROOT / "training" / "coverage" / "axis_hdfc.jsonl"))
    ap.add_argument("--model", default="rulebook-clerk-v3")
    ap.add_argument("--embed-model", default="nomic-embed-text")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--threshold", type=float, default=0.70)
    ap.add_argument("--ollama-host", default="http://localhost:11434")
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "logs" / "coverage-exam.json"))
    args = ap.parse_args(argv)

    import ollama
    client = ollama.Client(host=args.ollama_host)
    rules = load_rules(args.rules_dump)
    cases = [json.loads(line) for line in open(args.questions, encoding="utf-8") if line.strip()]
    pools = {b: [r for r in rules if r["vendor_id"] == b and r["card_tier"] == t] for b, t in TIERS.items()}
    known = {r["rule_id"] for r in rules}
    missing = sorted({g for c in cases for g in c["gold"]} - known)
    if missing or not all(pools.values()):
        print(f"setup problem: rules not in the dump: {missing[:5]}", file=sys.stderr)
        return 2

    results = []
    for n, case in enumerate(cases, 1):
        pool = pools[case["bank"]]
        vector = client.embeddings(model=args.embed_model, prompt="search_query: " + case["question"])["embedding"]
        ranked = rank(vector, pool)
        r = {**case, "top_score": round(ranked[0][0], 3), "gated": ranked[0][0] < args.threshold}
        accepted = accepted_ids(case, pool)
        if case["expect"] == "answer":
            r["rank"] = next(i for i, (_, x) in enumerate(ranked, 1) if x["rule_id"] in accepted)
        if not args.retrieval_only:
            rows = [x for _, x in ranked[: args.k]]
            if r["gated"]:
                r["retrieved"] = "escalated"
            else:
                answer, violations = ask(client, args.model, rows, case)
                cited = answer and answer.get("bian_rule_id")
                r["retrieved"] = outcome(case, answer, violations, cited in accepted)
                r["retrieved_cited"], r["retrieved_answer"] = cited, answer and answer["plain_english_explanation"]
            if case["expect"] == "answer":
                answer, violations = ask(client, args.model, oracle_rows(case, ranked, accepted, args.k), case)
                cited = answer and answer.get("bian_rule_id")
                r["oracle"] = outcome(case, answer, violations, cited in accepted)
                r["oracle_cited"], r["oracle_answer"] = cited, answer and answer["plain_english_explanation"]
        results.append(r)
        if n % 25 == 0:
            print(f"  {n}/{len(cases)}", file=sys.stderr)

    answerable = [r for r in results if r["expect"] == "answer"]
    unanswerable = [r for r in results if r["expect"] == "escalate"]
    hit = lambda rs, k: pct(sum(r["rank"] <= k for r in rs), len(rs))
    summary = {
        "cases": len(results), "answerable": len(answerable), "unanswerable": len(unanswerable),
        "retrieval_hit_pct_by_k": {k: hit(answerable, k) for k in (1, 2, 4, 8)},
        "retrieval_hit_pct": hit(answerable, args.k),
        "answerable_stopped_by_gate": sum(r["gated"] for r in answerable),
        "unanswerable_stopped_by_gate": sum(r["gated"] for r in unanswerable),
        "by_bank": {b: {"answerable": len(rs), "hit_pct": hit(rs, args.k)}
                    for b in TIERS for rs in [[r for r in answerable if r["bank"] == b]]},
        "by_family": {f: {"answerable": len(rs), "hit_pct": hit(rs, args.k),
                          "unanswerable": sum(r["family"] == f for r in unanswerable)}
                      for f in FAMILIES for rs in [[r for r in answerable if r["family"] == f]]},
    }
    if not args.retrieval_only:
        summary["retrieved_answerable"] = tally(answerable, "retrieved")
        summary["oracle_answerable"] = tally(answerable, "oracle")
        summary["retrieved_unanswerable"] = tally(unanswerable, "retrieved")
        summary["escalation_recall_pct"] = pct(
            sum(r["retrieved"] in ("escalated", "blocked") for r in unanswerable), len(unanswerable))
    gates = {g: {"value": summary[g], "target": f">= {t}", "pass": summary[g] >= t}
             for g, t in GATES.items() if summary.get(g) is not None}
    report = {"model": None if args.retrieval_only else args.model, "k": args.k, "threshold": args.threshold,
              "rules_dump": Path(args.rules_dump).name, "search": "exact cosine", "summary": summary,
              "gates": gates, "results": results}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps({"summary": summary, "gates": gates}, indent=1))
    return 0 if all(g["pass"] for g in gates.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
