import os, pathlib, struct, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses.archive import archive_facts, strip_archive_metadata


def _zip(path, entries, comment=b""):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, kw in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 28, 6, 32, 0))
            info.create_system = kw.get("os", 3)
            info.external_attr = kw.get("mode", 0o100644) << 16
            info.extra = kw.get("extra", b"")
            info.comment = kw.get("comment", b"")
            z.writestr(info, data)
        z.comment = comment


def _uid_extra():
    return struct.pack("<HH", 0x7875, 5) + b"\x01\x02\xe8\x03\x02\xe8\x03"[:5]


class ArchiveContainer(unittest.TestCase):
    def test_clean_zip_and_strip_proof(self):
            with tempfile.TemporaryDirectory() as d:
                src, out = f"{d}/a.zip", f"{d}/b.zip"
                _zip(src, [("photo.jpg", b"P" * 500, {}),
                           ("notes.txt", b"hello", {})])
                f = archive_facts(src)
                assert f["format"] == "zip" and f["metadata_census"]["entries"] == 2
                assert "photo" not in str(f)  # names never echoed
                r = strip_archive_metadata(src, out)
                assert r["payload_identical"] and r["entries_kept"] == 2
                assert r["share_gate_after"] == "clean_to_share"
                assert archive_facts(out)["leak_rank"] == 0


    def test_leak_census_junk_uid_comments_sensitive(self):
            with tempfile.TemporaryDirectory() as d:
                src = f"{d}/a.zip"
                _zip(src, [("__MACOSX/._photo.jpg", b"fork", {}),
                           (".DS_Store", b"junk", {}),
                           ("photo.jpg", b"P" * 100,
                            {"extra": _uid_extra(), "comment": b"secret note"}),
                           (".ssh/id_rsa", b"key", {})],
                     comment=b"archive note")
                f = archive_facts(src)
                for kind in ("appledouble_macosx_entry", "os_junk_entry",
                             "unix_uid_gid", "entry_comment", "archive_comment",
                             "sensitive_named_entry"):
                    assert kind in f["metadata_leaks"], f
                assert f["share_gate"] == "do_not_share_as_is"
                assert "secret" not in str(f) and "id_rsa" not in str(f)
                out = f"{d}/b.zip"
                r = strip_archive_metadata(src, out)
                assert r["entries_dropped"] == 2 and r["payload_identical"]
                assert "unix_uid_gid" not in r["leaks_after"]
                assert r["verdict"] == "inspect_output"  # sensitive name kept


    def test_prepended_appended_and_symlink_refusal(self):
            with tempfile.TemporaryDirectory() as d:
                src, out = f"{d}/a.zip", f"{d}/b.zip"
                _zip(src, [("x.txt", b"data", {})])
                raw = pathlib.Path(src).read_bytes()
                pathlib.Path(src).write_bytes(b"MZ" + b"\x00" * 62 + raw + b"T" * 100)
                f = archive_facts(src)
                assert "prepended_bytes_sfx_stub" in f["metadata_leaks"]
                assert "appended_bytes_after_eocd" in f["metadata_leaks"]
                r = strip_archive_metadata(src, out)
                assert r["payload_identical"]
                assert archive_facts(out)["trailing_bytes"] == 0
                link = f"{d}/link.zip"
                _zip(link, [("link", b"/etc/passwd", {"mode": 0o120777})])
                assert "symlink_entry" in archive_facts(link)["metadata_leaks"]
                try:
                    strip_archive_metadata(link, f"{d}/c.zip")
                    raise AssertionError("symlink strip must refuse")
                except ValueError:
                    pass


    def test_timezone_inference_and_unknown(self):
            with tempfile.TemporaryDirectory() as d:
                src = f"{d}/a.zip"
                # DOS local 06:32 beside UT epoch for 03:32 UTC = +3h offset.
                from datetime import datetime, timezone
                ut = int(datetime(2026, 12, 28, 3, 32,
                                  tzinfo=timezone.utc).timestamp())
                extra = struct.pack("<HH", 0x5455, 5) + b"\x01" + \
                    struct.pack("<I", ut)
                _zip(src, [("x.txt", b"data", {"extra": extra})])
                f = archive_facts(src)
                assert "timezone_inferable_dos_vs_utc" in f["metadata_leaks"]
                plain = f"{d}/x.bin"
                pathlib.Path(plain).write_bytes(b"not a zip at all")
                g = archive_facts(plain)
                assert g["format"] == "unknown"
                assert g["share_gate"] == "unknown_format_inspect_first"


if __name__ == "__main__":
    unittest.main()
