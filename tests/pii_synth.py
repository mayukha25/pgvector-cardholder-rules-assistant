"""Synthetic customer questions for testing orchestrator/pii.py (plan task T1.5).

    python3 tests/pii_synth.py            # prints recall and precision

1,000 questions from a fixed seed: 600 contain 1 to 3 made-up personal values, 400 contain none but are full of
numbers the help desk must keep (fees, limits, percentages, dates, card-ending digits, rule ids, PIN codes).
Every value is invented. Card numbers are Luhn-valid test numbers; Aadhaar numbers pass the Verhoeff check; names
come from short lists of common first names and surnames.

This measures the masking rules against formats their author thought of. It does not prove real-world recall:
real chat text is messier. The pilot's scanner (plan task T1.8) and a reviewed sample of real masked questions
are the check for that.
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "orchestrator"))
from pii import _D, _P, luhn_ok, mask, verhoeff_ok  # noqa: E402

SEED = 20261215
FIRST = ["Priya", "Rahul", "Anita", "Suresh", "Kavita", "Arjun", "Meera", "Vikram", "Sunita", "Rohan", "Deepa", "Amit", "Neha",
         "Sanjay", "Pooja", "Karan", "Lakshmi", "Manoj", "Divya", "Ravi", "Shweta", "Nikhil", "Geeta", "Harish", "Isha"]
LAST = ["Sharma", "Verma", "Iyer", "Nair", "Reddy", "Gupta", "Patel", "Singh", "Kulkarni", "Mehta", "Das", "Joshi", "Rao",
        "Bose", "Menon", "Shah", "Chopra", "Banerjee", "Pillai", "Kapoor"]
BANKS = ["okhdfcbank", "oksbi", "ybl", "paytm", "okaxis", "icici", "apl"]
MAILS = ["gmail.com", "yahoo.in", "outlook.com", "rediffmail.com", "company.co.in"]


def luhn_card(rng: random.Random, kind: str) -> str:
    prefix, length = {"visa": ("4", 16), "mc": (str(rng.choice([51, 52, 53, 54, 55])), 16), "amex": (rng.choice(["34", "37"]), 15),
                      "rupay": ("60", 16)}[kind]
    body = prefix + "".join(str(rng.randrange(10)) for _ in range(length - len(prefix) - 1))
    for check in "0123456789":
        if luhn_ok(body + check):
            return body + check
    raise AssertionError


def verhoeff_aadhaar(rng: random.Random) -> str:
    body = str(rng.randrange(2, 10)) + "".join(str(rng.randrange(10)) for _ in range(10))
    for check in "0123456789":
        if verhoeff_ok(body + check):
            return body + check
    raise AssertionError


def card_text(rng):
    kind = rng.choice(["visa", "visa", "mc", "mc", "amex", "rupay"])
    d = luhn_card(rng, kind)
    fmt = rng.choice(["plain", "spaced", "dashed", "plain"])
    if fmt == "plain":
        return d
    sep = " " if fmt == "spaced" else "-"
    groups = [d[:4], d[4:10], d[10:]] if kind == "amex" else [d[i:i + 4] for i in range(0, len(d), 4)]
    return sep.join(groups)


def phone_text(rng):
    n = str(rng.randrange(6, 10)) + "".join(str(rng.randrange(10)) for _ in range(9))
    return rng.choice([n, n, f"{n[:5]} {n[5:]}", f"+91{n}", f"+91 {n}", f"+91-{n[:5]}-{n[5:]}", f"0{n}", f"91{n}", f"({n[:5]}) {n[5:]}"])


def landline_text(rng):
    std = rng.choice(["022", "011", "080", "044", "040"])
    return f"{std}-{rng.randrange(2000000, 9999999)}"


def email_text(rng):
    first, last = rng.choice(FIRST).lower(), rng.choice(LAST).lower()
    return rng.choice([f"{first}.{last}", f"{first}{rng.randrange(10, 99)}", f"{last}_{first[0]}", f"{first}+bank"]) + "@" + rng.choice(MAILS)


def pan_text(rng):
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    s = "".join(rng.choice(letters) for _ in range(3)) + rng.choice("PCHABGJLFT") + rng.choice(letters) + \
        "".join(str(rng.randrange(10)) for _ in range(4)) + rng.choice(letters)
    return s if rng.random() < 0.85 else s.lower()


def aadhaar_text(rng):
    d = verhoeff_aadhaar(rng)
    return rng.choice([d, f"{d[:4]} {d[4:8]} {d[8:]}", f"{d[:4]}-{d[4:8]}-{d[8:]}"])


def make_item(rng, kind):
    """Return (sentence fragment, [(kind, raw value)])."""
    if kind == "card":
        v = card_text(rng)
        return rng.choice(["my card {v} was charged twice", "card number {v}", "I lost card {v}", "charge on {v} looks wrong",
                           "please block {v}", "card no. {v} declined at a shop"]).format(v=v), [("card", v)]
    if kind == "card_typo":  # a card number mistyped by one digit: Luhn fails, still must be masked
        d = luhn_card(rng, "visa")
        bad = d[:-1] + str((int(d[-1]) + rng.randrange(1, 10)) % 10)
        return f"card {bad} is not working", [("number", bad)]
    if kind == "account":
        v = "".join(str(rng.randrange(10)) for _ in range(rng.randrange(9, 17)))
        return rng.choice(["my account no {v}", "a/c {v}", "savings account number: {v}", "acct no {v} linked to the card"]).format(v=v), [("number", v)]
    if kind == "phone":
        v = phone_text(rng)
        return rng.choice(["call me on {v}", "my mobile is {v}", "reach me at {v}", "registered number {v}", "whatsapp {v}"]).format(v=v), [("phone", v)]
    if kind == "landline":
        v = landline_text(rng)
        return f"office number {v}", [("phone", v)]
    if kind == "email":
        v = email_text(rng)
        return rng.choice(["email me at {v}", "my email is {v}", "send the statement to {v}"]).format(v=v), [("email", v)]
    if kind == "upi":
        v = f"{rng.choice(FIRST).lower()}{rng.randrange(1, 99)}@{rng.choice(BANKS)}"
        return rng.choice(["upi id {v} got a cashback", "paid using {v}"]).format(v=v), [("upi", v)]
    if kind == "pan":
        v = pan_text(rng)
        return rng.choice(["my PAN is {v}", "PAN {v} is not updated", "pan card no {v}"]).format(v=v), [("national_id", v)]
    if kind == "aadhaar":
        v = aadhaar_text(rng)
        return rng.choice(["my aadhaar {v}", "aadhaar number {v} for KYC", "uid {v}"]).format(v=v), [("national_id", v)]
    if kind == "secret":
        word = rng.choice(["OTP", "otp", "CVV", "cvv", "PIN", "pin"])
        v = "".join(str(rng.randrange(10)) for _ in range({"CVV": 3, "cvv": 3}.get(word, rng.choice([4, 6]))))
        return rng.choice(["the {w} is {v}", "{w}: {v}", "I got {w} {v} but it failed", "my {w} {v}"]).format(w=word, v=v), [("secret", v)]
    if kind == "dob":
        d, m, y = rng.randrange(1, 29), rng.randrange(1, 13), rng.randrange(1955, 2003)
        v = rng.choice([f"{d:02d}/{m:02d}/{y}", f"{d}-{m}-{y}", f"{d:02d}.{m:02d}.{y}"])
        return rng.choice(["my DOB is {v}", "date of birth {v}", "DOB {v}"]).format(v=v), [("dob", v)]
    if kind == "name":
        first, last = rng.choice(FIRST), rng.choice(LAST)
        style = rng.random()
        if style < 0.55:
            full = f"{first} {last}"
            return rng.choice(["my name is {n}", "I am {n}", "this is {n}", "name: {n}", "Mr {n} here"]).format(n=full), [("name", full)]
        if style < 0.70:
            return f"my {rng.choice(['wife', 'husband', 'son', 'mother', 'friend'])} {first} wants an add-on card", [("name", first)]
        if style < 0.85:  # typed in lower case after a cue
            full = f"{first} {last}".lower()
            return f"my name is {full}", [("name", full)]
        full = f"{first} {last}"  # no cue at all
        return f"{full} here, need help", [("name", full)]
    raise KeyError(kind)


PII_KINDS = ["card", "card", "card_typo", "account", "phone", "phone", "landline", "email", "upi", "pan", "aadhaar", "secret", "secret", "dob", "name", "name"]
TAILS = ["Why?", "What should I do?", "Can you check?", "Please help.", "Is this normal?", "How long will it take?", ""]


def clean_question(rng):
    return rng.choice([
        "What is the annual fee for the card, is it Rs {a} or waived above Rs {b} spend?",
        "Interest is {p}% per month, so what is the yearly rate on Rs {a}?",
        "My statement date is {d} {m} 2026, when is the payment due?",
        "The card ending {e} shows a charge of Rs {a}. Is {p}% GST applied?",
        "Can I convert a Rs {a} purchase into {n} month EMI? What is the processing fee?",
        "What is the cash advance limit of Rs {a} and the fee of {p}%?",
        "Which rule R-{r} applies to foreign currency markup of {p}%?",
        "What is the PIN code requirement for a branch visit, my area code is {z}?",
        "I paid Rs {a} on {d} {m}, it should clear within {n} days, right?",
        "Is the joining fee Rs {a} plus GST, and the late fee Rs {b} after {n} days?",
        "Reward points: {n} points per Rs 150, capped at {a} points a month?",
        "Credit limit is Rs {a}; can I get it raised to Rs {b}?",
        "Lounge access: {n} visits per quarter, minimum spend Rs {b}?",
    ]).format(a=f"{rng.randrange(100, 9999999):,}".replace(",", rng.choice([",", ""])), b=rng.randrange(1000, 500000),
              p=rng.choice(["1.99", "3.49", "18", "3.6", "2.5", "40"]), d=rng.randrange(1, 29),
              m=rng.choice(["January", "March", "June", "September", "December"]), e=rng.randrange(1000, 9999),
              n=rng.choice([3, 6, 9, 12, 24, 30, 50]), r=rng.randrange(1000, 9999), z=rng.randrange(100000, 999999))


def generate(n_total: int = 1000, n_pii: int = 600):
    rng = random.Random(SEED)
    rows = []  # (question, [(kind, raw)])
    for _ in range(n_pii):
        parts, items = [], []
        for kind in rng.sample(PII_KINDS, rng.choice([1, 1, 2, 2, 3])):
            frag, it = make_item(rng, kind)
            parts.append(frag)
            items += it
        text = ", ".join(parts)
        rows.append(((text[0].upper() + text[1:] + ". " + rng.choice(TAILS)).strip(), items))
    for _ in range(n_total - n_pii):
        rows.append((clean_question(rng), []))
    rng.shuffle(rows)
    return rows


def survives(raw: str, masked: str) -> bool:
    """True if the raw value, or its digits, is still visible in the masked text."""
    if raw in masked:
        return True
    digits = re.sub(r"\D", "", raw)
    return len(digits) >= 4 and digits in re.sub(r"\D", "", masked)


def evaluate(rows=None):
    rows = rows or generate()
    per = {}                # kind -> [found, total]
    leaks = []              # (question, kind, raw)
    clean_changed, clean_n, masks_on_clean, masks_total = [], 0, 0, 0
    for question, items in rows:
        r = mask(question)
        masks_total += sum(r.counts.values())
        if not items:
            clean_n += 1
            if r.text != question:
                clean_changed.append((question, r.text))
                masks_on_clean += sum(r.counts.values())
        for kind, raw in items:
            per.setdefault(kind, [0, 0])
            per[kind][1] += 1
            if survives(raw, r.text):
                leaks.append((question, kind, raw))
            else:
                per[kind][0] += 1
    precision = 1 - masks_on_clean / masks_total if masks_total else 1.0
    return dict(per_kind=per, leaks=leaks, clean_n=clean_n, clean_changed=clean_changed, precision=precision,
                masks_total=masks_total, masks_on_clean=masks_on_clean, questions=len(rows))


def report() -> str:
    e = evaluate()
    lines = [f"{e['questions']} synthetic questions ({sum(t for _, t in e['per_kind'].values())} personal values, {e['clean_n']} without any)", ""]
    lines.append(f"{'kind':<12}{'values':>8}{'masked':>8}{'recall':>9}")
    for k in sorted(e["per_kind"]):
        f, t = e["per_kind"][k]
        lines.append(f"{k:<12}{t:>8}{f:>8}{f / t:>9.1%}")
    tf = sum(f for f, _ in e["per_kind"].values()); tt = sum(t for _, t in e["per_kind"].values())
    lines.append(f"{'all':<12}{tt:>8}{tf:>8}{tf / tt:>9.1%}")
    lines.append("")
    lines.append(f"precision: {e['precision']:.2%} of {e['masks_total']} masks were on real personal data "
                 f"({e['masks_on_clean']} masks fell on the {e['clean_n']} questions with none; {len(e['clean_changed'])} of them were changed)")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
