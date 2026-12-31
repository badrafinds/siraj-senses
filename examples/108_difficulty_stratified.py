"""Difficulty-stratified baseline: stratify by difficulty
before forgiving shared failure.

expected_coincidence_baseline pools easy and hard shared
events, and pooled rates are weighted averages over case
mix (Simpson's paradox). A pair refuted often on hard
events carries an inflated pooled base rate that forgives
double faults on easy events, where nobody else failed.
difficulty_stratified_baseline=True sums expected
coincidence per difficulty band -- fraction of OTHER
exposed sources refuted at that timestamp, leave-pair-out
so a pair cannot label its own fault hard (easy < 1/3,
hard >= 1/3), each band shrunk exposed/(exposed+2), thin
bands at the pooled per-event rate. Bloc x4 + 4 splits +
2 double faults: faults on easy events with single faults
on hard ones expect 1.3333 stratified vs 1.6 pooled (rho
0.3636 vs 0.3509, taxed harder); every refutation on hard
events expects 1.5 vs 0.9 pooled (rho 0.3556 vs 0.3865,
forgiven). Zero deps:
  python3 examples/108_difficulty_stratified.py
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

for label, events in (("easy faults", EASY_FAULTS),
                      ("hard faults", HARD_FAULTS)):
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
        difficulty_stratified_baseline=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "pooled rho",
          new["expected_coincidence_rho"]["yolo"],
          "stratified rho",
          new["difficulty_stratified_rho"]["yolo"],
          "expected",
          new["difficulty_stratified_expected"]["yolo"],
          "bands", new["difficulty_stratified_bands"]["yolo"])
