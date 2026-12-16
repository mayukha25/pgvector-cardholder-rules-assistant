"""Mask personal data in customer text before it is stored or embedded (plan task T1.5, register item B-04).

    from pii import mask
    result = mask("My card 4111 1111 1111 1111, call me on 98765 43210")
    result.text    # "My card [CARD], call me on [PHONE]"
    result.counts  # {"card": 1, "phone": 1}

A pure function: no model, no network, no state. It never returns or logs the original values, only the
masked text and how many of each kind it found. Running it on already-masked text changes nothing.

What it masks:      card numbers (checked with the Luhn test), other long digit strings (account numbers and
                    mistyped cards), account numbers after a cue such as "account no", phone numbers (Indian
                    mobile and landline, international with +), e-mail addresses, UPI handles, Aadhaar, PAN,
                    passport, voter id and driving-licence numbers after a cue, one-time passwords, CVV, PIN and
                    password digits after a cue, dates of birth after a cue, and names after a cue.
What it keeps:      amounts, percentages, dates, years, fee figures, rule ids and a card's last four digits
                    when the customer writes only those, because the help desk's answers depend on them.
Known limits:       names are found only after a cue ("my name is ...", "Mr ...", "my wife ..."); a name written
                    on its own is not found. Digits spelled out in words, or broken up with other text, are not
                    found. A person's address is not masked. The privacy review should treat this as a first
                    layer: the scanner of plan task T1.8 looks for what slips through.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------------------------- checksums
_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


# ------------------------------------------------------------------------------------------------ result
@dataclass
class MaskResult:
    text: str
    counts: dict = field(default_factory=dict)

    @property
    def found(self) -> bool:
        return bool(self.counts)


# ---------------------------------------------------------------------------------------------- patterns
# Cue-based patterns replace only the value group; the cue words stay so the question keeps its meaning.
_ACCOUNT = re.compile(r"(?i)\b(?:a/c|acct?\.?|account)\s*(?:no\.?|number|num|#)?\s*[:\-]?\s*(\d[\d \-]{7,20}\d)(?!\d)")
_SECRET = re.compile(r"(?i)\b(?:cvv2?|cvc|otp|one[- ]time[- ]password|pin(?!\s*code)|passcode|password)\b[^\d\n]{0,14}?(?<!\d)(\d{3,8})(?!\d)")
_DOB = re.compile(r"(?i)\b(?:dob|d\.o\.b\.?|date of birth|born on|birthday)\b(?:\s+(?:is|was))?\W{0,6}"
                  r"(\d{1,2}[/\-. ]\d{1,2}[/\-. ]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?[ -][A-Za-z]{3,9}[ ,\-]+\d{2,4})")
_DOC_ID = re.compile(r"(?i)\b(?:passport|voter(?:\s*id)?|epic|driving\s+licen[cs]e|dl)\b[^\w\n]{0,4}(?:no\.?|number|id)?[^\w\n]{0,4}([A-Z0-9][A-Z0-9\- ]{5,17}[A-Z0-9])")
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?![\w-])")
_UPI = re.compile(r"(?<![\w.@-])[\w.\-]{2,64}@[A-Za-z][A-Za-z0-9]{1,30}(?![\w@-])(?!\.\w)")
_AADHAAR = re.compile(r"(?<!\d)([2-9]\d{3}[ \-]?\d{4}[ \-]?\d{4})(?!\d)")
_AADHAAR_CUE = re.compile(r"(?i)(aadhaar|aadhar|uidai|\buid\b)[^\d]{0,20}$")
_PAN = re.compile(r"(?i)\b[A-Z]{3}[PCHABGJLFT][A-Z]\d{4}[A-Z]\b")
# 12 to 19 digits, either unbroken or grouped like a card (4-4-4-4, 4-6-5, 4-4-4-4-3); two separate numbers are never joined
_LONG_DIGITS = re.compile(r"(?<!\d)(?:\d{12,19}|\d{4}(?:[ \-]\d{4}){2,3}(?:[ \-]\d{1,3})?|\d{4}[ \-]\d{6}[ \-]\d{4,5})(?!\d)")
_PHONE_INTL = re.compile(r"(?<![\w+])(?:\+|00)\s?\(?\d{1,3}\)?[ \-]?\d(?:[ \-]?\d){7,12}(?!\d)")
_PHONE_IN = re.compile(r"(?<![\d.,])(?:(?:\+?91|0)[ \-]?)?\(?[6-9]\d{4}\)?[ \-]?\d{5}(?!\d)")
_LANDLINE = re.compile(r"(?<![\d.,])0\d{2,4}[ \-]?\d{6,8}(?!\d)")

_CUE = (r"(?:my\s+name\s+is|my\s+name's|name\s*[:\-]|i\s+am|i'm|this\s+is|"
        r"mr\.?|mrs\.?|ms\.?|miss|dr\.?|shri|smt\.?|sri|"
        r"my\s+(?:wife|husband|son|daughter|mother|father|mom|dad|brother|sister|friend|colleague|boss|manager|"
        r"spouse|partner|uncle|aunt|cousin|nephew|niece)(?:\s+(?:is|named|called))?)")
_NAME_TOKEN = r"(?-i:[A-Z][a-zA-Z'\-]{1,24})"
_NAME = re.compile(rf"(?i:\b{_CUE})\s+({_NAME_TOKEN}(?:\s+{_NAME_TOKEN}){{0,2}})\b")
_NAME_LOWER = re.compile(r"(?i:\b(?:my\s+name\s+is|my\s+name's|name\s*:))\s+([a-z][a-z'\-]{1,24}(?:\s+[a-z][a-z'\-]{1,24})?)\b")
_COMMON = set("""a an the not on in at is was spelled misspelled wrong incorrect missing different printed written correct right same also already
only just still too and or but so because for to of with from by as it this that these those there here what why how when where who which my your
our their his her its can could will would should may might must do does did has have had be been being are am please pls kindly thanks thank hi
hello very really name card bank account""".split())
_NOT_NAMES = {"The", "Not", "Very", "Still", "Also", "Just", "Unable", "Sure", "Here", "There", "Fine", "Good", "Happy",
              "Sorry", "Interested", "Confused", "Worried", "Concerned", "Please", "Aware", "Having", "Facing",
              "Calling", "Writing", "Asking", "Trying", "Looking", "Getting", "Wondering", "Using", "Holding", "Paying",
              "Card", "Credit", "Debit", "Bank", "Customer", "Account", "Platinum", "Gold", "Silver", "Premium", "Regalia",
              "Axis", "Hdfc", "HDFC", "Sbi", "SBI", "Icici", "ICICI", "Indian", "India", "Mumbai", "Delhi", "Bangalore"}


def _sub_group(pattern: re.Pattern, text: str, placeholder: str, kind: str, counts: dict, check=None) -> str:
    """Replace only capture group 1 of each match (the value), keeping the cue words in front of it."""
    def repl(m: re.Match) -> str:
        value = m.group(1)
        if check and not check(m):
            return m.group(0)
        counts[kind] = counts.get(kind, 0) + 1
        s = m.start(1) - m.start(0)
        return m.group(0)[:s] + placeholder + m.group(0)[s + len(value):]
    return pattern.sub(repl, text)


def _sub_all(pattern: re.Pattern, text: str, placeholder: str, kind: str, counts: dict, check=None) -> str:
    def repl(m: re.Match) -> str:
        if check and not check(m):
            return m.group(0)
        counts[kind] = counts.get(kind, 0) + 1
        return placeholder
    return pattern.sub(repl, text)


def _name_check(m: re.Match) -> bool:
    first = m.group(1).split()[0]
    cue = m.group(0)[:m.start(1) - m.start(0)].strip().lower()
    if first in _NOT_NAMES:
        return False
    if cue in ("i am", "i'm", "this is") and re.search(r"(?:ing|ed)$", first):
        return False
    return True


def _name_sub(text: str, counts: dict) -> str:
    def repl(m: re.Match) -> str:
        if not _name_check(m):
            return m.group(0)
        tokens = m.group(1).split()
        keep = []  # trailing words that are not names ("My name is Priya Sharma And ...") stay
        for t in tokens:
            if t in _NOT_NAMES:
                break
            keep.append(t)
        if not keep:
            return m.group(0)
        counts["name"] = counts.get("name", 0) + 1
        s = m.start(1) - m.start(0)
        rest = " ".join(tokens[len(keep):])
        return m.group(0)[:s] + "[NAME]" + ((" " + rest) if rest else "")
    return _NAME.sub(repl, text)


def _name_lower_sub(text: str, counts: dict) -> str:
    """Lower-case names right after "my name is" or "name:", up to two words, stopping at the first common word."""
    def repl(m: re.Match) -> str:
        tokens = m.group(1).split()
        keep = []
        for t in tokens:
            if t.lower() in _COMMON:
                break
            keep.append(t)
        if not keep:
            return m.group(0)
        counts["name"] = counts.get("name", 0) + 1
        s = m.start(1) - m.start(0)
        rest = " ".join(tokens[len(keep):])
        return m.group(0)[:s] + "[NAME]" + ((" " + rest) if rest else "")
    return _NAME_LOWER.sub(repl, text)


def mask(text: str) -> MaskResult:
    """Return the text with personal data replaced by [KIND] markers, and how many of each kind were found."""
    if not text:
        return MaskResult(text or "", {})
    counts: dict = {}
    t = text
    # 1. e-mail and UPI first: they can contain digits that later rules would mistake for numbers
    t = _sub_all(_EMAIL, t, "[EMAIL]", "email", counts)
    t = _sub_all(_UPI, t, "[UPI]", "upi", counts)
    # 2. values that follow a cue word
    t = _sub_group(_ACCOUNT, t, "[NUMBER]", "number", counts)
    t = _sub_group(_SECRET, t, "[SECRET]", "secret", counts)
    t = _sub_group(_DOB, t, "[DOB]", "dob", counts)
    t = _sub_group(_DOC_ID, t, "[ID]", "national_id", counts, check=lambda m: any(c.isdigit() for c in m.group(1)))
    # 3. national ids, phone numbers and cards
    t = _sub_all(_PAN, t, "[ID]", "national_id", counts)
    t = _sub_group(_AADHAAR, t, "[ID]", "national_id", counts,
                   check=lambda m: verhoeff_ok(_digits(m.group(1))) or bool(_AADHAAR_CUE.search(m.string[max(0, m.start() - 30):m.start()])))
    # phone numbers before long digit strings, so "+91 98765 43210" is a phone and not a 12-digit number
    t = _sub_all(_PHONE_INTL, t, "[PHONE]", "phone", counts)
    t = _sub_all(_PHONE_IN, t, "[PHONE]", "phone", counts)
    t = _sub_all(_LANDLINE, t, "[PHONE]", "phone", counts)
    def long_digits(m: re.Match) -> str:
        d = _digits(m.group(0))
        if len(d) < 12:
            return m.group(0)
        kind, mark = ("card", "[CARD]") if 13 <= len(d) <= 19 and luhn_ok(d) else ("number", "[NUMBER]")
        counts[kind] = counts.get(kind, 0) + 1
        return mark
    t = _LONG_DIGITS.sub(long_digits, t)
    # 4. names after a cue
    t = _name_sub(t, counts)
    t = _name_lower_sub(t, counts)
    return MaskResult(t, counts)


def mask_text(text: str) -> str:
    return mask(text).text
