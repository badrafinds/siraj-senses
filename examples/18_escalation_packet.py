"""Escalation context packet: warm handoff, caller repeats nothing.

When the read-back budget escalates, the next channel/human gets a
packet BEFORE greeting the caller: offered readings, the caller's
own productions, where the slip localised, whether silence (dead
voice channel) or impossible values (hard-to-say value) caused it,
and what not to re-ask. Eliminated readings and repair suspects
travel as counts only -- the packet cannot be read aloud as a menu.
Zero dependencies:  python3 examples/18_escalation_packet.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_packet, identifier_words,
                          parse_identifier_reply,
                          plan_identifier_readback)

IBAN = "DE89370400440532013000"
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": IBAN,
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
slip = parse_identifier_reply(plan, identifier_words("B" + IBAN[1:]))
packet = escalation_packet(plan, [slip, "impossible_produced"])
print("whisper   :", packet["whisper"])
print("diagnosis :", packet["diagnosis"],
      "| first channel:", packet["recommended_first_channel"])
print("localised : groups", packet["reask_groups"],
      "positions", packet["reask_positions"],
      "| eliminated contents in packet: never (count",
      packet["eliminated_count"], ")")
for line in packet["do_not_reask"]:
    print("do not    :", line)
# Caller asks for a human on attempt zero: escalate now, no
# second ask, packet still travels.
early = escalation_packet(plan, [], trigger="caller_requested")
print("caller ask:", early["action"], "| failures:",
      early["failures"], "| trigger:", early["trigger"])
