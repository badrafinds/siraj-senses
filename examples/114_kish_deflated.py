"""Kish-deflated band shrink: halves are weaker evidence.

soft bands shrink on fractional exposed (sum of shares),
but a band built from eight half-events is weaker evidence
than one built from four whole events at the same exposed
4. Kish's effective sample size prices unequal weights;
here the halves are perfectly co-members of the other
band, so kish_deflated_band_shrink deflates by the
co-membership mass: per band n_eff = exposed - sum of
share(1-share) (eight halves -> 2, four wholes -> 4,
crisp bands untouched). n_eff drives the thin-band (< 2)
pooled fallback and the shrink n_eff/(n_eff+2). The
dilution correction still applies on top, capped at
stratified, floored at split-dilution expected -- never
less relief than split, never more than stratified.
Borderline: hard band n_eff 1, thin, pooled 0.1 instead
of soft 0.25; raw kish 0.269 floored to split 0.425.
Zero deps:
  python3 examples/114_kish_deflated.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_partner_diversity import DAY, NOW
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

for label, events in (("easy faults", EASY_FAULTS),
                      ("hard faults", HARD_FAULTS),
                      ("borderline", BORDER),
                      ("all borderline", ALL_BORDER)):
    sessions, outcomes = with_bystanders(events)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=True,
        dissent_proven_independence=True,
        double_fault_clawback=True,
        expected_coincidence_baseline=True,
        difficulty_stratified_baseline=True,
        soft_band_membership=True,
        split_dilution_correction=True,
        kish_deflated_band_shrink=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "soft",
          new["soft_band_expected"]["yolo"],
          "split", new["split_dilution_expected"]["yolo"],
          "kish raw", new["kish_raw_expected"]["yolo"],
          "kish", new["kish_expected"]["yolo"],
          "band n_eff", new["kish_band_n_eff"]["yolo"],
          "rho", new["kish_rho"]["yolo"])
