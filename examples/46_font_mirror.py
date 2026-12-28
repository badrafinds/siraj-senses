"""Font mirror: the name table names people.

A shared font carries its designer, manufacturer, unique ID,
URLs, build timestamps, vendor code, embedding-restriction bits
and sometimes a signature naming the signer; WOFF adds metadata
XML whose <licensee> can name the exact customer it was sold to,
plus a private vendor block. font_facts censuses all of it
presence-only (values never echoed); strip_font_metadata
rebuilds without them and proves glyph tables identical.
Zero dependencies:  python3 examples/46_font_mirror.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import font_facts, strip_font_metadata
from siraj_senses.font import _build_sfnt


def name_table(records):
    out = bytearray(struct.pack(">HHH", 0, len(records),
                                6 + 12 * len(records)))
    strings = bytearray()
    for nid, text in records:
        raw = text.encode("utf-16-be")
        out += struct.pack(">HHHHHH", 3, 1, 0x409, nid,
                           len(raw), len(strings))
        strings += raw
    return bytes(out) + bytes(strings)


head = bytearray(54)
struct.pack_into(">Q", head, 20, 3800000000)
struct.pack_into(">Q", head, 28, 3900000000)
os2 = bytearray(96)
os2[58:62] = b"ACME"
tables = {"head": bytes(head), "OS/2": bytes(os2),
          "maxp": struct.pack(">IH", 0x00010000, 512),
          "glyf": b"GLYPHDATA" * 20,
          "DSIG": struct.pack(">IHH", 1, 0, 1) + b"certbytes",
          "name": name_table([
              (1, "Example Sans"), (2, "Regular"),
              (3, "builder-username-2026-serial"),
              (4, "Example Sans Regular"),
              (6, "ExampleSans-Regular"),
              (8, "Example Foundry"), (9, "A Designer")])}
with tempfile.TemporaryDirectory() as d:
    p = f"{d}/example.ttf"
    pathlib.Path(p).write_bytes(
        _build_sfnt(b"\x00\x01\x00\x00", tables))
    f = font_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_font_metadata(p, f"{d}/clean.ttf")
    print(f"strip verdict={r['verdict']} "
          f"glyphs_identical="
          f"{r['untouched_tables_sha256_identical']} "
          f"dropped={r['tables_dropped']} "
          f"output_gate={r['output']['share_gate']}")
