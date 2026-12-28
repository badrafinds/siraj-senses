"""RAR mirror: header inventory leaks, values never echoed."""
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import rar_facts, strip_rar_metadata
from siraj_senses.rar import _vint_bytes as V
from siraj_senses.tools import dispatch, tool_schemas

SIG5 = b"Rar!\x1a\x07\x01\x00"
SIG4 = b"Rar!\x1a\x07\x00"


def header5(htype, fields, extra=b"", data=b"", hflags=0):
    body = V(htype)
    flags = hflags | (1 if extra else 0) | (2 if data else 0)
    body += V(flags)
    if extra:
        body += V(len(extra))
    if data:
        body += V(len(data))
    body += fields + extra
    sized = V(len(body)) + body
    return struct.pack("<I", zlib.crc32(sized) & 0xFFFFFFFF) \
        + sized + data


def record(rtype, body):
    return V(len(V(rtype)) + len(body)) + V(rtype) + body


def file5(name, data, extra=b"", host=1, attrs=0o100644,
          mtime=1700000000, comp=0):
    name_b = name.encode()
    fields = V(0x06) + V(len(data)) + V(attrs)
    fields += struct.pack("<I", mtime)
    fields += struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF)
    fields += V(comp) + V(host) + V(len(name_b)) + name_b
    return header5(2, fields, extra, data)


def service5(name, data, extra=b""):
    name_b = name.encode()
    fields = V(0) + V(len(data)) + V(0) + V(0) + V(0) \
        + V(len(name_b)) + name_b
    return header5(3, fields, extra, data, hflags=0x04)


def owner_record(user=b"bachir", group=b"staff", uid=1000):
    body = V(0x07) + V(len(user)) + user + V(len(group)) + group \
        + V(uid)
    return record(6, body)


def time_record():
    body = V(0x1F) + struct.pack("<III", 1700000000, 1690000000,
                                  1710000000) \
        + struct.pack("<III", 1, 2, 3)
    return record(3, body)


def rich_rar5():
    meta = record(2, V(0x03) + V(9) + b"secret42\x00"
                  + struct.pack("<I", 1690000000))
    main = header5(1, V(0), meta)
    comment = service5("CMT", b"call me maybe")
    extra = owner_record() + time_record() \
        + record(2, V(0) + b"\x11" * 32) \
        + record(4, V(0) + V(2))
    f1 = file5(".ssh/id_rsa", b"KEYDATA", extra)
    enc = record(1, V(0) + V(0x01) + bytes([15]) + b"s" * 16
                 + b"i" * 16 + b"c" * 12)
    f2 = file5("docs/report.txt", b"ENCRYPTEDBYTES", enc)
    stm = service5("STM", b"[ZoneTransfer]", record(
        7, b":Zone.Identifier"))
    end = header5(5, V(0))
    return SIG5 + main + comment + f1 + f2 + stm + end + b"X" * 80


def block4(htype, flags, body, add=b""):
    head = bytes([htype]) + struct.pack(
        "<HH", flags, 7 + len(body)) + body
    return struct.pack("<H", zlib.crc32(head) & 0xFFFF) + head + add


def rar4():
    main = block4(0x73, 0x0002, b"\x00" * 6)
    comment = block4(0x75, 0x8000,
                     struct.pack("<I", 5) + b"\x00" * 5, b"hello")
    name = b"notes.txt"
    data = b"RAWDATA"
    body = struct.pack("<I", len(data))  # add size
    body += struct.pack("<II", len(data), len(data))  # pack, unp
    body += bytes([3])  # host unix
    body += struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF)
    body += struct.pack("<I", 0x58000000)  # DOS time
    body += bytes([29, 0x30]) + struct.pack("<H", len(name))
    body += struct.pack("<I", 0o100644) + name
    body += b"\x00" * 4  # extended time bytes
    f1 = block4(0x74, 0x9000, body, data)
    end = block4(0x7B, 0, b"")
    return SIG4 + main + comment + f1 + end + b"tail"


class RarMirrorTest(unittest.TestCase):
    def write(self, d, name, data):
        p = f"{d}/{name}"
        pathlib.Path(p).write_bytes(data)
        return p

    def test_rar5_census_presence_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "share.rar", rich_rar5())
            f = rar_facts(p)
            self.assertEqual(f["format"], "rar")
            self.assertEqual(f["metadata_census"]["format_version"], 5)
            self.assertEqual(f["share_gate"], "do_not_share_as_is")
            for leak in ("original_archive_name",
                         "archive_creation_time", "archive_comment",
                         "unix_owner_names", "unix_owner_ids",
                         "creation_access_times",
                         "nanosecond_timestamps",
                         "blake2sp_content_hash",
                         "old_file_versions_kept",
                         "sensitive_named_entry",
                         "encrypted_contents_names_still_visible",
                         "untweaked_plaintext_checksum",
                         "password_check_value",
                         "ntfs_alternate_data_stream",
                         "zone_identifier_stream",
                         "appended_bytes_after_end_header"):
                self.assertIn(leak, f["metadata_leaks"], leak)
            blob = str(f)
            for secret in ("bachir", "secret42", "call me",
                           "id_rsa", "Zone.Identifier"):
                self.assertNotIn(secret, blob)

    def test_rar5_strip_rebuilds_and_proves_payload(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "share.rar", rich_rar5())
            out = f"{d}/clean.rar"
            r = strip_rar_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            for dropped in ("main_extra_records", "service_cmt",
                            "service_stm", "unix_owner",
                            "file_times", "blake2sp_hash",
                            "version_record", "appended_bytes"):
                self.assertIn(dropped, r["properties_dropped"])
            for gone in ("original_archive_name", "archive_comment",
                         "unix_owner_names", "creation_access_times",
                         "blake2sp_content_hash",
                         "ntfs_alternate_data_stream",
                         "appended_bytes_after_end_header"):
                self.assertNotIn(gone, r["leaks_after"], gone)
            # kept + warned: sensitive name, encrypted names visible
            self.assertIn("sensitive_named_entry", r["leaks_after"])
            self.assertEqual(r["verdict"], "inspect_output")
            data = pathlib.Path(out).read_bytes()
            self.assertIn(b"KEYDATA", data)
            self.assertIn(b"ENCRYPTEDBYTES", data)
            self.assertNotIn(b"bachir", data)
            self.assertNotIn(b"call me", data)

    def test_header_encrypted_named_not_censused_and_refused(self):
        enc_head = header5(4, V(0) + V(1) + bytes([15]) + b"s" * 16
                           + b"c" * 12)
        data = SIG5 + enc_head + b"\x00" * 64
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "locked.rar", data)
            f = rar_facts(p)
            self.assertIn("header_encrypted_not_censused",
                          f["metadata_leaks"])
            self.assertTrue(f["metadata_census"]["header_encrypted"])
            with self.assertRaises(ValueError):
                strip_rar_metadata(p, f"{d}/out.rar")

    def test_rar4_census_and_strip(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "old.rar", rar4())
            f = rar_facts(p)
            self.assertEqual(f["metadata_census"]["format_version"], 4)
            for leak in ("archive_comment", "creation_access_times",
                         "modification_times",
                         "appended_bytes_after_end_header"):
                self.assertIn(leak, f["metadata_leaks"], leak)
            out = f"{d}/clean.rar"
            r = strip_rar_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            self.assertIn("archive_comment", r["properties_dropped"])
            self.assertIn("extended_times", r["properties_dropped"])
            self.assertNotIn("archive_comment", r["leaks_after"])
            self.assertIn(b"RAWDATA", pathlib.Path(out).read_bytes())
            self.assertNotIn(b"hello", pathlib.Path(out).read_bytes())

    def test_sfx_prefix_and_unknown_format(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "setup.rar", b"MZ" + b"\x00" * 100
                           + rich_rar5())
            f = rar_facts(p)
            self.assertIn("sfx_executable_prefix",
                          f["metadata_leaks"])
            self.assertEqual(f["metadata_census"]["prefix_bytes"], 102)
            q = self.write(d, "nope.rar", b"not an archive")
            g = rar_facts(q)
            self.assertEqual(g["format"], "unknown")
            self.assertEqual(g["share_gate"],
                             "unknown_format_inspect_first")
            with self.assertRaises(ValueError):
                strip_rar_metadata(q, f"{d}/out.rar")
            with self.assertRaises(ValueError):
                strip_rar_metadata(p, p)

    def test_tool_dispatch_and_schema(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_rar_facts", names)
        self.assertIn("senses_strip_rar", names)
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "share.rar", rich_rar5())
            out = dispatch("senses_rar_facts", {"archive_path": p})
            self.assertEqual(out["format"], "rar")
            r = dispatch("senses_strip_rar",
                         {"archive_path": p,
                          "output_path": f"{d}/clean.rar"})
            self.assertTrue(r["payload_identical"])
            missing = dispatch("senses_rar_facts",
                               {"archive_path": f"{d}/no.rar"})
            self.assertEqual(missing["error"], "archive_not_found")


if __name__ == "__main__":
    unittest.main()
