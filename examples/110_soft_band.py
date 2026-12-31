"""Soft band membership: no cliff at the difficulty edge.

difficulty_stratified_baseline bands shared events easy
(d < 1/3) or hard (d >= 1/3), so one bystander verdict
flips an event's band and reprices the pair
discontinuously, though d=0.32 is far more like d=0.34
than like d=0. Crisp bins are discontinuous estimators;
fuzzy membership (Zadeh 1965) replaces the binary
partition with degrees summing to 1.
soft_band_membership=True: easy membership falls linearly
from 1 at d <= 1/6 to 0 at d >= 1/2 (50/50 at the old
1/3 edge), band counts accumulate fractionally, thin
fractional bands at the pooled rate, unknown difficulty
unchanged, mean membership entropy reported. Far from
the edge it is the stratified baseline exactly (easy
faults expect 1.3333, hard faults 1.5, entropy 0);
borderline double faults at d = 1/3 split 50/50 and
expect 0.375 vs crisp-hard 0.6667 (rho 0.4183 vs 0.4,
entropy 0.5) -- splitting dilutes both bands' base
rates, so a label flip never forgives. Zero deps:
  python3 examples/110_soft_band.py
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

for label, events in (("easy faults", EASY_FAULTS),
                      ("hard faults", HARD_FAULTS),
                      ("borderline", BORDER)):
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
        soft_band_membership=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "crisp rho",
          new["difficulty_stratified_rho"]["yolo"],
          "soft rho", new["soft_band_rho"]["yolo"],
          "expected", new["soft_band_expected"]["yolo"],
          "bands", new["soft_band_bands"]["yolo"],
          "entropy", new["soft_band_entropy"]["yolo"])
