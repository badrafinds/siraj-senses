"""Identifier repair: suspects named, nothing auto-applied.

OCR could not read one ISBN digit and said so ("?"): the checksum
determines it, but the fill is reconstructed, not read. A failing
reading gets transposition / glyph-confusion suspects plus the
unrestricted ambiguity count -- for mod-10 that count is large,
so the checksum alone cannot say which digit is wrong and a
re-read or read-back decides. Verhoeff/Damm catch the 09<->90
swap Luhn misses.
Zero dependencies:  python3 examples/13_identifier_repair.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import identifier_check, identifier_repair

erasure = identifier_repair("97831614841?0", "isbn13")
print("erasure fill:", erasure["candidates"][0]["value"],
      "reconstructed_not_read:",
      erasure["candidates"][0]["reconstructed_not_read"],
      "confirmed:", erasure["confirmed"])

failing = identifier_repair("9783161484101", "isbn13")
print("failing suspects:",
      [(c["value"], c["kind"]) for c in failing["candidates"]],
      "unrestricted fixes:", failing["unrestricted_substitutions"],
      "localises:", failing["localises"])

for scheme, value in (("verhoeff", "2363"), ("damm", "5724")):
    print(scheme, value, "valid:",
          identifier_check(value, scheme)["valid"],
          "(every single + adjacent swap caught, incl. 09<->90)")
