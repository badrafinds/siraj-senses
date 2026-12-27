"""Chunked identifier read-back: an IBAN slip stays in its group.

Long identifiers are produced in printed groups of four with a
'next' boundary echo. A wrong-length group is localised before
the checksum gate; a checksum-failing production names only the
differing group (contents never spoken -- that would be a menu),
and re-producing just that group splices into the prior
production, checksum-gated, instead of restarting 22 characters.
Zero dependencies:  python3 examples/16_chunked_identifier_readback.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (parse_identifier_reply,
                          plan_identifier_readback,
                          splice_identifier_group)

IBAN = "DE89370400440532013000"
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": IBAN,
     "eliminated": ["DE88370400440532013000"]}, stakes="high")
print("prompt :", plan["prompt"])
groups = ["delta echo eight nine", "three seven zero five",
          "zero zero four four", "zero five three two",
          "zero one three zero", "zero zero"]
verdict = parse_identifier_reply(plan, " next ".join(groups))
print("slip   :", verdict["verdict"],
      "| re-ask groups:", verdict["reask_groups"])
fixed = splice_identifier_group(
    plan, verdict["value"], 2, "three seven zero four")
print("splice :", fixed["verdict"], fixed["value"])
