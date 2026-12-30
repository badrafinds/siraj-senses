"""Dissent-proven independence: a bloc that sometimes splits
has proven it can err differently.

correlation_ceiling prices witness correlation from agreement
co-presence only. But in Kuncheva & Whitaker's (2003)
diversity taxonomy, disagreement -- not separate attendance
-- is the evidence ensemble members complement each other.
dissent_proven_independence=True discounts each witness
pair's rho by agree/(agree+dissent), dissent being journaled
conflicts between the witnesses. Bloc x4 never splitting
keeps rho 0.6667 / weight 0.5238 exactly; 4 splits earn rho
0.3333, n_eff 1.5, weight 0.5556; 12 splits rho 0.1667,
weight 0.5758 -- never above the witness-diversity 0.6, and
every staged split debits both sides. Zero deps:
  python3 examples/102_dissent_proven.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_dissent_proven import bloc_with_dissent
from test_partner_diversity import DAY, NOW

for label, dissent in (("bloc x4, 0 splits ", 0),
                       ("bloc x4, 4 splits ", 4),
                       ("bloc x4, 12 splits", 12)):
    sessions, outcomes = bloc_with_dissent(4, dissent)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=True,
        dissent_proven_independence=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "ceiling", new["correlation_ceiling_weights"],
          "dissent-proven", new["dissent_proven_weights"],
          "rho", new["dissent_proven_rho"],
          "n_eff", new["dissent_proven_n_eff"],
          "dissent", new["dissent_proven_dissent"])
