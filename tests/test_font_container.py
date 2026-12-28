"""Font mirror: the name table names people, values never echoed."""
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import font_facts, strip_font_metadata
from siraj_senses.font import _build_sfnt, _build_woff, _checksum
from siraj_senses.tools import dispatch, tool_schemas

SECRET = "SecretDesignerName"


def name_table(records):
    storage = 6 + 12 * len(records)
    out = bytearray(struct.pack(">HHH", 0, len(records), storage))
    strings = bytearray()
    for nid, text in records:
        raw = text.encode("utf-16-be")
        out += struct.pack(">HHHHHH", 3, 1, 0x409, nid,
                           len(raw), len(strings))
        strings += raw
    return bytes(out) + bytes(strings)


def make_tables():
    head = bytearray(54)
    struct.pack_into(">Q", head, 20, 3800000000)   # created
    struct.pack_into(">Q", head, 28, 3900000000)   # modified
    os2 = bytearray(96)
    struct.pack_into(">H", os2, 8, 0x0002)         # restricted embed
    os2[58:62] = b"SECR"
    post = struct.pack(">I", 0x00020000) + b"\0" * 28 + b"glyphnames"
    maxp = struct.pack(">IH", 0x00010000, 42)
    dsig = struct.pack(">IHH", 1, 0, 1) + b"signercertbytes"
    return {
        "head": bytes(head), "OS/2": bytes(os2), "post": post,
        "maxp": maxp, "DSIG": dsig, "FFTM": b"\0" * 28,
        "glyf": b"GLYPHDATA" * 20, "cmap": b"CMAP" * 10,
        "name": name_table([
            (1, "Example Sans"), (2, "Regular"),
            (3, SECRET + "-build-serial-123"),
            (4, "Example Sans Regular"), (6, "ExampleSans-Regular"),
            (8, SECRET + " Foundry"), (9, SECRET),
            (12, "https://example.invalid/" + SECRET),
            (13, "Licensed, see license")]),
    }


class FontMirror(unittest.TestCase):
    def test_sfnt_census_presence_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/x.ttf"
            pathlib.Path(p).write_bytes(
                _build_sfnt(b"\x00\x01\x00\x00", make_tables())
                + b"APPENDEDSECRET")
            f = font_facts(p)
            self.assertEqual(f["format"], "sfnt")
            self.assertEqual(f["share_gate"], "do_not_share_as_is")
            for leak in ("name_designer", "name_manufacturer",
                         "name_unique_id", "name_designer_url",
                         "build_timestamps", "vendor_code",
                         "embedding_restricted_license",
                         "digital_signature_signer",
                         "fontforge_build_stamp", "glyph_names",
                         "subset_glyph_count",
                         "appended_bytes_after_font"):
                self.assertIn(leak, f["metadata_leaks"])
            self.assertNotIn(SECRET, str(f))
            self.assertNotIn("SECR", str(f))

    def test_strip_rebuilds_and_proves_glyphs(self):
        with tempfile.TemporaryDirectory() as d:
            p, out = f"{d}/x.ttf", f"{d}/clean.ttf"
            pathlib.Path(p).write_bytes(
                _build_sfnt(b"\x00\x01\x00\x00", make_tables()))
            r = strip_font_metadata(p, out)
            self.assertEqual(r["verdict"], "stripped")
            self.assertTrue(
                r["untouched_tables_sha256_identical"])
            self.assertEqual(sorted(r["tables_dropped"]),
                             ["DSIG", "FFTM"])
            raw = pathlib.Path(out).read_bytes()
            self.assertNotIn(SECRET.encode("utf-16-be"), raw)
            self.assertIn("Example Sans".encode("utf-16-be"), raw)
            leaks = r["output"]["metadata_leaks"]
            for leak in ("name_designer", "name_unique_id",
                         "build_timestamps", "vendor_code",
                         "digital_signature_signer", "glyph_names"):
                self.assertNotIn(leak, leaks)
            # Licence bits are the foundry's terms, kept + named.
            self.assertIn("embedding_restricted_license", leaks)
            # Whole-font checksum magic holds after rebuild.
            self.assertEqual(_checksum(raw), 0xB1B0AFBA)

    def test_woff_licensee_and_private_block(self):
        with tempfile.TemporaryDirectory() as d:
            p, out = f"{d}/x.woff", f"{d}/clean.woff"
            woff = bytearray(_build_woff(
                b"\x00\x01\x00\x00", make_tables(), 1, 0))
            xml = zlib.compress(
                b"<metadata><licensee>" + SECRET.encode()
                + b"</licensee><vendor>x</vendor></metadata>")
            meta_off = len(woff)
            woff += xml
            priv_off = len(woff)
            woff += b"PRIVATEVENDORBYTES"
            struct.pack_into(">I", woff, 8, len(woff))
            struct.pack_into(">III", woff, 24, meta_off, len(xml),
                             len(xml) + 50)
            struct.pack_into(">II", woff, 36, priv_off, 18)
            pathlib.Path(p).write_bytes(bytes(woff))
            f = font_facts(p)
            self.assertEqual(f["format"], "woff")
            self.assertIn("woff_licensee_named",
                          f["metadata_leaks"])
            self.assertIn("woff_private_data_block",
                          f["metadata_leaks"])
            self.assertEqual(f["max_rank"], 4)
            self.assertNotIn(SECRET, str(f))
            r = strip_font_metadata(p, out)
            self.assertEqual(r["output"]["format"], "woff")
            self.assertNotIn("woff_licensee_named",
                             r["output"]["metadata_leaks"])
            self.assertNotIn(b"PRIVATEVENDORBYTES",
                             pathlib.Path(out).read_bytes())

    def test_woff2_honest_and_unknown_and_tools(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/x.woff2"
            header = struct.pack(
                ">4s4sIHHIIHHIIIII", b"wOF2", b"\x00\x01\x00\x00",
                48, 5, 0, 1000, 500, 1, 0, 0, 0, 0, 0, 0)
            assert len(header) == 48
            pathlib.Path(p).write_bytes(header)
            f = font_facts(p)
            self.assertEqual(f["format"], "woff2")
            self.assertIn("woff2_inner_not_censused",
                          f["metadata_leaks"])
            self.assertNotEqual(f["share_gate"], "clean_to_share")
            with self.assertRaises(ValueError):
                strip_font_metadata(p, f"{d}/y.woff2")
            q = f"{d}/x.bin"
            pathlib.Path(q).write_bytes(b"not a font at all")
            self.assertEqual(font_facts(q)["share_gate"],
                             "unknown_format_inspect_first")
            names = [t["name"] for t in tool_schemas()]
            self.assertIn("senses_font_facts", names)
            self.assertIn("senses_strip_font", names)
            out = dispatch("senses_font_facts", {"font_path": q})
            self.assertEqual(out["format"], "unknown")


if __name__ == "__main__":
    unittest.main()
