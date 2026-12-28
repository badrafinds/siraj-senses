"""7z mirror: header inventory leaks, values never echoed."""
import lzma
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import sevenzip_facts, strip_sevenzip_metadata
from siraj_senses.sevenzip import _varint_bytes as V
from siraj_senses.tools import dispatch, tool_schemas

FILETIME = 133500000000000000


def streams(pack_pos, pack_size, unpack_size, coder=b"\x00",
            attrs=b""):
    folder = V(1) + bytes([len(coder) | (0x20 if attrs else 0)]) \
        + coder + (V(len(attrs)) + attrs if attrs else b"")
    return (b"\x06" + V(pack_pos) + V(1) + b"\x09" + V(pack_size)
            + b"\x00"
            + b"\x07\x0b" + V(1) + b"\x00" + folder
            + b"\x0c" + V(unpack_size) + b"\x00" + b"\x00")


def prop(pid, body):
    return bytes([pid]) + V(len(body)) + body


def files_info(names, anti_at=None):
    n = len(names)
    out = b"\x05" + V(n)
    if anti_at is not None:
        bits = bytearray((n + 7) // 8)
        bits[anti_at // 8] |= 0x80 >> (anti_at % 8)
        out += prop(0x0E, bytes(bits))
        out += prop(0x10, b"\x80")  # the empty-stream one is anti
    name_body = b"\x00" + b"".join(
        name.encode("utf-16-le") + b"\x00\x00" for name in names)
    out += prop(0x11, name_body)
    for pid in (0x12, 0x13, 0x14):
        out += prop(pid, b"\x01\x00" + struct.pack(
            "<Q", FILETIME) * n)
    attr = 0x02 | 0x8000 | (0o120777 << 16)  # hidden + symlink
    out += prop(0x15, b"\x01\x00" + struct.pack("<I", attr) * n)
    out += prop(0x19, b"hiding!")  # nonzero dummy padding
    return out + b"\x00"


def archive(packed, header):
    start = struct.pack("<QQI", len(packed), len(header),
                        zlib.crc32(header) & 0xFFFFFFFF)
    return (b"7z\xbc\xaf'\x1c" + bytes([0, 4])
            + struct.pack("<I", zlib.crc32(start) & 0xFFFFFFFF)
            + start + packed + header)


def plain_archive(names=("docs/report.txt", ".ssh/id_rsa",
                         "deleted-secret.txt"),
                  coder=b"\x00", attrs=b""):
    payload = b"PAYLOAD" * 10
    header = (b"\x01\x04"
              + streams(0, len(payload), len(payload), coder, attrs)
              + files_info(list(names), anti_at=2) + b"\x00")
    return archive(payload, header), payload, header


class SevenZip(unittest.TestCase):
    def write(self, d, data, name="a.7z"):
        p = f"{d}/{name}"
        pathlib.Path(p).write_bytes(data)
        return p

    def test_plain_header_census_presence_only(self):
        data, _payload, _h = plain_archive()
        with tempfile.TemporaryDirectory() as d:
            f = sevenzip_facts(self.write(d, data + b"APPENDED" * 20))
        self.assertEqual(f["format"], "7z")
        self.assertEqual(f["metadata_census"]["entries"], 3)
        self.assertEqual(f["metadata_census"]["anti_items"], 1)
        for leak in ("sensitive_named_entry",
                     "anti_items_deleted_names_kept",
                     "creation_times_filetime",
                     "access_times_filetime",
                     "hidden_attribute", "symlink_entry",
                     "nonzero_dummy_padding",
                     "appended_bytes_after_header"):
            self.assertIn(leak, f["metadata_leaks"])
        self.assertEqual(f["share_gate"], "do_not_share_as_is")
        blob = str(f)
        self.assertNotIn("deleted-secret", blob)
        self.assertNotIn("id_rsa", blob)
        self.assertNotIn(str(FILETIME), blob)

    def test_strip_drops_times_attrs_dummy(self):
        data, payload, _h = plain_archive(
            names=("docs/report.txt", "notes.txt", "old.txt"))
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, data)
            r = strip_sevenzip_metadata(p, f"{d}/clean.7z")
            out = pathlib.Path(f"{d}/clean.7z").read_bytes()
        self.assertTrue(r["payload_identical"])
        self.assertEqual(sorted(r["properties_dropped"]),
                         ["access_times", "attributes",
                          "creation_times", "dummy_padding",
                          "modification_times"])
        self.assertNotIn(struct.pack("<Q", FILETIME), out)
        self.assertNotIn(b"hiding!", out)
        self.assertIn(payload, out)
        # anti-item name kept + warned, never claimed clean
        self.assertIn("anti_items_deleted_names_kept",
                      r["leaks_after"])
        self.assertEqual(r["verdict"], "inspect_output")

    def test_encoded_header_lzma2_decoded_and_stripped(self):
        _data, payload, header = plain_archive(
            names=("a.txt", "b.txt", "c.txt"))
        packed_header = lzma.compress(
            header, format=lzma.FORMAT_RAW,
            filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 4096}])
        enc = b"\x17" + streams(len(payload), len(packed_header),
                                len(header), b"\x21", b"\x00")
        data = archive(payload + packed_header, enc)
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, data)
            f = sevenzip_facts(p)
            r = strip_sevenzip_metadata(p, f"{d}/clean.7z")
            out = pathlib.Path(f"{d}/clean.7z").read_bytes()
        self.assertEqual(f["metadata_census"]["header_kind"],
                         "encoded_decoded")
        self.assertEqual(f["metadata_census"]["entries"], 3)
        self.assertTrue(r["payload_identical"])
        # old encoded header bytes + times not carried over
        self.assertNotIn(packed_header, out)
        self.assertNotIn(struct.pack("<Q", FILETIME), out)

    def test_encrypted_header_named_and_strip_refused(self):
        enc = b"\x17" + streams(0, 16, 100, b"\x06\xf1\x07\x01",
                                b"\x00\x00")
        data = archive(b"\x00" * 16, enc)
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, data)
            f = sevenzip_facts(p)
            with self.assertRaises(ValueError):
                strip_sevenzip_metadata(p, f"{d}/clean.7z")
        self.assertIn("header_encrypted_not_censused",
                      f["metadata_leaks"])
        self.assertEqual(f["share_gate"], "inspect_before_sharing")

    def test_encrypted_contents_names_still_visible(self):
        data, _p, _h = plain_archive(
            names=("a.txt", "b.txt", "c.txt"),
            coder=b"\x06\xf1\x07\x01", attrs=b"\x00\x00")
        with tempfile.TemporaryDirectory() as d:
            f = sevenzip_facts(self.write(d, data))
        self.assertIn("encrypted_contents_names_still_visible",
                      f["metadata_leaks"])

    def test_unknown_and_tools(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, b"not an archive", "x.7z")
            f = sevenzip_facts(p)
            self.assertEqual(f["format"], "unknown")
            data, _pl, _h = plain_archive()
            p2 = self.write(d, data, "b.7z")
            out = dispatch("senses_sevenzip_facts",
                           {"archive_path": p2})
            self.assertEqual(out["format"], "7z")
            names = [t["name"] for t in tool_schemas()]
            self.assertIn("senses_sevenzip_facts", names)
            self.assertIn("senses_strip_sevenzip", names)


if __name__ == "__main__":
    unittest.main()
