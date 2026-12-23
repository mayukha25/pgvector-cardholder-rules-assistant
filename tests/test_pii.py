"""Tests for orchestrator/pii.py (plan task T1.5). Synthetic data only; every value is invented."""
import pytest

import pii_synth
from pii import luhn_ok, mask, mask_text, verhoeff_ok


def test_checksum_vectors():
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")
    assert verhoeff_ok("2363") and not verhoeff_ok("2364")  # the published Verhoeff example, 236 + check digit 3


@pytest.mark.parametrize("text,expected", [
    ("My card 4111 1111 1111 1111 was charged twice", "My card [CARD] was charged twice"),
    ("card 4111-1111-1111-1111 declined", "card [CARD] declined"),
    ("card 4111111111111111.", "card [CARD]."),
    ("amex 3782 822463 10005 lost", "amex [CARD] lost"),
    ("call 98765 43210 now", "call [PHONE] now"),
    ("call +91-98765-43210 now", "call [PHONE] now"),
    ("call 09876543210 now", "call [PHONE] now"),
    ("mail rahul.k+bank@gmail.com please", "mail [EMAIL] please"),
    ("upi rahul@okhdfcbank. thanks", "upi [UPI]. thanks"),
    ("PAN ABCPE1234F is wrong", "PAN [ID] is wrong"),
    ("OTP is 482913", "OTP is [SECRET]"),
    ("my CVV 123", "my CVV [SECRET]"),
    ("a/c no 1234567890", "a/c no [NUMBER]"),
    ("My name is Priya Sharma and I need help", "My name is [NAME] and I need help"),
    ("my wife Anita wants a card", "my wife [NAME] wants a card"),
    ("DOB is 12/03/1985", "DOB is [DOB]"),
])
def test_masks_the_value_and_keeps_the_question(text, expected):
    assert mask_text(text) == expected


@pytest.mark.parametrize("text", [
    "Is the annual fee Rs 2,500, or waived above Rs 1,00,000 spend?",
    "Interest is 3.49% per month on Rs 50000, so what is the yearly rate?",
    "My statement date is 15 December 2026 and the card ends 4417.",
    "What is the PIN code requirement for a branch visit, my area code is 400001?",
    "Can I convert Rs 12000 into 12 month EMI?",
    "Which rule R-1234 covers the 3.5% foreign currency markup?",
    "I am 25 years old, can I get a card?",
    "I am Interested in the Regalia card",
    "I am unable to pay on time",
    "My name is spelled wrong on the card",
    "The account number is not visible on the app",
    "Is there a pin on the card or only a signature?",
    "This is urgent, my card was blocked at 10:30 on 14/12/2026",
    "Credit limit 5,00,000 and cash limit 1,50,000",
])
def test_ordinary_questions_are_left_alone(text):
    assert mask_text(text) == text


def test_result_carries_counts_but_never_the_values():
    r = mask("Card 4111 1111 1111 1111, mobile 98765 43210, mail a.b@gmail.com")
    assert r.counts == {"email": 1, "card": 1, "phone": 1}
    assert "4111" not in repr(r) and "98765" not in repr(r) and "gmail" not in repr(r)
    assert r.found and not mask("What is the late fee?").found


def test_idempotent_and_safe_on_empty():
    for q, _ in pii_synth.generate():
        once = mask_text(q)
        assert mask_text(once) == once
    assert mask("").text == "" and mask(None).text == ""


def test_documented_limits_hold():
    """Things the module says it does not catch. If one starts being caught, update the docstring."""
    assert mask_text("Priya Sharma here, need help") == "Priya Sharma here, need help"      # a name with no cue
    assert mask_text("card four one one one one one one one") == "card four one one one one one one one"  # spelled digits
    assert mask_text("12 MG Road, Pune") == "12 MG Road, Pune"                              # addresses


# ------------------------------------------------------------------------------ the 1,000-question set
@pytest.fixture(scope="module")
def evaluation():
    return pii_synth.evaluate()


def test_no_card_number_survives_in_1000_synthetic_questions(evaluation):
    assert evaluation["questions"] == 1000
    card_like = [l for l in evaluation["leaks"] if l[1] in ("card", "number")]
    assert card_like == [], card_like[:3]
    assert evaluation["per_kind"]["card"][1] > 100  # the set really does contain cards


def test_recall_and_precision(evaluation):
    per = evaluation["per_kind"]
    for kind, (found, total) in per.items():
        recall = found / total
        if kind == "name":
            assert recall >= 0.85, f"names {recall:.1%}"   # names without a cue are not found (see the module docstring)
        else:
            assert recall >= 0.99, f"{kind} {recall:.1%}"
    assert evaluation["precision"] >= 0.99
    assert evaluation["clean_changed"] == [], evaluation["clean_changed"][:3]


def test_the_report_prints():
    text = pii_synth.report()
    assert "recall" in text and "precision" in text
