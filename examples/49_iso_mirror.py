"""ISO mirror: one disc, three inventories.

The plain ISO tree shows README.TXT;1. The Joliet tree and the
Rock Ridge entries carry the real names, the owner's uid/gid
and access timestamps -- and the volume descriptor names the
publisher and data preparer outright. iso_facts censuses all
three trees presence-only (a sensitive name hidden in the
Joliet/Rock Ridge tree outranks one the plain tree shows);
strip_iso_metadata blanks the identifiers, dates and owner ids
in place and proves the file data identical.
Zero dependencies:  python3 examples/49_iso_mirror.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import iso_facts, strip_iso_metadata
from test_iso9660_container import build

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/share.iso"
    pathlib.Path(p).write_bytes(build())
    f = iso_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print("sensitive name trees:",
          f["metadata_census"]["sensitive_name_trees"])
    r = strip_iso_metadata(p, f"{d}/clean.iso")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("kept + warned:", r["warnings"][0])
