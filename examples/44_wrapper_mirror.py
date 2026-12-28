"""Wrapper mirror: the compression wrapper is a container too.

xz names its integrity check (none = no check at all) and filter
chain (BCJ = executable content), concatenated xz/bzip2 streams
and trailing junk survive naive decompressors, and zstd skippable
frames carry arbitrary user data every decoder skips. tar_facts
censuses xz/bzip2 inner TARs under a cap and frame-walks zstd
(inner honestly not censused -- no stdlib decoder here);
strip_tar_metadata accepts xz/bzip2, refuses zstd.
Zero dependencies:  python3 examples/44_wrapper_mirror.py
"""
import io, lzma, pathlib, struct, sys, tarfile, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import tar_facts, strip_tar_metadata

buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w",
                  format=tarfile.PAX_FORMAT) as t:
    info = tarfile.TarInfo("photo.jpg")
    info.size = 500; info.uname = "creator"
    info.pax_headers = {"comment": "note"}
    t.addfile(info, io.BytesIO(b"P" * 500))

with tempfile.TemporaryDirectory() as d:
    xz = f"{d}/share.tar.xz"
    pathlib.Path(xz).write_bytes(
        lzma.compress(buf.getvalue(), check=lzma.CHECK_NONE)
        + b"JUNKJUNK")
    f = tar_facts(xz)
    print(f"xz gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_tar_metadata(xz, f"{d}/clean.tar")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']}")
    skip = struct.pack("<I", 0x184D2A50) + struct.pack("<I", 4) \
        + b"meta"
    frame = b"\x28\xb5\x2f\xfd" + bytes([0x20, 5]) + \
        struct.pack("<I", (5 << 3) | 1)[:3] + b"hello"
    zst = f"{d}/share.tar.zst"
    pathlib.Path(zst).write_bytes(skip + frame)
    f = tar_facts(zst)
    print(f"zstd gate={f['share_gate']} leaks={f['metadata_leaks']}")
