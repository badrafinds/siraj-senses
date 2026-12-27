"""Promotion hysteresis + asymmetric decay + per-receiver slicing.

Three guards on the check-first whisper. Layout evidence decays
at 60 days, channel evidence at 30: channel quality drifts, a
layout bug persists until fixed. A promoted field holds through
the [0.5, 1.0) deadband (Schmitt trigger) so the whisper does
not flip-flop as evidence decays through one threshold; a
challenger needs a full promotion bar of margin to displace it.
And if one receiver re-asks a field while another took two
handoffs clean, that is the first receiver's screen, not the
packet layout -- aggregate blame would be Simpson's paradox.
Zero dependencies:
  python3 examples/23_promotion_hysteresis.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          learned_channel_order,
                          plan_identifier_readback,
                          repeat_ask_field_ranking)

NOW, DAY = 1_800_000_000, 86400
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": "DE89370400440532013000",
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
packet = escalation_packet(plan, ["impossible_produced"] * 2)


def out(days, field="diagnosis", channel="type"):
    return escalation_outcome(
        packet, channel, True,
        repeat_asked=[field] if field else [],
        ts=NOW - days * DAY)


aged = [out(45), out(45)]
print("45-day-old re-asks promote (60d half-life):",
      repeat_ask_field_ranking(aged, slot="iban",
                               now=NOW)["promoted_field"],
      "| same-age channel wins learn (30d):",
      learned_channel_order(aged, slot="iban",
                            now=NOW)["basis"])

deadband = [out(90), out(90)]
print("deadband evidence, no incumbent:",
      repeat_ask_field_ranking(deadband, slot="iban",
                               now=NOW)["promoted_field"],
      "| incumbent holds:",
      repeat_ask_field_ranking(
          deadband, slot="iban", now=NOW,
          currently_promoted="diagnosis")["promotion_basis"])

one_screen = [out(1, channel="human"), out(1, channel="human"),
              out(1, field=None), out(1, field=None)]
rank = repeat_ask_field_ranking(one_screen, slot="iban", now=NOW)
print("human-only re-asks, type clean x2 -> promoted:",
      rank["promoted_field"], "| receiver_specific:",
      rank["fields_ranked"][0]["receiver_specific"],
      "| clean receivers:",
      rank["fields_ranked"][0]["clean_receivers"])
