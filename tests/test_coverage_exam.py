"""training/coverage_exam.py: dump parsing, ranking, the oracle evidence and the question file."""
import json
from pathlib import Path

import coverage_exam as ce

QUESTIONS = Path(__file__).resolve().parent.parent / "training" / "coverage" / "axis_hdfc.jsonl"


def rule(rule_id, text, vector):
    return {"rule_id": rule_id, "clause_text": text, "vector": vector}


def test_load_rules_reads_the_copy_block_and_skips_retired(tmp_path):
    dump = tmp_path / "d.sql"
    dump.write_text("COPY core.bank_rulebook (rule_id, clause_text, embedding, retired_at) FROM stdin;\n"
                    "A\tline one\\nline two\t[3,4]\t\\N\n"
                    "B\told\t[1,0]\t2026-11-28\n\\.\n")
    rules = ce.load_rules(dump)
    assert [r["rule_id"] for r in rules] == ["A"]
    assert rules[0]["clause_text"] == "line one\nline two" and rules[0]["vector"] == [0.6, 0.8]


def test_duplicates_of_a_gold_rule_are_accepted():
    pool = [rule("A", "Fee is  Rs. 500", [1, 0]), rule("B", "fee is rs. 500", [0, 1]), rule("C", "other", [1, 1])]
    assert ce.accepted_ids({"gold": ["A"]}, pool) == {"A", "B"}


def test_oracle_rows_always_contain_an_accepted_rule():
    pool = [rule(i, i, [1, n]) for n, i in enumerate("ABCDEF")]
    ranked = ce.rank([1, 0], pool)
    for case_id in ("C001", "C002", "C003"):
        rows = ce.oracle_rows({"id": case_id}, ranked, {"F"}, 4)
        assert len(rows) == 4 and "F" in [r["rule_id"] for r in rows]


def test_question_file_is_well_formed():
    cases = [json.loads(line) for line in QUESTIONS.read_text().splitlines()]
    assert len({c["id"] for c in cases}) == len(cases)
    assert all(c["bank"] in ce.TIERS and bool(c["gold"]) == (c["expect"] == "answer") for c in cases)
    covered = {c["family"] for c in cases if c["expect"] == "answer"}
    assert covered == set(ce.FAMILIES)
