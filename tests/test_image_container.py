"""Trailing-payload + metadata-leak ladder for zero-model eyes."""
import os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import image_facts

def _write(data, suffix=".bin"):
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f: f.write(data)
    return path

def _chunk(ctype, data):
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(
        ">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

def _png(extra_chunks=b""):
    ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + extra_chunks
            + _chunk(b"IDAT", zlib.compress(b"\x00" + b"\x00" * 12) * 4)
            + _chunk(b"IEND", b""))

def _jpeg(exif_entries=(), scan=b"\x00\x11\xff\x00\x22\xff\xd0\x33"):
    parts = [b"\xff\xd8"]
    if exif_entries:
        entries = b"".join(
            struct.pack("<HHI", tag, 4, 1) + struct.pack("<I", 0)
            for tag in exif_entries)
        tiff = (b"II" + struct.pack("<HI", 42, 8)
                + struct.pack("<H", len(exif_entries)) + entries
                + struct.pack("<I", 0))
        app1 = b"Exif\x00\x00" + tiff
        parts.append(b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1)
    parts.append(b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, 10, 10, 3)
                 + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    parts.append(b"\xff\xda" + struct.pack(">H", 12)
                 + b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    parts.append(scan + b"\xff\xd9")
    return b"".join(parts)

class TestImageContainer(unittest.TestCase):
    def facts(self, data, suffix=".bin"):
        path = _write(data, suffix); self.addCleanup(os.unlink, path)
        return image_facts(path)

    def test_clean_png_ok(self):
        f = self.facts(_png(), ".png")
        self.assertEqual((f["trailing_bytes"], f["trailing_rank"]), (0, 0))
        self.assertEqual(f["share_gate"], "ok_no_trailing_or_leak_found")

    def test_png_zip_polyglot(self):
        f = self.facts(_png() + b"PK\x03\x04" + b"x" * 100, ".png")
        self.assertEqual(f["trailing_magic"], "archive_zip_polyglot")
        self.assertEqual(f["trailing_rank"], 4)
        self.assertEqual(f["share_gate"], "do_not_share_trailing_payload")

    def test_png_text_key_named_value_never_echoed(self):
        secret = b"parameters\x00a private prompt seed 12345"
        f = self.facts(_png(_chunk(b"tEXt", secret)), ".png")
        self.assertIn("png_text:parameters", f["metadata_leaks"])
        self.assertNotIn("private prompt", str(f))
        self.assertEqual(f["share_gate"], "strip_metadata_first")

    def test_jpeg_program_after_eoi_stuffing_and_restart_ok(self):
        f = self.facts(_jpeg() + b"MZ" + b"\x90" * 50, ".jpg")
        self.assertEqual((f["trailing_magic"], f["trailing_rank"]),
                         ("program_pe", 5))

    def test_jpeg_gps_presence_only_no_coordinates(self):
        f = self.facts(_jpeg(exif_entries=(0x8825, 0x010F)), ".jpg")
        self.assertIn("gps", f["metadata_leaks"])
        self.assertEqual(f["metadata_leak_rank"], 4)
        self.assertEqual(f["share_gate"], "strip_metadata_first")

    def test_extension_mismatch_jpeg_named_png(self):
        f = self.facts(_jpeg(), ".png")
        self.assertEqual(f["format"], "jpeg")
        self.assertIn("really jpeg", f["extension_mismatch"])

    def test_majority_unknown_trailing_escalates(self):
        f = self.facts(_png() + b"\x01\x02" * 2000, ".png")
        self.assertEqual(f["trailing_rank"], 3)
        self.assertIn("majority_of_file", f["trailing_magic"])

    def test_gif_comment_and_trailing_text(self):
        gif = (b"GIF89a" + struct.pack("<HH", 1, 1) + b"\x00\x00\x00"
               + b"\x21\xfe\x05hello\x00" + b"\x3b")
        f = self.facts(gif + b"trailing note", ".gif")
        self.assertIn("gif_comment", f["metadata_leaks"])
        self.assertNotIn("hello", str(f["metadata_leaks"]))
        self.assertEqual(f["trailing_magic"], "text")

    def test_bmp_declared_size_trailing(self):
        bmp = bytearray(54)
        bmp[:2] = b"BM"; struct.pack_into("<I", bmp, 2, 54)
        struct.pack_into("<ii", bmp, 18, 2, 2)
        struct.pack_into("<H", bmp, 28, 24)
        f = self.facts(bytes(bmp) + b"#!/bin/sh\necho hi\n", ".bmp")
        self.assertEqual((f["trailing_magic"], f["trailing_rank"]),
                         ("script_shebang", 5))

if __name__ == "__main__":
    unittest.main()
