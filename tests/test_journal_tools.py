import contextlib, io, json, pathlib, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.events import SenseEvent, Modality
from siraj_senses.fusion import fuse
from siraj_senses.imaging import image_size, normalize_bbox
from siraj_senses.journal import EventJournal
from siraj_senses.tools import tool_schemas, dispatch

def _png(w, h):
    """A real, valid 1-color PNG built with stdlib only (fixture)."""
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def _events():
    return [SenseEvent(Modality.VISION, "invoice", .94, bbox=(.1,.1,.9,.9), source="t"),
            SenseEvent(Modality.OCR, "text", .98, text="Total 4,900 DZD",
                       bbox=(.2,.7,.6,.8), source="t"),
            SenseEvent(Modality.VOICE_ACTIVITY, "voice", 1.0, start=0., end=2.5, source="t"),
            SenseEvent(Modality.SPEECH, "speech", 1.0, text="Read the total",
                       start=.1, end=2.4, source="t")]

class Imaging(unittest.TestCase):
    def test_png_size_real_fixture(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(_png(640, 480)); path = f.name
        self.assertEqual(image_size(path), (640, 480))
    def test_gif_and_unknown(self):
        with tempfile.NamedTemporaryFile(suffix=".gif", delete=False) as f:
            f.write(b"GIF89a" + struct.pack("<HH", 320, 200) + b"\x00" * 20); p = f.name
        self.assertEqual(image_size(p), (320, 200))
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"not an image at all, really........"); p = f.name
        self.assertIsNone(image_size(p))
    def test_normalize_clamps(self):
        self.assertEqual(normalize_bbox((0, 0, 1280, 480), (640, 480)),
                         (0.0, 0.0, 1.0, 1.0))
        with self.assertRaises(ValueError): normalize_bbox((0,0,1,1), (0, 5))

class GroundingUnits(unittest.TestCase):
    def test_pixel_ocr_never_grounds_wrong(self):
        # PaddleOCR pixel box vs YOLO normalized box: no fake link,
        # but the text is still read.
        r = fuse([SenseEvent(Modality.VISION, "invoice", .9, bbox=(0,0,1,1)),
                  SenseEvent(Modality.OCR, "text", .9, text="Total",
                             bbox=(128, 336, 384, 384),
                             meta={"bbox_units": "pixels"})])
        self.assertEqual(r["grounding_links"], [])
        self.assertEqual(r["summary"]["read_text"], "Total")
    def test_normalized_ocr_grounds(self):
        px = normalize_bbox((128, 336, 384, 384), (640, 480))
        r = fuse([SenseEvent(Modality.VISION, "invoice", .9, bbox=(0,0,1,1)),
                  SenseEvent(Modality.OCR, "text", .9, text="Total", bbox=px)])
        self.assertEqual(r["grounding_links"][0]["on_object"], "invoice")

class Journal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.j = EventJournal(f"{self.dir}/j.db")
    def tearDown(self): self.j.close()
    def test_record_sessions_replay(self):
        out = self.j.record(_events(), session="morning")
        self.assertEqual(out, {"session": "morning", "recorded": 4})
        self.assertEqual(self.j.sessions()[0]["events"], 4)
        r = self.j.replay("morning")
        self.assertEqual(r["session"], "morning")
        self.assertEqual(r["grounding_links"][0]["on_object"], "invoice")
        self.assertEqual(r["summary"]["transcript"], "Read the total")
        speech = [e for e in r["events"] if e["modality"] == "speech"][0]
        self.assertTrue(speech["meta"]["vad_confirmed"])
    def test_replay_unknown_session(self):
        with self.assertRaises(KeyError): self.j.replay("nope")
    def test_query_and_export(self):
        self.j.record(_events(), session="a")
        self.assertEqual(len(self.j.events(modality="ocr")), 1)
        out = self.j.export_jsonl(f"{self.dir}/out.jsonl", session="a")
        lines = pathlib.Path(out["path"]).read_text().strip().splitlines()
        self.assertEqual(out["exported"], 4)
        self.assertEqual(json.loads(lines[0])["label"], "invoice")
    def test_persistence_across_reopen(self):
        self.j.record(_events(), session="keep"); self.j.close()
        self.j = EventJournal(f"{self.dir}/j.db")
        self.assertEqual(self.j.replay("keep")["summary"]["objects"], 1)

class Tools(unittest.TestCase):
    def test_schemas_mcp_shaped(self):
        tools = tool_schemas()
        self.assertEqual({t["name"] for t in tools},
            {"senses_look","senses_image_facts", "senses_strip_image", "senses_audio_facts", "senses_strip_audio","senses_video_facts","senses_strip_video","senses_archive_facts","senses_strip_archive","senses_tar_facts","senses_strip_tar","senses_sqlite_facts","senses_strip_sqlite","senses_font_facts","senses_strip_font","senses_sevenzip_facts","senses_strip_sevenzip","senses_rar_facts","senses_strip_rar","senses_iso_facts","senses_strip_iso","senses_elf_facts","senses_strip_elf","senses_pe_facts","senses_strip_pe","senses_macho_facts","senses_strip_macho","senses_deb_facts","senses_strip_deb","senses_rpm_facts","senses_strip_rpm","senses_share_check","senses_context_carry","senses_document_facts","senses_listen","senses_speak","senses_voices","senses_fuse",
             "senses_turn_check", "senses_doctor","senses_credibility","senses_record_outcome","senses_reconcile", "senses_readback", "senses_identifier_check", "senses_identifier_readback", "senses_replay","senses_read_document","senses_vad","senses_stream_listen"})
        for t in tools:
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertTrue(t["description"])
    def test_dispatch_fuse_and_doctor(self):
        r = dispatch("senses_fuse", {"events": [e.to_dict() for e in _events()]})
        self.assertEqual(r["summary"]["read_text"], "Total 4,900 DZD")
        d = dispatch("senses_doctor")
        self.assertEqual(len(d["adapters"]), 7)
        self.assertTrue(all("audit" in a and "installed" in a for a in d["adapters"]))
    def test_speak_license_gate(self):
        r = dispatch("senses_speak", {"text": "hi", "voice_path": "v.onnx",
                                      "out_wav": "o.wav"})
        self.assertEqual(r["error"], "license_not_checked")
    def test_missing_model_is_hint_not_fake(self):
        # missing file is named as such; a real image with no models
        # installed returns header facts + per-sense pip hints,
        # never a fabricated detection (v0.8.0 degradation)
        r = dispatch("senses_look", {"image_path": "nope.png"})
        self.assertEqual(r["error"], "image_not_found")
        import os
        fixture = os.path.join(os.path.dirname(__file__),
                               "fixtures", "photo.png")
        r = dispatch("senses_look", {"image_path": fixture})
        self.assertEqual(r["image"]["format"], "png")
        self.assertEqual(r["fusion"]["summary"]["objects"], 0)
    def test_unknown_tool(self):
        self.assertEqual(dispatch("senses_smell")["error"], "unknown_tool")
    def test_missing_required_arg_is_named(self):
        r = dispatch("senses_turn_check", {"transcript": "hi"})
        self.assertEqual(r["error"], "bad_request")
        self.assertIn("missing required argument(s): text", r["hint"])
        r = dispatch("senses_vad", {})
        self.assertIn("audio_path", r["hint"])
    def test_non_object_args_and_events_are_bad_request(self):
        self.assertEqual(dispatch("senses_doctor", [1])["error"],
                         "bad_request")
        r = dispatch("senses_fuse", {"events": "nope"})
        self.assertEqual(r["error"], "bad_request")
        self.assertIn("list of event objects", r["hint"])
    def test_cli_tool_bad_json_is_error_data_not_traceback(self):
        from siraj_senses.cli import main as cli_main
        def run(args):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(args)
            return rc, json.loads(buf.getvalue())
        rc, out = run(["tool", "senses_doctor", "not json"])
        self.assertEqual((rc, out["error"]), (1, "bad_json"))
        rc, out = run(["tool", "senses_doctor", "{}"])
        self.assertEqual(rc, 0)
        self.assertIn("adapters", out)
        rc, out = run(["tool", "senses_smell", "{}"])
        self.assertEqual(rc, 1)
        self.assertIn("error", out)

if __name__ == "__main__": unittest.main()
