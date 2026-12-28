"""FLAC/Ogg container mirror: block/page census, strip, proof."""
import os
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, strip_audio_metadata

FRAMES = b"\xff\xf8" + b"\x11" * 400


def streaminfo():
    packed = (16000 << 44) | (0 << 41) | (15 << 36) | 16000
    return (struct.pack(">HH", 4096, 4096) + b"\x00" * 6
            + packed.to_bytes(8, "big") + b"\x01" * 16)


def block(btype, data, last=False):
    return bytes([(0x80 if last else 0) | btype]) \
        + len(data).to_bytes(3, "big") + data


def comment(pairs, vendor=b"secret-encoder"):
    out = struct.pack("<I", len(vendor)) + vendor
    out += struct.pack("<I", len(pairs))
    for pair in pairs:
        out += struct.pack("<I", len(pair)) + pair
    return out


def flac(blocks):
    return b"fLaC" + b"".join(blocks) + FRAMES


def dirty_flac():
    picture = struct.pack(">I", 3) + struct.pack(">I", 10) \
        + b"image/jpeg" + struct.pack(">I", 0) + b"\x00" * 16 \
        + struct.pack(">I", 4) + b"jpeg"
    return flac([
        block(0, streaminfo()),
        block(4, comment([b"TITLE=secret title",
                          b"LOCATION=secret place"])),
        block(6, picture),
        block(2, b"ABCD" + b"x" * 40),
        block(1, b"\x00" * 8 + b"hidden!!", last=True)])


_CRC = []
for _i in range(256):
    _r = _i << 24
    for _ in range(8):
        _r = ((_r << 1) ^ 0x04C11DB7) & 0xFFFFFFFF \
            if _r & 0x80000000 else (_r << 1) & 0xFFFFFFFF
    _CRC.append(_r)


def ogg_page(serial, seq, granule, htype, packet):
    segs, left = [], len(packet)
    while left >= 255:
        segs.append(255)
        left -= 255
    segs.append(left)
    hdr = bytearray(b"OggS\x00") + bytes([htype]) \
        + struct.pack("<q", granule) + struct.pack("<I", serial) \
        + struct.pack("<I", seq) + b"\x00" * 4 \
        + bytes([len(segs)]) + bytes(segs)
    page = bytes(hdr) + packet
    crc = 0
    for b in page:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _CRC[((crc >> 24) ^ b) & 0xFF]
    return page[:22] + struct.pack("<I", crc) + page[26:]


def opus(serial=7, pairs=(b"TITLE=secret title",
                           b"LOCATION=secret place")):
    head = b"OpusHead\x01\x01" + b"\x00" * 11
    tags = b"OpusTags" + comment(list(pairs))
    return (ogg_page(serial, 0, 0, 0x02, head)
            + ogg_page(serial, 1, 0, 0x00, tags)
            + ogg_page(serial, 2, 960, 0x00, b"\xfc" + b"\x22" * 80)
            + ogg_page(serial, 3, 1920, 0x04, b"\xfc" + b"\x33" * 80))


class FlacOgg(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def put(self, name, data):
        path = os.path.join(self.dir, name)
        pathlib.Path(path).write_bytes(data)
        return path

    def test_flac_census_presence_only(self):
        f = audio_facts(self.put("a.flac", dirty_flac()))
        self.assertEqual(f["format"], "flac")
        self.assertEqual(f["sample_rate"], 16000)
        self.assertEqual(f["channels"], 1)
        self.assertEqual(f["duration_seconds"], 1.0)
        self.assertEqual(f["share_gate"], "strip_metadata_first")
        for leak in ("vorbis_comment_keys", "sensitive_comment_key",
                     "picture_block", "application_block",
                     "nonzero_padding_block"):
            self.assertIn(leak, f["metadata_leaks"])
        self.assertEqual(f["metadata_census"]["comment_keys"],
                         ["TITLE", "LOCATION"])
        self.assertNotIn("secret", str(f))

    def test_clean_flac_gate_ok(self):
        f = audio_facts(self.put(
            "a.flac", flac([block(0, streaminfo(), last=True)])))
        self.assertEqual(f["share_gate"],
                         "ok_no_trailing_or_leak_found")

    def test_flac_strip_proves_frames(self):
        src = self.put("a.flac", dirty_flac())
        out = os.path.join(self.dir, "clean.flac")
        r = strip_audio_metadata(src, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "clean_payload_identical")
        self.assertEqual(r["share_gate_after"],
                         "ok_no_trailing_or_leak_found")
        self.assertTrue(pathlib.Path(out).read_bytes()
                        .endswith(FRAMES))
        self.assertNotIn(b"secret", pathlib.Path(out).read_bytes())

    def test_flac_truncated_refused(self):
        src = self.put("a.flac", b"fLaC" + block(0, b"\x00" * 34)
                       + bytes([0x84]) + (999).to_bytes(3, "big"))
        out = os.path.join(self.dir, "o.flac")
        with self.assertRaises(ValueError):
            strip_audio_metadata(src, out)
        self.assertFalse(os.path.exists(out))

    def test_ogg_census_and_trailing(self):
        data = opus() + b"PK\x03\x04" + b"x" * 60
        f = audio_facts(self.put("a.opus", data))
        self.assertEqual(f["format"], "ogg")
        self.assertEqual(f["metadata_census"]["codecs"], ["opus"])
        self.assertEqual(f["channels"], 1)
        self.assertIn("sensitive_comment_key", f["metadata_leaks"])
        self.assertEqual(f["trailing_magic"],
                         "archive_zip_polyglot")
        self.assertEqual(f["share_gate"],
                         "do_not_share_trailing_payload")
        self.assertNotIn("secret", str(f))

    def test_ogg_strip_repaged_crc_valid(self):
        src = self.put("a.opus", opus() + b"PK\x03\x04" + b"x" * 60)
        out = os.path.join(self.dir, "clean.opus")
        r = strip_audio_metadata(src, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["trailing_bytes_removed"], 64)
        self.assertEqual(r["verdict"], "clean_payload_identical")
        after = audio_facts(out)
        self.assertEqual(after["metadata_census"]["crc_mismatches"], 0)
        self.assertEqual(after["metadata_census"]["seq_gaps"], 0)
        self.assertNotIn(b"secret", pathlib.Path(out).read_bytes())

    def test_ogg_chained_link_named_and_kept(self):
        data = opus(7) + opus(9, pairs=(b"TITLE=second",))
        f = audio_facts(self.put("a.ogg", data))
        self.assertEqual(f["metadata_census"]["chain_links"], 2)
        self.assertIn("chained_stream_extra_link",
                      f["metadata_leaks"])
        out = os.path.join(self.dir, "clean.ogg")
        r = strip_audio_metadata(
            self.put("b.ogg", data), out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "inspect_receipt")
        self.assertTrue(any("chained_links_kept" in w
                            for w in r["warnings"]))

    def test_ogg_corrupt_crc_strip_refused(self):
        data = bytearray(opus())
        data[-10] ^= 0xFF
        src = self.put("a.opus", bytes(data))
        f = audio_facts(src)
        self.assertEqual(f["metadata_census"]["crc_mismatches"], 1)
        out = os.path.join(self.dir, "o.opus")
        with self.assertRaises(ValueError):
            strip_audio_metadata(src, out)
        self.assertFalse(os.path.exists(out))

    def test_ogg_large_packet_survives_repage(self):
        head = b"OpusHead\x01\x01" + b"\x00" * 11
        big = b"\xfc" + b"\x44" * 60000
        data = (ogg_page(7, 0, 0, 0x02, head)
                + ogg_page(7, 1, 0, 0x00,
                           b"OpusTags" + comment([b"TITLE=x"]))
                + ogg_page(7, 2, 960, 0x04, big))
        src = self.put("a.opus", data)
        out = os.path.join(self.dir, "clean.opus")
        r = strip_audio_metadata(src, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(audio_facts(out)["metadata_census"]
                         ["crc_mismatches"], 0)

    def test_ogg_seq_gap_named(self):
        head = b"OpusHead\x01\x01" + b"\x00" * 11
        data = (ogg_page(7, 0, 0, 0x02, head)
                + ogg_page(7, 5, 960, 0x04, b"\xfc" + b"\x22" * 40))
        f = audio_facts(self.put("a.opus", data))
        self.assertEqual(f["metadata_census"]["seq_gaps"], 1)
        self.assertIn("page_sequence_gap", f["metadata_leaks"])


if __name__ == "__main__":
    unittest.main()
