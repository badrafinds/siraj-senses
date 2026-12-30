"""Correlation ceiling: many labels, one witness.

witness_diversity decays repeats of one label, but distinct
labels that always show up together, agreeing, are one
witness wearing many hats -- Kish's design effect caps a
correlated bloc's effective size at 1/rho however many
labels it recruits. correlation_ceiling=True estimates each
source's witness-pair correlation from the journal itself
(Jaccard overlap of witnessed corroborated sessions, shrunk
toward 0 on thin evidence) and scales corroborated
substance by n_eff/n, n_eff = n/(1+(n-1)rho), floored at
the solo rate. Bloc x4: rho 0.6667, n_eff 1.2 of 2 labels,
weight 0.5238 vs witness 0.6; bloc x20 hits the ceiling
(rho 0.9091, n_eff 1.0476, floored weight 0.75); varied or
alternating witnesses price at rho 0 and pay full. Zero
deps:
  python3 examples/100_correlation_ceiling.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_correlation_ceiling import bloc_history
from test_partner_diversity import DAY, NOW

for label, kind, count, ceiling in (
        ("bloc x4 witness    ", "bloc", 4, False),
        ("bloc x4 ceiling    ", "bloc", 4, True),
        ("bloc x20 ceiling   ", "bloc", 20, True),
        ("varied x4 ceiling  ", "varied", 4, True),
        ("alternating x20    ", "alternating", 20, True)):
    sessions, outcomes = bloc_history(kind, count)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=ceiling)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "witness", new["witness_diversity_weights"],
          "ceiling", new.get("correlation_ceiling_weights",
                             "-"),
          "rho", new.get("correlation_ceiling_rho", "-"),
          "n_eff", new.get("correlation_ceiling_n_eff", "-"))
