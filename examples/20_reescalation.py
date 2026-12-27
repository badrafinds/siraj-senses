"""Re-escalation + learned starting budget: nobody picked it up.

Delivery is not acknowledgement. A packet sent to a channel that
never acknowledges has handed nothing off: wait a bounded window
(stakes-scaled, caller is on the line), ack stops the chain even
late, past the window ownership moves to the next untried channel,
then human, then a defined terminal state -- never a re-send to
an owner who ignored it, never back to voice. And a slot that
burned its voice budget twice and resolved on one channel starts
there next session instead of re-proving voice fails.
Zero dependencies:  python3 examples/20_reescalation.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          learned_starting_budget,
                          plan_identifier_readback,
                          readback_next_action, reescalation_check)

IBAN = "DE89370400440532013000"
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": IBAN,
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
packet = escalation_packet(plan, ["impossible_produced"] * 2)
first = packet["recommended_first_channel"]
print("packet sent to", first, "| ack window (high stakes) 120s")
for elapsed, tried, ack in [(30, [first], False),
                            (150, [first], False),
                            (150, [first, "type"], False),
                            (999, [first], True)]:
    out = reescalation_check(packet, elapsed, acknowledged=ack,
                             tried_channels=tried)
    print(f"  t+{elapsed}s tried={tried} ack={ack}:",
          out["action"], "->", out["next_channel"])

outcomes = [escalation_outcome(packet, "type", resolved=True)] * 2
start = learned_starting_budget(outcomes, slot="iban",
                                scheme="iban")
print("learned start:", start["basis"],
      "| voice budget", start["voice_budget"],
      "| start channel", start["start_channel"])
nxt = readback_next_action([], outcomes=outcomes, slot="iban",
                           scheme="iban")
print("next session first action:", nxt["action"],
      nxt["channels"])
