"""Debian package mirror: three nested witnesses.

A .deb looks like a clean installable artifact, but the ar
archive stamps every member with the build moment and uid/gid,
the control tar names Maintainer/Uploaders in plain text and
its maintainer scripts bake in /home/<name>/ paths and network
fetches, and the data tar repeats owner names per file next to
a changelog signed with author emails. deb_facts censuses all
of it presence-only and cross-checks the three inventories --
md5sums, conffiles and the data tar itself: a mismatch means
the package was edited after it was built. strip_deb_metadata
rebuilds it scrubbed, recomputes md5sums so the inventories
agree again, and proves payload contents identical. Signed
packages are refused.
Zero dependencies:  python3 examples/72_deb_mirror.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import deb_facts, strip_deb_metadata
from test_deb_container import build

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/mypkg.deb"
    pathlib.Path(p).write_bytes(build())
    f = deb_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print("inventory divergence:",
          f["metadata_census"]["inventory_divergence"])
    r = strip_deb_metadata(p, f"{d}/clean.deb")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']}")
    print("dropped:", r["properties_dropped"])
    print("kept warnings:", r["warnings"])
    edited = f"{d}/edited.deb"
    pathlib.Path(edited).write_bytes(build(diverge=True))
    g = deb_facts(edited)
    print("edited-after-build gate:", g["share_gate"],
          "divergence:",
          g["metadata_census"]["inventory_divergence"])
