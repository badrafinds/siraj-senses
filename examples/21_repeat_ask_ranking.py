"""Repeat-ask field ranking + channel decay: layout learns.

The packet field receivers re-ask avoidably most gets promoted
into the next packet's whisper as check-first -- at most one
field, because operator attention is scarce and a panel of ten
things makes the human slower. Policy re-verification never
counts (it must not be designed away), one re-ask is an anecdote,
and evidence decays with a 30-day half-life: wins and re-asks
from last quarter stop rewiring today's routing and layout.
Zero dependencies:  python3 examples/21_repeat_ask_ranking.py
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

recent = [escalation_outcome(packet, "type", True,
                             repeat_asked=["diagnosis"],
                             ts=NOW - 5 * DAY),
          escalation_outcome(packet, "type", True,
                             repeat_asked=["diagnosis"],
                             ts=NOW - 10 * DAY)]
rank = repeat_ask_field_ranking(recent, slot="iban",
                                scheme="iban", now=NOW)
print("promoted field:", rank["promoted_field"],
      "| fields:", [(f["field"], f["avoidable_reasks"],
                     f["effective_avoidable_reasks"])
                    for f in rank["fields_ranked"]])
packet2 = escalation_packet(plan, ["impossible_produced"] * 2,
                            outcomes=recent, now=NOW)
print("next whisper:", packet2["whisper"])

stale = [dict(o, ts=NOW - 120 * DAY) for o in recent]
print("120-day-old evidence promotes:",
      repeat_ask_field_ranking(stale, slot="iban",
                               now=NOW)["promoted_field"],
      "| channel basis:",
      learned_channel_order(stale, slot="iban",
                            now=NOW)["basis"])
print("recent channel basis:",
      learned_channel_order(recent, slot="iban",
                            now=NOW)["basis"])
