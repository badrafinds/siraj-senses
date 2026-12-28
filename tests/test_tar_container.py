import bz2, gzip, io, lzma, os, struct, sys, tarfile, tempfile, unittest
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import tar_facts, strip_tar_metadata
from siraj_senses.tools import dispatch, tool_schemas


def make(path, fmt=tarfile.PAX_FORMAT, extra=None):
    with tarfile.open(path, "w", format=fmt) as t:
        info = tarfile.TarInfo("photo.jpg")
        data = b"P" * 500
        info.size = len(data); info.mtime = 1767000000
        info.uid = 1000; info.gid = 1000
        info.uname = "secretuser"; info.gname = "secretgroup"
        info.mode = 0o644
        info.pax_headers = {"atime": "1767000100",
                            "comment": "private note",
                            "SCHILY.xattr.user.quarantine": "abc"}
        t.addfile(info, io.BytesIO(data))
        junk = tarfile.TarInfo(".DS_Store"); junk.size = 4
        junk.uname = "secretuser"
        t.addfile(junk, io.BytesIO(b"junk"))
        if extra:
            extra(t)


class TarMirror(unittest.TestCase):
    def test_pax_census_presence_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/share.tar"; make(p)
            f = tar_facts(p)
            self.assertEqual(f["format"], "tar")
            for kind in ("owner_name_in_header", "numeric_uid_gid",
                         "pax_atime_last_read", "pax_comment",
                         "extended_attributes_xattr",
                         "os_junk_entry"):
                self.assertIn(kind, f["metadata_leaks"])
            blob = str(f)
            for secret in ("secretuser", "secretgroup",
                           "private note", "photo.jpg"):
                self.assertNotIn(secret, blob)
            self.assertIn("atime", f["metadata_census"]["pax_keys"])
            self.assertEqual(f["share_gate"], "do_not_share_as_is")

    def test_strip_rebuilds_clean_payload_proven(self):
        with tempfile.TemporaryDirectory() as d:
            p, out = f"{d}/share.tar", f"{d}/clean.tar"; make(p)
            r = strip_tar_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            self.assertEqual(r["entries_kept"], 1)
            self.assertEqual(r["entries_dropped"], 1)
            after = tar_facts(out)
            self.assertEqual(after["metadata_leaks"], [])
            self.assertEqual(after["share_gate"], "clean_to_share")
            with tarfile.open(out) as t:
                m = t.getmembers()[0]
                self.assertEqual((m.uname, m.uid, m.mtime), ("", 0, 0))
                self.assertEqual(t.extractfile(m).read(), b"P" * 500)

    def test_gzip_wrapper_and_appended_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/share.tar"; make(p, tarfile.USTAR_FORMAT)
            raw = Path(p).read_bytes()
            gz = f"{d}/share.tgz"
            with open(gz, "wb") as fh:
                with gzip.GzipFile(filename="orig-name.tar",
                                   mode="wb", fileobj=fh,
                                   mtime=1767000000) as g:
                    g.write(raw)
            f = tar_facts(gz)
            self.assertEqual(f["wrapper"], "gzip")
            self.assertIn("gzip_original_filename",
                          f["metadata_leaks"])
            self.assertIn("owner_name_in_header",
                          f["metadata_leaks"])
            self.assertNotIn("orig-name", str(f))
            app = f"{d}/app.tar"
            Path(app).write_bytes(raw + b"X" * 100)
            self.assertIn("appended_bytes_after_end_blocks",
                          tar_facts(app)["metadata_leaks"])

    def test_symlink_refused_and_sensitive_ranked(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/link.tar"
            def add_link(t):
                ln = tarfile.TarInfo("link")
                ln.type = tarfile.SYMTYPE; ln.linkname = "/home/x/.ssh"
                t.addfile(ln)
            make(p, tarfile.USTAR_FORMAT, add_link)
            f = tar_facts(p)
            self.assertIn("symlink_entry_link_target_visible",
                          f["metadata_leaks"])
            self.assertNotIn("/home/x", str(f))
            with self.assertRaises(ValueError):
                strip_tar_metadata(p, f"{d}/out.tar")
            s = f"{d}/s.tar"
            with tarfile.open(s, "w") as t:
                i = tarfile.TarInfo(".env"); i.size = 3
                t.addfile(i, io.BytesIO(b"KEY"))
            self.assertEqual(tar_facts(s)["leak_rank"], 4)

    def test_tools_wired(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_tar_facts", names)
        self.assertIn("senses_strip_tar", names)
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/share.tar"; make(p)
            out = dispatch("senses_tar_facts", {"archive_path": p})
            self.assertEqual(out["format"], "tar")
            bad = dispatch("senses_tar_facts",
                           {"archive_path": f"{d}/nope.tar"})
            self.assertEqual(bad["error"], "archive_not_found")

class WrapperMirror(unittest.TestCase):
    def _raw(self, d):
        p = f"{d}/share.tar"; make(p)
        return Path(p).read_bytes()

    def test_xz_inner_censused_check_named(self):
        with tempfile.TemporaryDirectory() as d:
            raw = self._raw(d)
            p = f"{d}/share.tar.xz"
            Path(p).write_bytes(lzma.compress(
                raw, check=lzma.CHECK_NONE))
            f = tar_facts(p)
            self.assertEqual(f["wrapper"], "xz")
            self.assertIn("owner_name_in_header",
                          f["metadata_leaks"])
            self.assertIn("xz_no_integrity_check",
                          f["metadata_leaks"])
            self.assertEqual(
                f["metadata_census"]["wrapper"]["xz_check"], "none")
            self.assertNotIn("secretuser", str(f))
            out = f"{d}/clean.tar"
            r = strip_tar_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            self.assertTrue(any("xz wrapper dropped" in w
                                for w in r["warnings"]))

    def test_xz_trailing_and_bz2_concatenated(self):
        with tempfile.TemporaryDirectory() as d:
            raw = self._raw(d)
            p = f"{d}/a.tar.xz"
            Path(p).write_bytes(lzma.compress(raw) + b"JUNKJUNK")
            f = tar_facts(p)
            self.assertIn("wrapper_trailing_bytes",
                          f["metadata_leaks"])
            self.assertEqual(f["format"], "tar")
            p2 = f"{d}/b.tar.bz2"
            Path(p2).write_bytes(bz2.compress(raw) * 2)
            f2 = tar_facts(p2)
            self.assertEqual(f2["wrapper"], "bzip2")
            self.assertIn("wrapper_concatenated_streams",
                          f2["metadata_leaks"])

    def test_zstd_skippable_frame_inner_not_claimed(self):
        with tempfile.TemporaryDirectory() as d:
            skip = struct.pack("<I", 0x184D2A50) + \
                struct.pack("<I", 4) + b"meta"
            frame = b"\x28\xb5\x2f\xfd" + bytes([0x20, 5]) + \
                struct.pack("<I", (5 << 3) | 1)[:3] + b"hello"
            p = f"{d}/x.tar.zst"
            Path(p).write_bytes(skip + frame)
            f = tar_facts(p)
            self.assertEqual(f["format"], "compressed_wrapper")
            self.assertIn("zstd_skippable_frame_user_data",
                          f["metadata_leaks"])
            self.assertIn("zstd_inner_not_censused",
                          f["metadata_leaks"])
            self.assertNotEqual(f["share_gate"], "ok_to_share")
            with self.assertRaises(ValueError):
                strip_tar_metadata(p, f"{d}/y.tar")

    def test_zstd_dictionary_id_named(self):
        with tempfile.TemporaryDirectory() as d:
            # descriptor: FCS flag 0, not single, dictID flag 1
            frame = b"\x28\xb5\x2f\xfd" + bytes([0x01, 0x00, 7]) + \
                struct.pack("<I", 1)[:3] + b"Z"
            p = f"{d}/x.zst"; Path(p).write_bytes(frame)
            f = tar_facts(p)
            self.assertIn("zstd_dictionary_id", f["metadata_leaks"])


if __name__ == "__main__":
    unittest.main()
