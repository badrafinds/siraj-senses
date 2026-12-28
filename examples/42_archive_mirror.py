"""Archive mirror: the ZIP re-leaks what the strippers removed.

Clean files zipped for sharing still talk: the central directory
is never compressed or encrypted (names/sizes/times readable
without extracting), extra fields carry uid/gid and NTFS/UT
times, DOS-local beside UT-UTC infers the creator's timezone,
comments ride unseen, macOS adds __MACOSX/._ AppleDouble +
.DS_Store. archive_facts censuses it presence-only (names/values
never echoed); strip_archive_metadata rebuilds it junk-free with
payloads SHA-256 proven decompressed-identical.
Zero dependencies:  python3 examples/42_archive_mirror.py
"""
import pathlib, struct, sys, tempfile, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import archive_facts, strip_archive_metadata

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/share.zip", f"{d}/clean.zip"
    with zipfile.ZipFile(src, "w", zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("photo.jpg",
                               date_time=(2026, 12, 28, 6, 32, 0))
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        info.extra = struct.pack("<HH", 0x7875, 5) + b"\x01\x02\xe8\x03\x02"
        info.comment = b"note"
        z.writestr(info, b"P" * 500)
        z.writestr("__MACOSX/._photo.jpg", b"resource fork")
        z.writestr(".DS_Store", b"junk")
        z.comment = b"archive note"
    f = archive_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_archive_metadata(src, out)
    print(f"strip verdict={r['verdict']} kept={r['entries_kept']} "
          f"dropped={r['entries_dropped']} "
          f"payload_identical={r['payload_identical']}")
    print(f"after gate={archive_facts(out)['share_gate']}")
