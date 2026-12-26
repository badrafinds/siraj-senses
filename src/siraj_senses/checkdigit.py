"""Check digits: an identifier carries a checksum of itself.

Identifiers are not arithmetic (fusion refuses them as numeric
slots), but most issued identifiers embed redundancy on purpose:
one or two characters computed from the rest, so a misread digit
almost always turns a valid identifier into an invalid one instead
of a different valid one. That makes the checksum a third encoding
channel beside the senses and the human read-back:

* Luhn (mod 10; cards, IMEI): catches every single-digit
  substitution and almost every adjacent transposition -- the
  known blind spot is 09 <-> 90. A random wrong string still
  passes about 1 time in 10.
* GS1 (EAN-8/13, UPC-A, GTIN-14, ISBN-13): weights 3,1 from the
  right; same ~1/10 false-pass class as Luhn.
* ISBN-10 (mod 11, check may be X): catches every single-digit
  error and every adjacent transposition; ~1/11 false pass.
* IBAN (ISO 7064 MOD 97-10): catches every single-character error
  and every transposition; ~1/97 false pass.

Invented combination -- checksum tie-break, capped evidence:
when senses disagree on an identifier, readings that fail their
own checksum are eliminated deterministically (a failing reading
cannot be the issued identifier, assuming the scheme is right),
but a passing reading is only *well-formed*, never proven real,
correct, or the one the human meant -- exactly like reconcile.py
labels passing arithmetic printed redundancy, not corroboration.
So `checksum_tiebreak` can narrow candidates and name the
survivor, but it never confirms: at high stakes the read-back
still runs, now with fewer readings to produce.

Stdlib only, deterministic, no model. Validation only: this
module never computes a check digit for a partial identifier,
so it cannot mint a well-formed number out of a fragment.
"""
import re

_SCHEMES = ("luhn", "gs1", "isbn10", "isbn13", "iban")
_FALSE_PASS = {"luhn": "about 1 in 10", "gs1": "about 1 in 10",
               "isbn13": "about 1 in 10", "isbn10": "about 1 in 11",
               "iban": "about 1 in 97"}
_CATCHES = {
    "luhn": "every single-digit substitution, almost every "
            "adjacent transposition (09<->90 slips through)",
    "gs1": "every single-digit substitution, most adjacent "
           "transpositions (digits differing by 5 slip through)",
    "isbn13": "every single-digit substitution, most adjacent "
              "transpositions (digits differing by 5 slip through)",
    "isbn10": "every single-digit error and every adjacent "
              "transposition",
    "iban": "every single-character error and every transposition",
}


def _clean(value):
    if not isinstance(value, str):
        raise ValueError(f"identifier must be a string, got "
                         f"{type(value).__name__}")
    return re.sub(r"[\s\-]", "", value).upper()


def _digits(text, scheme):
    if not text.isdigit():
        raise ValueError(f"{scheme} identifier must be digits "
                         f"(spaces/hyphens ok), got {text!r}")
    return [int(c) for c in text]


def _luhn_ok(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _gs1_ok(digits):
    total = sum(d * (3 if i % 2 == 1 else 1)
                for i, d in enumerate(reversed(digits)))
    return total % 10 == 0


def _isbn10_ok(text):
    if len(text) != 10 or not text[:9].isdigit() \
            or not (text[9].isdigit() or text[9] == "X"):
        raise ValueError(f"isbn10 must be 9 digits + digit/X, "
                         f"got {text!r}")
    vals = [int(c) for c in text[:9]] + [10 if text[9] == "X"
                                         else int(text[9])]
    return sum(v * (10 - i) for i, v in enumerate(vals)) % 11 == 0


def _iban_ok(text):
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", text):
        raise ValueError("iban must be 2-letter country + 2 check "
                         f"digits + 11-30 alphanumerics, got {text!r}")
    rearranged = text[4:] + text[:4]
    numeric = "".join(str(int(c, 36)) if c.isalpha() else c
                      for c in rearranged)
    # Country-specific length is NOT checked (no table to fake
    # from); structure + MOD 97-10 only, and the result says so.
    return int(numeric) % 97 == 1


def identifier_check(value, scheme):
    """Validate an identifier's own check digit(s).

    Returns valid True/False plus what the scheme can and cannot
    prove. Malformed input (wrong alphabet/length for the scheme)
    raises ValueError -- a shape error is not a checksum failure
    and must not be reported as one. A pass means well-formed
    only: never real, never authorised, never corroboration."""
    if scheme not in _SCHEMES:
        raise ValueError(f"scheme must be one of {_SCHEMES}, "
                         f"got {scheme!r}")
    text = _clean(value)
    if scheme == "luhn":
        digits = _digits(text, scheme)
        if not 8 <= len(digits) <= 19:
            raise ValueError(f"luhn identifier length must be "
                             f"8-19 digits, got {len(digits)}")
        valid = _luhn_ok(digits)
    elif scheme in ("gs1", "isbn13"):
        digits = _digits(text, scheme)
        allowed = (13,) if scheme == "isbn13" else (8, 12, 13, 14)
        if len(digits) not in allowed:
            raise ValueError(f"{scheme} length must be one of "
                             f"{allowed}, got {len(digits)}")
        valid = _gs1_ok(digits)
    elif scheme == "isbn10":
        valid = _isbn10_ok(text)
    else:
        valid = _iban_ok(text)
    out = {"scheme": scheme, "value": text, "valid": valid,
           "well_formed_only": True,
           "catches": _CATCHES[scheme],
           "false_pass": _FALSE_PASS[scheme],
           "note": "passing proves well-formed only -- not real, "
                   "not authorised, not independent corroboration"
                   if valid else
                   "fails its own checksum: as read, this cannot "
                   "be the issued identifier (if the scheme is "
                   "right) -- a digit was misread or mistyped"}
    if scheme == "iban":
        out["unchecked"] = ["country_specific_length"]
    return out


def checksum_tiebreak(candidates, scheme):
    """Narrow disagreeing identifier readings by their checksums.

    Failing readings are eliminated (deterministic: they cannot
    be the issued identifier under this scheme). Passing readings
    survive but are NOT confirmed -- capped evidence, like
    reconcile's printed redundancy. `decisive` only means exactly
    one reading survived; the read-back / a second sense still
    decides truth, especially at high stakes. Malformed readings
    are eliminated as shape errors, named separately, because
    OCR dropping a character is a different fault than a digit
    substitution."""
    if scheme not in _SCHEMES:
        raise ValueError(f"scheme must be one of {_SCHEMES}, "
                         f"got {scheme!r}")
    if not candidates:
        raise ValueError("candidates must be a non-empty list")
    survivors, eliminated, malformed = [], [], []
    for cand in candidates:
        try:
            result = identifier_check(cand, scheme)
        except ValueError as e:
            malformed.append({"value": cand, "error": str(e)})
            continue
        (survivors if result["valid"] else eliminated).append(
            result["value"])
    decisive = len(survivors) == 1 and bool(eliminated or malformed)
    return {"scheme": scheme, "survivors": survivors,
            "eliminated": eliminated, "malformed": malformed,
            "decisive": decisive, "confirmed": False,
            "false_pass": _FALSE_PASS[scheme],
            "note": "checksum eliminates, never confirms: a "
                    "survivor is well-formed only (false pass "
                    f"{_FALSE_PASS[scheme]}); confirm by read-back "
                    "or an independent sense before acting"}
