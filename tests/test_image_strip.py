"""Selective lossless stripper: fix beside the share_gate."""
import os, struct, sys, tempfile, unittest, zlib
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import dispatch, image_facts, strip_image_metadata

def _chunk(ctype, data):
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(
        ">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

def _png(extra=b""):
    ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + extra
            + _chunk(b"IDAT", zlib.compress(b"\x00" * 52))
            + _chunk(b"IEND", b""))

def _jpeg(orientation=6, extra_segments=b""):
    entries = b"".join([
        struct.pack("<HHI", 0x0112, 3, 1) + struct.pack("<HH", orientation, 0),
        struct.pack("<HHI", 0x8825, 4, 1) + struct.pack("<I", 0)])
    tiff = (b"II" + struct.pack("<HI", 42, 8) + struct.pack("<H", 2)
            + entries + struct.pack("<I", 0))
    app1 = b"Exif\x00\x00" + tiff
    return (b"\xff\xd8"
            + b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1
            + extra_segments
            + b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, 10, 10, 3)
            + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
            + b"\xff\xda" + struct.pack(">H", 12)
            + b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00"
            + b"\x00\x11\xff\x00\x22\xff\xd9")

class TestImageStrip(unittest.TestCase):
    def strip(self, data, suffix, **kw):
        fd, src = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, "wb") as f: f.write(data)
        out = src + ".clean" + suffix
        self.addCleanup(lambda: [os.path.exists(p) and os.unlink(p)
                                 for p in (src, out)])
        return strip_image_metadata(src, out, **kw), out

    def test_png_text_and_trailing_removed_payload_proven(self):
        data = _png(_chunk(b"tEXt", b"parameters\x00secret prompt")) \
            + b"PK\x03\x04" + b"x" * 50
        r, out = self.strip(data, ".png")
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "ready_to_share")
        self.assertIn("tEXt", r["removed"])
        self.assertEqual(r["trailing_bytes_removed"], 54)
        self.assertNotIn(b"secret prompt", Path(out).read_bytes())
        self.assertEqual(image_facts(out)["share_gate"],
                         "ok_no_trailing_or_leak_found")

    def test_jpeg_gps_removed_orientation_kept(self):
        r, out = self.strip(_jpeg(orientation=6), ".jpg")
        self.assertTrue(r["payload_identical"])
        self.assertIn("exif_orientation_only", r["kept"])
        facts = image_facts(out)
        self.assertEqual(facts["exif_orientation"], 6)   # stays upright
        self.assertNotIn("gps", facts["metadata_leaks"])
        self.assertEqual(r["verdict"], "ready_to_share")

    def test_jpeg_orientation_optout_warns(self):
        r, out = self.strip(_jpeg(orientation=6), ".jpg",
                            keep_orientation=False)
        self.assertIn("orientation_dropped_photo_may_display_sideways",
                      r["warnings"])
        self.assertNotIn("exif_orientation", image_facts(out))

    def test_c2pa_kept_by_default_removed_only_on_optout(self):
        png = _png(_chunk(b"caBX", b"jumb-manifest-bytes"))
        r, out = self.strip(png, ".png")
        self.assertIn("c2pa_provenance", r["kept"])
        self.assertEqual(r["verdict"], "ready_to_share")
        self.assertTrue(any("binding_not_verified" in w
                            for w in r["warnings"]))
        r2, _ = self.strip(png, ".png", keep_provenance=False)
        self.assertIn("c2pa_provenance", r2["removed"])
        self.assertTrue(any("provenance_removed" in w
                            for w in r2["warnings"]))

    def test_icc_kept_by_default(self):
        icc = b"ICC_PROFILE\x00\x01\x01fakeprofile"
        seg = b"\xff\xe2" + struct.pack(">H", len(icc) + 2) + icc
        r, out = self.strip(_jpeg(extra_segments=seg), ".jpg")
        self.assertIn("icc_profile", r["kept"])
        self.assertIn(b"ICC_PROFILE", Path(out).read_bytes())

    def test_webp_exif_dropped_flags_and_riff_size_fixed(self):
        def chunk(t, d):
            return t + struct.pack("<I", len(d)) + d + (b"\x00" if len(d) % 2 else b"")
        vp8x = bytes([0x2C, 0, 0, 0]) + (3).to_bytes(3, "little") \
            + (3).to_bytes(3, "little")
        body = chunk(b"VP8X", vp8x) + chunk(b"EXIF", b"II*\x00gpsdata") \
            + chunk(b"VP8L", b"\x2f\x00\x00\x00\x00")
        webp = b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body
        r, out = self.strip(webp + b"trailing!", ".webp")
        data = Path(out).read_bytes()
        self.assertIn("EXIF", r["removed"])
        self.assertTrue(r["payload_identical"])
        self.assertEqual(struct.unpack("<I", data[4:8])[0], len(data) - 8)
        self.assertEqual(data[20] & 0x0C, 0)            # EXIF/XMP flags clear
        self.assertNotIn(b"gpsdata", data)

    def test_gif_comment_dropped_loop_kept(self):
        gif = (b"GIF89a" + struct.pack("<HH", 1, 1) + b"\x00\x00\x00"
               + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
               + b"\x21\xfe\x05hello\x00"
               + b"\x2c" + struct.pack("<HHHHB", 0, 0, 1, 1, 0)
               + b"\x02\x02\x44\x01\x00" + b"\x3b")
        r, out = self.strip(gif, ".gif")
        self.assertIn("gif_comment", r["removed"])
        self.assertIn("gif_animation_loop", r["kept"])
        self.assertTrue(r["payload_identical"])
        self.assertNotIn(b"hello", Path(out).read_bytes())

    def test_refuses_inplace_and_unknown_no_output(self):
        fd, src = tempfile.mkstemp(suffix=".bin")
        with os.fdopen(fd, "wb") as f: f.write(b"not an image at all......")
        self.addCleanup(os.unlink, src)
        with self.assertRaises(ValueError):
            strip_image_metadata(src, src)
        out = src + ".out"
        with self.assertRaises(ValueError):
            strip_image_metadata(src, out)
        self.assertFalse(os.path.exists(out))

    def test_pixel_hidden_boundary_named(self):
        r, _ = self.strip(_png(), ".png")
        self.assertTrue(any("pixel_hidden_data_not_removed" in w
                            for w in r["warnings"]))

    def test_dispatch_tool(self):
        fd, src = tempfile.mkstemp(suffix=".png")
        with os.fdopen(fd, "wb") as f:
            f.write(_png(_chunk(b"tEXt", b"k\x00v")))
        out = src + ".clean.png"
        self.addCleanup(lambda: [os.path.exists(p) and os.unlink(p)
                                 for p in (src, out)])
        r = dispatch("senses_strip_image",
                     {"image_path": src, "output_path": out})
        self.assertEqual(r["verdict"], "ready_to_share")
        bad = dispatch("senses_strip_image",
                       {"image_path": src, "output_path": src})
        self.assertEqual(bad["error"], "cannot_strip")

if __name__ == "__main__":
    unittest.main()
