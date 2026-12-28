"""Mach-O mirror: the third executable sibling.

No build timestamp, so it looks clean -- but LC_UUID joins
this build to any .dSYM that surfaces, LC_RPATH is spelled
as the build machine spelled it (routinely /Users/<name>/),
the symbol table keeps local/stab names, and the code
signature names the team and entitlements. macho_facts
censuses the witnesses presence-only (paths classified,
never echoed; fat slices and the signature story checked
for divergence); strip_macho_metadata blanks them in place
and proves only blanked ranges changed. Code-signed
binaries (ad-hoc included) are refused.
Zero dependencies:  python3 examples/52_macho_mirror.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import macho_facts, strip_macho_metadata
from test_macho_container import build, build_fat

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/app"
    pathlib.Path(p).write_bytes(build())
    f = macho_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print("rpath class:", f["metadata_census"]["rpath_classes"],
          "(never echoed)")
    r = strip_macho_metadata(p, f"{d}/clean")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("kept + warned:", r["warnings"][0])
    pf = f"{d}/universal"
    pathlib.Path(pf).write_bytes(build_fat())
    ff = macho_facts(pf)
    print("fat slice divergence:",
          ff["metadata_census"]["slice_divergence"])
