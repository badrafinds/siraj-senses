"""Double-fault clawback: theatrical splits that still fail
together earn nothing.

dissent_proven_independence counts splits, but Kuncheva &
Whitaker's double-fault measure is the dark twin, and
Knight & Leveson (1986) showed 27 independently developed
versions failing together far more often than independence
predicts. double_fault_clawback=True escrows dissent relief
against shared failure: each journaled double fault (both
witnesses refuted by verified outcomes at the same
timestamp) claws back one dissent credit before the rho
discount. Bloc x4 + 4 splits: 0 faults keep rho 0.3333 /
weight 0.5556, 2 faults rho 0.4444 / 0.5439, 4 faults
restore the ceiling rho 0.6667 / 0.5238 exactly -- relief
survives only for pairs whose splits predict separate
errors. Zero deps:
  python3 examples/104_double_fault.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_double_fault import bloc_with_faults
from test_partner_diversity import DAY, NOW

for label, faults in (("4 splits, 0 faults", 0),
                      ("4 splits, 2 faults", 2),
                      ("4 splits, 4 faults", 4)):
    sessions, outcomes = bloc_with_faults(faults)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=True,
        dissent_proven_independence=True,
        double_fault_clawback=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "dissent", new["dissent_proven_weights"],
          "clawback", new["double_fault_weights"],
          "rho", new["double_fault_rho"],
          "faults", new["double_fault_faults"])
