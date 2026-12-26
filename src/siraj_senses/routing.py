"""Trust routing: selective prediction for fused sense claims.

Corroboration says how strongly independent senses agree; conflicts
say where they disagree. Neither alone tells an agent what to *do*.
This module is that decision layer, from the selective-prediction
literature (Geifman & El-Yaniv): separate prediction from acceptance,
keep an abstention band instead of one cutoff, and scale the bar by
what a wrong action costs (risk-scaled thresholds).

Every corroboration claim gets one of three routes:

- ``accept``  -- act on it: score clears the stakes bar, at least two
  independent senses support it, and no conflict touching its events
  is severe enough to block.
- ``verify``  -- worth checking (another sense, a stronger model, a
  human): inside the abstention band, single-sense, or contradicted.
- ``abstain`` -- too weak to act on or spend verification on.

The bar is cost-derived, not magic: accepting a claim that is right
with strength ``p`` risks ``(1-p) * error_cost``; verifying costs
``verify_cost``. Accept only when ``p >= 1 - verify_cost/error_cost``
-- so reading a balance (cheap error) accepts easily and moving
money (expensive error) demands near-certainty. Named stakes are
just preset cost ratios.

Honesty rule, same as fusion: claim scores are a routing heuristic,
not calibrated probabilities, so thresholds are operating points to
tune with ``evaluate_routing`` on labeled data (coverage vs
selective risk), never guarantees.
"""

# stakes -> (error_cost, verify_cost); bar = 1 - verify/error
STAKES = {
    "low": (4.0, 1.0),        # bar 0.75 -> discounted below by band
    "normal": (8.0, 1.0),     # bar 0.875
    "high": (20.0, 1.0),      # bar 0.95
    "critical": (100.0, 1.0),  # bar 0.99
}
# The abstention band: verify from this fraction of the bar upward.
VERIFY_FRACTION = 0.6
# A conflict at/above this severity blocks acceptance outright.
CONFLICT_BLOCK = 0.5


def accept_bar(error_cost, verify_cost=1.0):
    """Cost-derived acceptance bar: accept when (1-p)*error <= verify."""
    if error_cost <= 0 or verify_cost < 0:
        raise ValueError("costs must be positive (verify may be 0)")
    return round(max(0.0, min(1.0, 1.0 - verify_cost / error_cost)), 4)


def _bar_for(stakes):
    if isinstance(stakes, (int, float)):  # explicit error:verify ratio
        return accept_bar(float(stakes), 1.0)
    try:
        error, verify = STAKES[stakes]
    except (KeyError, TypeError):
        raise ValueError(
            f"stakes must be one of {sorted(STAKES)} or a cost ratio, "
            f"got {stakes!r}") from None
    return accept_bar(error, verify)


def route_claim(claim, conflicts=(), stakes="normal"):
    """Route one corroboration claim: accept / verify / abstain.

    ``conflicts`` is the full conflict list; only conflicts touching
    this claim's events can block it -- an unrelated disagreement
    elsewhere never vetoes a clean claim.
    """
    bar = _bar_for(stakes)
    score = claim["score"]
    events = set(claim.get("events", []))
    touching = [c for c in conflicts if events & set(c.get("events", []))]
    worst = max((c["severity"] for c in touching), default=None)
    reasons = []
    if worst is not None and worst >= CONFLICT_BLOCK:
        decision = "verify"
        reasons.append(f"conflict severity {worst} blocks acceptance")
    elif score >= bar and claim.get("independent_senses", 1) >= 2:
        decision = "accept"
        reasons.append(f"score {score} >= bar {bar} for stakes={stakes}")
    elif score >= bar:
        decision = "verify"
        reasons.append("clears the bar on one sense only; "
                       "agreement must be independent")
    elif score >= bar * VERIFY_FRACTION:
        decision = "verify"
        reasons.append(f"score {score} in abstention band "
                       f"[{round(bar * VERIFY_FRACTION, 4)}, {bar})")
    else:
        decision = "abstain"
        reasons.append(f"score {score} below verify floor "
                       f"{round(bar * VERIFY_FRACTION, 4)}")
    return {"claim": claim["claim"], "kind": claim["kind"],
            "score": score, "decision": decision, "bar": bar,
            "stakes": stakes, "worst_touching_conflict": worst,
            "reasons": reasons}


def route_claims(claims, conflicts=(), stakes="normal"):
    """Route every claim; returns decisions in claim order.

    Stakes are validated even when there are no claims: a typo'd
    stakes value must never pass silently just because fusion found
    nothing to route (same rule as the streaming trust guard)."""
    _bar_for(stakes)
    return [route_claim(c, conflicts, stakes) for c in claims]


def evaluate_routing(decisions, correct):
    """Coverage vs selective risk on labeled outcomes.

    ``correct`` is a parallel list of bools (was the claim true?).
    Coverage = fraction accepted; selective risk = error rate among
    accepted (None when nothing was accepted -- undefined, not 0).
    This is the curve to tune stakes thresholds on real data.
    """
    if len(decisions) != len(correct):
        raise ValueError("decisions and correct must be parallel")
    accepted = [(d, ok) for d, ok in zip(decisions, correct)
                if d["decision"] == "accept"]
    n = len(decisions)
    return {
        "total": n,
        "accepted": len(accepted),
        "verified": sum(d["decision"] == "verify" for d in decisions),
        "abstained": sum(d["decision"] == "abstain" for d in decisions),
        "coverage": round(len(accepted) / n, 4) if n else None,
        "selective_risk": (round(
            sum(not ok for _, ok in accepted) / len(accepted), 4)
            if accepted else None),
    }
