"""The BIAN labels the code can write: no outdated names, and training data agrees with extraction."""
import importlib.util
import json
from pathlib import Path
from typing import get_args

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("parse_disclosure", ROOT / "ingestion" / "parse_disclosure.py")
parse_disclosure = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(parse_disclosure)


def test_extraction_labels_drop_the_outdated_names():
    labels = set(get_args(parse_disclosure.BIAN_DOMAINS))
    assert {"Payment Settlement", "Card Financial Settlement"} <= labels
    assert not labels & {"Payment Execution", "CreditCharge Card Financial Settlement"}


def test_training_seed_rules_use_only_extraction_labels():
    rules = json.loads((ROOT / "training" / "seed_rules.json").read_text())["rules"]
    assert {r["bian_domain"] for r in rules} <= set(get_args(parse_disclosure.BIAN_DOMAINS))
