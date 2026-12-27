"""Read-back budget + E-set targeted re-ask: never loop the prompt.

One failed voice attempt earns ONE retry with a changed, narrower
strategy; a second failure switches channel (type / show / keypad)
instead of asking again -- repetition is what makes callers quit.
And when an impossible production differs only at E-set letters
(B C D E G P T V Z, the near-homophones), only those positions are
re-produced in NATO; the rest of the human's production stands.
Zero dependencies:  python3 examples/17_readback_budget.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (identifier_words, parse_identifier_reply,
                          plan_identifier_readback,
                          readback_next_action,
                          splice_identifier_positions)

IBAN = "DE89370400440532013000"
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": IBAN,
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
# Human produced bravo where delta belongs: checksum-impossible,
# but the difference is one E-set letter at position 1.
verdict = parse_identifier_reply(
    plan, identifier_words("B" + IBAN[1:]))
print("slip   :", verdict["verdict"],
      "| re-ask positions:", verdict["reask_positions"])
print("next   :", readback_next_action([verdict])["strategy"])
fixed = splice_identifier_positions(
    plan, verdict["value"], verdict["reask_positions"], "delta")
print("splice :", fixed["verdict"], fixed["value"])
print("budget :", readback_next_action(
    ["inconclusive", "impossible_produced"])["action"],
    "-> type/show/keypad, voice prompt not repeated")
