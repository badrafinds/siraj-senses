"""Expected-coincidence baseline: only excess shared
failure proves correlation.

double_fault_clawback charges every double fault, but
coincidence is expected under independence at the pair's
own refutation base rates -- Eckhardt & Lee (1985)
modelled coincident errors from variation in input
difficulty. expected_coincidence_baseline=True charges
only faults above expected = refuted_a * refuted_b /
exposed over shared verified events, shrunk by
exposed/(exposed+2). Bloc x4 + 4 splits + 2 double faults
in 8 shared events: a flaky pair (each refuted 4/8)
expects 1.6 coincidences, rho 0.3509, near full relief; a
reliable pair (each refuted only in the shared faults)
expects 0.4, rho 0.4167; clawback charges both rho
0.4444. Zero deps:
  python3 examples/106_expected_coincidence.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_expected_coincidence import (FLAKY, RELIABLE,
                                       bloc_with_exposure)
from test_partner_diversity import DAY, NOW

for label, patterns in (("flaky pair   ", FLAKY),
                        ("reliable pair", RELIABLE)):
    sessions, outcomes = bloc_with_exposure(patterns)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=True,
        dissent_proven_independence=True,
        double_fault_clawback=True,
        expected_coincidence_baseline=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "clawback rho", new["double_fault_rho"],
          "baseline rho", new["expected_coincidence_rho"],
          "expected", new["expected_coincidence_expected"],
          "weights", new["expected_coincidence_weights"])
