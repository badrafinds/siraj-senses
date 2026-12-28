"""TAR mirror: the tarball names its creator outright.

ZIP hides owners behind numeric extras; ustar writes uname/gname
as plain text in every header, pax headers add atime (last READ),
comment and SCHILY.xattr quarantine bytes, and appended bytes
survive untar. tar_facts censuses it presence-only (names/values
never echoed); strip_tar_metadata rebuilds plain ustar with
payloads SHA-256 proven identical.
Zero dependencies:  python3 examples/43_tar_mirror.py
"""
import io, pathlib, sys, tarfile, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import tar_facts, strip_tar_metadata

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/share.tar", f"{d}/clean.tar"
    with tarfile.open(src, "w", format=tarfile.PAX_FORMAT) as t:
        info = tarfile.TarInfo("photo.jpg")
        info.size = 500; info.mtime = 1767000000
        info.uid = info.gid = 1000
        info.uname = info.gname = "creator"
        info.pax_headers = {"atime": "1767000100",
                            "comment": "note"}
        t.addfile(info, io.BytesIO(b"P" * 500))
        junk = tarfile.TarInfo(".DS_Store"); junk.size = 4
        t.addfile(junk, io.BytesIO(b"junk"))
    f = tar_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_tar_metadata(src, out)
    print(f"strip verdict={r['verdict']} kept={r['entries_kept']} "
          f"dropped={r['entries_dropped']} "
          f"payload_identical={r['payload_identical']}")
    print(f"after gate={tar_facts(out)['share_gate']}")
