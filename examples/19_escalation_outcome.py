"""Escalation outcome loop: handoffs learn from real resolutions.

A packet nobody picked up is not a handoff, and a channel that
resolved this slot twice is evidence, not a heuristic. Outcomes
journal which channel/human got the packet, whether they picked it
up, whether the slot resolved, and what they re-asked anyway --
only avoidable re-asks count against handoff quality (policy
re-verification is not a packet failure). Two acknowledged wins
let learned routing outrank the failure-kind guess.
Zero dependencies:  python3 examples/19_escalation_outcome.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, escalation_packet,
                          learned_channel_order,
                          plan_identifier_readback,
                          record_escalation_outcome)

IBAN = "DE89370400440532013000"
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": IBAN,
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
history = ["impossible_produced"] * 2

with tempfile.TemporaryDirectory() as d:
    journal = EventJournal(f"{d}/journal.db")
    for i in range(2):
        packet = escalation_packet(
            plan, history,
            outcomes=journal.escalations(slot="iban"))
        print(f"packet {i + 1}: first channel",
              packet["recommended_first_channel"],
              "| basis:", packet["channel_basis"])
        # Heuristic said keypad; the caller typed it instead and
        # it resolved -- but the human re-asked the offered
        # reading the packet already carried.
        outcome = record_escalation_outcome(
            journal, packet, "type", resolved=True,
            repeat_asked=["offered_readings"] if i == 0 else [])
        print("  outcome:", outcome["verdict"],
              "| avoidable repeats:",
              outcome["avoidable_repeat_count"])
    learned = learned_channel_order(
        journal.escalations(slot="iban"),
        slot="iban", scheme="iban")
    print("learned   :", learned["recommended_first_channel"],
          "| basis:", learned["basis"],
          "| repeat-ask rate:", learned["repeat_ask_rate"])
    journal.close()
