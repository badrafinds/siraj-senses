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
* Verhoeff (dihedral group D5; Aadhaar, SNOMED CT) and Damm
  (totally anti-symmetric quasigroup): group-table schemes that
  catch every single-digit error AND every adjacent transposition
  with one decimal digit -- the 09<->90 swap Luhn misses, and most
  twin (aa->bb) and jump-transposition (abc->cba) errors weighted
  sums miss entirely (their weights repeat every two positions, so
  a jump swap changes nothing). Still ~1/10 false pass: which
  typos they notice differs, how often a random string passes
  does not.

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

_SCHEMES = ("luhn", "gs1", "isbn10", "isbn13", "iban",
            "verhoeff", "damm")
_FALSE_PASS = {"luhn": "about 1 in 10", "gs1": "about 1 in 10",
               "isbn13": "about 1 in 10", "isbn10": "about 1 in 11",
               "iban": "about 1 in 97",
               "verhoeff": "about 1 in 10",
               "damm": "about 1 in 10"}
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
    "verhoeff": "every single-digit error and every adjacent "
                "transposition, most twin and jump-transposition "
                "errors (phonetic 13<->30 often slips)",
    "damm": "every single-digit error and every adjacent "
            "transposition, most twin, jump and phonetic errors",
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


# Verhoeff: multiplication in D5, position permutation (period 8).
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6), (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4), (9, 8, 7, 6, 5, 4, 3, 2, 1, 0))
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2), (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8))

# Damm: one totally anti-symmetric quasigroup table, zero diagonal.
_DAMM = (
    (0, 3, 1, 7, 5, 9, 8, 6, 4, 2), (7, 0, 9, 2, 1, 5, 4, 8, 6, 3),
    (4, 2, 0, 6, 8, 7, 1, 3, 5, 9), (1, 7, 5, 0, 9, 8, 3, 4, 2, 6),
    (6, 1, 2, 3, 0, 4, 5, 9, 7, 8), (3, 6, 7, 4, 2, 0, 9, 5, 8, 1),
    (5, 8, 6, 9, 7, 2, 0, 1, 3, 4), (8, 9, 4, 5, 3, 6, 2, 0, 1, 7),
    (9, 4, 3, 8, 6, 1, 7, 2, 0, 5), (2, 5, 8, 1, 4, 3, 6, 7, 9, 0))


def _verhoeff_ok(digits):
    c = 0
    for i, d in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][d]]
    return c == 0


def _damm_ok(digits):
    interim = 0
    for d in digits:
        interim = _DAMM[interim][d]
    return interim == 0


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
    elif scheme in ("verhoeff", "damm"):
        digits = _digits(text, scheme)
        if not 4 <= len(digits) <= 19:
            raise ValueError(f"{scheme} identifier length must be "
                             f"4-19 digits, got {len(digits)}")
        valid = (_verhoeff_ok(digits) if scheme == "verhoeff"
                 else _damm_ok(digits))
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


# OCR glyph-confusion digit pairs (same set conflicts.py uses to
# name a likely cause): a repair restricted to these is a suspect
# list, where an unrestricted single-substitution search is not --
# for mod-10 schemes the digit alphabet almost spans the modulus,
# so nearly every position admits a substitution that passes and
# the checksum alone cannot localise the error.
_GLYPH_PAIRS = (("1", "7"), ("8", "6"), ("8", "3"), ("5", "6"),
                ("0", "8"), ("2", "7"), ("4", "9"), ("3", "8"),
                ("6", "9"))
_GLYPH_SWAPS = {}
for _a, _b in _GLYPH_PAIRS:
    _GLYPH_SWAPS.setdefault(_a, set()).add(_b)
    _GLYPH_SWAPS.setdefault(_b, set()).add(_a)


def _passes(text, scheme):
    try:
        return identifier_check(text, scheme)["valid"]
    except ValueError:
        return False


def _check_positions(text, scheme):
    """Indices holding check characters, not payload."""
    if scheme == "iban":
        return {2, 3}
    return {len(text) - 1}


def identifier_repair(value, scheme):
    """Name repair suspects for a failing identifier reading.

    Invented combination -- repair as suspicion, never correction.
    Three channels, each labelled, none auto-applied:

    * Erasure: exactly one ``?`` where a sense knows it could not
      read a character. The checksum then determines that character
      (usually uniquely) -- but the result is *reconstructed, not
      read*, and an erasure at a check position is refused outright:
      filling the check character proves nothing about the payload
      and would mint a well-formed number from a fragment.
    * Adjacent transposition: the classic transcription error;
      swaps that pass are named.
    * Glyph-confusion substitution: one digit replaced by its OCR
      look-alike (8/6, 1/7, ...) that passes. Restricting to the
      confusion class is what makes the list short enough to mean
      something; ``unrestricted_substitutions`` counts how many
      single-digit changes pass with no restriction, so the caller
      sees when the checksum cannot localise the error at all
      (mod-10: usually many; IBAN mod-97: usually one).

    A reading that already passes gets no repair: inventing
    alternatives to a well-formed identifier is minting, not
    repair. Every candidate is ``confirmed: False`` -- a re-read
    by a second sense or a human read-back decides, and the
    outcome journals per source so credibility learns which sense
    misreads identifiers. Malformed shape raises, as in
    identifier_check, except the single-``?`` erasure form."""
    if scheme not in _SCHEMES:
        raise ValueError(f"scheme must be one of {_SCHEMES}, "
                         f"got {scheme!r}")
    text = _clean(value)
    candidates = []
    if "?" in text:
        if text.count("?") != 1:
            raise ValueError("erasure repair takes exactly one "
                             "'?' -- two unknowns is guessing, "
                             "re-read the identifier instead")
        pos = text.index("?")
        if pos in _check_positions(text, scheme):
            raise ValueError(
                "erasure at a check position refused: filling "
                "the check character proves nothing about the "
                "payload and mints a well-formed number from a "
                "fragment -- re-read it")
        alphabet = ("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                    if scheme == "iban" else
                    "0123456789X" if scheme == "isbn10"
                    and pos == len(text) - 1 else "0123456789")
        for ch in alphabet:
            filled = text[:pos] + ch + text[pos + 1:]
            if _passes(filled, scheme):
                candidates.append(
                    {"value": filled, "kind": "erasure_fill",
                     "position": pos, "filled": ch,
                     "reconstructed_not_read": True})
        return {"scheme": scheme, "value": text,
                "status": "erasure", "candidates": candidates,
                "confirmed": False,
                "note": "the checksum determined the unread "
                        "character; it was reconstructed, not "
                        "read -- confirm by re-read or read-back "
                        "before acting, and journal the outcome"}
    result = identifier_check(text, scheme)  # shape errors raise
    if result["valid"]:
        return {"scheme": scheme, "value": text,
                "status": "already_valid", "candidates": [],
                "confirmed": False,
                "note": "already well-formed: no repair offered "
                        "(alternatives would be minted, not "
                        "repaired); well-formed is still not "
                        "proof it is real or the intended one"}
    unrestricted = 0
    for i, ch in enumerate(text):
        if i + 1 < len(text) and text[i + 1] != ch:
            swapped = text[:i] + text[i + 1] + ch + text[i + 2:]
            if _passes(swapped, scheme):
                candidates.append(
                    {"value": swapped,
                     "kind": "adjacent_transposition",
                     "position": i})
        for alt in sorted(_GLYPH_SWAPS.get(ch, ())):
            fixed = text[:i] + alt + text[i + 1:]
            if _passes(fixed, scheme):
                candidates.append(
                    {"value": fixed,
                     "kind": "glyph_confusion_substitution",
                     "position": i, "read": ch, "suspect": alt})
        if ch.isdigit():
            for alt in "0123456789":
                if alt != ch and _passes(
                        text[:i] + alt + text[i + 1:], scheme):
                    unrestricted += 1
    return {"scheme": scheme, "value": text, "status": "failing",
            "candidates": candidates,
            "unrestricted_substitutions": unrestricted,
            "localises": unrestricted <= 1,
            "confirmed": False,
            "note": "suspects only, never auto-applied: "
                    + ("the checksum localises this error; still "
                       "confirm by re-read or read-back"
                       if unrestricted <= 1 else
                       f"{unrestricted} unrestricted single-digit "
                       "changes also pass, so the checksum alone "
                       "cannot say which digit is wrong -- the "
                       "named suspects are the plausible ones "
                       "(transposition / OCR look-alike); "
                       "re-read or read-back decides")}


# --- identifier slots: label-anchored extraction for fusion -------
# Shape alone never assigns a scheme: a bare 13-digit string could
# be an ISBN-13, an EAN-13, or neither, and a 9-digit string is an
# ABA routing number to one reader and most of an ISBN-10 to
# another. So extraction is label-anchored (ISBN / IBAN / EAN /
# GTIN / UPC / barcode in the text, or an explicit meta slot) --
# the label is the scheme evidence, the checksum is then a third
# channel beside the senses. Unlabelled identifiers stay skipped,
# exactly as numeric slots skip them: ambiguity kept open beats a
# scheme guessed from length.
_DIGIT_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2",
                "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9", "ex": "X"}
_LABEL_RE = re.compile(
    r"\b(isbn(?:-1[03])?|iban|ean|gtin|upc|barcode)\b", re.I)
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


def _slot_observation(slot, raw, value):
    """One extracted reading, checksum-checked, shape errors named
    (a dropped character is a different fault than a misread digit,
    so malformed is data here, not an exception)."""
    scheme = None
    if slot == "isbn":
        scheme = {10: "isbn10", 13: "isbn13"}.get(len(value))
    elif slot == "iban":
        scheme = "iban"
    elif slot == "barcode":
        scheme = "gs1"
    obs = {"slot": slot, "scheme": scheme, "raw": raw,
           "value": value, "valid": False, "checksum_valid": False,
           "prefix_ok": None, "shape_error": None,
           "false_pass": _FALSE_PASS.get(scheme)}
    if scheme is None:
        obs["shape_error"] = (f"{slot} reading {value!r} is "
                              f"{len(value)} characters; no scheme "
                              "fits that length")
        return obs
    try:
        result = identifier_check(value, scheme)
    except ValueError as e:
        obs["shape_error"] = str(e)
        return obs
    obs["checksum_valid"] = result["valid"]
    obs["valid"] = result["valid"]
    if scheme == "isbn13":
        # Bookland: an ISBN-13 is an EAN-13 in the 978/979 range.
        # A passing GS1 checksum outside it is a barcode, not an
        # ISBN -- the prefix is a second deterministic channel.
        obs["prefix_ok"] = value[:3] in ("978", "979")
        obs["valid"] = result["valid"] and obs["prefix_ok"]
    if scheme == "iban":
        obs["unchecked"] = ["country_specific_length"]
    return obs


def extract_identifier_slots(text, meta_slot=None):
    """Labelled identifiers in a text: [{slot, scheme, raw, value,
    valid, checksum_valid, prefix_ok, shape_error, false_pass}].

    Written forms (\"ISBN 978-0-306-40615-7\", \"IBAN DE89 3704 ...\",
    \"barcode 4006381333931\") and spoken digit-by-digit forms
    (\"isbn nine seven eight ...\") both extract, so eyes and ears
    land in the same slot. A bare identifier extracts only when
    ``meta_slot`` names its slot. Spoken IBANs do not extract:
    country letters spoken as words are a different encoding and
    guessing them would fake a reading."""
    text = str(text or "")
    out, seen = [], set()

    def add(slot, raw, value):
        key = (slot, value)
        if value and key not in seen:
            seen.add(key)
            out.append(_slot_observation(slot, raw, value))

    if meta_slot in ("isbn", "iban", "barcode"):
        value = _clean(text)
        if re.fullmatch(r"[A-Z0-9]{8,34}", value):
            add(meta_slot, text.strip(), value)
    for match in _LABEL_RE.finditer(text):
        label = match.group(1).lower()
        slot = ("isbn" if label.startswith("isbn") else
                "iban" if label == "iban" else "barcode")
        rest = text[match.end():match.end() + 200]
        tokens = _TOKEN_RE.findall(rest)
        # Spoken digit-by-digit: a run of digit words after the
        # label. "ex" is the ISBN-10 check character spoken aloud.
        spoken, spoken_words = [], []
        for tok in tokens:
            word = tok.lower()
            if word in _DIGIT_WORDS:
                spoken.append(_DIGIT_WORDS[word])
                spoken_words.append(word)
            elif spoken:
                break
            elif word in ("is", "number", "no"):
                continue
            else:
                break
        if len(spoken) >= 8 and slot != "iban":
            add(slot, " ".join(spoken_words),
                "".join(spoken))
            continue
        # Written: collect digit-bearing groups (IBAN groups may be
        # pure letters after the country+check head, so once an
        # IBAN head is seen, alphanumeric groups continue it).
        groups, started = [], False
        for tok in tokens:
            clean = tok.replace("-", "").upper()
            if slot == "iban" and not started:
                if re.fullmatch(r"[A-Z]{2}\d{2}", clean):
                    started = True
                    groups.append(clean)
                    continue
                if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", clean):
                    started = True
                    groups.append(clean)
                    break
                if groups or clean.isalpha():
                    break
                continue
            if any(c.isdigit() for c in clean) or \
                    (slot == "isbn" and clean.endswith("X")
                     and clean[:-1].isdigit()):
                groups.append(clean)
                started = True
                cap = {"isbn": 13, "barcode": 14}.get(slot)
                if cap and len("".join(groups)) >= cap:
                    break  # complete; a following number is new data
                if "-" in tok:
                    break  # one hyphenated group is the whole id
            elif started:
                break
            elif clean.isalpha() and clean not in ("IS", "NUMBER",
                                                   "NO"):
                break
        if groups:
            add(slot, " ".join(groups), "".join(groups))
    return out
