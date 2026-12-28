"""Audio container ladder + stripper: WAV chunks, MP3 tags, proof."""
import os
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, dispatch, strip_audio_metadata, \
    tool_schemas


def chunk(cid, data):
    return cid + struct.pack("<I", len(data)) + data \
        + (b"\x00" if len(data) & 1 else b"")


def wav(extra=b"", trailing=b"", samples=b"\x00\x00" * 1600):
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
    body = b"WAVE" + chunk(b"fmt ", fmt) + extra \
        + chunk(b"data", samples)
    return b"RIFF" + struct.pack("<I", len(body)) + body + trailing


def info(*pairs):
    sub = b"".join(chunk(k, v + b"\x00") for k, v in pairs)
    return chunk(b"LIST", b"INFO" + sub)


def id3(frames):
    body = b""
    for fid, data in frames:
        body += fid + struct.pack(">I", len(data)) + b"\x00\x00" + data
    size = len(body)
    sync = bytes([(size >> 21) & 0x7F, (size >> 14) & 0x7F,
                  (size >> 7) & 0x7F, size & 0x7F])
    return b"ID3\x03\x00\x00" + sync + body


MP3_FRAMES = b"\xff\xfb\x90\x00" + b"\x00" * 200


class AudioContainer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def put(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_clean_wav_gate_ok(self):
        f = audio_facts(self.put("a.wav", wav()))
        self.assertEqual(f["share_gate"],
                         "ok_no_trailing_or_leak_found")
        self.assertEqual(f["trailing_bytes"], 0)

    def test_list_info_presence_only(self):
        f = audio_facts(self.put("a.wav", wav(info(
            (b"INAM", b"secret title"), (b"IART", b"secret name")))))
        self.assertIn("list_info_tags", f["metadata_leaks"])
        self.assertEqual(f["metadata_census"]["list_info_keys"],
                         ["INAM", "IART"])
        self.assertNotIn("secret", str(f))
        self.assertEqual(f["share_gate"], "strip_metadata_first")

    def test_bext_and_unknown_chunk_rank(self):
        extra = chunk(b"bext", b"x" * 602) + chunk(b"hDDn",
                                                   b"y" * 2048)
        f = audio_facts(self.put("a.wav", wav(extra)))
        self.assertIn("bext_originator_time_umid",
                      f["metadata_leaks"])
        self.assertIn("unknown_chunk:hDDn", f["metadata_leaks"])
        self.assertGreaterEqual(f["metadata_leak_rank"], 3)

    def test_trailing_zip_polyglot(self):
        f = audio_facts(self.put(
            "a.wav", wav(trailing=b"PK\x03\x04" + b"z" * 100)))
        self.assertEqual(f["trailing_magic"],
                         "archive_zip_polyglot")
        self.assertEqual(f["share_gate"],
                         "do_not_share_trailing_payload")

    def test_trailing_id3v1_named(self):
        f = audio_facts(self.put(
            "a.wav", wav(trailing=b"TAG" + b"\x00" * 125)))
        self.assertEqual(f["trailing_magic"], "id3v1_tag")
        self.assertIn("id3v1_tag", f["metadata_leaks"])

    def test_nonzero_filler_is_leak_zero_filler_is_not(self):
        bad = audio_facts(self.put(
            "a.wav", wav(chunk(b"JUNK", b"hidden!"))))
        good = audio_facts(self.put(
            "b.wav", wav(chunk(b"JUNK", b"\x00" * 64))))
        self.assertIn("nonzero_filler_chunk", bad["metadata_leaks"])
        self.assertNotIn("nonzero_filler_chunk",
                         good["metadata_leaks"])

    def test_strip_wav_proof_and_c2pa_kept(self):
        extra = info((b"INAM", b"secret")) \
            + chunk(b"c2pa", b"manifest") \
            + chunk(b"bext", b"x" * 100)
        src = self.put("a.wav", wav(extra, trailing=b"MZ" + b"q" * 50))
        out = os.path.join(self.dir, "clean.wav")
        r = strip_audio_metadata(src, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "clean_payload_identical")
        self.assertEqual(r["share_gate_after"],
                         "ok_no_trailing_or_leak_found")
        self.assertIn("chunk:c2pa", r["kept"])
        self.assertTrue(any("trailing_bytes" in x
                            for x in r["removed"]))
        self.assertIn("LSB", r["boundary"])
        after = audio_facts(out)
        self.assertTrue(after["metadata_census"]["c2pa_provenance"])
        self.assertEqual(after["duration_seconds"], 0.1)

    def test_strip_wav_drop_provenance_warns(self):
        src = self.put("a.wav", wav(chunk(b"c2pa", b"manifest")))
        out = os.path.join(self.dir, "clean.wav")
        r = strip_audio_metadata(src, out, keep_provenance=False)
        self.assertIn("provenance_removed_c2pa_chain_ended",
                      r["warnings"])
        self.assertNotIn("chunk:c2pa", r["kept"])

    def test_mp3_census_and_strip(self):
        tag = id3([(b"TIT2", b"\x00secret title"),
                   (b"APIC", b"\x00image/jpeg\x00\x03\x00cover"),
                   (b"GEOB", b"\x00app/octet\x00\x00\x00payload")])
        src = self.put("a.mp3", tag + MP3_FRAMES
                       + b"TAG" + b"\x00" * 125)
        f = audio_facts(src)
        self.assertEqual(f["format"], "mp3")
        self.assertIn("cover_art", f["metadata_leaks"])
        self.assertIn("embedded_object", f["metadata_leaks"])
        self.assertIn("id3v1_tag", f["metadata_leaks"])
        self.assertNotIn("secret", str(f))
        out = os.path.join(self.dir, "clean.mp3")
        r = strip_audio_metadata(src, out)
        self.assertTrue(r["payload_identical"])
        with open(out, "rb") as fh:
            self.assertEqual(fh.read(), MP3_FRAMES)
        self.assertEqual(r["share_gate_after"],
                         "ok_no_trailing_or_leak_found")

    def test_refusals_write_nothing(self):
        src = self.put("a.wav", wav())
        with self.assertRaises(ValueError):
            strip_audio_metadata(src, src)
        junk = self.put("a.bin", b"not audio at all")
        out = os.path.join(self.dir, "x.bin")
        with self.assertRaises(ValueError):
            strip_audio_metadata(junk, out)
        self.assertFalse(os.path.exists(out))
        cut = self.put("cut.wav", wav()[:30])
        with self.assertRaises(ValueError):
            strip_audio_metadata(cut, out)
        self.assertFalse(os.path.exists(out))

    def test_tool_registered_and_dispatches(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_strip_audio", names)
        src = self.put("a.wav", wav(info((b"ICMT", b"hi"))))
        out = os.path.join(self.dir, "clean.wav")
        r = dispatch("senses_strip_audio",
                     {"audio_path": src, "output_path": out})
        self.assertTrue(r["payload_identical"])
        bad = dispatch("senses_strip_audio",
                       {"audio_path": src, "output_path": src})
        self.assertEqual(bad["error"], "cannot_strip")


if __name__ == "__main__":
    unittest.main()
