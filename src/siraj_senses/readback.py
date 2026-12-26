"""Read-back confirmation: verify a number in a different encoding.

Fusion can say *verify* (ambiguous readings, teen/tens suspect,
near agreement, high stakes) but until now nothing said how.
Voice-UI practice and aviation readback agree on the traps:
callers say "yes" to anything that sounds about right, hearback
fails by expectation bias (the checker hears what they expect),
and "fifteen"/"fifty" differ by one fragile syllable -- so
confirming in the same encoding that may have caused the error
proves nothing.

Invented protocol -- encoding-switch confirmation:

* The agent speaks every candidate reading digit-by-digit
  ("five zero", never "fifty") and asks the human to *produce*
  the digits, not to approve them. There is no "is that right?"
  to yes-bias through.
* A reply counts only if it carries digits (digit words or digit
  characters). "yes" / "roger" / "correct" confirm nothing --
  roger never confirms a value. A bare cardinal ("fifty") is
  the same fragile encoding, so it is inconclusive too: the
  confirmation channel must differ from the error channel.
* A correction restarts the whole value: the reply's full digit
  sequence is the corrected value, never a patch to one digit
  (patching is how corrections get lost).
* The verdict maps onto journal outcomes, so a confirmed reading
  credits and a corrected one refutes the source that produced
  the wrong reading -- credibility learns from read-backs.

Exact, pinned, unambiguous agreement at low/normal stakes needs
no explicit read-back (implicit confirmation); everything else
does. Stdlib only, deterministic, no model.
"""
import math
import re

_DIGIT_WORDS = ["zero", "one", "two", "three", "four", "five",
                "six", "seven", "eight", "nine"]
_WORD_DIGIT = {w: str(i) for i, w in enumerate(_DIGIT_WORDS)}
_WORD_DIGIT["oh"] = "0"  # spoken zero in identifiers/amounts
_STAKES = ("low", "normal", "high", "critical")
_NUMERIC = re.compile(r"^-?\d+(\.\d+)?$")


def _canonical(value):
    """Exact decimal string for a reading, or raise. Strings keep
    trailing zeros ("1.50" stays 1.50 -- the zeros were spoken);
    floats use repr-shortest; exponents/bool/NaN/inf refuse."""
    if isinstance(value, bool):
        raise ValueError(f"not a numeric reading: {value!r}")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"not a finite reading: {value!r}")
        text = repr(value)
        if "e" in text or "E" in text:
            raise ValueError(f"exponent reading refused: {value!r}")
        return text[:-2] if text.endswith(".0") else text
    if isinstance(value, str) and _NUMERIC.match(value.strip()):
        return value.strip()
    raise ValueError(f"not a numeric reading: {value!r}")


def digit_words(value):
    """'50' -> 'five zero'; '1.50' -> 'one point five zero';
    '-15' -> 'minus one five'. One digit, one word, never grouped
    into pairs (grouping invites the listener to rebuild a
    cardinal -- the fragile encoding this protocol exists to
    avoid)."""
    text = _canonical(value)
    words = []
    for ch in text:
        if ch == "-":
            words.append("minus")
        elif ch == ".":
            words.append("point")
        else:
            words.append(_DIGIT_WORDS[int(ch)])
    return " ".join(words)


def _readings_of(claim):
    """Candidate readings from a fusion claim/conflict dict."""
    readings = []
    for key in ("readings", "alternatives", "value_range"):
        for v in claim.get(key) or []:
            c = _canonical(v)
            if c not in readings:
                readings.append(c)
    if claim.get("value") is not None:
        c = _canonical(claim["value"])
        if c not in readings:
            readings.insert(0, c)
    for group in claim.get("candidates") or []:  # numeric conflict
        for v in group if isinstance(group, (list, tuple)) else [group]:
            c = _canonical(v)
            if c not in readings:
                readings.append(c)
    return readings


def plan_readback(claim, stakes="normal"):
    """Plan how to confirm a numeric claim/conflict dict (as
    emitted by fuse(): numeric_slot_agreement claims and numeric
    conflicts). Returns mode explicit/implicit, the exact prompt
    to speak, candidate readings with digit-words, and why."""
    if stakes not in _STAKES:
        raise ValueError(f"stakes must be one of {_STAKES}, "
                         f"got {stakes!r}")
    if not isinstance(claim, dict):
        raise ValueError("claim must be a fusion claim/conflict dict")
    readings = _readings_of(claim)
    if not readings:
        raise ValueError("claim carries no numeric reading to confirm")
    slot = claim.get("slot") or "value"
    reasons = []
    if claim.get("ambiguous") or len(readings) > 1:
        reasons.append("ambiguous_readings")
    if claim.get("value") is None and len(readings) == 1:
        reasons.append("unpinned_value")
    if claim.get("exact") is False:
        reasons.append("near_agreement")
    if claim.get("likely_cause") == "teen_tens_confusion_suspect":
        reasons.append("teen_tens_confusion_suspect")
    if stakes in ("high", "critical"):
        reasons.append(f"{stakes}_stakes")
    spoken = [{"value": r, "digit_words": digit_words(r)}
              for r in readings]
    if not reasons:
        return {"mode": "implicit", "slot": slot, "stakes": stakes,
                "reasons": [], "readings": spoken, "prompt": None,
                "note": "exact pinned agreement at low/normal "
                        "stakes: mention it in passing, do not "
                        "spend a turn confirming"}
    if len(readings) == 1:
        prompt = (f"I have {slot} {spoken[0]['digit_words']}. "
                  f"Say those digits back, or say the correct "
                  f"digits one at a time.")
    else:
        options = " or ".join(s["digit_words"] for s in spoken)
        prompt = (f"For {slot} I have more than one reading: "
                  f"{options}. Say the correct digits one at a "
                  f"time.")
    return {"mode": "explicit", "slot": slot, "stakes": stakes,
            "reasons": reasons, "readings": spoken,
            "prompt": prompt,
            "note": "confirmation must produce digits in a "
                    "different encoding; yes/roger/a bare "
                    "cardinal confirm nothing"}


def _reply_digits(text):
    """Digit sequence a reply actually carries, or None. Digit
    words and digit characters count; cardinals do not (that is
    the encoding under suspicion). 'point'/'minus' keep place."""
    if not isinstance(text, str):
        return None
    tokens = re.findall(r"[a-z]+|\d", text.lower())
    out, started = [], False
    for tok in tokens:
        if tok in _WORD_DIGIT:
            out.append(_WORD_DIGIT[tok]); started = True
        elif tok.isdigit():
            out.append(tok); started = True
        elif tok in ("point", "minus") and (started or tok == "minus"):
            out.append("." if tok == "point" else "-")
        elif started:
            break  # digits ended; trailing words are not digits
    text_out = "".join(out).strip("-.")
    return text_out if any(c.isdigit() for c in text_out) else None


def parse_readback_reply(plan, reply):
    """Judge a human reply against a plan_readback() plan.
    confirmed: digits match a candidate reading. corrected:
    digits carry a different full value (restart-whole rule --
    the sequence is the value, never a one-digit patch).
    inconclusive: no digits produced (yes/roger/bare cardinal/
    silence), so nothing was confirmed and the agent must ask
    again. journal_outcome maps confirmed->verified and
    corrected->refuted for the source behind the wrong reading;
    inconclusive records nothing."""
    readings = [r["value"] for r in plan["readings"]]
    digits = _reply_digits(reply)
    if digits is None:
        return {"verdict": "inconclusive", "value": None,
                "journal_outcome": None,
                "note": "reply produced no digits; yes/roger/a "
                        "bare cardinal confirm nothing -- ask "
                        "for the digits one at a time"}
    # Compare numerically so 1.50 confirms 1.5, but report the
    # candidate's own string (its zeros were part of the claim).
    for r in readings:
        if float(digits) == float(r):
            return {"verdict": "confirmed", "value": r,
                    "journal_outcome": "verified",
                    "note": "digits produced in a different "
                            "encoding match the reading"}
    return {"verdict": "corrected", "value": digits,
            "journal_outcome": "refuted",
            "note": "full digit sequence is the corrected value "
                    "(restart-whole, never a patch); the reading "
                    "it replaces is refuted for credibility"}


def apply_readback(journal, plan, reply, sources, weight=1.0):
    """Judge a reply AND journal the outcome per source, so
    credibility learns without the caller remembering to record
    it (the gap run #11 left: parse returned the outcome, nobody
    wrote it down).

    ``sources`` maps each candidate reading (as in
    plan["readings"]) to the source that produced it, or a list
    of sources. Attribution rules, invented to avoid punishing
    ambiguity as if it were error:

    * confirmed: sources of the confirmed reading are verified;
      sources found ONLY on losing readings are refuted. A source
      that appears on both sides (one sense, candidate-set
      ambiguity like "1,234" -> {1234, 1.234}) is credited, never
      debited for its own alternative -- candidates are not
      assertions.
    * corrected (human produced a value no sense offered): every
      distinct candidate source is refuted; nobody is verified,
      because no sense produced the true value.
    * inconclusive (yes/roger/bare cardinal): records NOTHING.
      A non-answer must not move credibility either way.

    Unknown reading keys in ``sources`` raise -- crediting the
    wrong source silently is worse than failing loudly. Readings
    with no source listed simply record nothing for that side.
    Returns the parse verdict plus ``recorded`` outcomes."""
    if not isinstance(sources, dict):
        raise ValueError("sources must map reading -> source(s)")
    readings = [r["value"] for r in plan["readings"]]
    unknown = [k for k in sources if k not in readings]
    if unknown:
        raise ValueError(f"sources for readings not in plan: "
                         f"{unknown} (plan readings: {readings})")

    def sources_of(reading):
        raw = sources.get(reading) or []
        if isinstance(raw, str):
            raw = [raw]
        return [str(s) for s in raw if str(s).strip()]

    verdict = parse_readback_reply(plan, reply)
    slot = plan.get("slot") or "value"
    recorded = []
    if verdict["verdict"] == "inconclusive":
        return {**verdict, "recorded": recorded}
    if verdict["verdict"] == "confirmed":
        winners = sources_of(verdict["value"])
        losers = [s for r in readings if r != verdict["value"]
                  for s in sources_of(r) if s not in winners]
        plan_outcomes = [(s, True) for s in dict.fromkeys(winners)]
        plan_outcomes += [(s, False)
                          for s in dict.fromkeys(losers)]
    else:  # corrected: every candidate reading was wrong
        everyone = [s for r in readings for s in sources_of(r)]
        plan_outcomes = [(s, False)
                         for s in dict.fromkeys(everyone)]
    for source, verified in plan_outcomes:
        recorded.append(journal.record_outcome(
            source, verified, weight=weight,
            note=f"readback {slot}={verdict['value']} "
                 f"{verdict['verdict']}"))
    return {**verdict, "recorded": recorded}
