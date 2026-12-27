"""Debounce + receiver-targeted whisper + decaying clean veto.

Two re-asks in one bad shift are one incident, not a layout
verdict: fresh promotion needs evidence on distinct UTC days.
A receiver_specific field is suppressed globally but promoted
into packets headed to the culprit receiver -- that screen is
where the check-first line helps. And clean counter-evidence
decays at the field half-life, so last quarter's clean handoffs
cannot veto today's re-asks forever.
Zero dependencies:
  python3 examples/24_promotion_debounce.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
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


shift = [out(1), out(1), out(1)]
print("one bad shift x3 -> promoted:",
      repeat_ask_field_ranking(shift, slot="iban",
                               now=NOW)["promoted_field"],
      "| basis:",
      repeat_ask_field_ranking(shift, slot="iban",
                               now=NOW)["promotion_basis"])
print("two distinct days -> promoted:",
      repeat_ask_field_ranking([out(1), out(2)], slot="iban",
                               now=NOW)["promoted_field"])

one_screen = [out(1, channel="human"), out(2, channel="human"),
              out(1, field=None), out(2, field=None)]
print("human-only re-asks, global -> promoted:",
      repeat_ask_field_ranking(one_screen, slot="iban",
                               now=NOW)["promoted_field"],
      "| targeted at human ->",
      repeat_ask_field_ranking(
          one_screen, slot="iban", now=NOW,
          target_receiver="human")["promotion_scope"])

old_clean = [out(1, channel="human"), out(2, channel="human"),
             out(200, field=None), out(201, field=None)]
rank = repeat_ask_field_ranking(old_clean, slot="iban", now=NOW)
print("clean handoffs 200d old -> promoted:",
      rank["promoted_field"], "| effective clean:",
      rank["fields_ranked"][0]["clean_receiver_evidence"]
      ["type"]["effective_clean_handoffs"])
