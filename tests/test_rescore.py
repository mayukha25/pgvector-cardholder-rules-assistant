"""training/rescore.py: the frozen exam re-scored with the current guardrail reproduces the report's figures."""
import json
from pathlib import Path

import rescore

FROZEN = Path(__file__).resolve().parent.parent / "training" / "reports" / "frozen"


def _run(run, tmp_path):
    out = tmp_path / "r.json"
    code = rescore.main(["--report", str(FROZEN / f"{run}.json"),
                         "--failures", str(FROZEN / f"{run}_failures.jsonl"), "--out", str(out)])
    return code, json.loads(out.read_text())


def test_v3_rescore_gives_the_reported_deflection(tmp_path):
    code, r = _run("20261127-060813_rulebook-clerk-v3", tmp_path)
    assert code == 0
    assert r["original_summary"]["deflection_pct"] == 91.736
    assert r["summary"]["deflection_pct"] == 99.587          # the training report's 99.6%
    assert r["summary"]["misquote_rate_pct"] == 0.206         # relaxing a rule must not hide a misquote
    assert r["summary"]["shipped_misquote_pct"] == 0.0
    assert len(r["cases_changed"]) == 38                      # "38 correct answers blocked"


def test_v2_still_leaks_tiers_after_the_rescore(tmp_path):
    code, r = _run("20261127-063132_rulebook-clerk-v2", tmp_path)
    assert code == 0 and r["summary"]["misquote_rate_pct"] == 26.598


def test_incomplete_failures_file_is_refused(tmp_path):
    f = tmp_path / "f.jsonl"
    lines = (FROZEN / "20261127-060813_rulebook-clerk-v3_failures.jsonl").read_text().splitlines()
    f.write_text("\n".join(lines[:-1]) + "\n")
    code = rescore.main(["--report", str(FROZEN / "20261127-060813_rulebook-clerk-v3.json"),
                         "--failures", str(f), "--out", str(tmp_path / "x.json")])
    assert code == 2
