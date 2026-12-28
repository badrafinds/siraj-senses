"""PE mirror: the release build names its builder.

No .pdb shipped, no debugging on -- and the .exe still holds
the absolute PDB path from the build machine, routinely
C:\\Users\\<name>\\source\\..., plus the GUID that correlates
it with any PDB that surfaces, a Rich toolchain header, and
version-resource identity. pe_facts censuses the witnesses
presence-only (path classified, never echoed; COFF vs debug
timestamps checked for divergence); strip_pe_metadata blanks
them in place and proves only blanked ranges changed.
Signed binaries are refused.
Zero dependencies:  python3 examples/51_pe_mirror.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import pe_facts, strip_pe_metadata
from test_pe_container import build

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/app.exe"
    pathlib.Path(p).write_bytes(build())
    f = pe_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print("pdb path class:",
          f["metadata_census"]["pdb_path_class"], "(never echoed)")
    r = strip_pe_metadata(p, f"{d}/clean.exe")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("kept + warned:", r["warnings"][0])
