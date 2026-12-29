"""The fusion brain: cross-modal grounding no single upstream provides.
Links OCR text to the detected object it sits on, speech segments to voice
activity, and produces one timeline an agent can reason over.

Corroboration: when *independent* senses agree on a claim (OCR text sits
on a detected object, heard/read text literally appears in a document,
speech falls inside a voice-activity window, OCR and speech produce the
same text), fusion scores how much stronger the claim is than any single
sense alone. The score is a discounted noisy-OR over modalities:

    score = 1 - prod(1 - confidence_m * link_weight_m)   per modality m

Only the strongest event per modality counts, so the same sense repeated
never inflates a claim — agreement must come from a different sense.
This is a transparent heuristic for ranking/routing, not a calibrated
probability: upstream confidences are not calibrated against each other.

Numeric slot agreement is corroboration's other mirror (conflicts.py
flags senses reading *different* numbers for one labelled slot; until
now agreement only meant "no conflict", which routing cannot act on).
Consensus-agreement research (multi-model OCR consensus entropy) says
agreement is evidence only from *independent* witnesses -- correlated
witnesses agreeing is one witness repeated -- so a numeric claim
needs >=2 modalities AND >=2 sources. Invented guard on top: shared
ambiguity is not agreement. "1,234" seen and "one fifty"-style
candidate sets that merely *overlap* on one reading still carry the
other reading, so each supporter's link weight is discounted by
1/len(candidates) (and halved again for a merely near, rounded match
instead of an exact one). Two senses both unsure between 1234 and
1.234 therefore verify; they never accept a value neither pinned.

Missing-sense ignorance mass: renormalising surviving fusion
weights when an expected sense is absent sharpens the posterior
precisely because contradicting evidence was removed, with no
signal of what was not seen (Dempster-Shafer: ignorance is mass
on the universal hypothesis, not redistributed). So fuse() can
declare expected_modalities with weights; an absent sense's share
becomes explicit ignorance_mass, corroboration is capped at
1 - ignorance_mass, and the output names the missing senses.
Default (nothing expected) caps nothing, exactly as before.

Per-claim vacuity attribution (opt-in): session-global ignorance
prices every claim alike, but modality importance is claim-
dependent -- a missing speech sense should cap a seen-and-heard
claim harder than text-on-object, which never needed ears (the
MCCF vacuity vector, localised to the absent stream; recent
missing-modality work likewise finds no global modality-weight
table fits every sample). With per_claim_vacuity, each claim's
ignorance is the missing share among only the modalities that
could support or contradict its kind, the claim carries its
vacuity vector {modality: share}, and cap_lift_sense names the
one sense whose return would lift its cap most -- routing can
ask for that sense instead of a generic re-check. An irrelevant
absent sense caps nothing; an unknown claim kind treats every
expected sense as relevant (conservative, never a free pass).

Shapley sense credit (opt-in): a corroboration score says how
strong a claim is, never which sense made it -- a sense riding
along at near-zero marginal contribution looks like corroboration
while the claim is silently unimodal (SHAPE: Shapley modality
contribution, with cooperation C = V(AB)-V(A)-V(B) separating
synergy from redundancy; PID work likewise separates unique from
redundant/synergistic information). With sense_credit, each claim
carries exact Shapley values over its modality coalitions (noisy-OR
value function; <=7 modalities, enumerated exactly): credits sum
to the uncapped score (conservation), equal senses get equal
credit, a dummy sense gets zero, and riding_along_senses names
present senses under 5% of the credit. Pairwise cooperation is
reported too; under noisy-OR it is always <=0 (redundancy, never
invented synergy). Credit for present senses pairs with vacuity
for absent ones: one conservation ledger per claim.

Unique-credit / shared-pool ledger (same opt-in): Shapley splits
the score fairly but hides how much any one sense uniquely proves
-- leave-one-out attribution alone errs the other way, zeroing
redundant-but-real senses (LOCO/Hi-Fi separates unique from
redundant/synergistic for exactly this reason; PID likewise).
So each claim also carries unique_credit (leave-one-sense-out:
V(full) - V(full without it), what the score actually loses if
that sense vanishes), unique_credit_total, and shared_pool =
score - sum(unique), the redundant overlap no single sense owns
(always >= 0 under noisy-OR; a lone sense's pool is 0, its whole
score is unique). shared_pool_dominant flags a multi-sense claim
whose score is mostly pool -- corroboration by overlap, which is
robustness if the senses are independent and echo if they are
not; the ledger names the split, routing decides which.

Identifier slots complete the mirror: identifiers were skipped as
arithmetic, so a misread ISBN flowed through unchecked. Now a
label-anchored reading (ISBN/IBAN/barcode, written or spoken
digit-by-digit) is checksum-checked in fusion -- agreement on a
well-formed identifier claims, agreement on an impossible one
conflicts with the checksum channel itself, disagreement lets the
checksum eliminate (never confirm: the touching conflict keeps
routing at verify), and two well-formed rivals conflict because
the checksum cannot decide between them.
"""
import itertools
import math

from .checkdigit import extract_identifier_slots, identifier_repair
from .conflicts import extract_numeric_slots, find_conflicts
from .credibility import validate_discounts
from .routing import route_claims
from .events import SenseEvent, Modality


def _iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    union = area(a) + area(b) - inter
    return inter / union if union else 0.0


def _contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1]
            and outer[2] >= inner[2] and outer[3] >= inner[3])


def _area(box):
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def corroboration_score(support, credibility=None):
    """Discounted noisy-OR over independent modalities.

    ``support`` is a list of ``(event, link_weight)`` pairs, weight in
    0..1 expressing how tightly the event is linked to the claim
    (1.0 = exact/contained, lower = partial overlap). Returns
    ``(score, modalities)``; a single modality scores exactly its own
    discounted confidence — corroboration never invents strength.
    """
    best = _effective_by_modality(
        support, validate_discounts(credibility))
    return round(_noisy_or(best.values()), 4), sorted(best)


def _effective_by_modality(support, discounts):
    """Strongest discounted effective confidence per modality --
    the exact inputs corroboration_score combines, kept so credit
    attribution decomposes the same numbers that made the score."""
    best = {}
    for event, weight in support:
        # Learned credibility discounts a repeat offender's
        # effective confidence; it never boosts (<= 1).
        effective = (event.confidence * max(0.0, min(1.0, weight))
                     * discounts.get(event.source, 1.0))
        modality = event.modality.value
        if modality not in best or effective > best[modality]:
            best[modality] = effective
    return best


def _noisy_or(effectives):
    remaining = 1.0
    for effective in effectives:
        remaining *= 1.0 - effective
    return 1.0 - remaining


def _validate_effective(effective):
    if not isinstance(effective, dict) or not effective:
        raise ValueError("effective must be a non-empty dict of "
                         "modality -> effective confidence")
    for modality, value in effective.items():
        if isinstance(value, bool) or not isinstance(
                value, (int, float)) or not 0.0 <= float(value) <= 1.0:
            raise ValueError("effective confidences must be "
                             "numbers in [0, 1]")


def unique_sense_credit(effective):
    """Leave-one-sense-out unique credit per modality.

    unique_i = V(full) - V(full without i): what the noisy-OR
    score actually loses if that sense vanishes. Unlike Shapley
    credit these need not sum to the score -- the remainder is
    the shared pool, redundant overlap no single sense owns.
    A lone sense's unique credit is its whole score; a dummy
    sense (0.0) and a sense beside a certain one (1.0) both
    uniquely prove nothing. Invalid inputs raise."""
    _validate_effective(effective)
    full = _noisy_or(effective.values())
    return {name: round(full - _noisy_or(
                effective[m] for m in effective if m != name), 4)
            for name in sorted(effective)}


def shapley_sense_credit(effective):
    """Exact Shapley credit per modality for a noisy-OR claim.

    ``effective`` maps modality -> effective confidence in [0, 1]
    (the strongest discounted support per modality). Value of a
    coalition is its noisy-OR score, empty coalition 0, so credits
    sum exactly to the full score: conservation, no invented or
    lost strength. Enumerated over all coalitions (modalities are
    few); invalid inputs raise rather than attribute nonsense."""
    _validate_effective(effective)
    names = sorted(effective)
    n = len(names)
    credit = {}
    for name in names:
        others = [m for m in names if m != name]
        total = 0.0
        for size in range(n):
            weight = (math.factorial(size)
                      * math.factorial(n - size - 1)
                      / math.factorial(n))
            for coalition in itertools.combinations(others, size):
                base = _noisy_or(effective[m] for m in coalition)
                with_name = _noisy_or(
                    [effective[m] for m in coalition]
                    + [effective[name]])
                total += weight * (with_name - base)
        credit[name] = round(total, 4)
    return credit


def _sense_credit_fields(effective):
    """Claim fields for sense_credit: Shapley credit, shares,
    dominant/riding-along senses, pairwise cooperation."""
    credit = shapley_sense_credit(effective)
    total = _noisy_or(effective.values())
    share = {m: (round(credit[m] / total, 4) if total > 0 else 0.0)
             for m in credit}
    cooperation = {}
    for a, b in itertools.combinations(sorted(effective), 2):
        # SHAPE cooperation: V(AB)-V(A)-V(B)+V(empty). Noisy-OR
        # makes this -ea*eb: redundancy priced, synergy never
        # claimed where the value function cannot produce it.
        cooperation[f"{a}+{b}"] = round(
            _noisy_or([effective[a], effective[b]])
            - effective[a] - effective[b], 4)
    unique = unique_sense_credit(effective)
    unique_total = round(sum(unique.values()), 4)
    # Shared pool: score no single sense uniquely owns. >= 0
    # under noisy-OR (sum of leave-one-out drops never exceeds
    # the score); clamp only against float dust.
    shared_pool = round(max(0.0, total - unique_total), 4)
    shared_share = (round(shared_pool / total, 4)
                    if total > 0 else 0.0)
    return {
        "sense_credit": credit,
        "credit_share": share,
        "dominant_sense": (max(credit, key=lambda m: credit[m])
                           if total > 0 else None),
        "riding_along_senses": sorted(
            m for m in credit
            if len(credit) > 1 and share[m] < 0.05),
        "cooperation": cooperation,
        "unique_credit": unique,
        "unique_credit_total": unique_total,
        "shared_pool": shared_pool,
        "shared_pool_share": shared_share,
        "shared_pool_dominant": bool(
            len(credit) > 1 and shared_share > 0.5)}


def _expected_weights(expected):
    """Validate expected_modalities -> {modality_value: weight}.

    A dict maps modality -> share weight in (0, 1]; a list/tuple/set
    of modalities means equal shares. Unknown modality, bool/str
    weight, out-of-range weight, or an empty declaration raises --
    silently ignoring a declared sense would recreate the exact
    renormalisation flaw this exists to stop.
    """
    if expected is None:
        return {}
    if isinstance(expected, dict):
        items = list(expected.items())
    elif isinstance(expected, (list, tuple, set)):
        items = [(m, 1.0) for m in expected]
    else:
        raise ValueError("expected_modalities must be a dict of "
                         "modality weights or a list of modalities")
    if not items:
        raise ValueError("expected_modalities must not be empty")
    weights = {}
    for modality, weight in items:
        name = modality.value if isinstance(modality, Modality) \
            else modality
        if name not in {m.value for m in Modality}:
            raise ValueError(f"unknown expected modality: {name!r}")
        if isinstance(weight, bool) or not isinstance(
                weight, (int, float)) or not 0.0 < float(weight) <= 1.0:
            raise ValueError("expected modality weights must be "
                             "numbers in (0, 1]")
        if name in weights:
            raise ValueError(f"duplicate expected modality: {name!r}")
        weights[name] = float(weight)
    return weights


# Which senses could support OR contradict each claim kind. A
# missing sense outside this set is vacuous for the claim: it
# could not have changed the verdict, so it must not cap it.
_CLAIM_RELEVANCE = {
    "text_on_object": ("vision", "ocr"),
    "speech_is_voice": ("speech", "voice_activity"),
    "text_in_document": ("ocr", "speech", "text"),
    "seen_and_heard": ("ocr", "speech"),
    "numeric_slot_agreement": ("ocr", "text", "speech"),
    "identifier_slot_agreement": ("ocr", "text", "speech"),
    "identifier_checksum_tiebreak": ("ocr", "text", "speech"),
}


def _claim_vacuity(kind, expected_weights, missing):
    """Per-claim ignorance: missing share among relevant senses.

    Returns (ignorance, relevant, relevant_missing, vacuity,
    cap_lift_sense). Unknown kinds: every expected sense counts
    as relevant, so an unmapped claim never gets a free pass.
    No relevant sense declared -> ignorance 0 (nothing relevant
    was promised, so nothing relevant is missing)."""
    relevant = [m for m in _CLAIM_RELEVANCE.get(
        kind, tuple(expected_weights)) if m in expected_weights]
    relevant_total = sum(expected_weights[m] for m in relevant)
    relevant_missing = [m for m in relevant if m in missing]
    if not relevant_total:
        return 0.0, relevant, [], {}, None
    vacuity = {m: round(expected_weights[m] / relevant_total, 4)
               for m in relevant_missing}
    ignorance = round(sum(vacuity.values()), 4)
    cap_lift = (max(relevant_missing,
                    key=lambda m: expected_weights[m])
                if relevant_missing else None)
    return ignorance, relevant, relevant_missing, vacuity, cap_lift


def _claim(kind, text, support, credibility=None):
    score, modalities = corroboration_score(support, credibility)
    return {"kind": kind, "claim": text, "score": score,
            "modalities": modalities,
            "events": [e.id for e, _ in support],
            "independent_senses": len(modalities),
            "_effective": _effective_by_modality(
                support, validate_discounts(credibility))}


def _close(a, b):
    return (abs(a - b) <= 0.01
            or abs(a - b) <= 0.001 * max(abs(a), abs(b)))


def _fmt_value(v):
    return int(v) if float(v) == int(v) else v


def _numeric_claims(ev, discounts):
    """Labelled-slot numeric agreement as routable claims.

    Hypothesis-driven: every candidate reading of every observation
    is tried as the agreed value; supporters are observations (one
    per event, strongest weight) whose candidate set contains that
    reading within tolerance and whose unit is compatible. The best
    hypothesis per slot wins, its supporters are consumed, and the
    search repeats -- so two different corroborated totals in one
    session both claim, but no observation corroborates twice.
    """
    pool = [e for e in ev if e.text and e.modality in
            (Modality.OCR, Modality.TEXT, Modality.SPEECH)]
    by_slot = {}
    seen = set()
    for e in pool:
        for slot in extract_numeric_slots(
                e.text, (e.meta or {}).get("slot")):
            key = (e.id, slot["slot"], tuple(slot["candidates"]),
                   slot["unit"])
            if key in seen:
                continue
            seen.add(key)
            by_slot.setdefault(slot["slot"], []).append((e, slot))
    claims = []
    for slot_name, observations in sorted(by_slot.items()):
        remaining = list(observations)
        while remaining:
            best = None
            units = sorted({s["unit"] for _, s in remaining
                            if s["unit"]}) + [None]
            for _, seed in remaining:
                for value in seed["candidates"]:
                    for unit in units:
                        support = {}
                        for e, s in remaining:
                            if unit is None and s["unit"] is not None:
                                continue
                            if unit is not None and s["unit"] not in (
                                    unit, None):
                                continue
                            diffs = [abs(c - value)
                                     for c in s["candidates"]
                                     if _close(c, value)]
                            if not diffs:
                                continue
                            exact = min(diffs) == 0
                            # Shared ambiguity is not agreement:
                            # an observation still carrying another
                            # reading supports this one only in
                            # proportion to its specificity.
                            weight = (1.0 / len(s["candidates"])
                                      * (1.0 if exact else 0.5))
                            if (e.id not in support
                                    or weight > support[e.id][1]):
                                support[e.id] = (e, weight, s, exact)
                        supporters = list(support.values())
                        if not all(x for *_, x in supporters):
                            # Near agreement pins no exact value, so
                            # every supporter is discounted -- the
                            # seed matching its own hypothesis is
                            # not exactness evidence.
                            supporters = [(e, w * 0.5, s, x)
                                          for e, w, s, x in supporters]
                        modalities = {e.modality.value
                                      for e, *_ in supporters}
                        sources = {e.source for e, *_ in supporters}
                        if len(modalities) < 2 or len(sources) < 2:
                            continue  # correlated witnesses: no claim
                        score, _ = corroboration_score(
                            [(e, w) for e, w, _, _ in supporters],
                            discounts)
                        alternatives = sorted({
                            c for _, _, s, _ in supporters
                            for c in s["candidates"]
                            if not _close(c, value)})
                        rank = (score, len(modalities),
                                -len(alternatives))
                        if best is None or rank > best[0]:
                            best = (rank, value, unit, supporters,
                                    score, alternatives)
            if best is None:
                break
            _, value, unit, supporters, score, alternatives = best
            exact = all(x for *_, x in supporters)
            modalities = sorted({e.modality.value
                                 for e, *_ in supporters})
            # A value is only claimed when a supporter pins it: one
            # unambiguous exact reading. Shared ambiguity (every
            # supporter still carrying another reading) and near
            # agreement (1000 vs 1001) claim no single value --
            # picking the seed's reading would be a silent guess.
            pinned = any(len(s["candidates"]) == 1 and x
                         for _, _, s, x in supporters)
            matched = [min(s["candidates"],
                           key=lambda c: abs(c - value))
                       for _, _, s, _ in supporters]
            readings = sorted({_fmt_value(value)} | {
                _fmt_value(a) for a in alternatives})
            unit_text = f" {unit}" if unit else ""
            if alternatives and not pinned:
                claim_text = (f"{slot_name} ambiguous between "
                              + " / ".join(str(r) for r in readings)
                              + f"{unit_text}, agreed by "
                              + " + ".join(modalities)
                              + " -- shared ambiguity, verify")
                claimed, value_range = None, None
            elif not exact:
                lo, hi = min(matched), max(matched)
                claim_text = (f"{slot_name} near {_fmt_value(lo)}"
                              f"-{_fmt_value(hi)}{unit_text} agreed by "
                              + " + ".join(modalities)
                              + " (near/rounded agreement)")
                claimed = None
                value_range = [_fmt_value(lo), _fmt_value(hi)]
            else:
                claim_text = (f"{slot_name} = {_fmt_value(value)}"
                              f"{unit_text} agreed by "
                              + " + ".join(modalities))
                if alternatives:
                    claim_text += (" (ambiguous: also reads "
                                   + ", ".join(str(_fmt_value(a))
                                               for a in alternatives)
                                   + ")")
                claimed, value_range = _fmt_value(value), None
            claims.append({
                "kind": "numeric_slot_agreement",
                "claim": claim_text, "score": score,
                "modalities": modalities,
                "events": [e.id for e, *_ in supporters],
                "independent_senses": len(modalities),
                "slot": slot_name, "value": claimed,
                "value_range": value_range,
                "readings": readings,
                "unit": unit,
                "values": [s["raw"] for _, _, s, _ in supporters],
                "_effective": _effective_by_modality(
                    [(e, w) for e, w, _, _ in supporters], discounts),
                "exact": exact,
                "ambiguous": bool(alternatives),
                "alternatives": [_fmt_value(a)
                                  for a in alternatives]})
            used = {(e.id, s["raw"]) for e, _, s, _ in supporters}
            remaining = [(e, s) for e, s in remaining
                         if (e.id, s["raw"]) not in used
                         and not (e.id in {x.id for x, *_ in supporters}
                                  and any(_close(c, value)
                                          for c in s["candidates"]))]
    return claims


def _identifier_claims(ev, discounts):
    """Labelled identifier readings as claims + checksum conflicts.

    Returns (claims, conflicts). The checksum is a third channel:
    it can eliminate a reading deterministically, but a pass is
    well-formed only (false pass named), so a tie-break survivor
    still carries a touching conflict and routing verifies it --
    elimination is not confirmation, in fusion as in checkdigit.
    """
    pool = [e for e in ev if e.text and e.modality in
            (Modality.OCR, Modality.TEXT, Modality.SPEECH)]
    by_slot = {}
    seen = set()
    for e in pool:
        for obs in extract_identifier_slots(
                e.text, (e.meta or {}).get("slot")):
            key = (e.id, obs["slot"], obs["value"])
            if key in seen:
                continue
            seen.add(key)
            by_slot.setdefault(obs["slot"], []).append((e, obs))
    claims, conflicts = [], []

    def conflict(kind, text, events, severity, extra):
        out = {"kind": kind, "claim": text,
               "severity": round(severity, 4),
               "modalities": sorted({e.modality.value
                                     for e in events}),
               "events": [e.id for e in events],
               "action": "verify_before_acting"}
        out.update(extra)
        conflicts.append(out)

    def repair_suspects(obs):
        if not obs["scheme"] or obs["shape_error"] or obs["valid"]:
            return []
        try:
            return [c["value"] for c in identifier_repair(
                obs["value"], obs["scheme"])["candidates"]]
        except ValueError:
            return []

    for slot, observations in sorted(by_slot.items()):
        readings = {}
        for e, obs in observations:
            readings.setdefault(obs["value"], []).append((e, obs))
        valid = {v: rows for v, rows in readings.items()
                 if rows[0][1]["valid"]}
        invalid = {v: rows for v, rows in readings.items()
                   if not rows[0][1]["valid"]}
        all_events = [e for e, _ in observations]
        if len(readings) == 1 and valid:
            value, rows = next(iter(valid.items()))
            modalities = {e.modality.value for e, _ in rows}
            sources = {e.source for e, _ in rows}
            if len(modalities) < 2 or len(sources) < 2:
                continue  # one witness, well-formed: nothing to route
            obs = rows[0][1]
            score, mods = corroboration_score(
                [(e, 1.0) for e, _ in rows], discounts)
            claims.append({
                "kind": "identifier_slot_agreement",
                "claim": (f"{slot} = {value} agreed by "
                          + " + ".join(mods)
                          + f" ({obs['scheme']} checksum passes; "
                          "well-formed only, not proof it is real)"),
                "score": score, "modalities": mods,
                "events": [e.id for e, _ in rows],
                "independent_senses": len(mods),
                "slot": slot, "value": value,
                "scheme": obs["scheme"],
                "values": [o["raw"] for _, o in rows],
                "_effective": _effective_by_modality(
                    [(e, 1.0) for e, _ in rows], discounts),
                "checksum_valid": True, "well_formed_only": True,
                "confirmed": False,
                "false_pass": obs["false_pass"],
                "eliminated": []})
        elif len(valid) == 1 and invalid:
            value, rows = next(iter(valid.items()))
            obs = rows[0][1]
            score, mods = corroboration_score(
                [(e, 1.0) for e, _ in rows], discounts)
            eliminated = sorted(invalid)
            claims.append({
                "kind": "identifier_checksum_tiebreak",
                "claim": (f"{slot} = {value} survives: rival "
                          f"reading(s) {', '.join(eliminated)} fail "
                          f"their own {obs['scheme']} checksum and "
                          "are eliminated, never confirmed -- "
                          "verify by read-back or a second sense"),
                "score": score, "modalities": mods,
                "events": [e.id for e, _ in rows],
                "independent_senses": len(mods),
                "slot": slot, "value": value,
                "scheme": obs["scheme"],
                "values": [o["raw"] for _, o in rows],
                "_effective": _effective_by_modality(
                    [(e, 1.0) for e, _ in rows], discounts),
                "checksum_valid": True, "well_formed_only": True,
                "confirmed": False,
                "false_pass": obs["false_pass"],
                "eliminated": eliminated})
            weaker = min(max(e.confidence for e, _ in rows),
                         max(e.confidence for rows2 in
                             invalid.values() for e, _ in rows2))
            conflict(
                "identifier_slot_mismatch",
                f"{slot} readings disagree ({value} vs "
                f"{', '.join(eliminated)}); checksum eliminates "
                "the failing side but cannot confirm the survivor",
                all_events, weaker,
                {"slot": slot, "scheme": obs["scheme"],
                 "readings": sorted(readings),
                 "eliminated": eliminated, "survivor": value})
        elif len(valid) >= 2:
            weaker = min(max(e.confidence for e, _ in rows)
                         for rows in valid.values())
            conflict(
                "identifier_slot_mismatch",
                f"{slot} readings {', '.join(sorted(valid))} all "
                "pass their checksum -- well-formed rivals, the "
                "checksum cannot decide; verify which is meant",
                all_events, weaker,
                {"slot": slot,
                 "scheme": observations[0][1]["scheme"],
                 "readings": sorted(readings),
                 "eliminated": sorted(invalid), "survivor": None})
        else:
            # No well-formed reading: every sense agrees on, or
            # offers, an identifier that cannot be the issued one
            # (or is not even the right shape / Bookland prefix).
            rows = observations
            reasons = []
            for value in sorted(readings):
                o = readings[value][0][1]
                if o["shape_error"]:
                    reasons.append(f"{value}: {o['shape_error']}")
                elif o["prefix_ok"] is False:
                    reasons.append(
                        f"{value}: outside the 978/979 Bookland "
                        "range, so not an ISBN-13 whatever its "
                        "barcode checksum says")
                else:
                    reasons.append(
                        f"{value}: fails its own {o['scheme']} "
                        "checksum")
            suspects = sorted({s for _, o in rows
                               for s in repair_suspects(o)})
            conflict(
                "identifier_checksum_failure",
                f"{slot} cannot be read as issued -- "
                + "; ".join(reasons)
                + ("; repair suspects (never auto-applied): "
                   + ", ".join(suspects) if suspects else ""),
                all_events,
                min(e.confidence for e, _ in rows) * 0.9,
                {"slot": slot,
                 "scheme": observations[0][1]["scheme"],
                 "readings": sorted(readings),
                 "eliminated": sorted(readings), "survivor": None,
                 "repair_suspects": suspects})
    return claims, conflicts



def fuse(events: list[SenseEvent], min_confidence: float = 0.25,
         stakes="normal", credibility=None,
         expected_modalities=None,
         per_claim_vacuity: bool = False,
         sense_credit: bool = False) -> dict:
    """Fuse events; ``credibility`` optionally discounts sources by
    learned history ({source: discount in (0, 1]} or a
    credibility_from_sessions() report) so a repeat offender's
    claims score lower and routing verifies instead of accepting.
    ``expected_modalities`` (dict modality->weight in (0,1], or a
    list for equal shares) declares senses that should have run:
    an absent one's share becomes ignorance mass capping every
    corroboration score at 1 - ignorance_mass, instead of the
    survivors silently renormalising to full confidence. A sense
    whose events all fall below min_confidence counts as missing:
    it contributed no usable evidence. ``per_claim_vacuity=True``
    attributes that ignorance per claim kind instead of session-
    globally (see module docstring); it needs expected_modalities
    to attribute against and raises without it.
    ``sense_credit=True`` adds exact Shapley credit per present
    modality (summing to the uncapped score), credit shares,
    dominant/riding-along senses, pairwise cooperation, and the
    unique-credit/shared-pool ledger (leave-one-sense-out proof
    vs redundant overlap no single sense owns); the score and
    routing are unchanged either way."""
    if not isinstance(per_claim_vacuity, bool):
        raise ValueError("per_claim_vacuity must be a bool")
    if not isinstance(sense_credit, bool):
        raise ValueError("sense_credit must be a bool")
    discounts = validate_discounts(credibility)
    expected_weights = _expected_weights(expected_modalities)
    if per_claim_vacuity and not expected_weights:
        raise ValueError("per_claim_vacuity needs "
                         "expected_modalities to attribute against")
    ev = [e for e in events if e.confidence >= min_confidence]
    _norm = lambda e: e.bbox and all(0.0 <= v <= 1.0 for v in e.bbox)
    objects = [e for e in ev if e.modality == Modality.VISION and _norm(e)]
    texts = [e for e in ev if e.modality == Modality.OCR and e.bbox]
    groundable = [t for t in texts if _norm(t)]  # pixel boxes never ground wrong
    links, claims = [], []
    for t in groundable:
        best = None
        for o in objects:
            contained = _contains(o.bbox, t.bbox)
            score = 1.0 if contained else _iou(o.bbox, t.bbox)
            # Contained ties all score 1.0: the smallest containing
            # box is the specific object the text sits on (a bottle
            # label grounds to the bottle, not the table under it).
            # Then higher confidence, then label/id, so the winner
            # never depends on detection order.
            rank = (score, -_area(o.bbox) if contained else 0.0,
                    o.confidence)
            if (best is None or rank > best[2]
                    or (rank == best[2]
                        and (o.label, o.id) < (best[0].label, best[0].id))):
                best = (o, score, rank)
        if best and best[1] > 0:
            links.append({"text_event": t.id, "text": t.text,
                          "on_object": best[0].label,
                          "object_event": best[0].id,
                          "score": round(best[1], 3)})
            claims.append(_claim(
                "text_on_object",
                f"{t.text!r} is printed on {best[0].label!r}",
                [(t, 1.0), (best[0], best[1])], discounts))
    speech = [e for e in ev if e.modality == Modality.SPEECH]
    vad = [e for e in ev if e.modality == Modality.VOICE_ACTIVITY]
    for s in speech:
        confirming = [v for v in vad
                      if v.start is not None and s.start is not None
                      and v.start <= s.start and (v.end or 0) >= (s.end or 0)]
        s.meta["vad_confirmed"] = bool(confirming) if vad else None
        if confirming:
            claims.append(_claim(
                "speech_is_voice",
                f"speech {s.text!r} is real voice activity",
                [(s, 1.0), (confirming[0], 1.0)], discounts))
    documents = [e for e in ev if e.modality == Modality.TEXT]
    # Cross-modal: OCR/speech text that literally appears in a read
    # document is grounded in that document (exact normalized match,
    # never fuzzy-invented).
    _norm_text = lambda s: " ".join(str(s).lower().split()).strip(" .")
    doc_links = []
    for e in texts + speech:
        needle = _norm_text(e.text)
        if len(needle) < 4:
            continue
        for d in documents:
            if needle in _norm_text(d.text):
                doc_links.append({"event": e.id, "modality": e.modality.value,
                                  "text": e.text, "document_event": d.id,
                                  "document": d.meta.get("path") or d.label})
                claims.append(_claim(
                    "text_in_document",
                    f"{e.text!r} appears in {d.meta.get('path') or d.label!r}",
                    [(e, 1.0), (d, 1.0)], discounts))
    # Two senses producing the same text independently (seen + heard).
    heard = {_norm_text(s.text): s for s in speech if len(_norm_text(s.text)) >= 4}
    for t in texts:
        match = heard.get(_norm_text(t.text))
        if match is not None:
            claims.append(_claim(
                "seen_and_heard",
                f"{t.text!r} was both seen and heard",
                [(t, 1.0), (match, 1.0)], discounts))
    claims.extend(_numeric_claims(ev, discounts))
    identifier_claims, identifier_conflicts = _identifier_claims(
        ev, discounts)
    claims.extend(identifier_claims)
    # Merge duplicate claims (same kind + text): keep the strongest,
    # unioning support so extra independent senses still count once.
    merged = {}
    for c in claims:
        key = (c["kind"], c["claim"])
        if key not in merged or c["score"] > merged[key]["score"]:
            merged[key] = c
    # Missing-sense ignorance mass: cap, never renormalise.
    present = sorted({e.modality.value for e in ev})
    missing = sorted(set(expected_weights) - set(present))
    total_weight = sum(expected_weights.values())
    ignorance = (round(sum(expected_weights[m] for m in missing)
                       / total_weight, 4) if total_weight else 0.0)
    score_cap = round(1.0 - ignorance, 4)
    if expected_weights:
        for c in merged.values():
            c["uncapped_score"] = c["score"]
            if per_claim_vacuity:
                (claim_ignorance, relevant, relevant_missing,
                 vacuity, cap_lift) = _claim_vacuity(
                     c["kind"], expected_weights, set(missing))
                claim_cap = round(1.0 - claim_ignorance, 4)
                c["score"] = round(min(c["score"], claim_cap), 4)
                c["ignorance_mass"] = claim_ignorance
                c["session_ignorance_mass"] = ignorance
                c["score_cap"] = claim_cap
                c["relevant_modalities"] = relevant
                c["missing_modalities"] = relevant_missing
                c["vacuity"] = vacuity
                c["cap_lift_sense"] = cap_lift
            else:
                c["score"] = round(min(c["score"], score_cap), 4)
                c["ignorance_mass"] = ignorance
                c["missing_modalities"] = missing
    for c in merged.values():
        effective = c.pop("_effective", {})
        if sense_credit and effective:
            c.update(_sense_credit_fields(effective))
    corroboration = sorted(merged.values(),
                           key=lambda c: c["score"], reverse=True)
    conflicts = sorted(find_conflicts(ev, min_confidence)
                       + identifier_conflicts,
                       key=lambda c: c["severity"], reverse=True)
    routing = route_claims(corroboration, conflicts, stakes)
    timeline = sorted(ev, key=lambda e: (e.start if e.start is not None else 0, e.ts))
    return {"events": [e.to_dict() for e in timeline],
            "grounding_links": links,
            "document_links": doc_links,
            "corroboration": corroboration,
            "conflicts": conflicts,
            "routing": routing,
            "missing_senses": {
                "expected": sorted(expected_weights),
                "present": [m for m in sorted(expected_weights)
                            if m in present],
                "missing": missing,
                "ignorance_mass": ignorance,
                "per_claim_vacuity": per_claim_vacuity,
                "sense_credit": sense_credit,
                "score_cap": score_cap},
            "credibility_applied": {src: d for src, d in
                                    sorted(discounts.items())
                                    if d < 1.0},
            "summary": {"objects": len(objects), "texts": len(texts),
                        "speech_segments": len(speech),
                        "documents": len(documents),
                        "corroborated_claims": len(corroboration),
                        "strongest_claim": (corroboration[0]["score"]
                                            if corroboration else None),
                        "ignorance_mass": ignorance,
                        "missing_modalities": missing,
                        "conflicts": len(conflicts),
                        "worst_conflict": (conflicts[0]["severity"]
                                           if conflicts else None),
                        "accepted": sum(r["decision"] == "accept"
                                        for r in routing),
                        "verify": sum(r["decision"] == "verify"
                                      for r in routing),
                        "abstained": sum(r["decision"] == "abstain"
                                         for r in routing),
                        "transcript": " ".join(s.text for s in speech if s.text),
                        "read_text": " ".join(t.text for t in texts if t.text),
                        "document_text": "\n\n".join(d.text for d in documents if d.text)}}
