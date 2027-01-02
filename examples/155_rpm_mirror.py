"""RPM package mirror: the .deb sibling for Fedora/RHEL.

An .rpm looks like a clean installable artifact, but the
signature header may name the signer by key, the main header
carries the build host, packager identity, build cookie and
changelog authors in plain text, its scriptlets bake in
/home/<name>/ paths and network fetches, and the cpio payload
repeats uid/gid/mtimes per file. rpm_facts censuses all of it
presence-only and cross-checks the three inventories -- header
file list, cpio entries and FILEDIGESTS: a mismatch means the
package was edited after it was built. strip_rpm_metadata
rebuilds it scrubbed, recomputes the signature-header hashes
so the inventories agree again, and proves payload contents
identical. Signed packages and zstd payloads are refused.
Zero dependencies:  python3 examples/155_rpm_mirror.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import rpm_facts, strip_rpm_metadata, share_check
from test_rpm_container import build

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/mypkg.rpm"
    pathlib.Path(p).write_bytes(build())
    f = rpm_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_rpm_metadata(p, f"{d}/clean.rpm")
    print(f"strip gate {r['share_gate_before']} -> "
          f"{r['share_gate_after']} "
          f"payload_identical={r['payload_contents_identical']}")
    print("kept warnings:", r["leaks_after"])
    edited = f"{d}/edited.rpm"
    pathlib.Path(edited).write_bytes(build(diverge=True))
    g = rpm_facts(edited)
    print("edited-after-build gate:", g["share_gate"],
          "digest_mismatches:",
          g["metadata_census"]["digest_mismatches"],
          "header_only:",
          g["metadata_census"]["header_only_files"])
    lying = f"{d}/photo.jpg"
    pathlib.Path(lying).write_bytes(build())
    print("lying extension:", share_check(lying)["verdict"],
          "->", share_check(lying)["routed_to"])
