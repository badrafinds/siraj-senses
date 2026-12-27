"""Zero-model eyes: header facts + honest look() degradation."""
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from siraj_senses import dispatch, image_facts
from siraj_senses.pipeline import Senses

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "photo.png")


def _write(data, suffix=".bin"):
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return path


def _png_chunk(ctype, data):
    return (struct.pack(">I", len(data)) + ctype + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF))


def _jpeg(w=4032, h=3024, orientation=None, endian="<", progressive=False):
    parts = [b"\xff\xd8"]
    if orientation is not None:
        bo = b"II" if endian == "<" else b"MM"
        entry = struct.pack(endian + "HHI", 0x0112, 3, 1) \
            + struct.pack(endian + "H", orientation) + b"\x00\x00"
        tiff = bo + struct.pack(endian + "HI", 42, 8) \
            + struct.pack(endian + "H", 1) + entry \
            + struct.pack(endian + "I", 0)
        app1 = b"Exif\x00\x00" + tiff
        parts.append(b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1)
    sof = 0xC2 if progressive else 0xC0
    parts.append(bytes([0xFF, sof])
                 + struct.pack(">HBHHB", 17, 8, h, w, 3)
                 + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    parts.append(b"\xff\xda" + struct.pack(">H", 12) + b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    parts.append(b"\x00\x11\x22\xff\xd9")
    return b"".join(parts)


class TestImageFacts(unittest.TestCase):
    def facts(self, data, suffix=".bin"):
        path = _write(data, suffix)
        self.addCleanup(os.unlink, path)
        return image_facts(path)

    def test_committed_png_fixture(self):
        f = image_facts(FIXTURE)
        self.assertEqual((f["format"], f["width"], f["height"]),
                         ("png", 64, 48))
        self.assertEqual(f["color_type"], "rgb")
        self.assertEqual(f["bit_depth"], 8)
        self.assertFalse(f["interlaced"])
        self.assertFalse(f["portrait"])
        self.assertEqual(f["display_width"], 64)

    def test_apng_frames(self):
        ihdr = struct.pack(">IIBBBBB", 10, 10, 8, 6, 0, 0, 0)
        data = (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
                + _png_chunk(b"acTL", struct.pack(">II", 12, 0))
                + _png_chunk(b"IDAT", zlib.compress(b"\x00" * 41))
                + _png_chunk(b"IEND", b""))
        f = self.facts(data, ".png")
        self.assertTrue(f["animated"])
        self.assertEqual(f["frames"], 12)
        self.assertEqual(f["color_type"], "rgba")

    def test_jpeg_exif_orientation_swaps_display(self):
        for endian in ("<", ">"):
            f = self.facts(_jpeg(orientation=6, endian=endian), ".jpg")
            self.assertEqual((f["width"], f["height"]), (4032, 3024))
            self.assertEqual(f["exif_orientation"], 6)
            self.assertEqual(f["orientation"], "rotate-90-cw")
            self.assertEqual((f["display_width"], f["display_height"]),
                             (3024, 4032))
            self.assertTrue(f["portrait"])
            self.assertFalse(f["progressive"])
            self.assertEqual(f["components"], 3)

    def test_jpeg_no_exif_and_progressive(self):
        f = self.facts(_jpeg(800, 600, progressive=True), ".jpg")
        self.assertTrue(f["progressive"])
        self.assertNotIn("exif_orientation", f)
        self.assertEqual((f["display_width"], f["display_height"]),
                         (800, 600))

    def test_animated_gif_frame_walk(self):
        # 2 frames; compressed data contains 0x2C bytes that a naive
        # byte scan would miscount as extra frames.
        frame = (b"\x2c" + struct.pack("<HHHHB", 0, 0, 2, 2, 0)
                 + b"\x02\x04\x2c\x2c\x2c\x2c\x00")
        data = (b"GIF89a" + struct.pack("<HHBBB", 2, 2, 0x70, 0, 0)
                + frame + frame + b"\x3b")
        f = self.facts(data, ".gif")
        self.assertEqual(f["frames"], 2)
        self.assertTrue(f["animated"])
        self.assertEqual(f["color_depth_bits"], 8)

    def test_bmp_top_down(self):
        data = b"BM" + b"\x00" * 16 + struct.pack("<iiHH", 320, -200, 1, 24)
        f = self.facts(data, ".bmp")
        self.assertEqual((f["width"], f["height"]), (320, 200))
        self.assertTrue(f["top_down"])
        self.assertEqual(f["bit_depth"], 24)

    def test_webp_variants(self):
        vp8x = (b"RIFF" + struct.pack("<I", 22) + b"WEBPVP8X"
                + struct.pack("<I", 10) + bytes([0x12, 0, 0, 0])
                + (1919).to_bytes(3, "little")
                + (1079).to_bytes(3, "little"))
        f = self.facts(vp8x, ".webp")
        self.assertEqual((f["variant"], f["width"], f["height"]),
                         ("extended", 1920, 1080))
        self.assertTrue(f["animated"] and f["has_alpha"])
        bits = (63) | (47 << 14) | (1 << 28)
        vp8l = (b"RIFF" + struct.pack("<I", 17) + b"WEBPVP8L"
                + struct.pack("<I", 5) + b"\x2f"
                + bits.to_bytes(4, "little"))
        f = self.facts(vp8l, ".webp")
        self.assertEqual((f["variant"], f["width"], f["height"]),
                         ("lossless", 64, 48))
        self.assertTrue(f["has_alpha"])

    def test_unknown_and_truncated_say_so(self):
        f = self.facts(b"just some text, not an image at all")
        self.assertIsNone(f["format"])
        self.assertIsNone(f["width"])
        f = self.facts(b"\x89PNG\r\n\x1a\n\x00\x00", ".png")
        self.assertEqual(f["format"], "png")
        self.assertTrue(f["truncated"])
        f = self.facts(b"\xff\xd8\xff\xe0\x00\x04ab", ".jpg")
        self.assertEqual(f["format"], "jpeg")
        self.assertTrue(f["truncated"])

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            image_facts("/nonexistent/photo.jpg")


class TestLookDegradation(unittest.TestCase):
    def test_look_without_models_still_sees_facts(self):
        out = Senses().look(FIXTURE)
        self.assertEqual(out["image"]["format"], "png")
        # In CI neither model is installed; if one is, it ran.
        ran = set(out["senses_ran"])
        missing = {h["sense"] for h in out.get("missing_senses", [])}
        self.assertEqual(ran | missing, {"yolo", "paddleocr"})
        self.assertFalse(ran & missing)
        for h in out.get("missing_senses", []):
            self.assertIn("pip install", h["hint"])
        self.assertIn("summary", out["fusion"])

    def test_tool_dispatch(self):
        out = dispatch("senses_image_facts", {"image_path": FIXTURE})
        self.assertEqual(out["width"], 64)
        out = dispatch("senses_image_facts",
                       {"image_path": "/nonexistent/x.png"})
        self.assertEqual(out["error"], "image_not_found")
        out = dispatch("senses_look", {"image_path": FIXTURE})
        self.assertEqual(out["image"]["height"], 48)
        out = dispatch("senses_look", {"image_path": "/nonexistent/x.png"})
        self.assertEqual(out["error"], "image_not_found")


if __name__ == "__main__":
    unittest.main()
