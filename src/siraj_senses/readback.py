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


# --- Identifier read-back: NATO encoding-switch -------------------
# Alphanumeric capture is all-or-nothing: word accuracy 98.4% still
# left only 81.7% of whole identifiers right (SNuC corpus, Barker
# et al. LREC 2022), because codes have no linguistic prior to
# rescue a misheard character and the E-set letters (B C D E G P
# T V Z) are near-homophones at telephone bandwidth. The NATO
# alphabet exists exactly for this: each letter becomes a distinct
# multi-syllable word. So identifier confirmation switches encoding
# twice over -- letters as NATO words, digits as digit words --
# and the human produces the whole string, never approves it.
# Two rules the numeric protocol did not need, invented here:
# eliminated readings and repair suspects are NEVER spoken in the
# prompt (offering an impossible reading invites yes-bias toward
# it; offering a suspect turns a guess into a menu), and a produced
# value that fails its own checksum is not a correction -- it
# cannot be the issued identifier, so it journals nothing and the
# agent asks again (the human may simply have misspoken; sources
# are not refuted by an impossible value).

_NATO = {
    "A": "alfa", "B": "bravo", "C": "charlie", "D": "delta",
    "E": "echo", "F": "foxtrot", "G": "golf", "H": "hotel",
    "I": "india", "J": "juliett", "K": "kilo", "L": "lima",
    "M": "mike", "N": "november", "O": "oscar", "P": "papa",
    "Q": "quebec", "R": "romeo", "S": "sierra", "T": "tango",
    "U": "uniform", "V": "victor", "W": "whiskey", "X": "xray",
    "Y": "yankee", "Z": "zulu",
}
_WORD_NATO = {w: c for c, w in _NATO.items()}
_WORD_NATO.update({"alpha": "A", "juliet": "J", "x": None})
del _WORD_NATO["x"]  # bare letter names are the E-set trap itself


def _clean_identifier(value):
    if not isinstance(value, str):
        raise ValueError(f"not an identifier reading: {value!r}")
    text = re.sub(r"[\s\-]", "", value).upper()
    if not text or not text.isalnum():
        raise ValueError(f"not an identifier reading: {value!r}")
    return text


def identifier_words(value):
    """'DE89' -> 'delta echo eight nine'. Letters NATO, digits
    digit-words, one character one word. Anything that is not
    alphanumeric refuses rather than being silently dropped."""
    text = _clean_identifier(value)
    return " ".join(_NATO[ch] if ch.isalpha()
                    else _DIGIT_WORDS[int(ch)] for ch in text)


def identifier_chunks(value, size=4):
    """'DE89370400440532013000' -> ['DE89','3704','0044','0532',
    '0130','00']. Groups of four because that is how IBANs are
    printed for humans (ISO 13616 human-readable form): the
    boundary must match the unit the human is looking at, not an
    abstract optimum -- position recall in the lab peaks at
    threes (Wickelgren), but a boundary that cuts across the
    printed group forces re-chunking mid-production. Last group
    keeps its variable length; padding it would invent
    characters."""
    if not isinstance(size, int) or isinstance(size, bool) or size < 2:
        raise ValueError(f"chunk size must be an int >= 2, got {size!r}")
    text = _clean_identifier(value)
    return [text[i:i + size] for i in range(0, len(text), size)]


def chunked_identifier_words(value, size=4):
    """Grouped spoken form: NATO/digit words per group, groups
    joined by an explicit boundary marker the human can echo
    ('next') so an omission localises to one group instead of
    silently shifting every later character."""
    return " -- next group -- ".join(
        identifier_words(g) for g in identifier_chunks(value, size))


def _is_chunked(value, scheme):
    return len(value) >= 20 or (scheme == "iban" and len(value) > 16)


def plan_identifier_readback(item, stakes="normal"):
    """Plan confirmation for an identifier claim/conflict dict
    from fuse() (identifier_slot_agreement,
    identifier_checksum_tiebreak, identifier_slot_mismatch,
    identifier_checksum_failure).

    Only well-formed readings are offered: a tie-break survivor,
    or rival readings the checksum could not eliminate.
    Eliminated readings and repair suspects are carried in the
    plan for attribution but never spoken -- the prompt must not
    put an impossible value in the human's mouth. A checksum
    failure offers nothing and asks for the whole identifier
    produced character by character. Exact agreement at
    low/normal stakes is implicit, as with numbers."""
    if stakes not in _STAKES:
        raise ValueError(f"stakes must be one of {_STAKES}, "
                         f"got {stakes!r}")
    if not isinstance(item, dict):
        raise ValueError("item must be a fusion identifier "
                         "claim/conflict dict")
    slot = item.get("slot") or "identifier"
    eliminated = [_clean_identifier(v)
                  for v in item.get("eliminated") or []]
    suspects = [_clean_identifier(v)
                for v in item.get("repair_suspects") or []]
    survivor = item.get("survivor") or item.get("value")
    if survivor:
        offered = [_clean_identifier(survivor)]
    else:
        offered = [r for r in (_clean_identifier(v) for v in
                               item.get("readings") or [])
                   if r not in eliminated]
    if not offered and not eliminated and not suspects:
        raise ValueError("item carries no identifier reading "
                         "to confirm")
    reasons = []
    if item.get("kind") == "identifier_checksum_tiebreak":
        reasons.append("checksum_tiebreak_survivor_unconfirmed")
    if len(offered) > 1:
        reasons.append("well_formed_rivals")
    if not offered:
        reasons.append("no_well_formed_reading")
    if stakes in ("high", "critical"):
        reasons.append(f"{stakes}_stakes")
    spoken = []
    for v in offered:
        chunked = _is_chunked(v, item.get("scheme"))
        chunks = identifier_chunks(v) if chunked else [v]
        spoken.append({"value": v,
                       "spoken_words": identifier_words(v),
                       "chunked": chunked, "chunks": chunks,
                       "chunk_lengths": [len(c) for c in chunks],
                       "grouped_spoken_words":
                           chunked_identifier_words(v)
                           if chunked else identifier_words(v)})
    plan = {"kind": "identifier_readback", "slot": slot,
            "scheme": item.get("scheme"), "stakes": stakes,
            "reasons": reasons, "readings": spoken,
            "eliminated": eliminated, "repair_suspects": suspects,
            "note": "eliminated readings and repair suspects are "
                    "never spoken: offering an impossible value "
                    "invites yes-bias, offering a suspect turns "
                    "a guess into a menu"}
    if not reasons:
        return {**plan, "mode": "implicit", "prompt": None,
                "note": "independent agreement on a well-formed "
                        "identifier at low/normal stakes: "
                        "mention it, do not spend a turn"}
    how = ("character by character -- NATO words for letters, "
           "digit words for digits")
    if any(s["chunked"] for s in spoken):
        how += (", in groups of four as printed, saying 'next' "
                "between groups so a slip stays inside one group")
    if len(spoken) == 1:
        prompt = (f"I have {slot} "
                  f"{spoken[0]['grouped_spoken_words']}. "
                  f"Say it back {how}, or produce the correct "
                  f"one whole.")
    elif spoken:
        options = " or ".join(s["grouped_spoken_words"]
                              for s in spoken)
        prompt = (f"For {slot} I have more than one well-formed "
                  f"reading: {options}. Produce the correct one "
                  f"{how}.")
    else:
        if item.get("scheme") == "iban":
            how += (", in groups of four as printed, saying "
                    "'next' between groups")
        prompt = (f"I could not read a well-formed {slot}. "
                  f"Produce the whole identifier {how}.")
    return {**plan, "mode": "explicit", "prompt": prompt}


def _reply_identifier(text):
    """Identifier a reply actually produces, or None. NATO words
    and digit words count; a typed alphanumeric token counts
    (typing is a different channel from hearing); bare letter
    names and yes/roger produce nothing -- they are the
    confusion class this protocol exists to avoid."""
    if not isinstance(text, str):
        return None
    out, started = [], False
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        if tok in _WORD_NATO:
            out.append(_WORD_NATO[tok]); started = True
        elif tok in _WORD_DIGIT:
            out.append(_WORD_DIGIT[tok]); started = True
        elif tok.isdigit():
            out.extend(tok); started = True
        elif len(tok) >= 4 and any(c.isdigit() for c in tok):
            out.extend(tok.upper()); started = True
        elif tok in ("next", "group"):
            continue  # chunk boundary echo, not content
        elif started:
            break  # production ended; trailing words are not it
    return "".join(out) or None


def _reply_groups(reply):
    """Boundary-marked groups a reply produces, or None when the
    reply carries no boundary markers (a flat production -- its
    groups can still be inferred by position, but an omission
    then shifts everything and cannot be localised)."""
    if not isinstance(reply, str):
        return None
    parts = re.split(r"\bnext\b|\bgroup\b|[,;/\n]",
                     reply.lower())
    if len(parts) < 2:
        return None
    groups = [_reply_identifier(part) for part in parts]
    groups = [g for g in groups if g]
    return groups if len(groups) >= 2 else None


def _differing_groups(produced, offered):
    """1-based groups where produced differs from the closest
    same-length offered reading. Contents are never returned --
    naming the group to re-produce must not speak what belongs
    in it (that would be a menu, not production)."""
    best = None
    for value in offered:
        if len(value) != len(produced):
            continue
        diff = [i + 1 for i, (a, b) in enumerate(zip(
            identifier_chunks(produced), identifier_chunks(value)))
            if a != b]
        if best is None or len(diff) < len(best):
            best = diff
    return best


def parse_identifier_reply(plan, reply):
    """Judge a reply against a plan_identifier_readback() plan.

    confirmed: produced value matches an offered reading.
    corrected: produced a different value that passes its own
    checksum (matching a repair suspect is named -- the human
    produced it unprompted, which is evidence, not a menu pick).
    impossible_produced: produced value is an eliminated reading
    or fails its checksum -- it cannot be the issued identifier,
    so nothing is confirmed, corrected or journaled; ask again.
    inconclusive: nothing (or only a fragment) produced."""
    offered = [r["value"] for r in plan["readings"]]
    produced = _reply_identifier(reply)
    groups = _reply_groups(reply)
    patterns = [r["chunk_lengths"] for r in plan["readings"]
                if r.get("chunked") and r.get("chunk_lengths")]
    if groups and patterns and produced:
        expected = min(patterns, key=lambda pat: (
            abs(len(pat) - len(groups)),
            sum(abs(a - b) for a, b in zip(
                pat, [len(g) for g in groups]))))
        got = [len(g) for g in groups]
        if got != expected:
            bad = [i + 1 for i in range(max(len(got),
                                            len(expected)))
                   if i >= len(got) or i >= len(expected)
                   or got[i] != expected[i]]
            return {"verdict": "group_length_mismatch",
                    "value": produced, "journal_outcome": None,
                    "differing_groups": bad, "reask_groups": bad,
                    "expected_group_lengths": expected,
                    "produced_group_lengths": got,
                    "note": "a group has the wrong length, so "
                            "the slip is localised before any "
                            "checksum gate: re-produce only "
                            f"group(s) {bad} (contents not "
                            "spoken); nothing journaled"}
    shortest = min((len(v) for v in offered), default=4)
    if produced is None or len(produced) < shortest:
        return {"verdict": "inconclusive", "value": None,
                "journal_outcome": None,
                "note": "reply produced no whole identifier; "
                        "yes/roger/bare letter names confirm "
                        "nothing -- ask for NATO words and "
                        "digit words, character by character"}
    if produced in offered:
        return {"verdict": "confirmed", "value": produced,
                "journal_outcome": "verified",
                "differing_groups": [], "reask_groups": [],
                "note": "identifier produced in NATO/digit-word "
                        "encoding matches the reading"}
    scheme = plan.get("scheme")
    impossible = produced in (plan.get("eliminated") or [])
    if not impossible and scheme:
        from .checkdigit import identifier_check
        try:
            impossible = not identifier_check(produced,
                                              scheme)["valid"]
        except ValueError:
            impossible = True  # wrong shape cannot be issued
        if scheme == "isbn13" and produced[:3] not in ("978",
                                                       "979"):
            impossible = True  # Bookland: a barcode, not an ISBN
    if impossible:
        diff = _differing_groups(produced, offered)
        note = ("produced value cannot be the issued "
                "identifier (eliminated reading or "
                "checksum/shape failure); nothing "
                "journaled -- ask again, check the "
                "scheme label")
        if diff:
            note += (f"; it differs from the closest reading "
                     f"only in group(s) {diff}, so re-produce "
                     f"only those groups (contents not spoken) "
                     f"instead of restarting the whole string")
        positions = eset_reask_positions(produced, offered) \
            if offered else None
        if positions:
            note += (f"; it differs only at E-set letter "
                     f"position(s) {positions}, so re-produce "
                     f"only those in NATO (contents not spoken) "
                     f"and the rest stands")
        return {"verdict": "impossible_produced",
                "value": produced, "journal_outcome": None,
                "differing_groups": diff,
                "reask_groups": diff or [],
                "reask_positions": positions or [],
                "note": note}
    note = ("full produced identifier is the corrected value "
            "(restart-whole, never a patch)")
    if produced in (plan.get("repair_suspects") or []):
        note += ("; it matches a repair suspect the human was "
                 "never offered, so production -- not a menu "
                 "pick -- is the evidence")
    return {"verdict": "corrected", "value": produced,
            "journal_outcome": "refuted",
            "differing_groups":
                _differing_groups(produced, offered),
            "reask_groups": [], "note": note}


def splice_identifier_group(plan, prior_produced, group_index,
                            reply):
    """Judge a re-produced single group against the production
    that localised it. Sound only with that prior production:
    every other group was already produced by the human, so
    splicing the re-produced group in completes THEIR string --
    splicing into the offered reading instead would confirm
    groups nobody produced. Refuses when the prior production
    differed in more than this group (then restart whole), when
    the group length is wrong, and gates the spliced value by
    its checksum exactly like a whole production."""
    offered = [r["value"] for r in plan["readings"]]
    if not offered:
        raise ValueError("plan offers no reading to localise "
                         "against; produce the whole identifier")
    prior = _clean_identifier(prior_produced)
    diff = _differing_groups(prior, offered)
    if diff is None:
        raise ValueError("prior production length matches no "
                         "offered reading; restart whole")
    if diff != [group_index]:
        raise ValueError(f"prior production differs in groups "
                         f"{diff}, not only group {group_index}; "
                         f"re-produce those groups or restart")
    chunks = identifier_chunks(prior)
    if not 1 <= group_index <= len(chunks):
        raise ValueError(f"group_index {group_index} outside "
                         f"1..{len(chunks)}")
    produced_group = _reply_identifier(reply)
    expected_len = len(chunks[group_index - 1])
    if produced_group is None or len(produced_group) != expected_len:
        return {"verdict": "group_length_mismatch", "value": None,
                "journal_outcome": None,
                "differing_groups": [group_index],
                "reask_groups": [group_index],
                "expected_group_lengths": [expected_len],
                "produced_group_lengths":
                    [len(produced_group or "")],
                "note": "re-produced group has the wrong "
                        "length; nothing journaled, ask for "
                        "that group again"}
    chunks[group_index - 1] = produced_group
    spliced = "".join(chunks)
    verdict = parse_identifier_reply(
        plan, identifier_words(spliced))
    verdict["spliced_from_group"] = group_index
    return verdict


def apply_identifier_readback(journal, plan, reply, sources,
                              weight=1.0):
    """Judge an identifier reply AND journal per source, closing
    repair -> re-read -> credibility for identifiers.

    ``sources`` maps offered AND eliminated readings to their
    source(s). Confirmed: the offered reading's sources verify,
    every other source (rival or eliminated -- an impossible
    reading is now proven wrong) refutes, unless it also
    produced the winner. Corrected: everyone refutes, nobody
    verifies (no sense produced the true value, even when it
    matches a repair suspect). Inconclusive and
    impossible_produced record NOTHING."""
    if not isinstance(sources, dict):
        raise ValueError("sources must map reading -> source(s)")
    offered = [r["value"] for r in plan["readings"]]
    known = offered + list(plan.get("eliminated") or [])
    unknown = [k for k in sources if k not in known]
    if unknown:
        raise ValueError(f"sources for readings not in plan: "
                         f"{unknown} (plan readings: {known})")

    def sources_of(reading):
        raw = sources.get(reading) or []
        if isinstance(raw, str):
            raw = [raw]
        return [str(s) for s in raw if str(s).strip()]

    verdict = parse_identifier_reply(plan, reply)
    if verdict["verdict"] not in ("confirmed", "corrected"):
        return {**verdict, "recorded": []}
    if verdict["verdict"] == "confirmed":
        winners = sources_of(verdict["value"])
        losers = [s for r in known if r != verdict["value"]
                  for s in sources_of(r) if s not in winners]
        outcomes = [(s, True) for s in dict.fromkeys(winners)]
        outcomes += [(s, False) for s in dict.fromkeys(losers)]
    else:
        everyone = [s for r in known for s in sources_of(r)]
        outcomes = [(s, False) for s in dict.fromkeys(everyone)]
    slot = plan.get("slot") or "identifier"
    recorded = [journal.record_outcome(
        source, verified, weight=weight,
        note=f"identifier readback {slot}={verdict['value']} "
             f"{verdict['verdict']}")
        for source, verified in outcomes]
    return {**verdict, "recorded": recorded}


# --- Read-back budget + E-set targeted re-ask ---------------------
# Voice repair ladders that work change strategy on every rung and
# stop early: one shorter/narrower reprompt, then switch channel
# (keypad / type it / show it) or hand off -- repeating the same
# prompt verbatim is the primary abandonment driver, and a third
# identical ask proves the channel, not the human, is failing.
# Counters are per step/slot and reset on success, so one stumble
# does not punish every later value. Two inventions on top:
# (1) the budget is failure-kind aware in its retry strategy --
# inconclusive (nothing produced) narrows the ask, impossible /
# group mismatch narrows to the localised group/positions, never
# a verbatim repeat; (2) E-set localisation -- when an impossible
# production differs from the closest offered reading ONLY at
# E-set letters (B C D E G P T V Z, the near-homophone class),
# only those positions are re-produced in NATO and the rest of
# the human's own production stands, spliced exactly like a
# group (into the prior production, never the offered reading).

E_SET = frozenset("BCDEGPTVZ")
_FAILURE_VERDICTS = ("inconclusive", "impossible_produced",
                     "group_length_mismatch", "splice_refused")
_SUCCESS_VERDICTS = ("confirmed", "corrected")
_CHANNELS = ("type", "show", "keypad")


def eset_reask_positions(produced, offered):
    """1-based positions to re-produce when ``produced`` differs
    from the closest same-length offered reading only at E-set
    letters, else None. Contents are never returned -- naming a
    position must not speak what belongs there (a menu, not
    production). A digit difference, a non-E-set letter, or a
    length change localises nothing here."""
    produced = _clean_identifier(produced)
    best = None
    for value in offered:
        value = _clean_identifier(value)
        if len(value) != len(produced):
            continue
        diffs = [(i + 1, a, b) for i, (a, b) in enumerate(
            zip(produced, value)) if a != b]
        if diffs and all(a in E_SET and b in E_SET
                         for _, a, b in diffs):
            positions = [i for i, _, _ in diffs]
            if best is None or len(positions) < len(best):
                best = positions
    return best


def splice_identifier_positions(plan, prior_produced, positions,
                                reply):
    """Judge re-produced E-set positions against the production
    that localised them. Same soundness rule as the group splice:
    every other character was already produced by the human, so
    splicing into THEIR string completes it; splicing into the
    offered reading would confirm characters nobody produced.
    Refuses positions that are not exactly the E-set difference,
    a wrong-length re-production, and gates the spliced value by
    checksum exactly like a whole production."""
    offered = [r["value"] for r in plan["readings"]]
    if not offered:
        raise ValueError("plan offers no reading to localise "
                         "against; produce the whole identifier")
    prior = _clean_identifier(prior_produced)
    expected = eset_reask_positions(prior, offered)
    if expected is None:
        raise ValueError("prior production does not differ from "
                         "an offered reading only at E-set "
                         "letters; restart whole")
    if list(positions) != expected:
        raise ValueError(f"E-set difference is at positions "
                         f"{expected}, not {list(positions)}; "
                         f"re-produce exactly those or restart")
    produced = _reply_identifier(reply)
    if produced is None or len(produced) != len(expected):
        return {"verdict": "inconclusive", "value": None,
                "journal_outcome": None,
                "reask_positions": expected,
                "note": "re-production must carry exactly "
                        f"{len(expected)} character(s), NATO "
                        "words for letters; nothing journaled"}
    chars = list(prior)
    for pos, ch in zip(expected, produced):
        chars[pos - 1] = ch
    verdict = parse_identifier_reply(
        plan, identifier_words("".join(chars)))
    verdict["spliced_from_positions"] = expected
    return verdict


def readback_next_action(history, channels=_CHANNELS, budget=2,
                         outcomes=None, slot=None, scheme=None,
                         now=None, half_life_days=30.0):
    """What to do after a sequence of read-back verdicts for ONE
    slot/step. ``history`` is verdict strings or verdict dicts,
    oldest first. Success resets the counter (per-step, not
    per-call). Below budget: retry once with a CHANGED, narrower
    strategy -- never the same prompt verbatim. At budget:
    escalate channel (type / show / keypad, in the caller's
    available order) with prompt None, so no caller can loop the
    voice prompt by accident; no channel available means hand
    off to a human. Unknown verdicts/channels raise. With
    ``outcomes`` (journaled escalations for this slot/scheme) the
    starting budget is learned: a slot that exhausted voice twice
    and resolved on one channel starts there, budget 0."""
    if not isinstance(budget, int) or isinstance(budget, bool) \
            or budget < 1:
        raise ValueError(f"budget must be an int >= 1, "
                         f"got {budget!r}")
    channels = list(channels or [])
    unknown_ch = [c for c in channels if c not in _CHANNELS]
    if unknown_ch:
        raise ValueError(f"unknown channels {unknown_ch}; "
                         f"known: {list(_CHANNELS)}")
    verdicts = []
    for item in history or []:
        verdict = item.get("verdict") if isinstance(item, dict) \
            else item
        if verdict not in _FAILURE_VERDICTS + _SUCCESS_VERDICTS:
            raise ValueError(f"unknown read-back verdict: "
                             f"{verdict!r}")
        verdicts.append(item)
    failures = 0
    for item in reversed(verdicts):
        verdict = item.get("verdict") if isinstance(item, dict) \
            else item
        if verdict in _SUCCESS_VERDICTS:
            break
        failures += 1
    starting = None
    if outcomes:
        starting = learned_starting_budget(
            outcomes, slot=slot, scheme=scheme,
            channels=channels, base_budget=budget,
            now=now, half_life_days=half_life_days)
        if starting["voice_budget"] < budget:
            budget = starting["voice_budget"]
        if starting["start_channel"] in channels:
            channels = [starting["start_channel"]] + [
                c for c in channels
                if c != starting["start_channel"]]
    if verdicts and failures == 0:
        return {"action": "done", "failures": 0,
                "remaining": budget, "prompt": None,
                "strategy": None, "channels": [],
                "note": "last verdict resolved the slot; the "
                        "per-step counter resets for the next "
                        "value"}
    if failures >= budget:
        learned_note = (f" Learned: {starting['note']}"
                        if starting and starting["basis"] !=
                        "base_budget" else "")
        if channels:
            return {"action": "escalate_channel",
                    "failures": failures, "remaining": 0,
                    "prompt": None, "strategy": None,
                    "channels": channels,
                    "note": f"{failures} failed voice attempts "
                            "for this slot: the channel is "
                            "failing, not the human -- switch "
                            "to " + "/".join(channels) +
                            " instead of asking again by voice"
                            + learned_note}
        return {"action": "escalate_human", "failures": failures,
                "remaining": 0, "prompt": None, "strategy": None,
                "channels": [],
                "note": f"{failures} failed voice attempts and "
                        "no alternate channel available: hand "
                        "off with context, do not loop the prompt"}
    last = verdicts[-1] if verdicts else None
    last_verdict = last.get("verdict") if isinstance(last, dict) \
        else last
    if isinstance(last, dict) and last.get("reask_positions"):
        strategy = "reask_eset_positions_only"
    elif isinstance(last, dict) and last.get("reask_groups"):
        strategy = "reask_localised_groups_only"
    elif last_verdict == "inconclusive":
        strategy = "shorter_prompt_with_example"
    elif last_verdict in _FAILURE_VERDICTS:
        strategy = "narrower_prompt_changed_wording"
    else:
        strategy = "initial_prompt"
    return {"action": "retry" if failures else "ask",
            "failures": failures,
            "remaining": budget - failures, "prompt": None,
            "strategy": strategy, "channels": [],
            "note": "change strategy on every rung; never "
                    "repeat the same prompt verbatim"}


# --- Escalation context packet (warm handoff) ----------------------
# Warm-transfer practice: a handoff is judged by how much the
# caller has to repeat, not by whether it connected. Cold transfer
# (human starts from zero) is why callers hate phone trees; the
# context packet -- verified facts, intent, actions already taken
# and their side effects, open issue, attempt count -- is the
# actual deliverable, and it must reach the human BEFORE they greet
# the caller. Two inventions on top for read-back: (1) the packet
# is menu-proof -- eliminated readings and repair suspects travel
# as COUNTS only, never contents, so a human reading the packet
# aloud cannot turn a guess into a menu pick or offer an
# impossible value for yes-bias; offered readings and the caller's
# own productions do travel (already spoken / already produced).
# (2) failure-kind diagnosis splits no-input from no-match:
# silence twice means the voice channel is dead (type/show first),
# impossible values twice means the value is hard to say (keypad/
# type first) -- same budget, different next channel, and the
# packet says which instead of leaving the human to guess.
# Splice refusals count into the same per-slot budget: a refused
# splice is a failed attempt, not a free retry.

_FAILURE_KINDS = {"inconclusive": "no_input",
                  "impossible_produced": "no_match",
                  "group_length_mismatch": "shape",
                  "splice_refused": "shape"}
_ESCALATION_TRIGGERS = ("budget_exhausted", "caller_requested",
                        "risk", "learned_skip_voice")


def splice_refused_entry(reason):
    """History entry for a splice the protocol refused (multi-
    group difference, wrong positions, no localisation). Append
    it to the slot history so the refusal counts into the same
    read-back budget instead of earning a free extra ask."""
    return {"verdict": "splice_refused", "value": None,
            "journal_outcome": None,
            "note": f"splice refused: {reason}; counts as a "
                    "failed attempt for this slot"}


def escalation_packet(plan, history, channels=_CHANNELS, budget=2,
                      trigger="budget_exhausted", outcomes=None,
                      now=None, half_life_days=30.0,
                      field_half_life_days=60.0,
                      currently_promoted=None,
                      target_receiver=None):
    """Warm-handoff packet for a read-back slot that is leaving
    the voice loop -- to another channel or to a human who must
    not restart from zero.

    Refuses before the budget is exhausted (trigger
    ``budget_exhausted``) and after a success (nothing to hand
    off). ``caller_requested`` / ``risk`` escalate immediately at
    any attempt count: never make a caller ask twice. Carries
    slot/scheme/stakes, offered readings (already spoken), the
    caller's own productions and verdicts in order, localised
    reask groups/positions, failure-kind diagnosis with a
    recommended first channel, and an explicit do_not_reask list.
    Eliminated readings and repair suspects are counts only --
    their contents never travel, so the packet cannot be read
    aloud as a menu."""
    if trigger not in _ESCALATION_TRIGGERS:
        raise ValueError(f"trigger must be one of "
                         f"{_ESCALATION_TRIGGERS}, got {trigger!r}")
    if not isinstance(plan, dict) or "readings" not in plan:
        raise ValueError("plan must be a read-back plan dict")
    nxt = readback_next_action(history, channels=channels,
                               budget=budget)
    if nxt["action"] == "done":
        raise ValueError("slot already resolved; there is "
                         "nothing to escalate")
    if trigger == "budget_exhausted" and nxt["action"] not in (
            "escalate_channel", "escalate_human"):
        raise ValueError(
            f"budget not exhausted (next action "
            f"{nxt['action']!r}, {nxt['failures']} failure(s)); "
            "retry with a changed strategy first, or pass "
            "trigger='caller_requested'/'risk'")
    entries = list(history or [])
    # Only attempts since the last success belong to this slot's
    # open issue; earlier resolved values are not the human's
    # problem and must not be re-asked about either.
    cut = 0
    for i, item in enumerate(entries):
        verdict = item.get("verdict") if isinstance(item, dict) \
            else item
        if verdict in _SUCCESS_VERDICTS:
            cut = i + 1
    attempts, kinds = [], {"no_input": 0, "no_match": 0,
                           "shape": 0}
    reask_groups, reask_positions = [], []
    for item in entries[cut:]:
        if isinstance(item, dict):
            verdict = item.get("verdict")
            attempts.append({
                "verdict": verdict,
                "produced": item.get("value"),
                "reask_groups": item.get("reask_groups") or [],
                "reask_positions":
                    item.get("reask_positions") or []})
            reask_groups = item.get("reask_groups") or reask_groups
            reask_positions = (item.get("reask_positions")
                               or reask_positions)
        else:
            verdict = item
            attempts.append({"verdict": verdict,
                             "produced": None,
                             "reask_groups": [],
                             "reask_positions": []})
        if verdict in _FAILURE_KINDS:
            kinds[_FAILURE_KINDS[verdict]] += 1
    failures = sum(kinds.values())
    if failures and kinds["no_input"] == failures:
        diagnosis = "voice_channel_suspect"
        prefer = ("type", "show", "keypad")
        why = ("every attempt produced nothing: the voice "
               "channel, not the value, is failing")
    elif kinds["no_match"] and not kinds["no_input"]:
        diagnosis = "value_hard_to_say"
        prefer = ("keypad", "type", "show")
        why = ("the caller produced values the checksum "
               "rejects: saying it is the hard part")
    elif failures:
        diagnosis = "mixed_failures"
        prefer = ("type", "keypad", "show")
        why = "mixed no-input/no-match/shape failures"
    else:
        diagnosis = "no_attempts_yet"
        prefer = tuple(channels or ())
        why = f"escalated on {trigger} before any attempt"
    available = list(channels or [])
    recommended = next((c for c in prefer if c in available),
                       None)
    slot = plan.get("slot") or "value"
    # Outcome loop: journaled resolutions for this slot/scheme can
    # outrank the failure-kind heuristic, but only on real evidence
    # (>=2 acknowledged resolutions on one channel -- one lucky
    # success never rewires routing).
    learned = None
    field_ranking = None
    channel_basis = "failure_kind_heuristic"
    if outcomes:
        learned = learned_channel_order(
            outcomes, slot=slot, scheme=plan.get("scheme"),
            channels=available, heuristic_order=prefer,
            now=now, half_life_days=half_life_days)
        # Asymmetric decay: channel quality drifts (30d), a
        # packet-layout bug persists until somebody fixes the
        # layout (60d) -- same evidence, different half-lives.
        if learned["basis"] == "learned_from_outcomes" and \
                learned["recommended_first_channel"] in available:
            recommended = learned["recommended_first_channel"]
            channel_basis = "learned_from_outcomes"
        if target_receiver is None:
            target_receiver = recommended or "human"
        field_ranking = repeat_ask_field_ranking(
            outcomes, slot=slot, scheme=plan.get("scheme"),
            now=now, half_life_days=field_half_life_days,
            currently_promoted=currently_promoted,
            target_receiver=target_receiver)
    offered = [r["value"] for r in plan["readings"]]
    action = nxt["action"]
    if action not in ("escalate_channel", "escalate_human"):
        # caller_requested / risk before budget: still leaves
        # the voice loop now, channel if one exists else human.
        action = ("escalate_channel" if available
                  else "escalate_human")
    do_not_reask = [
        f"do not ask for the whole {slot} by voice again: "
        f"{failures} attempt(s) already made",
        "do not re-verify anything already confirmed in this "
        "call; only this slot is open"]
    if offered:
        do_not_reask.append(
            "offered reading(s) were already spoken to the "
            "caller; do not present eliminated readings or "
            "repair suspects as options (counts only in this "
            "packet, by design)")
    if reask_groups or reask_positions:
        where = (f"group(s) {reask_groups}" if reask_groups
                 else f"position(s) {reask_positions}")
        do_not_reask.append(
            f"the slip is already localised to {where}; the "
            "rest of the caller's production stands -- do not "
            "restart the whole string")
    promoted = (field_ranking or {}).get("promoted_field")
    promoted_line = None
    if promoted:
        # The promoted field is not always ranked[0]: a hysteresis
        # incumbent holds the whisper inside its deadband while a
        # challenger already out-ranks it on raw evidence.
        top = next(st for st in field_ranking["fields_ranked"]
                   if st["field"] == promoted)
        # Contents of menu-risk fields never enter the whisper
        # (it may be read aloud); safe scalars/localisation do.
        safe = {"diagnosis": diagnosis,
                "reask_groups": reask_groups or None,
                "reask_positions": reask_positions or None,
                "slot": slot, "scheme": plan.get("scheme"),
                "stakes": plan.get("stakes")}
        detail = (f"={safe[promoted]}"
                  if safe.get(promoted) not in (None, [], "")
                  else " (in packet)")
        targeted = (field_ranking.get("promotion_scope")
                    == "receiver_targeted")
        promoted_line = (
            f"check first: {promoted}{detail} -- re-asked "
            f"avoidably {top['avoidable_reasks']}x in past "
            "handoffs, do not re-ask it"
            + (f" (for {target_receiver} receiver only: "
               "other receivers take it clean)"
               if targeted else ""))
    whisper = ((promoted_line + "; ") if promoted_line else "") + \
        (f"{slot}"
               + (f" ({plan['scheme']})" if plan.get("scheme")
                  else "")
               + f": {failures} failed voice attempt(s), "
                 f"{diagnosis}; "
               + (f"next channel {recommended}" if recommended
                  and action == "escalate_channel"
                  else "human handoff")
               + "; caller must not repeat what is in the packet")
    return {"kind": "escalation_packet", "slot": slot,
            "scheme": plan.get("scheme"),
            "stakes": plan.get("stakes"),
            "trigger": trigger, "action": action,
            "channels": available,
            "recommended_first_channel": recommended,
            "channel_basis": channel_basis,
            "learned_channel": learned,
            "repeat_ask_fields": field_ranking,
            "promoted_field": promoted,
            "target_receiver": target_receiver,
            "diagnosis": diagnosis, "diagnosis_note": why,
            "failures": failures, "failure_kinds": kinds,
            "offered_readings": offered,
            "eliminated_count": len(plan.get("eliminated") or []),
            "repair_suspect_count":
                len(plan.get("repair_suspects") or []),
            "attempts": attempts,
            "reask_groups": reask_groups,
            "reask_positions": reask_positions,
            "open_issue": f"{slot} not confirmed by voice; "
                          f"{why}",
            "do_not_reask": do_not_reask,
            "whisper": whisper,
            "note": "warm handoff: packet reaches the next "
                    "channel/human before they greet the caller; "
                    "eliminated/suspect contents never travel "
                    "(counts only) so the packet cannot become "
                    "a spoken menu"}


# --- Escalation outcome loop (handoff quality) --------------------
# A packet nobody picked up is not a handoff, and a channel that
# resolved a slot twice is evidence, not a heuristic. Handoff QA
# scores repeat-ask rate (human re-asks what the packet already
# carried) sliced by reason: policy re-verification and a value
# corrected mid-transfer are NOT packet failures, so only
# "avoidable" repeats count against handoff quality. Channel
# learning mirrors credibility.py: shrinkage, evidence threshold,
# unacknowledged packets credit/debit nobody (delivery failure is
# its own signal), and resolution without acknowledgement never
# credits the channel -- somebody else fixed it.

_REPEAT_REASONS = ("avoidable", "policy_reverification",
                   "corrected_during_transfer", "packet_late",
                   "field_hidden")
_PACKET_FIELDS = ("slot", "scheme", "stakes", "offered_readings",
                  "attempts", "reask_groups", "reask_positions",
                  "diagnosis", "open_issue", "do_not_reask")

def _decay_weight(ts, now, half_life_days):
    """Exponential half-life weight for one outcome.

    Undated outcomes (hand-built dicts, pre-journal data) weigh 1.0
    and are counted as undated by callers -- unknown age must not
    silently decay to nothing, nor silently pretend to be fresh.
    A future timestamp raises: clock skew named, not clamped into
    weight > 1 evidence."""
    if half_life_days is not None and (
            isinstance(half_life_days, bool) or
            not isinstance(half_life_days, (int, float)) or
            not math.isfinite(half_life_days) or
            half_life_days <= 0):
        raise ValueError("half_life_days must be > 0 or None, "
                         f"got {half_life_days!r}")
    if ts is None or half_life_days is None:
        return 1.0
    if isinstance(ts, bool) or not isinstance(ts, (int, float)) \
            or not math.isfinite(ts):
        raise ValueError(f"outcome ts must be a finite number, "
                         f"got {ts!r}")
    if now is None:
        raise ValueError("now unresolved for dated outcome")
    if isinstance(now, bool) or not isinstance(now, (int, float)) \
            or not math.isfinite(now):
        raise ValueError(f"now must be a finite number, "
                         f"got {now!r}")
    age_days = (now - ts) / 86400.0
    if age_days < 0:
        raise ValueError("outcome ts is in the future relative "
                         "to now (clock skew); refusing weight "
                         "> 1 evidence")
    return 0.5 ** (age_days / half_life_days)


def _resolve_now(outcomes, slot, scheme, now):
    """Decay reference time. Explicit now wins; otherwise the
    latest dated matched outcome is 'now' -- reproducible from
    the data itself, never a hidden wall-clock read, and fresh
    journal evidence weighs ~1 exactly as before decay existed.
    Pass now= to judge staleness against real today."""
    if now is not None:
        return now
    dated = [o["ts"] for o in outcomes or []
             if isinstance(o, dict)
             and isinstance(o.get("ts"), (int, float))
             and not isinstance(o.get("ts"), bool)
             and (slot is None or o.get("slot") == slot)
             and (scheme is None or o.get("scheme") == scheme)]
    return max(dated) if dated else None


def repeat_ask_field_ranking(outcomes, slot=None, scheme=None,
                             now=None, half_life_days=60.0,
                             currently_promoted=None,
                             target_receiver=None,
                             min_distinct_days=2):
    """Which packet field do receivers re-ask avoidably most?

    Agent-assist attention is the scarce resource: surfacing ten
    things makes the human slower, so at most ONE field is
    promoted into the whisper line. Only acknowledged handoffs
    count (a packet nobody opened cannot be re-asked from) and
    only avoidable repeats count against layout -- policy
    re-verification must never be designed away. Evidence is
    decay-weighted with a 60-day half-life default -- twice the
    channel half-life, on purpose: channel quality drifts, but a
    layout bug persists until somebody fixes the layout, so its
    evidence must age slower. Promotion needs >=2 raw avoidable
    re-asks AND >=1.0 decayed weight, so one recent repeat
    (anecdote) and two ancient ones (stale) both fail.

    Per-receiver slicing (Simpson guard): an aggregate can blame
    the packet for one receiver's screen. If every avoidable
    re-ask of a field came from ONE receiver while another
    receiver took >=2 acknowledged handoffs without re-asking
    it, the field is receiver_specific -- that receiver's UI,
    not the layout -- and is not promoted globally. With no
    clean counter-evidence elsewhere, concentration alone does
    not block promotion; it is flagged, not hidden.

    Hysteresis (Schmitt trigger): pass currently_promoted, the
    field the last packet promoted. An incumbent whose decayed
    evidence has slipped below the 1.0 promotion bar but not
    below half of it (the deadband) KEEPS the whisper -- a
    single threshold would flip the check-first field on noise
    as evidence decays through the line. A challenger displaces
    a live incumbent only by a full promotion bar of margin
    (effective >= incumbent + 1.0); below 0.5 the incumbent is
    demoted outright. Rates are None, never fake 0, with no
    acknowledged handoffs.

    Debounce (episode clustering): fresh promotion also needs
    avoidable re-asks on >= min_distinct_days distinct UTC days.
    Two re-asks in one bad shift are one incident with correlated
    causes, not two independent layout verdicts; undated re-asks
    prove no span and never satisfy the debounce. An incumbent
    already promoted is not demoted by debounce alone (that is
    hysteresis' job), but a challenger must clear it.

    Receiver-targeted promotion: with target_receiver set, a
    receiver_specific field whose culprit IS the target becomes
    promotable for that packet only (promotion_scope
    receiver_targeted) -- suppressing it globally is right,
    suppressing it on the culprit's own screen throws away the
    fix. Clean counter-evidence decays at the field half-life:
    a receiver counts clean only with >=2 raw clean handoffs AND
    >=1.0 effective (decayed) clean weight, so last quarter's
    clean handoffs cannot veto today's re-asks forever."""
    if currently_promoted is not None and \
            currently_promoted not in _PACKET_FIELDS:
        raise ValueError(
            f"currently_promoted {currently_promoted!r} is not "
            f"a packet field {_PACKET_FIELDS}")
    if target_receiver is not None and (
            not isinstance(target_receiver, str)
            or not target_receiver):
        raise ValueError("target_receiver must be a non-empty "
                         "string or None")
    if isinstance(min_distinct_days, bool) or \
            not isinstance(min_distinct_days, int) or \
            min_distinct_days < 1:
        raise ValueError("min_distinct_days must be an int >= 1")
    now = _resolve_now(outcomes, slot, scheme, now)
    stats = {}
    acked_rows = []
    receiver_acked = {}
    acked = undated = matched = 0
    eff_acked = 0.0
    for o in outcomes or []:
        if not isinstance(o, dict):
            raise ValueError("outcomes must be outcome dicts")
        if slot is not None and o.get("slot") != slot:
            continue
        if scheme is not None and o.get("scheme") != scheme:
            continue
        matched += 1
        if not o.get("acknowledged", True):
            continue
        w = _decay_weight(o.get("ts"), now, half_life_days)
        if o.get("ts") is None:
            undated += 1
        acked += 1
        eff_acked += w
        receiver = o.get("channel") or "unknown"
        receiver_acked[receiver] = \
            receiver_acked.get(receiver, 0) + 1
        seen = set()
        seen_fields = set()
        for r in o.get("repeat_asked") or []:
            if not isinstance(r, dict):
                continue
            field = r.get("field")
            if field not in _PACKET_FIELDS:
                raise ValueError(
                    f"repeat_asked field {field!r} is not a "
                    f"packet field {_PACKET_FIELDS}")
            st = stats.setdefault(field, {
                "field": field, "avoidable_reasks": 0,
                "effective_avoidable_reasks": 0.0,
                "excluded_reasks": 0, "by_receiver": {},
                "_days": set(), "_undated_reasks": 0})
            if r.get("counts_against_handoff", True):
                if field in seen:
                    continue  # one handoff, one vote per field
                seen.add(field)
                seen_fields.add(field)
                if isinstance(o.get("ts"), (int, float)) and \
                        not isinstance(o.get("ts"), bool):
                    st["_days"].add(int(o["ts"] // 86400))
                else:
                    st["_undated_reasks"] += 1
                st["avoidable_reasks"] += 1
                st["effective_avoidable_reasks"] += w
                by = st["by_receiver"].setdefault(
                    receiver, {"avoidable_reasks": 0,
                               "effective_avoidable_reasks": 0.0})
                by["avoidable_reasks"] += 1
                by["effective_avoidable_reasks"] += w
            else:
                st["excluded_reasks"] += 1
        acked_rows.append((receiver, w, seen_fields))
    ranked = []
    for st in stats.values():
        st = dict(st)
        st["effective_avoidable_reasks"] = round(
            st["effective_avoidable_reasks"], 4)
        st["avoidable_rate"] = (
            round(st["effective_avoidable_reasks"] / eff_acked, 4)
            if eff_acked else None)
        by_receiver = {}
        for receiver, by in sorted(st["by_receiver"].items()):
            by_receiver[receiver] = {
                "avoidable_reasks": by["avoidable_reasks"],
                "effective_avoidable_reasks": round(
                    by["effective_avoidable_reasks"], 4),
                "acknowledged_handoffs":
                    receiver_acked.get(receiver, 0)}
        st["by_receiver"] = by_receiver
        # Receiver-specific: one receiver re-asks, another took
        # >=2 handoffs clean. The packet reached both; only one
        # screen lost the field, so layout is not the culprit.
        culprits = [r for r, by in by_receiver.items()
                    if by["avoidable_reasks"]]
        clean_evidence = {}
        for r in sorted(receiver_acked):
            if r in culprits:
                continue
            rows = [w for recv, w, fields in acked_rows
                    if recv == r and st["field"] not in fields]
            if rows:
                clean_evidence[r] = {
                    "clean_handoffs": len(rows),
                    "effective_clean_handoffs":
                        round(sum(rows), 4)}
        clean = sorted(
            r for r, ev in clean_evidence.items()
            if ev["clean_handoffs"] >= 2 and
            ev["effective_clean_handoffs"] >= 1.0)
        st["receiver_concentrated"] = len(culprits) == 1
        st["receiver_specific"] = bool(
            st["receiver_concentrated"] and clean)
        st["culprit_receivers"] = culprits
        st["clean_receivers"] = clean
        st["clean_receiver_evidence"] = clean_evidence
        st["distinct_evidence_days"] = len(st.pop("_days"))
        st["undated_avoidable_reasks"] = st.pop("_undated_reasks")
        st["debounce_satisfied"] = bool(
            st["distinct_evidence_days"] >= min_distinct_days)
        base = bool(st["avoidable_reasks"] >= 2 and
                    st["effective_avoidable_reasks"] >= 1.0 and
                    st["debounce_satisfied"])
        st["promotable_globally"] = bool(
            base and not st["receiver_specific"])
        st["promotable_for_target"] = bool(
            base and (not st["receiver_specific"] or
                      target_receiver in culprits))
        st["promotable"] = (st["promotable_for_target"]
                            if target_receiver is not None
                            else st["promotable_globally"])
        ranked.append(st)
    ranked.sort(key=lambda st: (
        -st["effective_avoidable_reasks"],
        -st["avoidable_reasks"],
        _PACKET_FIELDS.index(st["field"])))
    by_field = {st["field"]: st for st in ranked}
    challenger = next((st for st in ranked
                       if st["promotable"]), None)
    incumbent = by_field.get(currently_promoted)
    promoted = None
    basis = "no_promotable_field"
    incumbent_targeted = bool(
        incumbent is not None and
        incumbent["receiver_specific"] and
        target_receiver in incumbent["culprit_receivers"])
    if incumbent is not None and \
            (not incumbent["receiver_specific"]
             or incumbent_targeted) \
            and incumbent["avoidable_reasks"] >= 2 and \
            incumbent["effective_avoidable_reasks"] >= 0.5:
        if challenger is None or \
                challenger["field"] == currently_promoted:
            promoted = currently_promoted
            basis = ("promoted_on_evidence"
                     if incumbent["promotable"]
                     else "hysteresis_hold")
        elif challenger["effective_avoidable_reasks"] >= \
                incumbent["effective_avoidable_reasks"] + 1.0:
            promoted = challenger["field"]
            basis = "challenger_displaced_incumbent"
        else:
            promoted = currently_promoted
            basis = "hysteresis_hold"
    elif challenger is not None:
        promoted = challenger["field"]
        basis = ("promoted_after_incumbent_demoted"
                 if currently_promoted else "promoted_on_evidence")
    elif currently_promoted and incumbent is not None and \
            incumbent["receiver_specific"]:
        basis = "incumbent_receiver_specific"
    elif currently_promoted:
        basis = "incumbent_demoted_below_deadband"
    elif any(st["avoidable_reasks"] >= 2 and
             st["effective_avoidable_reasks"] >= 1.0 and
             not st["debounce_satisfied"] and
             not st["receiver_specific"] for st in ranked):
        basis = "debounce_single_episode"
    promoted_st = by_field.get(promoted)
    scope = None
    if promoted_st is not None:
        scope = ("receiver_targeted"
                 if promoted_st["receiver_specific"]
                 else "global")
        if scope == "receiver_targeted" and basis in (
                "promoted_on_evidence",
                "promoted_after_incumbent_demoted"):
            basis = "receiver_targeted_promotion"
    return {"kind": "repeat_ask_field_ranking", "slot": slot,
            "scheme": scheme, "matched_outcomes": matched,
            "acknowledged_handoffs": acked,
            "effective_acknowledged_handoffs": round(eff_acked, 4),
            "undated_outcomes": undated,
            "half_life_days": half_life_days,
            "acknowledged_by_receiver": dict(
                sorted(receiver_acked.items())),
            "fields_ranked": ranked,
            "promoted_field": promoted,
            "promotion_basis": basis,
            "currently_promoted": currently_promoted,
            "target_receiver": target_receiver,
            "min_distinct_days": min_distinct_days,
            "promotion_scope": scope,
            "note": "at most one field promoted (operator "
                    "attention is scarce); promotion needs >=2 "
                    "avoidable re-asks with >=1.0 decayed "
                    "weight at a 60-day half-life (layout bugs "
                    "age slower than channel quality); a field "
                    "re-asked by one receiver while another "
                    "took >=2 handoffs clean is that "
                    "receiver's UI, not layout, and is promoted "
                    "only into packets targeted at that culprit "
                    "receiver; clean counter-evidence decays at "
                    "the same half-life (>=2 raw and >=1.0 "
                    "effective) so old clean handoffs cannot "
                    "veto forever; fresh promotion is debounced "
                    "across distinct UTC days (one bad shift is "
                    "one incident, undated re-asks prove no "
                    "span); an incumbent holds the whisper "
                    "through the [0.5, 1.0) deadband and a "
                    "challenger needs a full bar of margin to "
                    "displace it; policy/corrected/late/hidden "
                    "re-asks are excluded, never designed away"}


def escalation_outcome(packet, channel, resolved,
                       acknowledged=True, repeat_asked=(),
                       ts=None, ack_latency_seconds=None, hop=1):
    """Judge one escalated packet after the fact.

    ``channel`` is where it actually went (a packet channel or
    "human"); ``acknowledged`` means that channel/human picked it
    up; ``repeat_asked`` names packet fields the receiver re-asked
    anyway, as strings (avoidable) or {"field","reason"} dicts.
    Re-asking a field the packet never carried raises -- that is a
    missing field, not a repeat, and must not pollute the rate."""
    if not isinstance(packet, dict) or \
            packet.get("kind") != "escalation_packet":
        raise ValueError("packet must be an escalation_packet dict")
    allowed = list(packet.get("channels") or []) + ["human"]
    if channel not in allowed:
        raise ValueError(f"channel {channel!r} not in packet "
                         f"channels {allowed}")
    if not isinstance(resolved, bool) or \
            not isinstance(acknowledged, bool):
        raise ValueError("resolved/acknowledged must be bool")
    if isinstance(hop, bool) or not isinstance(hop, int) or hop < 1:
        raise ValueError(f"hop must be an int >= 1, got {hop!r}")
    if ack_latency_seconds is not None:
        if isinstance(ack_latency_seconds, bool) or \
                not isinstance(ack_latency_seconds, (int, float)) or \
                not math.isfinite(ack_latency_seconds) or \
                ack_latency_seconds < 0:
            raise ValueError("ack_latency_seconds must be a "
                             "finite number >= 0, got "
                             f"{ack_latency_seconds!r}")
        if not acknowledged:
            raise ValueError("ack_latency_seconds on an "
                             "unacknowledged packet is censored "
                             "data dressed as a measurement; "
                             "leave it None")
    if ts is not None and (isinstance(ts, bool) or
            not isinstance(ts, (int, float)) or
            not math.isfinite(ts)):
        raise ValueError(f"ts must be a finite epoch number, "
                         f"got {ts!r}")
    repeats = []
    for item in repeat_asked or ():
        if isinstance(item, dict):
            field = item.get("field")
            reason = item.get("reason", "avoidable")
        else:
            field, reason = item, "avoidable"
        if field not in _PACKET_FIELDS or not packet.get(field):
            raise ValueError(
                f"repeat_asked field {field!r} was not carried "
                "by this packet; a missing field is not a repeat")
        if reason not in _REPEAT_REASONS:
            raise ValueError(f"repeat reason must be one of "
                             f"{_REPEAT_REASONS}, got {reason!r}")
        repeats.append({"field": field, "reason": reason,
                        "counts_against_handoff":
                            reason == "avoidable"})
    avoidable = [r for r in repeats
                 if r["counts_against_handoff"]]
    if not acknowledged:
        verdict = "unacknowledged"
    elif resolved and avoidable:
        verdict = "resolved_with_repeat"
    elif resolved:
        verdict = "resolved_clean"
    else:
        verdict = "unresolved"
    return {"kind": "escalation_outcome",
            "slot": packet.get("slot"),
            "scheme": packet.get("scheme"),
            "diagnosis": packet.get("diagnosis"),
            "trigger": packet.get("trigger"),
            "channel": channel, "resolved": resolved,
            "acknowledged": acknowledged, "ts": ts,
            "ack_latency_seconds": ack_latency_seconds,
            "hop": hop,
            "repeat_asked": repeats,
            "avoidable_repeat_count": len(avoidable),
            "verdict": verdict,
            "credits_channel": bool(acknowledged and resolved),
            "note": "unacknowledged = delivery failure, credits/"
                    "debits no channel; only avoidable repeats "
                    "count against handoff quality (policy "
                    "re-verification is not a packet failure)"}


def record_escalation_outcome(journal, packet, channel, resolved,
                              acknowledged=True, repeat_asked=(),
                              ts=None, ack_latency_seconds=None,
                              hop=1):
    """Judge + journal one escalation outcome in one call."""
    outcome = escalation_outcome(packet, channel, resolved,
                                 acknowledged, repeat_asked,
                                 ts=ts,
                                 ack_latency_seconds=
                                 ack_latency_seconds, hop=hop)
    journal.record_escalation(outcome)
    outcome["journaled"] = True
    return outcome


def learned_channel_order(outcomes, slot=None, scheme=None,
                          channels=_CHANNELS,
                          heuristic_order=None, now=None,
                          half_life_days=30.0):
    """Rank escalation channels from journaled outcomes.

    Only outcomes for the same slot (and scheme, when given)
    count. Score is Beta(1,1)-shrunk resolution rate over
    ACKNOWLEDGED handoffs; a channel needs >=2 acknowledged
    resolutions before learned evidence may outrank the heuristic
    (one lucky success is an anecdote). Repeat-ask rate uses
    acknowledged handoffs as denominator -- an unacknowledged
    packet cannot be re-asked from -- and counts avoidable
    repeats only. Rates are None, never fake 0, with no data."""
    channels = list(channels or [])
    unknown = [c for c in channels if c not in _CHANNELS]
    if unknown:
        raise ValueError(f"unknown channels {unknown}; "
                         f"known: {list(_CHANNELS)}")
    order = [c for c in (heuristic_order or _CHANNELS)
             if c in channels]
    order += [c for c in channels if c not in order]
    now = _resolve_now(outcomes, slot, scheme, now)
    stats = {c: {"channel": c, "acknowledged": 0, "resolved": 0,
                 "unacknowledged": 0,
                 "effective_acknowledged": 0.0,
                 "effective_resolved": 0.0} for c in channels}
    acked = avoidable_handoffs = unacked = matched = undated = 0
    eff_acked = eff_avoidable = 0.0
    for o in outcomes or []:
        if not isinstance(o, dict):
            raise ValueError("outcomes must be outcome dicts")
        if slot is not None and o.get("slot") != slot:
            continue
        if scheme is not None and o.get("scheme") != scheme:
            continue
        matched += 1
        ch = o.get("channel")
        if not o.get("acknowledged", True):
            unacked += 1
            if ch in stats:
                stats[ch]["unacknowledged"] += 1
            continue
        w = _decay_weight(o.get("ts"), now, half_life_days)
        if o.get("ts") is None:
            undated += 1
        acked += 1
        eff_acked += w
        if o.get("avoidable_repeat_count") or any(
                r.get("counts_against_handoff", True)
                for r in o.get("repeat_asked") or []
                if isinstance(r, dict)):
            avoidable_handoffs += 1
            eff_avoidable += w
        if ch in stats:
            stats[ch]["acknowledged"] += 1
            stats[ch]["effective_acknowledged"] += w
            if o.get("resolved"):
                stats[ch]["resolved"] += 1
                stats[ch]["effective_resolved"] += w
    ranked = []
    for c in order:
        st = dict(stats[c])
        st["effective_acknowledged"] = round(
            st["effective_acknowledged"], 4)
        st["effective_resolved"] = round(
            st["effective_resolved"], 4)
        st["score"] = round((st["effective_resolved"] + 1) /
                            (st["effective_acknowledged"] + 2), 4)
        # Raw >=2 wins AND >=1.5 decayed wins: two wins 60 days
        # ago (0.25 each at 30-day half-life) are history, not
        # today's routing evidence.
        st["evidence"] = bool(st["resolved"] >= 2 and
                              st["effective_resolved"] >= 1.5)
        ranked.append(st)
    ranked.sort(key=lambda st: (-st["evidence"], -st["score"],
                                order.index(st["channel"])))
    learned = bool(ranked and ranked[0]["evidence"])
    recommended = (ranked[0]["channel"] if learned
                   else (order[0] if order else None))
    return {"kind": "learned_channel_order", "slot": slot,
            "scheme": scheme, "matched_outcomes": matched,
            "acknowledged_handoffs": acked,
            "unacknowledged_handoffs": unacked,
            "avoidable_repeat_handoffs": avoidable_handoffs,
            "repeat_ask_rate": (round(eff_avoidable / eff_acked, 4)
                                if eff_acked else None),
            "undated_outcomes": undated,
            "half_life_days": half_life_days,
            "channels_ranked": ranked,
            "recommended_first_channel": recommended,
            "basis": ("learned_from_outcomes" if learned
                      else "failure_kind_heuristic"),
            "note": "learned only on >=2 acknowledged resolutions "
                    "with >=1.5 decayed weight (30-day half-life "
                    "default) for this slot/scheme; unacknowledged "
                    "packets credit/debit nobody; repeat rate "
                    "counts avoidable re-asks over acknowledged "
                    "handoffs; undated outcomes weigh 1 and are "
                    "counted, never silently fresh"}


# --- Re-escalation + learned starting budget -----------------------
# Delivery is not acknowledgement: a packet sent to a channel
# nobody picked up has not handed anything off, and waiting
# forever is the failure. Escalation practice is notify -> wait a
# bounded window -> if no ack, ownership MOVES to the next
# responder; ack at any step stops the chain, and the chain ends
# in a defined terminal state, never an infinite loop. A reminder
# to the same owner is not escalation, so a re-route never goes
# back to a channel that already failed to acknowledge, and never
# back to the voice loop that already exhausted its budget.
# Windows here are caller-waiting defaults (a human is on the
# line), far shorter than incident paging; override per call.
# Learned starting budget closes the other loop: a slot that has
# burned its whole voice budget and escalated twice should not
# make the next caller prove voice fails again -- with >=2
# acknowledged wins on one channel it starts there (budget 0);
# without channel evidence it keeps exactly one changed-strategy
# voice try (budget 1), because skipping voice for an unproven
# channel is a guess. Caller-requested/risk escalations never
# count: caller preference is not voice failure.

_ACK_TIMEOUTS = {"low": 900, "normal": 300, "high": 120,
                 "critical": 60}


def reescalation_check(packet, elapsed_seconds, acknowledged=False,
                       tried_channels=(), ack_timeout_seconds=None,
                       outcomes=None, total_elapsed_seconds=None,
                       total_wait_seconds=None):
    """Decide wait / stop / re-route for an unacknowledged packet.

    ``elapsed_seconds`` is time since the CURRENT hop was sent;
    ``tried_channels`` lists every channel/human already sent to
    without acknowledgement, current hop last. Acknowledgement
    wins even past the deadline (checked at decision time, so a
    late ack never triggers a stampede re-route). Past the window
    with no ack, ownership moves to the next untried channel in
    learned/heuristic order, then human, then a defined
    ``terminal_unacknowledged`` -- never a re-send to a channel
    that already ignored it, never back to voice."""
    if not isinstance(packet, dict) or \
            packet.get("kind") != "escalation_packet":
        raise ValueError("packet must be an escalation_packet dict")
    if isinstance(elapsed_seconds, bool) or \
            not isinstance(elapsed_seconds, (int, float)) or \
            elapsed_seconds < 0:
        raise ValueError("elapsed_seconds must be a number >= 0, "
                         f"got {elapsed_seconds!r}")
    if not isinstance(acknowledged, bool):
        raise ValueError("acknowledged must be bool")
    tried = list(tried_channels or [])
    allowed = list(packet.get("channels") or []) + ["human"]
    if not tried:
        raise ValueError("tried_channels must name at least the "
                         "current hop; a packet sent nowhere "
                         "cannot be re-escalated")
    if len(set(tried)) != len(tried) or \
            any(c not in allowed for c in tried):
        raise ValueError(f"tried_channels {tried} must be unique "
                         f"members of packet channels {allowed}")
    stakes = packet.get("stakes") or "normal"
    window_basis = "explicit_override"
    if ack_timeout_seconds is None:
        if outcomes:
            w = learned_ack_window(
                outcomes, channel=tried[-1],
                slot=packet.get("slot"),
                scheme=packet.get("scheme"), stakes=stakes)
            timeout, window_basis = w["ack_window_seconds"], \
                w["basis"]
        else:
            timeout = _ACK_TIMEOUTS.get(stakes, 300)
            window_basis = "stakes_default"
    elif isinstance(ack_timeout_seconds, bool) or \
            not isinstance(ack_timeout_seconds, (int, float)) or \
            ack_timeout_seconds <= 0:
        raise ValueError("ack_timeout_seconds must be > 0, got "
                         f"{ack_timeout_seconds!r}")
    else:
        timeout = ack_timeout_seconds
    if total_wait_seconds is None:
        cap = _TOTAL_WAIT.get(stakes, 1200)
    elif isinstance(total_wait_seconds, bool) or \
            not isinstance(total_wait_seconds, (int, float)) or \
            total_wait_seconds <= 0:
        raise ValueError("total_wait_seconds must be > 0, got "
                         f"{total_wait_seconds!r}")
    else:
        cap = total_wait_seconds
    if total_elapsed_seconds is None:
        total_elapsed = elapsed_seconds
    elif isinstance(total_elapsed_seconds, bool) or \
            not isinstance(total_elapsed_seconds, (int, float)) or \
            total_elapsed_seconds < elapsed_seconds:
        raise ValueError("total_elapsed_seconds must be >= "
                         "elapsed_seconds (the current hop is "
                         "inside the total), got "
                         f"{total_elapsed_seconds!r}")
    else:
        total_elapsed = total_elapsed_seconds
    # Later hops shrink inside the caller's total patience: the
    # effective window is whichever runs out first.
    remaining_total = cap - total_elapsed
    effective = min(timeout, max(remaining_total, 0))
    base = {"kind": "reescalation_check",
            "slot": packet.get("slot"),
            "scheme": packet.get("scheme"),
            "stakes": packet.get("stakes"),
            "elapsed_seconds": elapsed_seconds,
            "ack_timeout_seconds": timeout,
            "ack_window_basis": window_basis,
            "effective_window_seconds": effective,
            "total_elapsed_seconds": total_elapsed,
            "total_wait_seconds": cap,
            "tried_channels": tried, "hop": len(tried)}
    if acknowledged:
        return {**base, "action": "stop_acknowledged",
                "next_channel": None, "remaining_seconds": 0,
                "note": "acknowledged: ownership is taken, the "
                        "chain stops -- even past the deadline, "
                        "a late ack beats a stampede re-route"}
    if remaining_total <= 0:
        return {**base, "action": "terminal_total_wait_exceeded",
                "next_channel": None, "remaining_seconds": 0,
                "note": f"caller has waited {total_elapsed}s of "
                        f"a {cap}s total patience budget: defined "
                        "terminal state even with channels "
                        "untried -- surface it, never spend "
                        "patience the caller did not give"}
    if elapsed_seconds < effective:
        return {**base, "action": "wait",
                "next_channel": None,
                "remaining_seconds": effective - elapsed_seconds,
                "note": f"{tried[-1]} has a bounded window to "
                        "acknowledge; delivery is not "
                        "acknowledgement, so the clock, not the "
                        "send receipt, decides"}
    learned = packet.get("learned_channel") or {}
    ranked = [r["channel"] for r in
              learned.get("channels_ranked") or []]
    order = ranked or ([packet["recommended_first_channel"]]
                       if packet.get("recommended_first_channel")
                       else [])
    order += [c for c in packet.get("channels") or []
              if c not in order]
    nxt = next((c for c in order if c not in tried), None)
    if nxt is not None:
        return {**base, "action": "reescalate_channel",
                "next_channel": nxt, "remaining_seconds": 0,
                "note": f"no acknowledgement from {tried[-1]} "
                        f"within {effective}s: ownership moves to "
                        f"{nxt} with the same packet -- a "
                        "reminder to the same owner is not "
                        "escalation, and voice already failed"}
    if "human" not in tried:
        return {**base, "action": "reescalate_human",
                "next_channel": "human", "remaining_seconds": 0,
                "note": "every channel failed to acknowledge: "
                        "the packet goes to a human, whisper "
                        "line first, caller repeats nothing"}
    return {**base, "action": "terminal_unacknowledged",
            "next_channel": None, "remaining_seconds": 0,
            "note": "channels and human all failed to "
                    "acknowledge: defined terminal state, not "
                    "a loop -- surface it, keep the packet "
                    "journaled, never restart voice or re-send "
                    "to an owner who already ignored it"}


def learned_starting_budget(outcomes, slot=None, scheme=None,
                            channels=_CHANNELS, base_budget=2,
                            now=None, half_life_days=30.0):
    """Voice budget a slot STARTS with, learned from escalations.

    Two budget-exhausted escalations for this slot/scheme prove
    voice keeps failing here. With >=2 acknowledged resolutions
    on one channel (same evidence bar as learned_channel_order)
    the next session starts on that channel, voice budget 0.
    Without channel evidence it keeps one changed-strategy voice
    try, budget 1. Fewer than two exhausted escalations, or only
    caller-requested/risk ones, keep the base budget: caller
    preference is not voice failure, one bad call is not a
    pattern. Unacknowledged escalations still count as voice
    failures -- voice burned its budget either way -- but they
    never supply channel evidence."""
    if not isinstance(base_budget, int) or \
            isinstance(base_budget, bool) or base_budget < 1:
        raise ValueError(f"base_budget must be an int >= 1, "
                         f"got {base_budget!r}")
    exhausted = matched = 0
    for o in outcomes or []:
        if not isinstance(o, dict):
            raise ValueError("outcomes must be outcome dicts")
        if slot is not None and o.get("slot") != slot:
            continue
        if scheme is not None and o.get("scheme") != scheme:
            continue
        matched += 1
        if o.get("trigger") == "budget_exhausted":
            exhausted += 1
    learned = learned_channel_order(
        outcomes, slot=slot, scheme=scheme, channels=channels,
        now=now, half_life_days=half_life_days)
    if exhausted >= 2 and \
            learned["basis"] == "learned_from_outcomes" and \
            learned["recommended_first_channel"]:
        budget, action, basis = 0, "escalate_channel", \
            "learned_skip_voice"
        note = (f"voice exhausted its budget and escalated "
                f"{exhausted}x for this slot, and "
                f"{learned['recommended_first_channel']} resolved "
                "it under acknowledgement >=2x: start there, "
                "do not make this caller re-prove voice fails")
    elif exhausted >= 2:
        budget, action, basis = min(1, base_budget), "ask", \
            "repeated_escalation_reduced_budget"
        note = (f"voice exhausted its budget {exhausted}x for "
                "this slot but no channel has >=2 acknowledged "
                "wins: one changed-strategy voice try, then "
                "escalate -- skipping voice for an unproven "
                "channel would be a guess")
    else:
        budget, action, basis = base_budget, "ask", "base_budget"
        note = ("fewer than two budget-exhausted escalations "
                "for this slot (caller-requested/risk never "
                "count): base voice budget stands")
    # Half-open recovery probe: a learned skip is not permanent.
    # Two consecutive clean resolutions that STARTED on the
    # proven channel (trigger learned_skip_voice, acknowledged,
    # no avoidable repeat) earn exactly one voice try back --
    # voice may have improved. A failed probe journals a new
    # budget_exhausted escalation, breaking the streak, and the
    # skip re-opens. One clean skip is not enough to probe.
    probe = False
    clean_skips = 0
    if budget == 0:
        for o in reversed(list(outcomes or [])):
            if slot is not None and o.get("slot") != slot:
                continue
            if scheme is not None and o.get("scheme") != scheme:
                continue
            if o.get("trigger") == "learned_skip_voice" and \
                    o.get("acknowledged", True) and \
                    o.get("resolved") and \
                    not o.get("avoidable_repeat_count") and \
                    o.get("channel") == \
                    learned["recommended_first_channel"]:
                clean_skips += 1
            else:
                break
        if clean_skips >= 2:
            # Probe RAMP, not binary reopen: each clean pair
            # earns one more voice try (2-3 cleans -> 1,
            # 4-5 -> 2, ...), capped at base. Jumping 0 ->
            # base on the first pair would slam a channel
            # that only proved itself twice back to full
            # trust; a failed probe breaks the streak and
            # re-opens the skip at any ramp level.
            probe = True
            ramp = min(base_budget, clean_skips // 2)
            budget, action, basis = ramp, "ask", \
                "half_open_voice_probe"
            note = (f"learned skip resolved clean {clean_skips}x "
                    "in a row on "
                    f"{learned['recommended_first_channel']}: "
                    f"half-open probe ramp level {ramp} of "
                    f"{base_budget} -- voice budget {ramp}, "
                    "earned one try per clean pair, never "
                    "slammed back to base; a learned skip "
                    "must not be permanent, and a failed "
                    "probe re-opens it")
    return {"kind": "learned_starting_budget", "slot": slot,
            "scheme": scheme, "matched_outcomes": matched,
            "budget_exhausted_escalations": exhausted,
            "base_budget": base_budget, "voice_budget": budget,
            "start_action": action,
            "start_channel": (learned["recommended_first_channel"]
                              if budget == 0 else None),
            "voice_probe": probe,
            "probe_ramp_level": (budget if probe else 0),
            "clean_learned_skips": clean_skips,
            "basis": basis, "learned_channel": learned,
            "note": note}


# --- Hop journal tuning: learned ack window + total-wait cap -----
# An ack timeout derived from a default is a guess; derived from
# measured ack latency it is a budget. Percentile, not mean: the
# mean hides the tail that produces stampede re-routes (primary
# acks just after backup is paged). Unacknowledged hops are
# CENSORED observations -- latency unknown, never counted as the
# window value, or the estimate feeds on its own cutoff. And
# per-hop windows must fit inside the caller's total patience:
# work backward from the total, later hops shrink, never the
# reverse. Recovery is a circuit-breaker half-open probe: a
# learned voice-skip that keeps resolving clean earns exactly
# ONE voice try back; a failed probe re-opens the skip.

_TOTAL_WAIT = {"low": 3600, "normal": 1200, "high": 600,
               "critical": 300}
_MIN_ACK_WINDOW = 15


def learned_ack_window(outcomes, channel=None, slot=None,
                       scheme=None, stakes="normal",
                       min_samples=5, now=None,
                       half_life_days=30.0):
    """Ack window from measured hop latencies, or the default.

    Needs >= ``min_samples`` acknowledged hops with a recorded
    ``ack_latency_seconds`` (for ``channel`` when given) AND
    >= half that in decayed weight (30-day half-life default,
    explicit ``now=`` or latest matched dated outcome -- never
    a hidden wall clock; undated weigh 1 and are counted).
    Window is the decay-WEIGHTED p90 (smallest latency whose
    cumulative normalised weight reaches 0.9), clamped to
    [15s, 2x the stakes default]: last quarter's fast acks
    must not shrink today's window, and the unweighted p90 is
    reported beside it so the decay's effect is auditable.
    Effective sample size (Kish ESS) is reported too.

    Unacknowledged hops are right-CENSORED: latency is known
    only to exceed the window that expired. They are counted,
    never averaged at the cutoff. Censoring bound: once the
    censored rate reaches 1 - 0.9 = 10% (with >=2 censored
    and >=10 measured+censored hops, so one timeout in a
    cold-start lane is not a verdict), the true p90 lies
    beyond the censoring times -- Kaplan-Meier makes it
    unbounded there, and the acked-only p90 is a lower bound
    that understates the tail. The window then never shrinks
    below the stakes default and ``window_too_short`` is
    named, instead of extrapolating a number nobody measured.
    Fewer/staler samples = stakes default, basis named."""
    if stakes not in _ACK_TIMEOUTS:
        raise ValueError(f"stakes must be one of "
                         f"{tuple(_ACK_TIMEOUTS)}, got {stakes!r}")
    if channel is not None and channel not in _CHANNELS + ("human",):
        raise ValueError(f"unknown channel {channel!r}")
    if isinstance(min_samples, bool) or \
            not isinstance(min_samples, int) or min_samples < 1:
        raise ValueError("min_samples must be an int >= 1")
    if isinstance(half_life_days, bool) or \
            not isinstance(half_life_days, (int, float)) or \
            not math.isfinite(half_life_days) or \
            half_life_days <= 0:
        raise ValueError("half_life_days must be a finite "
                         f"number > 0, got {half_life_days!r}")
    rows = []
    for o in outcomes or []:
        if not isinstance(o, dict):
            raise ValueError("outcomes must be outcome dicts")
        if slot is not None and o.get("slot") != slot:
            continue
        if scheme is not None and o.get("scheme") != scheme:
            continue
        if channel is not None and o.get("channel") != channel:
            continue
        rows.append(o)
    if now is None:
        dated = [o["ts"] for o in rows
                 if isinstance(o.get("ts"), (int, float))
                 and not isinstance(o.get("ts"), bool)]
        now = max(dated) if dated else None
    lat, censored, missing, undated = [], 0, 0, 0
    for o in rows:
        if not o.get("acknowledged", True):
            censored += 1
            continue
        v = o.get("ack_latency_seconds")
        if v is None:
            missing += 1
        elif isinstance(v, bool) or \
                not isinstance(v, (int, float)) or \
                not math.isfinite(v) or v < 0:
            raise ValueError(f"ack_latency_seconds {v!r} is not "
                             "a finite number >= 0")
        else:
            w = _decay_weight(o.get("ts"), now, half_life_days)
            if o.get("ts") is None:
                undated += 1
            lat.append((float(v), w))
    default = _ACK_TIMEOUTS[stakes]
    eff = sum(w for _, w in lat)
    ess = (eff * eff / sum(w * w for _, w in lat)) if lat else 0.0
    denom = len(lat) + censored
    censoring_rate = (round(censored / denom, 4)
                      if denom else None)
    censored_unbounded = bool(
        censored >= 2 and denom >= 10
        and censoring_rate is not None
        and censoring_rate >= 0.1)
    base = {"kind": "learned_ack_window", "channel": channel,
            "slot": slot, "scheme": scheme, "stakes": stakes,
            "samples": len(lat), "min_samples": min_samples,
            "effective_samples": round(eff, 4),
            "effective_sample_size": round(ess, 4),
            "undated_samples": undated,
            "half_life_days": half_life_days,
            "censored_unacknowledged": censored,
            "censoring_rate": censoring_rate,
            "censored_p90_unbounded": censored_unbounded,
            "window_too_short": censored_unbounded,
            "acknowledged_without_latency": missing,
            "default_seconds": default}
    if len(lat) < min_samples or eff < min_samples / 2:
        basis = ("default_insufficient_samples"
                 if len(lat) < min_samples
                 else "default_stale_samples")
        return {**base, "ack_window_seconds": default,
                "p90_seconds": None,
                "unweighted_p90_seconds": None,
                "basis": basis,
                "note": f"{len(lat)} measured ack latencies "
                        f"({round(eff, 4)} decayed) vs "
                        f"{min_samples} raw / "
                        f"{min_samples / 2} decayed needed: "
                        "stakes default stands; a percentile "
                        "of anecdotes -- or of last quarter's "
                        "fast acks -- is a guess with decimals"}
    lat.sort()
    rank = max(1, math.ceil(0.9 * len(lat)))
    unweighted = lat[rank - 1][0]
    cum, p90 = 0.0, lat[-1][0]
    for v, w in lat:
        cum += w
        if cum >= 0.9 * eff:
            p90 = v
            break
    window = min(max(p90, _MIN_ACK_WINDOW), 2 * default)
    if censored_unbounded:
        window = min(2 * default, max(default, window))
        return {**base, "ack_window_seconds": window,
                "p90_seconds": p90,
                "unweighted_p90_seconds": unweighted,
                "basis": "learned_p90_censored_floor",
                "note": f"censoring rate {censoring_rate} "
                        f"({censored}/{denom} hops never "
                        "acknowledged) reaches the p90 tail: "
                        "the true p90 lies beyond the expired "
                        "windows (right-censored, unbounded "
                        "there), so the acked-only p90 is a "
                        "lower bound and this window is too "
                        "short -- it never shrinks below the "
                        f"{default}s stakes default on "
                        "evidence that hides its own tail"}
    return {**base, "ack_window_seconds": window,
            "p90_seconds": p90,
            "unweighted_p90_seconds": unweighted,
            "basis": "learned_p90",
            "note": "decay-weighted p90 of measured ack "
                    "latency (mean hides the tail that "
                    "stampedes; unweighted p90 reported "
                    "beside it), clamped to "
                    f"[{_MIN_ACK_WINDOW}s, {2 * default}s]; "
                    "unacknowledged hops censored, never "
                    "counted at the cutoff"}


def escalation_wait_plan(packet, outcomes=None,
                         total_wait_seconds=None, now=None,
                         half_life_days=30.0):
    """Per-hop ack windows that fit the caller's total patience.

    Hops are the packet channels in order plus human. Each hop's
    window is learned (p90) or the stakes default; if the sum
    exceeds the total-wait cap (stakes default or override),
    windows shrink proportionally -- later hops never get more
    than earlier ones after shrinking -- with a 15s floor per
    hop. A cap too small for the floor raises: a plan that
    cannot fit must say so, not silently overrun the caller."""
    if not isinstance(packet, dict) or \
            packet.get("kind") != "escalation_packet":
        raise ValueError("packet must be an escalation_packet dict")
    stakes = packet.get("stakes") or "normal"
    if total_wait_seconds is None:
        cap = _TOTAL_WAIT.get(stakes, 1200)
    elif isinstance(total_wait_seconds, bool) or \
            not isinstance(total_wait_seconds, (int, float)) or \
            not math.isfinite(total_wait_seconds) or \
            total_wait_seconds <= 0:
        raise ValueError("total_wait_seconds must be > 0, got "
                         f"{total_wait_seconds!r}")
    else:
        cap = total_wait_seconds
    hops = list(packet.get("channels") or []) + ["human"]
    if cap < _MIN_ACK_WINDOW * len(hops):
        raise ValueError(
            f"total_wait_seconds {cap} cannot give {len(hops)} "
            f"hops the {_MIN_ACK_WINDOW}s floor each; drop hops "
            "or raise the cap -- the plan must fit the caller")
    windows = []
    for ch in hops:
        w = learned_ack_window(
            outcomes, channel=ch, slot=packet.get("slot"),
            scheme=packet.get("scheme"), stakes=stakes,
            now=now, half_life_days=half_life_days)
        windows.append({"channel": ch,
                        "ack_window_seconds":
                            w["ack_window_seconds"],
                        "basis": w["basis"],
                        "window_too_short":
                            w["window_too_short"],
                        "censoring_rate": w["censoring_rate"],
                        "samples": w["samples"]})
    total = sum(w["ack_window_seconds"] for w in windows)
    shrunk = False
    if total > cap:
        shrunk = True
        scale = cap / total
        for w in windows:
            w["ack_window_seconds"] = max(
                _MIN_ACK_WINDOW,
                round(w["ack_window_seconds"] * scale))
        # Floor rounding can still overrun: trim the largest
        # window above the floor until the plan fits.
        while sum(w["ack_window_seconds"]
                  for w in windows) > cap:
            cand = max(windows,
                       key=lambda w: w["ack_window_seconds"])
            if cand["ack_window_seconds"] <= _MIN_ACK_WINDOW:
                break
            cand["ack_window_seconds"] -= 1
        total = sum(w["ack_window_seconds"] for w in windows)
    return {"kind": "escalation_wait_plan",
            "slot": packet.get("slot"),
            "scheme": packet.get("scheme"), "stakes": stakes,
            "total_wait_seconds": cap,
            "planned_total_seconds": total,
            "fits_total_wait": total <= cap,
            "windows_shrunk_to_fit": shrunk, "hops": windows,
            "note": "windows work backward from the caller's "
                    "total patience; per-hop defaults that sum "
                    "past it shrink, they do not overrun"}
